import test from 'node:test';
import assert from 'node:assert/strict';

import {indexOntologyNames, toolPreview} from '../frontend/agentkit/toolPreview.js';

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

test('an entity description shows the verified name for the requested code', () => {
  const input = '{"entity":"BO01"}';
  const output = '[BO02] 客户 (BusinessObject)\n[BO01] 商机获取 (BusinessObject)\n  description: 从客户需求进入商机';
  assert.equal(toolPreview('Ontology-EntityDescribe', input, output), '商机获取');
  assert.equal(toolPreview('Ontology-EntityDescribe', input, '接口暂不可用'), '查看本体定义');
  const ontologyNames = indexOntologyNames([{entities: [{code: 'BO01', name: '商机获取'}]}]);
  assert.equal(toolPreview('Ontology-EntityDescribe', input, '', {ontologyNames}), '商机获取');
  const ambiguous = indexOntologyNames([{entities: [{code: 'BO01', name: '商机获取'}, {code: 'BO01', name: '客户'}]}]);
  assert.equal(toolPreview('Ontology-EntityDescribe', input, '', {ontologyNames: ambiguous}), '查看本体定义');
});

test('schema and rendering previews use actions, result titles and dimensions without payload dumps', () => {
  const physical = {table: 'ontology_opportunity_risk_dcc.opportunity'};
  assert.equal(toolPreview('DescribeTable', physical), '查看数据表结构');
  assert.equal(toolPreview('DescribeTable', physical, '# ontology_opportunity_risk_dcc.opportunity — 18 columns'), '查看数据表结构 · 18 个字段');
  assert.equal(toolPreview('TableGenerate', {rows: [['商机获取', 2144, 828.1]], title: '各阶段商机情况'}), '各阶段商机情况 · 1 行');
  assert.equal(toolPreview('TableGenerate', '{"rows":[["商机获取",2144'), '生成结果表格');
  assert.equal(toolPreview('ChartGenerate', {series: [{data: [828.1, 612]}], chart_type: 'bar'}, '', {
    chart: {title: '商机预计金额对比'},
  }), '商机预计金额对比 · 柱状图');
  assert.equal(toolPreview('ChartGenerateMultiDim', {series: [1, 2, 3]}), '生成多维图表');
});
