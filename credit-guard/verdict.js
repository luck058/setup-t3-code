'use strict';
// Asks the installed credit-guard plugin whether a Claude session may send its next API
// request, through the guard's own hook entry point, so every limit it knows applies.
const fs = require('fs');
const os = require('os');
const path = require('path');

const TIMEOUT_MS = 10000;
const ALLOW = Object.freeze({ block: false });

// Stops with no reset to wait for: credit stops, and stops while usage can't be read.
const NO_RESET = /^Usage guard: (monthly credit cap|usage credits rose|can't confirm )/;

const configDir = (env) => env.CLAUDE_CONFIG_DIR || path.join(os.homedir(), '.claude');

function readJson(file) {
  try { return JSON.parse(fs.readFileSync(file, 'utf8')); } catch { return null; }
}

// The credit-guard plugin Claude Code installed for this user: { id, root, data, version },
// or null when it is missing or disabled. root is what Claude Code passes its hooks as
// CLAUDE_PLUGIN_ROOT, data as CLAUDE_PLUGIN_DATA.
function findGuard(env) {
  const dir = configDir(env);
  const registry = readJson(path.join(dir, 'plugins', 'installed_plugins.json'));
  const enabled = (readJson(path.join(dir, 'settings.json')) || {}).enabledPlugins || {};
  for (const [id, entries] of Object.entries((registry && registry.plugins) || {})) {
    if (!/^credit-guard@/.test(id) || enabled[id] === false || !Array.isArray(entries)) continue;
    const e = entries.find((x) => x && x.scope === 'user' && x.installPath);
    if (!e || !fs.existsSync(path.join(e.installPath, 'usage-guard.js'))) continue;
    const data = path.join(dir, 'plugins', 'data', id.replace(/[^A-Za-z0-9_-]/g, '-'));
    return { id, root: e.installPath, data, version: e.version || null };
  }
  return null;
}

function withTimeout(promise, ms) {
  let timer;
  const late = new Promise((_, reject) => { timer = setTimeout(() => reject(new Error('timeout')), ms); });
  return Promise.race([promise, late]).finally(() => clearTimeout(timer));
}

// The time (epoch ms) the stop described by `message` lifts, or null. `since` is when the
// guard was asked.
function resetOf(guard, message, sessionId, since, env) {
  if (NO_RESET.test(message)) return null;
  const lib = (name) => require(path.join(guard.root, 'lib', name));
  const { paths, loadConfig } = lib('config.js');
  const p = paths(env, guard.root);
  const state = lib('state.js').readState(p.state);
  // Ask, default and session-budget stops: the guard has just recorded what was reached.
  const stop = state.sessions && state.sessions[sessionId] && state.sessions[sessionId].stopped;
  if (stop && stop.at >= since) {
    const times = [...(stop.reached || []), ...(stop.budgets || [])].map((x) => x && x.resetsAt);
    if (!times.length || times.some((t) => typeof t !== 'number')) return null;
    return Math.max(...times);
  }
  // Hard stops are never recorded. They name their meter, whose reset comes from the
  // reading the guard used. Any other stop without a fresh record (the guard could not
  // take its state lock) may have several limits behind it, so its reset is unknown.
  if (!message.includes('% (hard stop at ')) return null;
  const { label } = lib('meters.js');
  const models = Object.keys((state.readings && state.readings.endpoint && state.readings.endpoint.models) || {});
  for (const key of ['five_hour', 'seven_day', ...models]) {
    if (!message.startsWith(`Usage guard: ${label(key)} limit at `)) continue;
    const eff = lib('decide.js').effectiveWindow(state, key, loadConfig(p.dir), since);
    return eff.status === 'known' && typeof eff.resetsAt === 'number' ? eff.resetsAt : null;
  }
  return null;
}

// { block: false } or { block: true, message, resetsAt }. Fails open: a missing guard, an
// error or a slow answer allows the request, as the guard's own hooks do.
async function verdict(guard, { sessionId, cwd, env, io = {}, timeoutMs = TIMEOUT_MS }) {
  if (!guard || !sessionId) return ALLOW;
  try {
    const genv = { ...env, CLAUDE_PLUGIN_ROOT: guard.root, CLAUDE_PLUGIN_DATA: guard.data };
    delete genv.USAGE_GUARD_OFF;
    const since = typeof io.nowMs === 'number' ? io.nowMs : Date.now();
    const event = { hook_event_name: 'PreToolUse', session_id: sessionId, cwd, tool_name: 'Claude API request', tool_input: {} };
    const { main } = require(path.join(guard.root, 'usage-guard.js'));
    const r = await withTimeout(main(['hook'], { ...io, stdin: JSON.stringify(event), env: genv }), timeoutMs);
    const out = r && r.stdout ? JSON.parse(r.stdout) : null;
    if (!out || out.continue !== false) return ALLOW;
    const message = String(out.stopReason || 'Usage guard: work stopped.');
    let resetsAt = null;
    try { resetsAt = resetOf(guard, message, sessionId, since, genv); } catch {}
    return { block: true, message, resetsAt };
  } catch {
    return ALLOW;
  }
}

module.exports = { findGuard, verdict };
