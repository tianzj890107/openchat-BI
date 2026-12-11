// Browser-level smoke: the shipped bundle must mount the AgentKit shell.
//
// The route tests prove the server renders the page; this test proves the
// committed IIFE actually boots in a DOM with the shipped template — the
// closest reproducible check to opening the URL in a browser.
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {dirname, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';
import {createRequire} from 'node:module';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
// jsdom is a frontend devDependency; resolve it from the frontend package so
// the test does not require a second node_modules at the repo root.
const frontendRequire = createRequire(resolve(ROOT, 'frontend/package.json'));
const {JSDOM} = frontendRequire('jsdom');
const TEMPLATE = resolve(ROOT, 'bi_agent/web/static/agentkit/index.html');
const BUNDLE = process.env.AGENTKIT_TEST_BUNDLE || resolve(ROOT, 'bi_agent/web/static/vendor/agentkit/workbench-agentkit.js');

function renderTemplate(template) {
  return template
    .replaceAll('@@APP_ROOT_PATH@@', '')
    .replaceAll('@@APP_VERSION@@', 'ontology-v0.0.0')
    .replaceAll('@@AGENTKIT_CSS_VERSION@@', '1')
    .replaceAll('@@AGENTKIT_JS_VERSION@@', '1')
    // The bundle is injected manually so jsdom never tries to load the URL.
    .replace(/<script[^>]*workbench-agentkit\.js[^>]*><\/script>/, '');
}

function sseResponse(window, frames, {delayMs = 0} = {}) {
  const encoder = new window.TextEncoder();
  const stream = new window.ReadableStream({
    async start(controller) {
      for (const frame of frames) {
        if (delayMs) await new Promise((done) => setTimeout(done, delayMs));
        controller.enqueue(encoder.encode(`data: ${JSON.stringify(frame)}\n\n`));
      }
      controller.close();
    },
  });
  return {ok: true, status: 200, headers: {get: () => null}, body: stream, text: async () => ''};
}

function stubFetch(window, {chatFrames = null, chatDelay = 0, activatePayload = null, endpoints = {}} = {}) {
  const calls = [];
  window.fetch = async (url, options = {}) => {
    const target = String(url);
    calls.push({url: target, method: options.method || 'GET', body: options.body});
    const handler = endpoints[target.split('?')[0]];
    if (handler) {
      const {body, status = 200} = handler(options);
      return {ok: status < 400, status, text: async () => JSON.stringify(body)};
    }
    if (target.includes('api/chat') || target.includes('api/report/chat')) {
      if (chatFrames) return sseResponse(window, chatFrames, {delayMs: chatDelay});
      return sseResponse(window, [{type: 'done', turn_id: 't1'}]);
    }
    if (target.includes('/activate')) {
      return {
        ok: true,
        status: 200,
        headers: {get: () => null},
        text: async () => JSON.stringify(activatePayload || {session_id: '', messages: [], agentkit: {}}),
      };
    }
    if (target.includes('api/choice') || target.includes('api/report/choice')) {
      return sseResponse(window, [
        {type: 'text_delta', turn_id: 't2', text: '已按选择继续。'},
        {type: 'done', turn_id: 't2'},
      ]);
    }
    const body = target.includes('api/conversations')
      ? {conversations: [{id: 'conv-1', title: 'PACK 未签单商机', updated_at: '2026-11-24T10:00:00'}]}
      : {ok: true};
    return {
      ok: true,
      status: 200,
      headers: {get: () => null},
      text: async () => JSON.stringify(body),
      json: async () => body,
    };
  };
  return calls;
}

async function boot(options = {}) {
  const template = await readFile(TEMPLATE, 'utf8');
  const dom = new JSDOM(renderTemplate(template), {
    url: options.url
      || 'http://localhost/workbench-agentkit?source=v61-cockpit&anchor=PACK_OPP_COVERAGE&period=2026Q3',
    pretendToBeVisual: true,
    runScripts: 'outside-only',
  });
  const {window} = dom;
  for (const [key, value] of Object.entries(options.sessionStorageSeed || {})) {
    window.sessionStorage.setItem(key, value);
  }
  window.ResizeObserver = class {
    observe() {}
    unobserve() {}
    disconnect() {}
  };
  window.HTMLElement.prototype.scrollIntoView ??= () => {};
  // jsdom ships a DOM but not every WHATWG stream/encoding API the runtime uses.
  for (const name of ['TransformStream', 'ReadableStream', 'WritableStream', 'TextDecoder', 'TextEncoder', 'structuredClone']) {
    if (typeof globalThis[name] !== 'undefined' && typeof window[name] === 'undefined') {
      window[name] = globalThis[name];
    }
  }
  // Sigma probes WebGL globals at import time; the smoke test never renders
  // the graph, so the constructors only need to exist.
  window.WebGL2RenderingContext = window.WebGL2RenderingContext || class {};
  window.WebGLRenderingContext = window.WebGLRenderingContext || class {};
  window.HTMLCanvasElement.prototype.getContext = () => null;
  window.matchMedia = window.matchMedia || (() => ({
    matches: false,
    addEventListener() {},
    removeEventListener() {},
    addListener() {},
    removeListener() {},
  }));
  const calls = stubFetch(window, options);
  window.addEventListener('error', (event) => {
    window.__agentkitErrors = [...(window.__agentkitErrors || []), event.message];
  });
  const bundle = await readFile(BUNDLE, 'utf8');
  window.eval(bundle);
  await new Promise((done) => setTimeout(done, 400));
  return {window, calls};
}

test('the shipped bundle mounts the AgentKit shell with the handoff context', async () => {
  const {window, calls} = await boot();
  const {document} = window;
  const root = document.getElementById('agentkit-root');

  assert.ok(root, 'the template mount point survives');
  assert.equal(root.getAttribute('data-agentkit-runtime'), 'agentkit-runtime:assistant-ui');
  assert.ok(document.querySelector('.ak-shell'), 'AgentKit shell mounted');
  assert.ok(document.querySelector('[data-agentkit-sessions]'), 'session list region');
  const search = document.querySelector('input[aria-label="搜索会话"]');
  assert.equal(search.previousElementSibling?.textContent, '新建会话');
  assert.equal(Boolean(document.querySelector('button[aria-label="刷新会话"]')), false);
  assert.equal(Array.from(document.querySelectorAll('button')).some((button) => button.textContent === '回收站'), false);

  // assistant-ui composer input is rendered, not the first-paint skeleton.
  assert.ok(document.querySelector('textarea'), 'composer textarea');
  const attachment = document.querySelector('button[aria-label="添加附件"]');
  assert.equal(attachment?.closest('.ak-composer-entry')?.querySelector('textarea'), document.querySelector('textarea'));
  assert.doesNotMatch(document.body.textContent, /正在加载本体消费展示工作台/);

  // Empty-state copy and the invited question are visible.
  assert.match(document.body.textContent, /从一个经营问题开始/);
  assert.match(document.body.textContent, /PACK 未签单商机/);

  // V6.1 handoff context carried by the URL is shown to the user.
  assert.match(document.body.textContent, /已从来源卡带入分析范围/);
  assert.match(document.body.textContent, /PACK_OPP_COVERAGE/);
  assert.match(document.body.textContent, /2026Q3/);

  // The page loads the conversation list through the shared API contract.
  assert.ok(calls.some((call) => call.url.includes('api/conversations')), 'conversation list requested');
  assert.deepEqual(window.__agentkitErrors || [], []);
});

test('session archive asks before writing and keeps a failed archive in the list', async () => {
  let archiveAttempts = 0;
  const {window, calls} = await boot({endpoints: {
    '/api/conversations': () => ({body: {conversations: archiveAttempts > 1 ? [] : [
      {id: 'conv-1', title: '商机覆盖风险'},
    ]}}),
    '/api/conversations/conv-1/archive': () => (++archiveAttempts === 1
      ? {status: 503, body: {detail: '会话数据库暂不可用，请稍后重试归档'}}
      : {body: {ok: true, id: 'conv-1'}}),
  }});
  const {document} = window;
  const archive = await waitFor(() => document.querySelector('.ak-session-row button[aria-label="归档会话"]'));
  assert.ok(archive?.querySelector('svg'));
  archive.click();
  const dialog = await waitFor(() => document.querySelector('dialog[open]'));
  assert.match(dialog.textContent, /归档「商机覆盖风险」/);
  assert.equal(archiveAttempts, 0);
  findButton(dialog, '取消').click();
  assert.ok(await waitFor(() => !document.querySelector('dialog[open]')));
  assert.equal(archiveAttempts, 0);
  archive.click();
  const retry = await waitFor(() => document.querySelector('dialog[open]'));
  findButton(retry, '确认归档').click();
  assert.ok(await waitFor(() => retry.querySelector('[role="alert"]')?.textContent.includes('数据库暂不可用')));
  assert.ok(document.querySelector('.ak-session-row'));
  findButton(retry, '确认归档').click();
  assert.ok(await waitFor(() => !document.querySelector('.ak-session-row') && !document.querySelector('dialog[open]')));
  assert.equal(archiveAttempts, 2);
  assert.ok(calls.filter(({url}) => url.endsWith('/archive')).every(({method}) => method === 'POST'));
  assert.equal(calls.some(({url}) => url.includes('/activate')), false);
});

test('archiving the open session clears its transcript and keeps other sessions listed', async () => {
  let archived = false;
  const another = {id: 'conv-2', title: '另一条会话'};
  const {window} = await boot({
    activatePayload: {session_id: 'restored-session', agentkit: {version: 1, turns: [{
      id: 'turn-1', user: '归档前的问题', status: 'done', assistant: {text: '已有分析结果', tools: []},
    }]}},
    endpoints: {
      '/api/conversations': () => ({body: {conversations: archived ? [another] : [{id: 'conv-1', title: '待归档'}, another]}}),
      '/api/conversations/conv-1/archive': () => { archived = true; return {body: {ok: true}}; },
    },
  });
  const {document} = window;
  document.querySelector('.ak-session').click();
  assert.ok(await waitFor(() => document.querySelector('.ak-turn')?.textContent.includes('已有分析结果')));
  document.querySelector('.ak-session-archive').click();
  const dialog = await waitFor(() => document.querySelector('dialog[open]'));
  findButton(dialog, '确认归档').click();
  assert.ok(await waitFor(() => !document.querySelector('.ak-turn') && !document.querySelector('dialog[open]')));
  assert.match(document.querySelector('.ak-session-items').textContent, /另一条会话/);
  assert.doesNotMatch(document.querySelector('.ak-session-items').textContent, /待归档/);
});

async function typeAndSend(window, text) {
  const {document} = window;
  const textarea = document.querySelector('textarea');
  const setter = Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set;
  setter.call(textarea, text);
  textarea.dispatchEvent(new window.Event('input', {bubbles: true}));
  await new Promise((done) => setTimeout(done, 80));
  const send = document.querySelector('button.ak-send');
  assert.ok(send, 'send button rendered');
  send.click();
}

test('sending a question streams the answer instead of blanking the page', async () => {
  const {window, calls} = await boot({
    chatFrames: [
      {type: 'text_delta', turn_id: 't1', text: '结论：'},
      {type: 'render_enforce', turn_id: 't1', message: '强制纪律检查 · 渲染工具未调用'},
      {type: 'tool_result', id: 'repair-table', name: 'TableGenerate', turn_id: 't1',
        table: {title: '补做的明细', columns: ['客户'], rows: [['示例客户']]}},
      {type: 'text_delta', turn_id: 't1', text: 'PACK 未签单涉及 12 家客户。'},
      {type: 'done', turn_id: 't1', stop_reason: 'end'},
    ],
  });
  await typeAndSend(window, 'PACK 未签单商机主要涉及哪些客户？');
  await new Promise((done) => setTimeout(done, 500));

  const {document} = window;
  assert.deepEqual(window.__agentkitErrors || [], [], 'no runtime error after send');
  assert.ok(document.querySelector('.ak-shell'), 'workbench stays mounted after send');
  assert.match(document.body.textContent, /PACK 未签单涉及 12 家客户/, 'streamed answer is visible');
  assert.equal(calls.filter((call) => call.url === '/api/chat').length, 1);
  assert.equal(document.querySelectorAll('.ak-user').length, 1);
  assert.equal(document.querySelectorAll('.ak-turn-results').length, 1);
  assert.match(document.querySelector('.ak-board table').textContent, /示例客户/);
  assert.doesNotMatch(document.body.textContent, /强制纪律检查/);
  // The finished turn is persisted with its structured turns.
  const saveCall = calls.find((call) => call.url.includes('api/conversations/save'));
  assert.ok(saveCall, 'conversation saved after the turn');
  const saved = JSON.parse(saveCall.body);
  assert.equal(saved.agentkit.version, 1);
  assert.equal(saved.agentkit.turns[0].user, 'PACK 未签单商机主要涉及哪些客户？');
  assert.match(saved.session_id, /^agentkit-/);

  // done returns the composer to the send state.
  assert.ok(document.querySelector('button.ak-send'), 'send button restored after done');
  assert.equal(document.querySelector('button.ak-stop'), null, 'stop button removed after done');
});

test('stopping a slow stream keeps the partial answer', async () => {
  const {window} = await boot({
    chatDelay: 120,
    chatFrames: [
      {type: 'text_delta', turn_id: 't1', text: '已取到部分结论'},
      {type: 'text_delta', turn_id: 't1', text: '，仍在补全。'},
      {type: 'done', turn_id: 't1'},
    ],
  });
  await typeAndSend(window, '慢流测试');
  await new Promise((done) => setTimeout(done, 200));
  const stop = window.document.querySelector('button.ak-stop');
  assert.ok(stop, 'stop button appears while streaming');
  stop.click();
  await new Promise((done) => setTimeout(done, 400));

  assert.deepEqual(window.__agentkitErrors || [], []);
  assert.match(window.document.body.textContent, /已取到部分结论/, 'partial answer kept after stop');
  assert.match(window.document.body.textContent, /本轮已停止/, 'interrupt state surfaced');
});

test('the card scope travels with the request and the session survives a refresh', async () => {
  const url = 'http://localhost/workbench-agentkit?source=v61-cockpit'
    + '&anchor=PACK_OPP_COVERAGE&period=2026Q3'
    + '&filters=customer%3D%E5%AE%81%E5%BE%B7%E6%97%B6%E4%BB%A3&evidence=ev-11&handoff=h-7';
  const first = await boot({url, chatFrames: [
    {type: 'scope_accepted', turn_id: 't1', scope: {anchor: 'PACK_OPP_COVERAGE', period: '2026Q3'}},
    {type: 'text_delta', turn_id: 't1', text: '按范围分析'},
    {type: 'done', turn_id: 't1'},
  ]});
  await typeAndSend(first.window, 'PACK 未签单商机主要涉及哪些客户？');
  await new Promise((done) => setTimeout(done, 400));

  const firstChat = first.calls.find((call) => call.url.includes('api/chat'));
  assert.ok(firstChat, 'chat request issued');
  const firstBody = JSON.parse(firstChat.body);
  assert.equal(firstBody.message, 'PACK 未签单商机主要涉及哪些客户？');
  assert.equal(firstBody.scope.anchor, 'PACK_OPP_COVERAGE');
  assert.equal(firstBody.scope.period, '2026Q3');
  assert.deepEqual(firstBody.scope.filters, {customer: '宁德时代'});
  assert.deepEqual(firstBody.scope.evidence, ['ev-11']);
  assert.equal(firstBody.scope.handoff_id, 'h-7');
  assert.match(first.window.document.body.textContent, /分析服务已核对范围/, 'accepted scope is confirmed in the page');

  // Simulate a page refresh: same tab storage, same URL.
  const seed = {};
  for (let index = 0; index < first.window.sessionStorage.length; index += 1) {
    const key = first.window.sessionStorage.key(index);
    seed[key] = first.window.sessionStorage.getItem(key);
  }
  const second = await boot({url, sessionStorageSeed: seed, chatFrames: [{type: 'done', turn_id: 't2'}]});
  await typeAndSend(second.window, '继续追问');
  await new Promise((done) => setTimeout(done, 400));
  const secondBody = JSON.parse(second.calls.find((call) => call.url.includes('api/chat')).body);
  assert.equal(secondBody.session_id, firstBody.session_id,
    'a refresh of the same handoff reuses the established session');
});

test('opening a stored conversation restores the board and keeps the caller session', async () => {
  const activatePayload = {
    session_id: 'agentkit-restore',
    messages: [{role: 'user', content: [{type: 'text', text: 'PACK 缺口'}]}],
    agentkit: {
      version: 1,
      turns: [
        {
          id: 'turn-1',
          user: 'PACK 缺口',
          status: 'done',
          assistant: {
            text: '共 12 家客户。',
            thinking: '',
            tools: [
              {
                id: 'tool-1',
                name: 'TableGenerate',
                status: 'done',
                input: '{"title":"明细"}',
                table: {title: '客户缺口', columns: [{key: 'customer', label: '客户'}], rows: [['宁德时代']]},
                entities: [{code: 'BO_PACK_OPP_002', kind: 'business_object', name: 'PACK 商机'}],
                durationMs: 42,
              },
            ],
          },
        },
      ],
    },
  };
  const {window, calls} = await boot({activatePayload, chatFrames: [{type: 'done', turn_id: 't9'}]});
  const {document} = window;
  const sessionButton = document.querySelector('button.ak-session');
  assert.ok(sessionButton, 'stored conversation listed');
  sessionButton.click();
  await new Promise((done) => setTimeout(done, 400));

  const activateCall = calls.find((call) => call.url.includes('/activate'));
  assert.ok(activateCall, 'activate requested');
  assert.match(activateCall.url, /session_id=agentkit-/, 'restore carries the current session');

  assert.match(document.body.textContent, /共 12 家客户/, 'restored answer text');
  assert.match(document.body.textContent, /宁德时代/, 'restored table row');
  document.querySelector('[data-slot="tool-group-trigger"]').click();
  await waitFor(() => document.querySelector('[data-slot="tool-group-item"]'));
  const tool = document.querySelector('[data-slot="tool-group-item"]');
  assert.match(tool.textContent, /TableGenerate/, 'restored tool run');
  tool.querySelector('summary')?.click();
  assert.match(tool.textContent, /BO_PACK_OPP_002/, 'restored ontology hit');
  assert.equal(
    calls.filter((call) => call.url.includes('api/conversations/save')).length,
    0,
    'opening a stored conversation must not write to it',
  );

  // A follow-up must continue in the restored session.
  await typeAndSend(window, '继续追问');
  await new Promise((done) => setTimeout(done, 400));
  const chat = JSON.parse(calls.find((call) => call.url.includes('api/chat')).body);
  assert.equal(chat.session_id, 'agentkit-restore', 'follow-up reuses the activated session');

  const saves = calls.filter((call) => call.url.includes('api/conversations/save'));
  assert.equal(saves.length, 1, 'only the produced turn is saved');
  const savedTurns = JSON.parse(saves[0].body).agentkit.turns;
  assert.equal(savedTurns.length, 2, 'history and the new turn are saved together');
  assert.notEqual(savedTurns[0].id, savedTurns[1].id, 'turn ids stay unique after restore');
  assert.ok(
    calls.filter((call) => call.url.includes('api/conversations') && !call.url.includes('save')).length >= 2,
    'conversation list refreshes after saving',
  );
});

async function waitFor(predicate) {
  for (let attempt = 0; attempt < 50; attempt++) {
    const result = predicate();
    if (result) return result;
    await new Promise((resolve) => setTimeout(resolve, 20));
  }
  return null;
}

function findButton(document, label) {
  return [...document.querySelectorAll('button')].find((button) => button.textContent.trim() === label);
}

test('tool details own their evidence and single-anchor subgraph actions', async () => {
  const {window, calls} = await boot({
    chatFrames: [
      {type: 'tool_start', id: 'lookup', name: 'Ontology-SemanticQuery'},
      {type: 'tool_result', id: 'lookup', name: 'Ontology-SemanticQuery',
        input: {query: '客户覆盖'}, output: '命中客户覆盖指标', duration_ms: 42,
        ontology_entities: [{code: 'M_COVERAGE', kind: 'indicator', name: '覆盖率', repository_id: 'repo-a'}]},
      {type: 'tool_result', id: 'fallback', name: 'Ontology-RelationQuery', output: '关系检索失败',
        execution_status: 'FAILED', error_code: 'UPSTREAM_TIMEOUT',
        ontology_entities: [{code: 'BO_CUSTOMER', kind: 'business_object', name: '客户', repository_id: 'repo-a'}]},
      {type: 'tool_result', id: 'empty', name: 'Ontology-SemanticQuery', duration_ms: 12, ontology_entities: []},
      {type: 'tool_result', id: 'chart', name: 'TableGenerate', duration_ms: 17,
        table: {title: '客户结果表', columns: [{key: 'customer'}], rows: [['样例客户']]}},
      {type: 'done'},
    ],
    endpoints: {'/api/ontology/subgraph': () => ({body: {nodes: [], links: []}})},
  });
  const {document} = window;
  await typeAndSend(window, '跟踪证据');
  await waitFor(() => document.querySelector('.ak-board').textContent.includes('客户结果表'));
  assert.match(document.querySelector('.ak-board').textContent, /客户结果表/);
  assert.doesNotMatch(document.querySelector('.ak-board').textContent, /证据 · 工具过程|本体命中|M_COVERAGE/);
  const trigger = document.querySelector('[data-slot="tool-group-trigger"]');
  if (trigger.getAttribute('aria-expanded') === 'false') trigger.click();
  await waitFor(() => document.querySelectorAll('[data-slot="tool-group-item"]').length === 4);
  const [lookup, fallback, empty, table] = document.querySelectorAll('[data-slot="tool-group-item"]');
  lookup.querySelector('summary').click();
  fallback.querySelector('summary').click();
  assert.match(lookup.textContent, /客户覆盖.*命中客户覆盖指标/s);
  assert.equal(lookup.querySelectorAll('[data-ontology-code]').length, 1);
  assert.equal(empty.querySelectorAll('[data-ontology-code]').length, 0);
  assert.match(table.querySelector('summary').textContent, /TableGenerate/);
  assert.equal(fallback.dataset.status, 'error');
  assert.match(fallback.textContent, /UPSTREAM_TIMEOUT/);
  assert.doesNotMatch(lookup.textContent, /BO_CUSTOMER/);
  lookup.querySelector('[data-ontology-code="M_COVERAGE"]').click();
  await waitFor(() => document.querySelector('[role="dialog"]')?.textContent.includes('没有可展示'));
  findButton(document, '关系扩散').click();
  await waitFor(() => calls.filter((call) => call.url.includes('/api/ontology/subgraph')).length === 2);
  const graphCalls = calls.filter((call) => call.url.includes('/api/ontology/subgraph'))
    .map((call) => JSON.parse(call.body));
  const session = JSON.parse(calls.find((call) => call.url.includes('/api/chat')).body).session_id;
  assert.deepEqual(graphCalls, ['context', 'expand'].map((strategy) => ({
    code: 'M_COVERAGE', type: 'indicator', repository_id: 'repo-a', session_id: session, strategy,
  })));
});

test('single-anchor graphs restore the radial layout and unfold dense attributes without another subgraph request', async () => {
  const anchor = {code: 'BO_CUSTOMER', kind: 'BusinessObject', name: '客户'};
  const attributes = Array.from({length: 14}, (_, index) => ({id: `AT${index}`, type: 'BusinessAttribute', name: `属性 ${index}`}));
  const {window, calls} = await boot({
    activatePayload: {session_id: 'anchor-layout-test', agentkit: {version: 1, turns: [{
      id: 'first', user: '查看客户本体', status: 'done', assistant: {text: '已找到客户本体', tools: [
        {id: 'lookup', name: 'Ontology-SemanticQuery', status: 'done', entities: [anchor]},
      ]},
    }]}},
    endpoints: {'/api/ontology/subgraph': () => ({body: {
      nodes: [{id: anchor.code, name: anchor.name, type: anchor.kind, anchor: true}, ...attributes],
      links: attributes.map(({id}) => ({source: anchor.code, target: id})),
    }})},
  });
  let radial;
  let disposed = 0;
  const handlers = new Map();
  window.echarts = {init: () => ({
    setOption(option) { radial = option; }, resize() {}, on(event, handler) { handlers.set(event, handler); },
    dispose() { disposed += 1; },
  })};
  const {document} = window;
  document.querySelector('.ak-session').click();
  (await waitFor(() => document.querySelector('[data-slot="tool-group-trigger"]'))).click();
  (await waitFor(() => document.querySelector('[data-ontology-code]'))).click();
  const graph = await waitFor(() => document.querySelector('[aria-label="本体子图"]'));
  assert.ok(await waitFor(() => graph.textContent.includes('显示 1 个节点、0 条关系')));
  const layout = graph.querySelector('[aria-label="子图布局"]');
  assert.equal(layout.value, 'cluster');
  layout.value = 'radial';
  layout.dispatchEvent(new window.Event('change', {bubbles: true}));
  assert.ok(await waitFor(() => radial?.series[0].data.some(({id}) => id === anchor.code)));
  assert.ok(!radial.series[0].data.some(({id}) => id === 'AT0'));
  findButton(graph, '显示 14 个末端属性').click();
  assert.ok(await waitFor(() => radial?.series[0].data.some(({id}) => id === 'AT0')));
  assert.equal(radial.series[0].data.find(({id}) => id === 'AT0').itemStyle.color, '#64748b');
  handlers.get('click')({dataType: 'node', data: {id: 'AT0'}});
  assert.ok(await waitFor(() => graph.querySelector('.ak-graph-detail')?.textContent.includes('属性 0')));
  assert.equal(calls.filter(({url}) => url === '/api/ontology/subgraph').length, 1);
  graph.querySelector('[aria-label="关闭"]').click();
  assert.ok(await waitFor(() => disposed === 2));
  window.close();
});

test('workbench settings save paired sources and models and keep history on its own source', async () => {
  const pairs = [
    {name: '样例库 A', value: 'repo:a', databaseValue: 'db:a', dorisDatabase: 'schema_a'},
    {name: '样例库 B', value: 'repo:b', databaseValue: 'db:b', dorisDatabase: 'schema_b'},
    {name: '待配置库', value: 'repo:c', databaseValue: 'db:c', namespace: ''},
  ];
  const config = {
    models: [{model_key: 'test-model', label: '样例模型', max_output_tokens: 20000, supports_thinking: true}],
    current: {model_key: 'test-model', max_tokens: 8000, temperature: 0.5, thinking: false},
  };
  let rejectSource = true;
  const {window, calls} = await boot({
    activatePayload: {session_id: 'agentkit-history', messages: [{role: 'user', content: '旧会话问题'}]},
    endpoints: {
      '/api/sources': (options) => options.method === 'PUT'
        ? rejectSource
          ? (rejectSource = false, {status: 400, body: {detail: '源暂不可用'}})
          : {body: {...JSON.parse(options.body), changed: ['ontology', 'database']}}
        : {body: {
          ontology: {active: 'repo:a', options: ['local.xlsx', 'pg.xlsx', ...pairs.map((pair) => pair.value)], remote_repositories: pairs},
          database: {active: 'db:a', options: ['local.db', 'postgres', ...pairs.map((pair) => pair.databaseValue)],
            remote_databases: pairs, local_postgres: {value: 'postgres', ontology: 'pg.xlsx'}},
          retrieval: {mode: 'semantic', graph: {active: 'current.graph', options: ['current.graph', 'alternate.graph']}},
        }},
      '/api/config': (options) => ({body: options.method === 'PUT'
        ? {...config, current: JSON.parse(options.body)} : config}),
    },
  });
  const {document} = window;
  document.querySelector('button.ak-session').click();
  await waitFor(() => document.querySelector('.ak-turn')?.textContent.includes('旧会话问题'));
  assert.ok(!document.querySelector('.ak-topbar'), 'the page has no shared top bar');
  assert.match(document.querySelector('.ak-sessions').textContent, /智能分析.*ontology-v0\.0\.0/);
  const settings = findButton(document, '切换本体库/数据源');
  assert.ok(settings?.closest('.ak-nav-footer'), 'source settings are in the navigation footer');
  settings.click();
  const ontology = await waitFor(() => document.querySelector('[role="combobox"][name="ontology"]'));
  assert.ok(ontology);
  const database = document.querySelector('[role="combobox"][name="database"]');
  const press = (element, key) => element.dispatchEvent(new window.KeyboardEvent('keydown', {key, bubbles: true, cancelable: true}));
  const open = async (field, key) => {
    if (key) press(field, key);
    else field.click();
    const list = await waitFor(() => document.querySelector('[role="listbox"]'));
    assert.ok(list?.closest('dialog.ak-settings'));
    assert.equal(field.getAttribute('aria-expanded'), 'true');
    return [...list.querySelectorAll('[role="option"]')];
  };
  const option = (options, label) => options.find((item) => item.textContent === label);
  assert.equal(ontology.textContent, '样例库 A（本体平台）');
  assert.equal(database.textContent, 'schema_a · 样例库 A（本体平台）');
  const ontologyOptions = await open(ontology, 'ArrowDown');
  assert.ok(option(ontologyOptions, '亿纬锂能dev'));
  const unavailable = option(ontologyOptions, '待配置库（本体平台 · 缺少数据源配置）');
  assert.equal(unavailable.getAttribute('aria-disabled'), 'true');
  unavailable.click();
  assert.equal(ontology.getAttribute('aria-expanded'), 'true');
  press(document.activeElement, 'Escape');
  assert.ok(await waitFor(() => ontology.getAttribute('aria-expanded') === 'false' && document.activeElement === ontology));
  const select = async (field, label, pairedField, pairedLabel) => {
    option(await open(field), label).click();
    assert.ok(await waitFor(() => field.getAttribute('aria-expanded') === 'false' && pairedField.textContent === pairedLabel));
  };
  await select(database, '亿纬锂能dev', ontology, '亿纬锂能dev');
  await select(ontology, 'local.xlsx（本地）', database, 'local.db（本地 SQLite）');
  const mode = document.querySelector('[role="combobox"][name="retrieval_mode"]');
  option(await open(mode), '图谱检索').click();
  const graph = await waitFor(() => document.querySelector('[role="combobox"][name="graph"]'));
  assert.equal(graph.textContent, 'current.graph');
  option(await open(graph), 'alternate.graph').click();
  assert.ok(await waitFor(() => graph.textContent === 'alternate.graph'));
  await select(ontology, '亿纬锂能dev', database, '亿纬锂能dev');
  await select(ontology, '样例库 B（本体平台）', database, 'schema_b · 样例库 B（本体平台）');
  assert.equal(graph.isConnected, false);
  findButton(document, '保存本体库与数据源').click();
  assert.ok(await waitFor(() => document.querySelector('[role="alert"]')?.textContent.includes('源暂不可用')));
  assert.match(document.querySelector('.ak-turn').textContent, /旧会话问题/);
  findButton(document, '保存本体库与数据源').click();
  assert.ok(await waitFor(() => [...document.querySelectorAll('[role="status"]')].some((item) => item.textContent.includes('数据源已保存'))));
  assert.equal(document.querySelector('.ak-turn'), null, 'save opens a new conversation');

  assert.equal(document.querySelector('input[name="thinking"]'), null);
  document.querySelector('button.ak-close[aria-label="关闭切换本体库/数据源"]').click();
  const modelButton = await waitFor(() => findButton(document, '样例模型'));
  assert.ok(modelButton?.closest('.ak-composer'), 'the current model is displayed inside the composer');
  assert.ok(document.querySelector('.ak-send')?.closest('.ak-composer'));
  modelButton.click();
  const thinking = await waitFor(() => document.querySelector('input[name="thinking"]'));
  assert.ok(thinking, 'model settings open from the composer button');
  thinking.click();
  findButton(document, '保存模型').click();
  assert.ok(await waitFor(() => [...document.querySelectorAll('[role="status"]')].some((item) => item.textContent.includes('模型已保存'))));
  const modelPut = calls.find((call) => call.url === '/api/config' && call.method === 'PUT');
  assert.deepEqual(JSON.parse(modelPut.body), {...config.current, thinking: true});

  document.querySelector('button.ak-close[aria-label="关闭模型"]').click();
  await typeAndSend(window, '用新配置分析');
  await waitFor(() => calls.some((call) => call.url === '/api/chat'));
  const sourcePuts = calls.filter((call) => call.url === '/api/sources' && call.method === 'PUT');
  const saved = JSON.parse(sourcePuts.at(-1).body);
  assert.equal(saved.ontology, 'repo:b');
  assert.equal(saved.database, 'db:b');
  const chat = calls.find((call) => call.url === '/api/chat');
  assert.equal(JSON.parse(chat.body).session_id, saved.session_id);
  assert.notEqual(saved.session_id, 'agentkit-history');

  document.querySelector('button.ak-new').click();
  await typeAndSend(window, '新会话沿用默认源');
  await waitFor(() => calls.filter((call) => call.url === '/api/chat').length === 2);
  const nextSource = calls.filter((call) => call.url === '/api/sources' && call.method === 'PUT').at(-1);
  const nextChat = calls.filter((call) => call.url === '/api/chat').at(-1);
  assert.equal(JSON.parse(nextSource.body).ontology, 'repo:b');
  assert.equal(JSON.parse(nextChat.body).session_id, JSON.parse(nextSource.body).session_id);
  assert.notEqual(JSON.parse(nextChat.body).session_id, saved.session_id);
  assert.ok(calls.indexOf(nextSource) < calls.indexOf(nextChat), 'bind the source before sending the question');
});

test('each question shows its SOP above the session hits and tools', async () => {
  const {window} = await boot({
    chatDelay: 140,
    chatFrames: [
      {type: 'sop_progress', step: 1, detail: '识别经营问题'},
      {type: 'text_delta', iteration: 0, text: '我先查找这个问题对应的本体口径。'},
      {type: 'tool_start', id: 't', name: 'Ontology-SemanticQuery', iteration: 0},
      {type: 'llm_response', iteration: 0, tool_uses: [{id: 't'}]},
      {type: 'sop_progress', step: 3, detail: '规划校验'},
      {type: 'tool_result', id: 't', name: 'Ontology-SemanticQuery', output: '已有证据',
        ontology_entities: [{code: 'M_COVERAGE', kind: 'indicator', name: '覆盖率', repository_id: 'repo-a'}]},
      {type: 'text_delta', text: '已完成检查'},
      {type: 'done'},
    ],
  });
  const {document} = window;
  await typeAndSend(window, '验证 SOP 和工具');
  const sop = await waitFor(() => document.querySelector('.ak-turn [data-agentkit-sop]'));
  assert.ok(sop, 'the SOP is inside the question');
  const hits = sop.nextElementSibling;
  assert.match(hits.textContent, /命中本体/);
  const trigger = hits.nextElementSibling;
  assert.equal(trigger.dataset.slot, 'tool-group-trigger');
  assert.equal(trigger.closest('.ak-turn-activity'), sop.closest('.ak-turn-activity'));
  assert.equal(trigger.parentElement.className, 'ak-activity-header');
  assert.ok(await waitFor(() => sop.textContent.includes('意图识别 · 识别经营问题')));
  assert.equal(sop.querySelector('button').getAttribute('aria-expanded'), 'false');
  assert.ok(trigger);
  if (trigger.getAttribute('aria-expanded') !== 'true') trigger.click();
  assert.equal(await waitFor(() => trigger.getAttribute('aria-expanded') === 'true'), true);
  assert.ok(await waitFor(() => document.querySelector('.ak-tool-progress')?.textContent.includes('我先查找这个问题对应的本体口径。')));
  assert.equal(document.querySelector('.ak-tool-value'), null, 'narration is displayed before the tool result');
  assert.equal(document.querySelector('.ak-answer--muted'), null);
  assert.ok(await waitFor(() => document.querySelector('.ak-send')));
  const finished = document.querySelector('[data-slot="tool-group-trigger"]');
  assert.equal(finished.getAttribute('aria-expanded'), 'false');
  finished.click();
  assert.ok(await waitFor(() => document.querySelector('[data-slot="tool-group-item"]')));
  assert.equal(document.querySelectorAll('.ak-turn .ak-tool-progress').length, 1);
  assert.equal(document.querySelector('.ak-turn').textContent.split('我先查找这个问题对应的本体口径。').length, 2);
  assert.match(sop.textContent, /2\/2/);
  sop.querySelector('button').click();
  const sopSteps = document.getElementById(sop.querySelector('button').getAttribute('aria-controls'));
  assert.ok(await waitFor(() => sopSteps.querySelector('.ak-sop-steps')));
  assert.ok(sop.contains(sopSteps), 'expanded content belongs immediately beneath its own SOP button');
  assert.equal(sopSteps.compareDocumentPosition(hits) & window.Node.DOCUMENT_POSITION_FOLLOWING,
    window.Node.DOCUMENT_POSITION_FOLLOWING, 'expanded SOP is above the next heading');
  assert.match(sopSteps.textContent, /本轮无需执行.*本体模型匹配/s);
  assert.match(hits.textContent, /命中 1 个本体/);
  hits.querySelector('button').click();
  const graph = await waitFor(() => document.querySelector('[role="dialog"][aria-label="命中本体"]'));
  assert.ok(graph.querySelector('[aria-label="本体类型筛选"]'));
  assert.match(graph.textContent, /当前会话/);
  // The header actions are icon-only: a refresh glyph and an "x" close button.
  const reset = graph.querySelector('.ak-graph-actions button[aria-label="重置视图"]');
  const close = graph.querySelector('.ak-graph-actions button[aria-label="关闭"]');
  assert.ok(reset && close, 'both header actions must stay reachable by accessible name');
  assert.equal(reset.textContent.trim(), '');
  assert.equal(close.textContent.trim(), '');
  assert.ok(reset.querySelector('svg') && close.querySelector('svg'));
  assert.equal(reset.getAttribute('title'), '重置视图');
});

test('related tools share one plan paragraph per phase and collapsed previews use business text', async () => {
  const tools = [
    {id: 'semantic', name: 'Ontology-SemanticQuery', status: 'done', input: {query: '商机分析'},
      progress: '我先确认商机的定义。再核对适用口径。', entities: [{code: 'BO01', kind: 'BusinessObject', name: '商机获取'}]},
    {id: 'entity', name: 'Ontology-EntityDescribe', status: 'done', input: {entity: 'BO01'}, progress: '我再次确认定义。'},
    {id: 'schema', name: 'DescribeTable', status: 'done', input: {table: 'ontology_opportunity_risk_dcc.opportunity'},
      output: '# ontology_opportunity_risk_dcc.opportunity — 18 columns'},
    {id: 'data', name: 'Ontology-FactQuery', status: 'done', input: {query_description: '查各阶段商机明细'}},
    {id: 'table', name: 'TableGenerate', status: 'done', input: {rows: [['商机获取', 2144]], title: '商机阶段分布'}},
    {id: 'chart', name: 'ChartGenerate', status: 'done', input: {chart_type: 'bar', title: '各阶段商机对比', series: [{data: [2144]}]}},
  ];
  const {window} = await boot({activatePayload: {session_id: 'phases', agentkit: {version: 1, turns: [
    {id: 'turn', status: 'done', user: '看商机阶段分布', assistant: {text: '已整理商机情况。', tools}},
  ]}}});
  const {document} = window;
  document.querySelector('.ak-session').click();
  const trigger = await waitFor(() => document.querySelector('[data-slot="tool-group-trigger"]'));
  trigger.click();
  const phases = await waitFor(() => document.querySelector('.ak-tool-phases'));
  assert.deepEqual([...phases.children].map((group) => group.querySelectorAll('[data-slot="tool-group-item"]').length), [2, 2, 2]);
  assert.deepEqual([...phases.children].map((group) => group.firstElementChild.className), Array(3).fill('ak-tool-progress'));
  assert.match(phases.firstElementChild.textContent, /我先确认商机的定义。再核对适用口径。/);
  assert.doesNotMatch(phases.textContent, /我再次确认定义。/);
  const previews = [...phases.querySelectorAll('.ak-tool-preview')].map(({textContent}) => textContent);
  assert.deepEqual(previews, ['商机分析', '商机获取', '查看数据表结构 · 18 个字段', '查各阶段商机明细', '商机阶段分布 · 1 行', '各阶段商机对比 · 柱状图']);
  const entity = [...phases.querySelectorAll('summary')].find((summary) => summary.textContent.includes('Ontology-EntityDescribe'));
  entity.click();
  assert.match(entity.nextElementSibling.textContent, /"entity": "BO01"/);
  window.close();
});

test('historical questions keep their own SOP and open the same conversation ontology graph', async () => {
  const metric = {code: 'M_COVERAGE', kind: 'Indicator', name: '覆盖率', repository_id: 'repo-a'};
  const customer = {code: 'BO_CUSTOMER', kind: 'BusinessObject', name: '客户', repository_id: 'repo-a'};
  const activatePayload = {
    session_id: 'agentkit-restore-hits', messages: [], agentkit: {version: 1, turns: [
      {id: 'first', user: '统计覆盖率', status: 'done',
        sop: {todos: [{content: '查找覆盖率口径', status: 'completed'}]},
        assistant: {text: '已统计', tools: [{id: 't1', name: 'Ontology-SemanticQuery', status: 'done', entities: [metric]}]}},
      {id: 'second', user: '有哪些客户', status: 'done',
        sop: {todos: [{content: '查找客户分布', status: 'completed'}]},
        assistant: {text: '已分析', tools: [{id: 't2', name: 'Ontology-SemanticQuery', status: 'done', entities: [metric, customer]}]}},
    ]},
  };
  const {window, calls} = await boot({activatePayload, endpoints: {
    '/api/ontology/subgraph': () => ({body: {
      nodes: [
        {id: 'metric', code: metric.code, type: metric.kind},
        {id: 'customer', code: customer.code, type: customer.kind},
        {id: 'extra', code: 'LE_CONTACT', name: '未命中的联系人', type: 'LogicalEntity'},
      ],
      links: [{source: 'metric', target: 'extra'}, {source: 'extra', target: 'customer'}],
    }}),
  }});
  const {document} = window;
  assert.equal(document.querySelector('[data-agentkit-sop]'), null);
  document.querySelector('button.ak-session').click();
  await waitFor(() => document.querySelectorAll('.ak-turn').length === 2);
  const [first, second] = document.querySelectorAll('.ak-turn');
  for (const turn of [first, second]) {
    const sop = turn.querySelector('[data-agentkit-sop]');
    const hits = turn.querySelector('[data-agentkit-hits]');
    const tools = hits.nextElementSibling;
    assert.equal(sop.nextElementSibling, hits);
    assert.ok([sop.querySelector('button'), hits.querySelector('button'), tools].every((item) => item.matches('button.ak-tools-trigger')));
    const sopButton = sop.querySelector('button');
    sopButton.click();
    const sopSteps = document.getElementById(sopButton.getAttribute('aria-controls'));
    assert.ok(await waitFor(() => sopSteps.querySelector('.ak-sop-steps')));
    assert.match(hits.textContent, /命中 2 个本体/);
  }
  assert.match(first.textContent, /查找覆盖率口径/);
  assert.doesNotMatch(first.textContent, /查找客户分布/);
  assert.match(second.textContent, /查找客户分布/);
  assert.doesNotMatch(second.textContent, /查找覆盖率口径/);
  assert.equal(document.querySelector('[data-agentkit-sessions] [data-agentkit-hits]'), null);
  const graphCalls = () => calls.filter(({url}) => url === '/api/ontology/subgraph');
  assert.equal(graphCalls().length, 0);
  first.querySelector('[data-agentkit-hits] button').click();
  const graph = await waitFor(() => document.querySelector('[role="dialog"][aria-label="命中本体"]'));
  assert.ok(graph.querySelector('[role="img"]'));
  assert.ok(await waitFor(() => /当前会话命中 2 个本体 · 当前显示 2 个节点、1 条关系/.test(graph.textContent)));
  assert.match(graph.querySelector('.ak-hit-graph-legend').textContent, /推导关联 1/);
  assert.match(graph.querySelector('.ak-hit-graph-evidence').textContent, /间接路径.*未命中的联系人/);
  assert.doesNotMatch(graph.querySelector('.ak-hit-graph-fallback')?.textContent || '', /未命中的联系人/);
  assert.deepEqual(graphCalls().map(({body}) => JSON.parse(body).code).sort(), ['BO_CUSTOMER', 'M_COVERAGE']);
  assert.ok(graphCalls().every(({body}) => {
    const request = JSON.parse(body);
    return request.strategy === 'context' && request.session_id === activatePayload.session_id;
  }));
  const metricFilter = [...graph.querySelectorAll('[aria-pressed]')].find((button) => button.textContent === '指标');
  metricFilter.click();
  assert.ok(await waitFor(() => /当前显示 1 个节点、0 条关系/.test(graph.textContent)));
  assert.equal(metricFilter.getAttribute('aria-pressed'), 'false');
  assert.equal(graphCalls().length, 2, 'changing type filters uses already loaded context');
  const customerNode = await waitFor(() => [...graph.querySelectorAll('.ak-hit-graph-fallback button')]
    .find((button) => button.textContent.includes('BO_CUSTOMER')));
  assert.ok(customerNode, 'the keyboard-accessible fallback opens the same node action');
  customerNode.click();
  const anchor = await waitFor(() => document.querySelector('[role="dialog"][aria-label="本体子图"]'));
  assert.ok(anchor, 'clicking a hit opens the existing anchor subgraph');
  assert.ok(await waitFor(() => graphCalls().length === 3));
  assert.equal(JSON.parse(graphCalls().at(-1).body).code, 'BO_CUSTOMER');
  assert.equal(JSON.parse(graphCalls().at(-1).body).strategy, 'context');
  const expand = findButton(anchor, '关系扩散');
  assert.ok(await waitFor(() => !expand.disabled));
  expand.click();
  assert.ok(await waitFor(() => graphCalls().length === 4));
  assert.equal(JSON.parse(graphCalls().at(-1).body).strategy, 'expand');
  findButton(anchor, '返回命中本体').click();
  const returned = await waitFor(() => document.querySelector('[role="dialog"][aria-label="命中本体"]'));
  assert.equal(findButton(returned, '指标').getAttribute('aria-pressed'), 'false');
  assert.equal(graphCalls().length, 4, 'returning preserves loaded context and filters');
  returned.dispatchEvent(new window.KeyboardEvent('keydown', {key: 'Escape', bubbles: true}));
  await waitFor(() => !document.body.contains(returned));
  second.querySelector('[data-agentkit-hits] button').click();
  assert.ok(await waitFor(() => document.querySelector('[role="dialog"][aria-label="命中本体"]')?.textContent.includes('当前会话命中 2 个本体')));
});

test('answering a clarification resumes the same turn with the new request id', async () => {
  const {window, calls} = await boot({
    chatFrames: [
      {type: 'text_delta', turn_id: 'request-1', text: '需要确认统计期间。'},
      {
        type: 'user_choice_requested', turn_id: 'request-1', tool_use_id: 'tool-ask',
        question: '统计期间', options: [{id: 'q3', label: '2026Q3'}, {id: 'ytd', label: '本年至今'}],
      },
    ],
  });
  await typeAndSend(window, 'PACK 缺口');
  await new Promise((done) => setTimeout(done, 400));

  const {document} = window;
  assert.match(document.body.textContent, /统计期间/, 'clarification card rendered');
  const checkbox = document.querySelector('.ak-clarify input[type=checkbox]');
  assert.ok(checkbox, 'clarification option rendered');
  checkbox.click();
  await new Promise((done) => setTimeout(done, 80));
  const confirm = document.querySelector('.ak-clarify-actions button');
  confirm.click();
  await new Promise((done) => setTimeout(done, 500));

  const choiceCall = calls.find((call) => call.url.includes('api/choice'));
  assert.ok(choiceCall, 'choice submitted');
  const body = JSON.parse(choiceCall.body);
  assert.deepEqual(body.choice_ids, ['q3']);

  assert.match(document.body.textContent, /已按选择继续/, 'resumed answer visible under the same turn');
  assert.ok(document.querySelector('button.ak-send'), 'composer returns to send state');
  assert.doesNotMatch(document.body.textContent, /正在执行本轮分析/, 'no stuck streaming state');
  assert.deepEqual(window.__agentkitErrors || [], []);
});

test('a restored conversation keeps each turn board separate and never invents zeros', async () => {
  const activatePayload = {
    session_id: 'agentkit-restore-2',
    messages: [],
    agentkit: {
      version: 1,
      turns: [
        {
          id: 'turn-1', user: '第一轮：客户明细', status: 'done',
          assistant: {text: '第一轮结论', tools: [{
            id: 'tool-1', name: 'TableGenerate', status: 'done', input: '{}',
            table: {title: '第一轮明细', columns: [{key: 'customer', label: '客户'}], rows: [['宁德时代']]},
          }]},
        },
        {
          id: 'turn-2', user: '第二轮：缺口图', status: 'done',
          sop: {step: 3, visited: [3], todos: [{content: '数据获取和可视化', status: 'completed'}]},
          assistant: {text: '第二轮结论', tools: [{
            id: 'tool-2', name: 'ChartGenerate', status: 'done', input: '{}',
            chart: {
              title: '第二轮缺口图', chart_type: 'bar',
              option: {xAxis: {data: ['宁德时代', '比亚迪']}, series: [{name: '缺口', data: [3, null]}]},
            },
          }]},
        },
      ],
    },
  };
  const {window} = await boot({activatePayload});
  window.document.querySelector('button.ak-session').click();
  await new Promise((done) => setTimeout(done, 400));

  const groups = [...window.document.querySelectorAll('details.ak-turn-results')];
  const sopBars = window.document.querySelectorAll('[data-agentkit-sop]');
  assert.equal(sopBars.length, 2, 'the SOP is present for each restored turn');
  assert.doesNotMatch(sopBars[0].querySelector('button').textContent, /1\/1/);
  assert.match(sopBars[1].querySelector('button').textContent, /1\/1/);
  assert.equal(groups.length, 2, 'one board group per turn');
  assert.match(groups[0].textContent, /第一轮明细/);
  assert.doesNotMatch(groups[0].textContent, /第二轮缺口图/);
  assert.match(groups[1].textContent, /第二轮缺口图/);
  assert.match(groups[1].textContent, /—/, 'missing chart value renders as a dash');
  assert.doesNotMatch(groups[1].textContent, /缺口\s*0/, 'missing value is never rendered as zero');
});

test('refreshing a V6.1 card reopens the conversation it already produced', async () => {
  const url = 'http://localhost/workbench-agentkit?source=v61-cockpit'
    + '&anchor=PACK_OPP_COVERAGE&period=2026Q3&handoff=h-7';
  const activatePayload = {
    session_id: 'agentkit-h-7-abc',
    messages: [],
    agentkit: {version: 1, turns: [{
      id: 'turn-1', user: 'PACK 未签单商机', status: 'done',
      assistant: {text: '已恢复到该卡的会话', tools: []},
    }]},
  };
  const {window, calls} = await boot({
    url,
    activatePayload,
    sessionStorageSeed: {
      'agentkit.handoff-session.h-7': 'agentkit-h-7-abc',
      'agentkit.handoff-conversation.h-7': 'conv-7',
    },
    chatFrames: [{type: 'done', turn_id: 't9'}],
  });
  await new Promise((done) => setTimeout(done, 500));

  const activateCall = calls.find((call) => call.url.includes('/activate'));
  assert.ok(activateCall, 'the card conversation is reopened on load');
  assert.match(activateCall.url, /conversations\/conv-7\/activate\?unified=true&session_id=agentkit-h-7-abc/);
  assert.match(window.document.body.textContent, /已恢复到该卡的会话/);
  assert.doesNotMatch(window.document.body.textContent, /从一个经营问题开始/, 'no empty state');
  assert.equal(
    calls.filter((call) => call.url.includes('api/conversations/save')).length,
    0,
    'reopening the card conversation writes nothing',
  );
});

test('default entry submits an incoming question once in the unified workspace', async () => {
  const {window, calls} = await boot({url: 'http://localhost/workbench?prompt=%E8%BF%9B%E5%85%A5%E9%97%AE%E9%A2%98'});
  try {
    assert.equal(calls.filter(({url}) => url === '/api/chat').length, 1);
    assert.equal(new window.URL(window.location.href).searchParams.has('prompt'), false);
    assert.equal(Boolean(window.document.querySelector('[aria-label="分析模式"]')), false);
    assert.ok(window.document.querySelector('.ak-composer [aria-label="添加附件"]'));
    assert.ok(calls.some(({url}) => url === '/api/conversations'));
  } finally {
    window.close();
  }
});

test('legacy assets appear in the new history, and a board question locates the original turn', async () => {
  const {window, calls} = await boot({
    activatePayload: {session_id: 'legacy-target', mode: 'data', messages: [], agentkit: {}},
    endpoints: {
      '/api/conversations/conv-1/assets': () => ({body: {
        chat_html: '<div class="msg-user" data-turn="3"><p class="msg-body">旧问题</p></div>' +
          '<div class="msg-user" data-turn="4"><p class="msg-body">⚠️ <strong>强制纪律检查 · 渲染工具未调用</strong><br>请补表格</p></div>' +
          '<div class="msg-assistant"><div class="msg-body">旧结论<script>throw 1</script></div></div>',
        dashboard_html: '<div class="dash-card dash-table" data-turn="4"><span class="dash-title">旧明细</span>' +
          '<table><thead><tr><th>地区</th></tr></thead><tbody><tr><td>华东</td></tr></tbody></table></div>',
        ontology_html: '<div class="entity-card metric" data-code="M_LEGACY" data-name="旧指标"></div>',
        sop_steps: [{content: '核对数据口径', status: 'completed'}],
      }}),
      '/api/report/compose': () => ({body: {title: '结构化管报', summary: '执行摘要', sections: [{heading: '第一章', blocks: [0]}]}}),
    },
  });
  try {
    const {document} = window;
    document.querySelector('.ak-session').click();
    await new Promise((done) => setTimeout(done, 120));
    assert.deepEqual([...document.querySelectorAll('.ak-user')].map((node) => node.textContent.trim()), ['旧问题']);
    assert.match(document.querySelector('.ak-assistant').textContent, /旧结论/);
    assert.match(document.querySelector('[data-agentkit-hits]').textContent, /命中 1 个本体/);
    assert.doesNotMatch(document.querySelector('.ak-assistant').textContent, /throw 1/);
    assert.match(document.querySelector('.ak-board table').textContent, /华东/);
    // The row toggles the section; jumping is an explicit button on the right.
    assert.equal(document.querySelector('.ak-turn-question').tagName, 'SPAN');
    const jump = document.querySelector('.ak-turn-jump');
    assert.ok(jump, 'hover jump button rendered');
    document.querySelector('.ak-turn-results-head').click();
    await new Promise((done) => setTimeout(done, 100));
    assert.notEqual(document.activeElement.textContent, '旧问题', 'row click must not jump');
    jump.click();
    await new Promise((done) => setTimeout(done, 100));
    assert.equal(document.activeElement.textContent, '旧问题');
    // The thread no longer carries a question locator strip, and the session
    // list has no delete (×) control.
    assert.equal(document.querySelector('.ak-question-rail'), null);
    assert.equal(
      Array.from(document.querySelectorAll('.ak-session-items button')).some((button) => button.textContent.includes('×')),
      false,
    );
    const word = [...document.querySelectorAll('.ak-delivery button')].find((button) => button.textContent === '导出 Word');
    word.click();
    await new Promise((done) => setTimeout(done, 100));
    const compose = calls.find(({url}) => url === '/api/report/compose');
    assert.equal(JSON.parse(compose.body).blocks[0].kind, 'table');
    assert.match(document.querySelector('.ak-delivery').textContent, /下载 Word/);
    assert.equal(calls.filter(({url}) => url === '/api/conversations/save').length, 0);
  } finally { window.close(); }
});

test('upload adds context to the current conversation and removal resumes ordinary questions', async () => {
  const {window, calls} = await boot({
    url: 'http://localhost/workbench',
    endpoints: {
      '/api/conversations/save': () => ({body: {id: 'saved-1'}}),
      '/api/report/upload': () => ({body: {id: 'pdf-1', filename: '经营简报.pdf'}}),
      '/api/report/attachments': ({body}) => {
        const {report_ids} = JSON.parse(body);
        return {body: {active_reports: report_ids.map((id) => ({id, filename: '经营简报.pdf'})),
          has_session: report_ids.length > 0, with_db: true}};
      },
    },
  });
  try {
    const {document} = window;
    await typeAndSend(window, '先看经营数据');
    await waitFor(() => calls.some(({url}) => url === '/api/conversations/save'));
    document.querySelector('.ak-composer [aria-label="添加附件"]').click();
    await waitFor(() => [...document.querySelectorAll('button')].some((node) => node.textContent === '上传文件'));
    [...document.querySelectorAll('button')].find((node) => node.textContent === '上传文件').click();
    const input = document.querySelector('.ak-composer input[type=file]');
    Object.defineProperty(input, 'files', {value: [new window.File(['fixture'], '经营简报.pdf', {type: 'application/pdf'})]});
    input.dispatchEvent(new window.Event('change', {bubbles: true}));
    await waitFor(() => document.querySelector('[aria-label="移除经营简报.pdf"]'));
    assert.equal(document.querySelector('textarea').value, '请分析上传的附件。');
    assert.equal(calls.filter(({url}) => url === '/api/report/chat').length, 0);
    const attach = JSON.parse(calls.find(({url}) => url === '/api/report/attachments').body);
    assert.deepEqual(attach.report_ids, ['pdf-1']);
    assert.equal(attach.from_mode, 'data');
    assert.equal(attach.session_id, JSON.parse(calls.find(({url}) => url === '/api/chat').body).session_id);
    await typeAndSend(window, '核对报表金额');
    await waitFor(() => calls.some(({url}) => url === '/api/report/chat'));
    assert.equal(JSON.parse(calls.find(({url}) => url === '/api/report/chat').body).session_id, attach.session_id);
    await waitFor(() => calls.some(({url, body}) => url === '/api/conversations/save' &&
      JSON.parse(body).agentkit.turns.some(({user}) => user === '核对报表金额')));
    const savedReport = calls.filter(({url, body}) => url === '/api/conversations/save' && JSON.parse(body).runtime_mode === 'report').at(-1);
    assert.equal(JSON.parse(savedReport.body).cid, 'saved-1');
    assert.equal(JSON.parse(savedReport.body).mode, 'data');
    assert.deepEqual(JSON.parse(savedReport.body).agentkit.turns.at(-1).attachments, ['经营简报.pdf']);
    document.querySelector('[aria-label="移除经营简报.pdf"]').click();
    await waitFor(() => !document.querySelector('[aria-label="移除经营简报.pdf"]'));
    await typeAndSend(window, '继续看经营数据');
    await waitFor(() => calls.filter(({url}) => url === '/api/chat').length === 2);
    await waitFor(() => document.querySelector('.ak-transcript')?.textContent.includes('继续看经营数据'));
    assert.deepEqual(window.__agentkitErrors || [], []);
    assert.match(document.querySelector('.ak-transcript').textContent, /先看经营数据.*经营简报.pdf.*核对报表金额.*继续看经营数据/s);
    const separator = document.querySelector('.ak-divider--thread');
    separator.dispatchEvent(new window.KeyboardEvent('keydown', {key: 'ArrowRight', bubbles: true}));
    await waitFor(() => separator.getAttribute('aria-valuenow') === '44');
    assert.equal(window.localStorage.getItem('agentkit.layout.threadPercent'), '44');
  } finally { window.close(); }
});

test('standard report wizard is available in the attachment menu and uses the current conversation', async () => {
  const {window, calls} = await boot({url: 'http://localhost/workbench?mode=report'});
  try {
    const {document} = window;
    const button = (label) => [...document.querySelectorAll('button')].find((node) => node.textContent === label);
    document.querySelector('[aria-label="添加附件"]').click();
    await waitFor(() => button('标准报表生成'));
    button('标准报表生成').click();
    await waitFor(() => button('确认生成'));
    button('确认生成').click();
    await waitFor(() => button('确认 · 开启报表生成'));
    button('确认 · 开启报表生成').click();
    await waitFor(() => calls.some(({url}) => url === '/api/report/chat'));
    const generator = calls.find(({url}) => url.startsWith('/api/report/generate?'));
    const question = JSON.parse(calls.find(({url}) => url === '/api/report/chat').body);
    assert.equal(new window.URL(generator.url, window.location.href).searchParams.get('session_id'), question.session_id);
    assert.match(question.message, /标准报表生成任务.*报表期间.*模板.*配图/s);
    assert.equal(question.visible_user_text, '生成标准报表');
  } finally { window.close(); }
});

test('reopened report history shares the session list and keeps attachments and the draft on upload failure', async () => {
  const {window, calls} = await boot({
    url: 'http://localhost/workbench',
    activatePayload: {
      session_id: 'restored-report', mode: 'report', runtime_mode: 'report',
      report_context: {active_reports: [{id: 'old', filename: '既有报表.pdf'}], has_session: true, with_db: false},
      messages: [{role: 'user', content: '上次报表问题'}],
    },
    endpoints: {
      '/api/report/upload': () => ({status: 400, body: {detail: '文档无法解析'}}),
    },
  });
  try {
    const {document} = window;
    document.querySelector('.ak-session').click();
    assert.ok(await waitFor(() => document.querySelector('[aria-label="移除既有报表.pdf"]')));
    assert.ok(document.querySelector('.ak-transcript').textContent.includes('上次报表问题'));
    const textarea = document.querySelector('textarea');
    Object.getOwnPropertyDescriptor(window.HTMLTextAreaElement.prototype, 'value').set.call(textarea, '保留这条草稿');
    textarea.dispatchEvent(new window.Event('input', {bubbles: true}));
    const input = document.querySelector('.ak-composer input[type=file]');
    Object.defineProperty(input, 'files', {value: [new window.File(['fixture'], '坏文件.pdf')]});
    input.dispatchEvent(new window.Event('change', {bubbles: true}));
    assert.ok(await waitFor(() => document.querySelector('.ak-attachment-notice')?.textContent.includes('坏文件.pdf · 文档无法解析')));
    assert.equal(textarea.value, '保留这条草稿');
    assert.ok(document.querySelector('[aria-label="移除既有报表.pdf"]'));
    assert.ok(!calls.some(({url}) => url === '/api/report/attachments' || url === '/api/conversations/save'));
    await typeAndSend(window, '继续问原报表');
    assert.ok(await waitFor(() => calls.some(({url}) => url === '/api/report/chat')));
    assert.equal(JSON.parse(calls.find(({url}) => url === '/api/report/chat').body).session_id, 'restored-report');
  } finally { window.close(); }
});
