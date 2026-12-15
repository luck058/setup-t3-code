'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');
const { findGuard, verdict } = require('../verdict');

const tmp = (name) => fs.mkdtempSync(path.join(os.tmpdir(), `cg-${name}-`));
const writeJson = (file, value) => { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, JSON.stringify(value)); };

// A Claude config dir with credit-guard registered at `root`.
function claudeConfig(root, { enabled } = {}) {
  const dir = tmp('cfg');
  writeJson(path.join(dir, 'plugins', 'installed_plugins.json'), {
    version: 2,
    plugins: { 'credit-guard@trungjason': [{ scope: 'user', installPath: root, version: '0.5.0' }] },
  });
  if (enabled !== undefined) writeJson(path.join(dir, 'settings.json'), { enabledPlugins: { 'credit-guard@trungjason': enabled } });
  return dir;
}

// A stand-in guard whose hook runs `body` (the text of an async function of (argv, io)).
function fakeGuard(body) {
  const root = tmp('fake');
  fs.writeFileSync(path.join(root, 'usage-guard.js'), `module.exports = { main: async (argv, io) => { ${body} } };`);
  return { id: 'credit-guard@trungjason', root, data: tmp('data') };
}

test('findGuard reads the plugin registry and names the plugin data dir', () => {
  const root = fakeGuard('').root;
  const dir = claudeConfig(root);
  assert.deepEqual(findGuard({ CLAUDE_CONFIG_DIR: dir }), {
    id: 'credit-guard@trungjason', root, data: path.join(dir, 'plugins', 'data', 'credit-guard-trungjason'), version: '0.5.0',
  });
});

test('findGuard skips a disabled or missing plugin', () => {
  const root = fakeGuard('').root;
  assert.equal(findGuard({ CLAUDE_CONFIG_DIR: claudeConfig(root, { enabled: false }) }), null);
  assert.equal(findGuard({ CLAUDE_CONFIG_DIR: claudeConfig(path.join(root, 'gone')) }), null);
  assert.equal(findGuard({ CLAUDE_CONFIG_DIR: tmp('empty') }), null);
});

test('the guard is asked with a PreToolUse event, plugin env and without USAGE_GUARD_OFF', async () => {
  const guard = fakeGuard(`globalThis.seen = { argv, ev: JSON.parse(io.stdin), env: io.env }; return { stdout: '' };`);
  const v = await verdict(guard, { sessionId: 's1', cwd: '/work', env: { USAGE_GUARD_OFF: '1', X: 'y' } });
  assert.deepEqual(v, { block: false });
  const { argv, ev, env } = globalThis.seen;
  assert.deepEqual(argv, ['hook']);
  assert.equal(ev.hook_event_name, 'PreToolUse');
  assert.equal(ev.session_id, 's1');
  assert.equal(ev.cwd, '/work');
  assert.equal(env.USAGE_GUARD_OFF, undefined);
  assert.equal(env.X, 'y');
  assert.equal(env.CLAUDE_PLUGIN_ROOT, guard.root);
  assert.equal(env.CLAUDE_PLUGIN_DATA, guard.data);
});

test('fails open: no guard, no session, a throw, bad output, a warning, a slow guard', async () => {
  const a = { sessionId: 's1', cwd: '/', env: {} };
  assert.deepEqual(await verdict(null, a), { block: false });
  assert.deepEqual(await verdict(fakeGuard('return { stdout: "{}" };'), { ...a, sessionId: undefined }), { block: false });
  assert.deepEqual(await verdict(fakeGuard('throw new Error("bug");'), a), { block: false });
  assert.deepEqual(await verdict(fakeGuard('return { stdout: "not json" };'), a), { block: false });
  assert.deepEqual(await verdict(fakeGuard('return { stdout: JSON.stringify({ systemMessage: "warn" }) };'), a), { block: false });
  const slow = fakeGuard('await new Promise((r) => setTimeout(r, 200)); return { stdout: JSON.stringify({ continue: false, stopReason: "x" }) };');
  assert.deepEqual(await verdict(slow, { ...a, timeoutMs: 20 }), { block: false });
});

