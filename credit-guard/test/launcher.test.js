'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { spawnSync } = require('child_process');
const { fallbackReason } = require('../claude-guarded');

const LAUNCHER = path.join(__dirname, '..', 'claude-guarded');
const tmp = (name) => fs.mkdtempSync(path.join(os.tmpdir(), `cg-${name}-`));
const writeJson = (file, value) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, JSON.stringify(value)); };

// A stand-in for Claude Code: sends one model request to ANTHROPIC_BASE_URL (if it is local),
// records what it saw in $OUT, and exits 3.
const FAKE_CLAUDE = `#!/usr/bin/env node
const http = require('http');
const fs = require('fs');
const seen = { args: process.argv.slice(2), base: process.env.ANTHROPIC_BASE_URL || null, off: process.env.USAGE_GUARD_OFF || null };
const done = () => { fs.writeFileSync(process.env.OUT, JSON.stringify(seen)); process.exit(3); };
if (!seen.base || !seen.base.startsWith('http://127.0.0.1')) done();
else {
  const req = http.request(seen.base + '/v1/messages', { method: 'POST', headers: { 'x-claude-code-session-id': 's1' } }, (res) => {
    seen.status = res.statusCode; seen.reset = res.headers['anthropic-ratelimit-unified-reset'] || null;
    res.resume(); res.on('end', done);
  });
  req.end('{}');
}
`;

function setup({ guardBody } = {}) {
  const dir = tmp('launch');
  const claude = path.join(dir, 'claude');
  fs.writeFileSync(claude, FAKE_CLAUDE, { mode: 0o755 });
  const config = path.join(dir, 'config');
  fs.mkdirSync(config);
  if (guardBody) {
    const root = path.join(dir, 'guard');
    fs.mkdirSync(root);
    fs.writeFileSync(path.join(root, 'usage-guard.js'), `module.exports = { main: async () => { ${guardBody} } };`);
    writeJson(path.join(config, 'plugins', 'installed_plugins.json'), {
      version: 2, plugins: { 'credit-guard@trungjason': [{ scope: 'user', installPath: root, version: '0.5.0' }] },
    });
  }
  const out = path.join(dir, 'out.json');
  const env = { PATH: process.env.PATH, HOME: dir, CLAUDE_GUARDED_REAL: claude, CLAUDE_CONFIG_DIR: config, OUT: out };
  const launch = (extra = {}) => {
    const r = spawnSync(process.execPath, [LAUNCHER, '-p', 'hi'], { cwd: dir, env: { ...env, ...extra }, encoding: 'utf8' });
    return { ...r, seen: JSON.parse(fs.readFileSync(out, 'utf8')) };
  };
  return { dir, config, launch };
}

test('without the plugin, claude runs unchanged and its exit code passes through', () => {
  const r = setup().launch();
  assert.equal(r.status, 3);
  assert.equal(r.stdout, '');
  assert.match(r.stderr, /without the proxy \(credit-guard plugin not installed\)/);
  assert.deepEqual(r.seen, { args: ['-p', 'hi'], base: null, off: null });
});

test('with the plugin, claude talks through the proxy with the guard hooks off', () => {
  const r = setup({ guardBody: 'return { stdout: "" };' }).launch({ ANTHROPIC_BASE_URL: 'http://127.0.0.1:1' });
  assert.equal(r.status, 3);
  assert.equal(r.stdout, '');
  assert.match(r.seen.base, /^http:\/\/127\.0\.0\.1:\d+$/);
  assert.equal(r.seen.off, '1');
  assert.equal(r.seen.status, 502); // allowed, then forwarded to the unreachable upstream below
});

test('a guard stop reaches claude as a 429, without a reset when none can be found', () => {
  const { launch } = setup({ guardBody: 'return { stdout: JSON.stringify({ continue: false, stopReason: "Usage guard: stop" }) };' });
  const r = launch({ ANTHROPIC_BASE_URL: 'http://127.0.0.1:1' });
  assert.equal(r.seen.status, 429);
  assert.equal(r.seen.reset, null);
});

test('fallbackReason: guard version and settings that rule out the proxy', () => {
  const guard = { root: '/g', version: '0.5.0' };
  const cwd = tmp('proj');
  const config = tmp('cfg');
  const env = { CLAUDE_CONFIG_DIR: config };
  assert.equal(fallbackReason(env, cwd, guard), null);
  assert.equal(fallbackReason(env, cwd, null), 'credit-guard plugin not installed');
  assert.equal(fallbackReason({ ...env, USAGE_GUARD_OFF: '1' }, cwd, guard), 'USAGE_GUARD_OFF=1 is set');
  assert.equal(fallbackReason({ ...env, ANTHROPIC_API_KEY: 'k' }, cwd, guard), null);
  assert.equal(fallbackReason(env, cwd, { ...guard, version: '0.6.0' }), 'credit-guard 0.6.0 is installed, not 0.5.0');
  assert.equal(fallbackReason({ ...env, https_proxy: 'http://corp:3128' }, cwd, guard), 'https_proxy is set');
  writeJson(path.join(cwd, '.claude', 'settings.local.json'), { env: { ANTHROPIC_BASE_URL: 'https://gw' } });
  assert.match(fallbackReason(env, cwd, guard), /settings\.local\.json sets ANTHROPIC_BASE_URL$/);
  writeJson(path.join(config, 'settings.json'), { env: { ANTHROPIC_BASE_URL: 'https://gw' } });
  assert.match(fallbackReason(env, cwd, guard), /cg-cfg-[^/]+\/settings\.json sets ANTHROPIC_BASE_URL$/);
});
