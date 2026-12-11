// TDD RED: the AgentKit workbench page shell, theme scope and upstream import
// trail.  The page is built from this repo (frontend/agentkit) and served from
// its own asset directory, so the legacy Pro UI workbench keeps its bundle
// (spec §2, §2.1, §5).
import test from 'node:test';
import assert from 'node:assert/strict';
import {readFile, stat} from 'node:fs/promises';
import {fileURLToPath} from 'node:url';
import {dirname, resolve} from 'node:path';

const HERE = dirname(fileURLToPath(import.meta.url));
const ROOT = resolve(HERE, '..');
const read = (relative) => readFile(resolve(ROOT, relative), 'utf8');
const exists = async (relative) => {
  try {
    await stat(resolve(ROOT, relative));
    return true;
  } catch {
    return false;
  }
};

test('the page shell owns sessions, thread, board and handoff regions', async () => {
  const html = await read('bi_agent/web/static/agentkit/index.html');
  assert.match(html, /id="agentkit-root"/);
  assert.match(html, /data-agentkit-root/);
  for (const region of ['sessions', 'thread', 'board', 'handoff']) {
    assert.match(html, new RegExp(`data-agentkit-${region}`), `missing ${region} region`);
  }
  assert.match(html, /data-agentkit-layout-toggle/, 'narrow screens switch between thread and board');
  assert.match(html, /\.\.\/static\/vendor\/agentkit\/workbench-agentkit\.css|@@APP_ROOT_PATH@@\/static\/vendor\/agentkit\/workbench-agentkit\.css/);
  assert.match(html, /workbench-agentkit\.js\?v=@@AGENTKIT_JS_VERSION@@/);
});