// The real credit-guard, from a checkout named by CREDIT_GUARD_SRC (the pinned version).
const SRC = process.env.CREDIT_GUARD_SRC;
const real = { skip: SRC ? false : 'set CREDIT_GUARD_SRC to a credit-guard checkout' };
const NOW = Date.parse('2026-12-02T03:00:00Z');
const FIVE_H_RESET = Date.parse('2026-12-03T07:00:00Z');
const WEEK_RESET = Date.parse('2026-12-07T09:00:00Z');

function usage({ fiveHour = 12.3, week = 33.7, credits = null } = {}) {
  return {
    five_hour: { utilization: fiveHour, utilization_precise: fiveHour, resets_at: '2026-12-03T07:00:00+00:00' },
    seven_day: { utilization: week, utilization_precise: week, resets_at: '2026-12-07T09:00:00+00:00' },
    extra_usage: credits === null
      ? { is_enabled: false, monthly_limit: null, used_credits: null }
      : { is_enabled: true, monthly_limit: 5000, used_credits: credits },
  };
}

function realGuard(limits) {
  const data = tmp('data');
  const cred = path.join(tmp('cred'), '.credentials.json');
  writeJson(cred, { claudeAiOauth: { accessToken: 'tok', expiresAt: NOW + 1e9 } });
  writeJson(path.join(data, 'config.json'), { endpoint_ttl_s: 30, limits });
  const env = { USAGE_GUARD_CREDENTIALS: cred, USAGE_GUARD_TZ: 'UTC', CLAUDE_CONFIG_DIR: tmp('cfg') };
  return { guard: { id: 'credit-guard@trungjason', root: SRC, data }, env };
}

const ask = (guard, env, body, sessionId = 's1', nowMs = NOW) => verdict(guard, {
  sessionId, cwd: tmp('proj'), env,
  io: { nowMs, platform: 'linux', fetchImpl: async () => ({ status: 200, text: async () => JSON.stringify(body) }) },
});

test('real guard: under every limit allows', real, async () => {
  const { guard, env } = realGuard({ '5h': { ask: 80 } });
  assert.deepEqual(await ask(guard, env, usage()), { block: false });
});

test('real guard: an ask limit stops until that window resets', real, async () => {
  const { guard, env } = realGuard({ '5h': { ask: 80 } });
  const v = await ask(guard, env, usage({ fiveHour: 81 }));
  assert.equal(v.block, true);
  assert.match(v.message, /^Usage guard: 5-hour limit at 81\.0%/);
  assert.equal(v.resetsAt, FIVE_H_RESET);
});

test('real guard: two ask limits reached wait for the later reset', real, async () => {
  const { guard, env } = realGuard({ '5h': { ask: 80 }, week: { ask: 50 } });
  const v = await ask(guard, env, usage({ fiveHour: 81, week: 60 }));
  assert.equal(v.block, true);
  assert.equal(v.resetsAt, WEEK_RESET);
});

test('real guard: an ask stop the guard could not record has no reset', real, async () => {
  const { guard, env } = realGuard({ '5h': { ask: 80 }, week: { ask: 50 } });
  await ask(guard, env, usage({ fiveHour: 81, week: 60 }));
  // Another process holds the state lock, so this stop is not recorded.
  fs.writeFileSync(path.join(guard.data, 'refresh.lock'), 'other');
  const v = await ask(guard, env, usage({ fiveHour: 81, week: 60 }), 's1', NOW + 60e3);
  assert.equal(v.block, true);
  assert.match(v.message, /^Usage guard: 5-hour limit at 81\.0%/);
  assert.equal(v.resetsAt, null);
});

test('real guard: a hard limit stops until its window resets', real, async () => {
  const { guard, env } = realGuard({ week: { hard: 50 } });
  const v = await ask(guard, env, usage({ week: 60 }));
  assert.equal(v.block, true);
  assert.match(v.message, /^Usage guard: weekly limit at 60\.0% \(hard stop/);
  assert.equal(v.resetsAt, WEEK_RESET);
});

test('real guard: a credit tripwire stop has no reset', real, async () => {
  const { guard, env } = realGuard({});
  assert.deepEqual(await ask(guard, env, usage({ credits: 100 })), { block: false });
  const v = await ask(guard, env, usage({ credits: 250 }), 's1', NOW + 120e3);
  assert.equal(v.block, true);
  assert.match(v.message, /^Usage guard: usage credits rose/);
  assert.equal(v.resetsAt, null);
});
