import test from 'node:test';
import assert from 'node:assert/strict';

import {toolPreview} from '../frontend/agentkit/toolPreview.js';

test('semantic and metric tools show a one-line query object', () => {
  assert.equal(toolPreview('Ontology-SemanticQuery', {query: '商机覆盖风险'}), '商机覆盖风险');
  assert.equal(toolPreview('Ontology-MetricQuery', {metric_codes: ['B01', 'B02'], dimensions: []}), 'B01、B02');
  assert.equal(toolPreview('Ontology-RelationQuery', {entity: 'B01'}), 'B01');
});

test('FactQuery shows only a human description, never the SQL', () => {
  const input = {sql: 'SELECT * FROM opportunity', query_description: '统计 2026 商机覆盖缺口'};
  assert.equal(toolPreview('Ontology-FactQuery', input), '统计 2026 商机覆盖缺口');
  assert.equal(toolPreview('Ontology-FactQuery', {sql: 'SELECT 1'}), '');
});

test('string input, arrays and empty args are handled', () => {
  assert.equal(toolPreview('Ontology-SemanticQuery', '{"query":"目标"}'), '目标');
  assert.equal(toolPreview('Ontology-MetricQuery', {metric_codes: ['M0001']}), 'M0001');
  assert.equal(toolPreview('X', {}), '(无参数)');
  assert.equal(toolPreview('X', null), '');
});
