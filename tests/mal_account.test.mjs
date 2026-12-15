import {test} from 'node:test';
import assert from 'node:assert/strict';
import vm from 'node:vm';
import {readFileSync} from 'node:fs';

const source = readFileSync(new URL('../bi_agent/web/static/mal-account.js', import.meta.url), 'utf8');
function page(search) {
  const location = new URL('https://example.org/analytics/workbench' + search);
  const window = {APP_ROOT_PATH:'/analytics', fetch:async (url, init) => new Headers(init?.headers)};
  vm.runInNewContext(source, {window, URL, location, Request, Headers});
  return window.fetch;
}
test('account is preserved per mounted workbench, including streaming and history', async () => {
  const first = page('?repo=1&userAccount=0007'), second = page('?userAccount=102');
  const headers = await first('/analytics/api/chat', {headers:{Accept:'text/event-stream'}});
  assert.equal(headers.get('X-User-Account'), '0007');
  assert.equal(headers.get('Accept'), 'text/event-stream');
  assert.equal((await second('/analytics/api/analysis360/history')).get('X-User-Account'), '102');
  for (const url of ['https://elsewhere.org/analytics/api/chat','/other/api/chat','/analytics/static/a.js']) {
    assert.equal((await first(url)).has('X-User-Account'), false);
  }
  assert.equal((await page('')('/analytics/api/chat')).has('X-User-Account'), false);
});
test('invalid or ambiguous account never becomes the scheduled account', async () => {
  for (const query of ['?userAccount=', '?userAccount=abc','?userAccount=1&userAccount=2']) {
    await assert.rejects(page(query)('/analytics/api/chat'), /userAccount/);
  }
});
