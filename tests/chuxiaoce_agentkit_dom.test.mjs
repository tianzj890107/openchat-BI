import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {createRequire} from 'node:module';

const require = createRequire(new URL('../frontend/', import.meta.url));
const {JSDOM} = require('jsdom');
const bundle = await readFile(process.env.ASSISTANT_TEST_BUNDLE || new URL('../bi_agent/web/static/vendor/agentkit/workbench-assistant.js', import.meta.url), 'utf8');

function sseResponse(frames) {
  const encoder = new TextEncoder();
  let index = 0;
  return {
    ok: true,
    status: 200,
    body: {
      getReader() {
        return {
          async read() {
            if (index >= frames.length) return {done: true, value: undefined};
            return {done: false, value: encoder.encode(`data: ${JSON.stringify(frames[index++])}\n\n`)};
          },
        };
      },
    },
    text: async () => '',
    json: async () => ({}),
  };
}

function jsonResponse(body) {
  return {ok: true, status: 200, json: async () => body, text: async () => JSON.stringify(body)};
}

async function waitFor(predicate, timeout = 4000) {
  const started = Date.now();
  while (Date.now() - started < timeout) {
    const value = predicate();
    if (value) return value;
    await new Promise((resolve) => setTimeout(resolve, 25));
  }
  throw new Error('timeout waiting for DOM');
}

async function boot({path = '/cockpit/assistant', surface = 'assistant', history = [], referrer} = {}) {
  const dom = new JSDOM(`<!doctype html><html><body><div id="agentkit-root" data-a360="${surface}" data-app-version="ontology-v0.3.6"></div></body></html>`, {
    url: `https://cockpit.example/app${path}`,
    referrer,
    runScripts: 'outside-only',
    pretendToBeVisual: true,
  });
  const {window} = dom;
  for (const key of ['TransformStream', 'ReadableStream', 'TextEncoder', 'TextDecoder', 'MessageChannel', 'MessagePort', 'Response', 'Request', 'Headers']) {
    if (globalThis[key] && !window[key]) window[key] = globalThis[key];
  }
  window.ResizeObserver ||= class { observe() {} unobserve() {} disconnect() {} };
  window.WebGL2RenderingContext ||= class WebGL2RenderingContext {};
  window.WebGLRenderingContext ||= class WebGLRenderingContext {};
  window.HTMLCanvasElement.prototype.getContext ||= () => null;
  window.matchMedia ||= () => ({matches: false, addEventListener() {}, removeEventListener() {}, addListener() {}, removeListener() {}});
  window.scrollTo ||= () => {};
  window.APP_ROOT_PATH = '/app';
  const calls = [];
  window.fetch = async (url, init = {}) => {
    const target = String(url);
    calls.push({url: target, method: String(init.method || 'GET').toUpperCase(), body: init.body});
    if (target.endsWith('/api/meta')) {
      return jsonResponse({agent: {model: '团队模型 · 深度分析'}});
    }
    if (target.endsWith('/api/analysis360/history')) {
      return jsonResponse({conversations: history});
    }
    if (target.includes('/api/analysis360/chat')) {
      return sseResponse([{type: 'text_delta', text: '先看商机覆盖。'}, {type: 'done', cockpit_revision: 7}]);
    }
    if (target.includes('/api/analysis360/history/')) {
      if (target.endsWith('/archive')) {
        history = [];
        return jsonResponse({ok: true});
      }
      return jsonResponse({id: 'a360-test', title: '客户风险', turns: [{id: 't1', user: '原来的问题', assistant: {text: '已保存的答案'}}]});
    }
    return jsonResponse({});
  };
  window.eval(bundle);
  const root = window.document.getElementById('agentkit-root');
  await waitFor(() => root.querySelector('.ak-shell'));
  return {dom, window, root, calls};
}

test('the shareable assistant opens both panes and puts the composer last in the conversation', async () => {
  const {root, window} = await boot();
  assert.equal(root.querySelector('.ak-brand-name')?.textContent, '储小策智能助手');
  assert.ok(root.querySelector('.ak-sessions'), 'session sidebar is mounted');
  assert.ok(root.querySelector('.ak-session-pane'), 'shared SessionList container is mounted');
  assert.equal(root.querySelector('.ak-nav-footer'), null);
  const thread = root.querySelector('[data-agentkit-thread]');
  assert.ok(thread, 'conversation column is mounted');
  assert.ok(root.querySelector('[data-agentkit-board]'), 'board column is mounted');
  assert.ok(root.querySelector('.ak-composer-input'), 'sticky composer is mounted');
  assert.equal(root.querySelectorAll('.ak-divider').length, 2, 'both shared dividers are mounted');
  assert.ok(thread.lastElementChild.matches('.ak-composer-dock'));
  assert.equal([...root.querySelectorAll('a')].find((link) => link.textContent === '返回主页')?.getAttribute('href'), '/app/cockpit/overview');
  for (const label of ['会话', '对话', '看板', '本体库/数据源（只读）', '显示对话看板', '收起']) {
    assert.ok(![...root.querySelectorAll('button')].some((button) => button.textContent.trim() === label));
  }
  window.close();
});

