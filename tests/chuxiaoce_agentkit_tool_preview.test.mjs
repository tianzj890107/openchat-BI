import test from 'node:test';
import assert from 'node:assert/strict';

import {toolPreview} from '../frontend/agentkit/toolPreview.js';

test('semantic and metric tools show a one-line query object', () => {
  assert.equal(toolPreview('Ontology-SemanticQuery', {query: '商机覆盖风险'}), '商机覆盖风险');
  assert.equal(toolPreview('Ontology-MetricQuery', {metric_codes: ['B01', 'B02'], dimensions: []}), '');
  assert.equal(toolPreview('Ontology-RelationQuery', {entity: 'B01'}), '关系查询');
});

test('FactQuery shows only a human description, never the SQL', () => {
  const input = {sql: 'SELECT * FROM opportunity', query_description: '统计 2026 商机覆盖缺口'};
  assert.equal(toolPreview('Ontology-FactQuery', input), '统计 2026 商机覆盖缺口');
  assert.equal(toolPreview('Ontology-FactQuery', {sql: 'SELECT 1'}), '');
});

test('metric preview uses display names from the tool result, never codes', () => {
  const output = '# Ontology-MetricQuery\n\n' + JSON.stringify({
    scope: {metrics: [{code: 'B01', display_name: '年度销售目标'}, {code: 'B02', display_name: '商机总预测金额'}]},
    semantic: {metric_names: {B01: '年度销售目标', B02: '商机总预测金额'}},
  });
  assert.equal(toolPreview('Ontology-MetricQuery', {metric_codes: ['B01', 'B02']}, output), '年度销售目标、商机总预测金额');
});

test('MetricCalculation shows the name returned for a code query', () => {
  const output = '[B02] 商机总预测金额 (Indicator)\n  英文名: 商机总预测金额';
  assert.equal(toolPreview('MetricCalculation', {metric: 'B02'}, output), '商机总预测金额');
  assert.equal(toolPreview('MetricCalculation', {metric: 'B02'}, ''), '');
});

test('string input, arrays and empty args are handled', () => {
  assert.equal(toolPreview('Ontology-SemanticQuery', '{"query":"目标"}'), '目标');
  assert.equal(toolPreview('Ontology-MetricQuery', {metric_codes: ['M0001']}), '');
  assert.equal(toolPreview('X', {}), '(无参数)');
  assert.equal(toolPreview('X', null), '');
});
