'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const http = require('http');
const { startProxy } = require('../proxy');

const NOW = Date.parse('2026-12-02T03:00:00Z');

// An upstream that records requests and answers with a two-chunk event stream.
function upstream() {
  const seen = [];
  const server = http.createServer((req, res) => {
    let body = '';
    req.on('data', (c) => { body += c; });
    req.on('end', () => {
      seen.push({ method: req.method, url: req.url, host: req.headers.host, body });
      res.writeHead(200, { 'content-type': 'text/event-stream', 'x-up': '1' });
      res.write('event: a\ndata: 1\n\n');
      setTimeout(() => res.end('event: b\ndata: 2\n\n'), 10);
    });
  });
  return new Promise((resolve) => server.listen(0, '127.0.0.1', () => resolve({ server, seen, url: `http://127.0.0.1:${server.address().port}` })));
}

function request(port, { method = 'POST', path = '/v1/messages?beta=true', session = 's1', body = '{"model":"m"}' } = {}) {
  return new Promise((resolve, reject) => {
    const headers = { 'content-type': 'application/json' };
    if (session) headers['x-claude-code-session-id'] = session;
    const req = http.request({ host: '127.0.0.1', port, method, path, headers }, (res) => {
      let text = '';
      res.on('data', (c) => { text += c; });
      res.on('end', () => resolve({ status: res.statusCode, headers: res.headers, text }));
    });
    req.on('error', reject);
    req.end(body);
  });
}

async function withProxy(check, fn, base = '') {
  const up = await upstream();
  const calls = [];
  const proxy = await startProxy({
    upstream: up.url + base,
    check: async (sid) => { calls.push(sid); return check(sid); },
    now: () => NOW,
  });
  try { await fn({ port: proxy.port, up, calls }); } finally { await proxy.close(); up.server.close(); }
}

test('a stop with a reset answers 429 with the reset rounded up and never reaches upstream', () =>
  withProxy(() => ({ block: true, message: 'Usage guard: 5-hour limit at 81.0%', resetsAt: NOW + 3600e3 + 1 }), async ({ port, up, calls }) => {
    const r = await request(port);
    assert.equal(r.status, 429);
    assert.equal(r.headers['x-should-retry'], 'false');
    assert.equal(r.headers['anthropic-ratelimit-unified-status'], 'rejected');
    assert.equal(r.headers['anthropic-ratelimit-unified-reset'], String(Math.ceil((NOW + 3600e3 + 1) / 1000)));
    assert.deepEqual(JSON.parse(r.text), { type: 'error', error: { type: 'rate_limit_error', message: 'Usage guard: 5-hour limit at 81.0% (reset after 1h 1s)' } });
    assert.deepEqual(calls, ['s1']);
    assert.equal(up.seen.length, 0);
  }));

test('a stop without a reset, or with one already past, sends no reset header', () =>
  withProxy((sid) => ({ block: true, message: 'Usage guard: usage credits rose', resetsAt: sid === 'past' ? NOW - 1 : null }), async ({ port }) => {
    for (const session of ['none', 'past']) {
      const r = await request(port, { session });
      assert.equal(r.status, 429);
      assert.equal(r.headers['anthropic-ratelimit-unified-status'], 'rejected');
      assert.equal(r.headers['anthropic-ratelimit-unified-reset'], undefined);
      assert.equal(JSON.parse(r.text).error.message, 'Usage guard: usage credits rose');
    }
  }));

test('an allowed request is forwarded with its path, query and body, and streamed back', () =>
  withProxy(() => ({ block: false }), async ({ port, up }) => {
    const r = await request(port, { body: '{"model":"x"}' });
    assert.equal(r.status, 200);
    assert.equal(r.headers['x-up'], '1');
    assert.equal(r.text, 'event: a\ndata: 1\n\nevent: b\ndata: 2\n\n');
    assert.equal(up.seen[0].url, '/v1/messages?beta=true');
    assert.equal(up.seen[0].body, '{"model":"x"}');
    assert.equal(up.seen[0].host, new URL(up.url).host);
  }));

test('an upstream base path is kept', () =>
  withProxy(() => ({ block: false }), async ({ port, up }) => {
    await request(port);
    assert.equal(up.seen[0].url, '/gateway/v1/messages?beta=true');
  }, '/gateway/'));

test('only model requests with a session id are checked', () =>
  withProxy(() => ({ block: true, message: 'stop', resetsAt: null }), async ({ port, up, calls }) => {
    assert.equal((await request(port, { path: '/v1/messages/count_tokens' })).status, 200);
    assert.equal((await request(port, { session: null })).status, 200);
    assert.equal((await request(port, { method: 'GET', path: '/api/hello', body: '' })).status, 200);
    assert.deepEqual(calls, []);
    assert.equal(up.seen.length, 3);
  }));

test('a failing check forwards the request', () =>
  withProxy(() => { throw new Error('guard bug'); }, async ({ port, up }) => {
    assert.equal((await request(port)).status, 200);
    assert.equal(up.seen.length, 1);
  }));

test('the reset text counts whole hours, minutes and seconds', () =>
  withProxy((sid) => ({ block: true, message: 'm', resetsAt: NOW + Number(sid) }), async ({ port }) => {
    const text = async (ms) => JSON.parse((await request(port, { session: String(ms) })).text).error.message;
    assert.equal(await text(1), 'm (reset after 1s)');
    assert.equal(await text(59 * 60e3), 'm (reset after 59m 0s)');
    assert.equal(await text(2 * 3600e3 + 61e3), 'm (reset after 2h 1m 1s)');
  }));

test('a stream cut upstream is cut downstream too', async () => {
  const up = http.createServer((req, res) => {
    req.resume();
    res.writeHead(200, { 'content-type': 'text/event-stream' });
    res.write('event: a\ndata: 1\n\n');
    setTimeout(() => res.socket.destroy(), 20);
  });
  await new Promise((r) => up.listen(0, '127.0.0.1', r));
  const proxy = await startProxy({ upstream: `http://127.0.0.1:${up.address().port}`, check: async () => ({ block: false }) });
  try {
    const outcome = await new Promise((resolve) => {
      const req = http.request({ host: '127.0.0.1', port: proxy.port, method: 'POST', path: '/v1/messages', headers: { 'x-claude-code-session-id': 's1' } }, (res) => {
        res.on('data', () => {});
        res.on('end', () => resolve('end'));
        res.on('aborted', () => resolve('aborted'));
        res.on('error', () => resolve('error'));
      });
      req.on('error', () => resolve('error'));
      req.end('{}');
      setTimeout(() => resolve('hung'), 2000);
    });
    assert.notEqual(outcome, 'hung');
  } finally { await proxy.close(); up.close(); }
});

test('an unreachable upstream answers 502', async () => {
  const proxy = await startProxy({ upstream: 'http://127.0.0.1:1', check: async () => ({ block: false }) });
  try {
    const r = await request(proxy.port);
    assert.equal(r.status, 502);
  } finally { await proxy.close(); }
});