test('the AgentKit theme is scoped and never leaks into the legacy page', async () => {
  const source = await read('frontend/agentkit/agentkit-theme.css');
  assert.match(source, /\.ak-shell/);
  assert.match(source, /--ak-bg/);
  assert.match(source, /--ak-accent/);
  // Wide layout keeps three panes; narrow switches thread/board instead of stacking.
  assert.match(source, /@media \(max-width: 960px\)/);
  // Theme variables live on the workbench scope, not the global root.
  assert.ok(!/^\s*:root\s*\{[^}]*--ak-/m.test(source), 'theme tokens must not be declared on :root');

  // The built stylesheet keeps the same scope (minified selectors unchanged).
  const built = await read('bi_agent/web/static/vendor/agentkit/workbench-agentkit.css');
  assert.match(built, /\.ak-shell\{/);
  assert.match(built, /@media\(max-width:960px\)/);
});

test('the committed AgentKit bundle is built from this repo', async () => {
  const js = await read('bi_agent/web/static/vendor/agentkit/workbench-agentkit.js');
  assert.ok(js.length > 1000);
  assert.match(js, /agentkit-root/);
  assert.match(js, /ak-shell/);
  // One conversation state module, imported by the app entry.
  const state = await read('frontend/agentkit/state.js');
  assert.match(state, /export function applyEvent/);
  assert.match(state, /export function parseHandoff/);
});

test('the AgentKit app builds from frontend/agentkit with its own config', async () => {
  const config = await read('frontend/vite.agentkit.config.js');
  assert.match(config, /agentkit\/main\.jsx/);
  assert.match(config, /static\/vendor\/agentkit/);
  assert.match(config, /workbench-agentkit\.js/);
  assert.ok(await exists('frontend/agentkit/main.jsx'));
  assert.ok(await exists('frontend/agentkit/App.jsx'));
});

test('the upstream import keeps the pinned commit and file list on record', async () => {
  const upstream = await read('frontend/agentkit/UPSTREAM.md');
  assert.match(upstream, /b8df86dfa3c30de6676cd1d768cda504bf3c3338/);
  assert.match(upstream, /agentkit-ui\/public\/r\/aui-thread\.json/);
  assert.match(upstream, /agentkit-ui\/src\/components\/assistant-ui\/elements\//);
  const script = await read('scripts/import_agentkit_upstream.py');
  assert.match(script, /get-tar-commit-id/);
  assert.match(script, /b8df86dfa3c30de6676cd1d768cda504bf3c3338/);
});

test('the right pane contains results and the thread owns tools and their subgraph actions', async () => {
  const board = await read('frontend/agentkit/components/Board.jsx');
  assert.match(board, /turnBoardItems/);
  assert.match(board, /ak-turn-results/);
  assert.doesNotMatch(board, /turnEvidence|turnHits|OntologyGraph/);

  const graph = await read('frontend/agentkit/components/OntologyGraph.jsx');
  assert.match(graph, /@boulderaitech\/ontology-graph/);
  assert.match(graph, /ontologyGraphModel\.js/);
  assert.match(graph, /\/api\/ontology\/subgraph|ontology\/subgraph/);

  const api = await read('frontend/agentkit/api.js');
  assert.match(api, /ontology\/subgraph/);
  // The request body (code/type/strategy/session) is built by the pure adapter.
  assert.match(graph, /关系扩散/);

  // The shipped bundle carries the same contract strings.
  const js = await read('bi_agent/web/static/vendor/agentkit/workbench-agentkit.js');
  assert.match(js, /ontology\/subgraph/);
  assert.match(js, /本体命中/);
  assert.match(js, /证据/);
});

test('the workbench limits scrolling to the transcript and keeps the composer in the thread', async () => {
  const css = await read('frontend/agentkit/agentkit-theme.css');
  assert.match(css, /\.ak-shell\s*\{[^}]*height:\s*100dvh/);
  assert.match(css, /\.ak-transcript\s*\{[^}]*overflow-y:\s*auto/);
  assert.match(css, /\.ak-composer\s*\{[^}]*flex-shrink:\s*0/);
  assert.match(css, /\.ak-composer-entry\s*\{[^}]*display:\s*flex/);
  assert.match(css, /\.ak-session-search\s*\{[^}]*width:\s*100%/);
  assert.match(css, /\.ak-suggestions button\s*\{[^}]*border:\s*0/);
  assert.match(css, /button:hover:not\(:disabled\)[^{]*\{\s*background:\s*var\(--ak-hover\);\s*\}/);
  const app = await read('frontend/agentkit/App.jsx');
  assert.match(app, /data-agentkit-thread[\s\S]*<Thread[\s\S]*<Composer\b/);
});

test('the board uses the same Pro BI chart adapter and library as the legacy workbench', async () => {
  const board = await read('frontend/agentkit/components/Board.jsx');
  assert.match(board, /ProBiChart/);
  assert.doesNotMatch(board, /function (BarChart|PieChart|LineChart)\b/);
  const renderer = await read('frontend/agentkit/components/ProBiChart.jsx');
  assert.match(renderer, /analyticsChartAdapter\.js/);
  assert.match(renderer, /ProHorizontalBarChart/);
  const css = await read('frontend/agentkit/agentkit-theme.css');
  assert.match(css, /\.ak-board \.ak-pro-bi-chart \.pro-bi-comp-wrap\s*\{\s*border:\s*0;\s*border-radius:\s*0;\s*\}/);
});

test('hosts can build the handoff URL through one helper', async () => {
  const state = await read('frontend/agentkit/state.js');
  assert.match(state, /export function buildHandoffUrl/);
});

test('the transcript driver is the assistant-ui external store runtime', async () => {
  const runtime = await read('frontend/agentkit/runtime.js');
  assert.match(runtime, /useExternalStoreRuntime/);
  assert.match(runtime, /@assistant-ui\/react/);
  // A pending clarification blocks sending, not typing.
  assert.match(runtime, /isSendDisabled/);

  const composer = await read('frontend/agentkit/components/Composer.jsx');
  assert.match(composer, /ComposerPrimitive/);

  const app = await read('frontend/agentkit/App.jsx');
  assert.match(app, /AssistantRuntimeProvider/);
  assert.match(app, /useAgentkitRuntime/);

  const js = await read('bi_agent/web/static/vendor/agentkit/workbench-agentkit.js');
  assert.match(js, /agentkit-runtime:assistant-ui/);
});

test('the tool group is adapted from the pinned AgentKit component', async () => {
  const thread = await read('frontend/agentkit/components/Thread.jsx');
  assert.match(thread, /adapters\/ToolGroup\.jsx/);

  const adapter = await read('frontend/agentkit/adapters/ToolGroup.jsx');
  assert.match(adapter, /@radix-ui\/react-collapsible/);
  assert.match(adapter, /lucide-react/);
  assert.match(adapter, /tool-group\.aui\.tsx/);
  assert.match(adapter, /data-slot="tool-group-root"/);
  assert.match(adapter, /toolGroupCountLabel/);
  // The count label itself comes from the vendored upstream util.
  const util = await read(
    'frontend/agentkit/upstream/agentkit-ui/src/components/assistant-ui/utils/tool-display-label.ts',
  );
  assert.match(util, /export function toolGroupCountLabel/);
});

test('assistant bodies render markdown instead of raw markers', async () => {
  const thread = await read('frontend/agentkit/components/Thread.jsx');
  assert.match(thread, /MarkdownText/);

  const adapter = await read('frontend/agentkit/adapters/MarkdownText.jsx');
  assert.match(adapter, /react-markdown/);
  assert.match(adapter, /remark-gfm/);
  // Raw HTML stays disabled: the backend only sends Markdown.
  assert.ok(!/rehype-raw/.test(adapter), 'raw HTML must not be enabled');

  const js = await read('bi_agent/web/static/vendor/agentkit/workbench-agentkit.js');
  assert.match(js, /ak-markdown/);
});

test('the thread has no question strip and board titles are not links', async () => {
  const app = await read('frontend/agentkit/App.jsx');
  assert.ok(!/ak-question-rail/.test(app), 'question locator strip removed');

  const board = await read('frontend/agentkit/components/Board.jsx');
  assert.ok(!/ak-link[^\n]*ak-turn-question/.test(board), 'board turn title is not a link');
  // The row only toggles; a hover-revealed button jumps to the conversation.
  assert.match(board, /<span className="ak-turn-question">/);
  assert.match(board, /className="ak-turn-jump"/);
  const boardCss = await read('frontend/agentkit/agentkit-theme.css');
  assert.match(boardCss, /\.ak-turn-results-head:hover \.ak-turn-jump/);
  assert.match(boardCss, /\.ak-turn-jump \{[^}]*visibility: hidden/s);

  const css = await read('frontend/agentkit/agentkit-theme.css');

  const start = css.indexOf('.ak-turn-question {');
  const rule = css.slice(start, css.indexOf('}', start));
  assert.ok(!/text-decoration/.test(rule), 'board title has no underline');
  assert.ok(!/color:\s*var\(--ak-accent\)/.test(rule), 'board title is not accent-coloured');
});

test('the session list has no delete control', async () => {
  const list = await read('frontend/agentkit/components/SessionList.jsx');
  assert.ok(!/ak-trash-trigger/.test(list), 'no trash trigger');
  assert.ok(!/移入回收站|removeConversation/.test(list), 'no delete action in the list');
});

test('settings label platform sources as 本体平台 and the local pair by name', async () => {
  const settings = await read('frontend/agentkit/components/Settings.jsx');
  assert.match(settings, /const LOCAL_PAIR_LABEL = "亿纬锂能dev"/);
  assert.ok(!/（平台）|（平台 ·/.test(settings), 'old （平台） suffix removed');
  assert.match(settings, /（本体平台）/);
  assert.match(settings, /value === postgres\.ontology\) return LOCAL_PAIR_LABEL/);
});