test('questions go to the 360 endpoints and never touch generic configuration APIs', async () => {
  const {root, calls, window} = await boot();
  [...root.querySelectorAll('.ak-suggestions button')][0].click();
  const send = await waitFor(() => root.querySelector('.ak-send:not(:disabled)'));
  send.click();
  await waitFor(() => calls.some((call) => call.url.includes('/api/analysis360/chat')));
  const chat = calls.find((call) => call.url.includes('/api/analysis360/chat'));
  const body = JSON.parse(chat.body);
  assert.equal(body.analysis360_direct, true);
  assert.ok(chat.url.endsWith('/app/api/analysis360/chat'));
  const saved = await waitFor(() => calls.find((call) => call.url.endsWith('/api/analysis360/history') && call.method === 'POST'));
  assert.equal(JSON.parse(saved.body).revision, 7);
  for (const forbidden of ['/api/config', '/api/sources', '/api/conversations', '/api/report', '/api/roles']) {
    assert.equal(calls.some((call) => call.url.includes(forbidden)), false, `no ${forbidden} request`);
  }
  window.close();
});

test('archiving an assistant history entry uses the customer archive endpoint', async () => {
  const {root, calls, window} = await boot({history: [{id: 'a360-test', title: '客户风险'}]});
  const archive = await waitFor(() => root.querySelector('.ak-session-archive'));
  archive.click();
  const confirm = await waitFor(() => root.querySelector('dialog .ak-primary'));
  confirm.click();
  await waitFor(() => !root.querySelector('.ak-session-row'));
  assert.equal(calls.find(({url}) => url.endsWith('/a360-test/archive')).method, 'POST');
  assert.ok(calls.some(({url}) => url === '/app/api/analysis360/history/a360-test/archive'));
  assert.ok(calls.every(({url}) => !url.includes('/api/conversations')));
  window.close();
});

test('the embedded conversation opens the current chat without loading a session list', async () => {
  const {root, window, calls} = await boot({path: '/cockpit/assistant/sessions?session=a360-test', surface: 'sessions'});
  assert.ok(root.querySelector('[data-agentkit-thread] .ak-composer-input'));
  assert.equal(Boolean(root.querySelector('.ak-brand, .ak-sessions, .ak-nav-footer, [data-agentkit-board]')), false);
  await waitFor(() => root.textContent.includes('已保存的答案'));
  assert.ok(calls.some(({url}) => url.endsWith('/api/analysis360/history/a360-test')));
  const textarea = root.querySelector('.ak-composer-input');
  Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set.call(textarea, '继续分析');
  textarea.dispatchEvent(new window.Event('input', {bubbles: true}));
  (await waitFor(() => root.querySelector('.ak-send:not(:disabled)'))).click();
  const chat = await waitFor(() => calls.find(({url}) => url.endsWith('/api/analysis360/chat')));
  assert.equal(JSON.parse(chat.body).session_id, 'a360-test');
  const saved = await waitFor(() => calls.find(({url, method}) => url.endsWith('/api/analysis360/history') && method === 'POST'));
  assert.equal(JSON.parse(saved.body).session_id, 'a360-test');
  assert.ok(!calls.some(({url, method}) => url.endsWith('/api/analysis360/history') && method === 'GET'));
  window.close();
});

test('a selected history entry restores in the full assistant and clears the temporary URL', async () => {
  const {root, window, calls} = await boot({path: '/cockpit/assistant?session=a360-test'});
  await waitFor(() => root.textContent.includes('已保存的答案'));
  assert.ok(calls.some(({url}) => url.endsWith('/api/analysis360/history/a360-test')));
  assert.equal(window.location.search, '');
  window.close();
});

test('return home uses the previous browser entry for an assistant opened from another frontend', async () => {
  const {root, window} = await boot({referrer: 'https://portal.example/'});
  Object.defineProperty(window.history, 'length', {value: 2});
  let wentBack = false;
  window.history.back = () => { wentBack = true; };
  const link = root.querySelector('.ak-assistant-return');
  link.click();
  assert.equal(wentBack, true);
  window.close();
});

test('return home uses the frontend referrer when the assistant opens in a new tab', async () => {
  const source = 'https://portal.example/energy/cockpit?region=domestic';
  const {root, window} = await boot({referrer: source});
  assert.equal(root.querySelector('.ak-assistant-return').href, source);
  window.close();
});
