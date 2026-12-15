'use strict';
// A local proxy between Claude Code and the Anthropic API. Before each model request it asks
// `check` about the session; on a stop it answers the way the API answers a usage limit, so
// Claude Code (and T3 Code reading its output) treat the stop as a usage limit with a reset.
const http = require('http');
const https = require('https');

const SESSION_HEADER = 'x-claude-code-session-id';

function isModelRequest(req) {
  return req.method === 'POST' && req.url.split('?')[0] === '/v1/messages' && !!req.headers[SESSION_HEADER];
}

// "1h 59m 30s", rounded up to whole seconds.
function duration(ms) {
  const total = Math.ceil(ms / 1000);
  const h = Math.floor(total / 3600);
  const m = Math.floor((total % 3600) / 60);
  return [h && `${h}h`, m && `${m}m`, `${total % 60}s`].filter(Boolean).join(' ');
}

// x-should-retry stops Claude Code retrying. A known reset goes out twice: in the unified
// headers, which Claude Code reports as a rejected rate limit (OAuth sessions, first stop in
// a process), and as "(reset after …)" in the message, which T3 Code reads from any 429.
function sendStop(res, v, nowMs) {
  const headers = {
    'content-type': 'application/json',
    'x-should-retry': 'false',
    'anthropic-ratelimit-unified-status': 'rejected',
  };
  let message = v.message;
  if (typeof v.resetsAt === 'number' && v.resetsAt > nowMs) {
    // Rounded up: a reset before the failed run ends would not arm T3 Code's resume.
    headers['anthropic-ratelimit-unified-reset'] = String(Math.ceil(v.resetsAt / 1000));
    message = `${message} (reset after ${duration(v.resetsAt - nowMs)})`;
  }
  res.writeHead(429, headers);
  res.end(JSON.stringify({ type: 'error', error: { type: 'rate_limit_error', message } }));
}

function forward(req, res, upstream) {
  const base = new URL(upstream);
  const target = new URL(base.pathname.replace(/\/$/, '') + req.url, base);
  const headers = { ...req.headers, host: target.host };
  const lib = target.protocol === 'http:' ? http : https;
  const up = lib.request(target, { method: req.method, headers }, (upRes) => {
    res.writeHead(upRes.statusCode, upRes.headers);
    upRes.pipe(res);
    // A cut upstream stream must cut Claude's too, or Claude waits on it forever.
    upRes.on('aborted', () => res.destroy());
    upRes.on('error', () => res.destroy());
  });
  res.on('close', () => { if (!res.writableFinished) up.destroy(); });
  up.on('error', () => {
    if (res.headersSent) return res.destroy();
    res.writeHead(502, { 'content-type': 'application/json' });
    res.end(JSON.stringify({ type: 'error', error: { type: 'api_error', message: 'credit-guard proxy: upstream unreachable' } }));
  });
  req.pipe(up);
}

// check(sessionId) resolves to { block: false } or { block: true, message, resetsAt }.
function startProxy({ upstream, check, now = Date.now }) {
  const server = http.createServer(async (req, res) => {
    let v = { block: false };
    if (isModelRequest(req)) {
      try { v = await check(String(req.headers[SESSION_HEADER])); } catch { v = { block: false }; }
    }
    if (!v || !v.block) return forward(req, res, upstream);
    req.resume();
    sendStop(res, v, now());
  });
  return new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(0, '127.0.0.1', () => resolve({
      port: server.address().port,
      close: () => new Promise((done) => { server.close(() => done()); server.closeAllConnections(); }),
    }));
  });
}

module.exports = { startProxy };
