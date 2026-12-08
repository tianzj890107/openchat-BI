// Randomized property tests for invariants that earlier bugs violated.
// No external dependency: a deterministic LCG keeps every failure reproducible.
import test from 'node:test';
import assert from 'node:assert/strict';

import {
  buildHandoffUrl, handoffConversationStorageKey, handoffSessionStorageKey, parseHandoff,
  resolveHandoffSession,
} from '../frontend/agentkit/state.js';

function lcg(seed) {
  let state = seed >>> 0;
  return () => {
    state = (state * 1664525 + 1013904223) >>> 0;
    return state / 0x100000000;
  };
}

const pick = (rand, values) => values[Math.floor(rand() * values.length)];

test('property: a handoff URL round-trips through parseHandoff', () => {
  const rand = lcg(20261207);
  for (let round = 0; round < 300; round += 1) {
    const card = {
      source: pick(rand, ['v61-cockpit', 'operations', '']),
      anchor: `OPP-0${1 + Math.floor(rand() * 3)}`,
      period: pick(rand, ['2025', '2025-10', '2026Q3', '']),
      filters: rand() < 0.5 ? {customer: `C${Math.floor(rand() * 99)}`} : {},
      evidence: rand() < 0.5 ? [`EV${Math.floor(rand() * 9)}`] : [],
      handoffId: rand() < 0.4 ? `h-${Math.floor(rand() * 999)}` : '',
    };
    const url = buildHandoffUrl(card, '/app');
    const parsed = parseHandoff(new URL(url, 'http://local').search);
    assert.equal(parsed.active, true);
    assert.equal(parsed.invalid, false, `round ${round}: ${url}`);
    assert.equal(parsed.anchor, card.anchor);
    assert.equal(parsed.source, card.source);
    assert.equal(parsed.period, card.period);
    assert.equal(parsed.handoffId, card.handoffId);
    assert.deepEqual(parsed.filters, card.filters);
    assert.deepEqual(parsed.evidence, card.evidence);
  }
});

test('property: an active handoff without an anchor is always invalid, never half-valid', () => {
  const rand = lcg(31);
  for (let round = 0; round < 200; round += 1) {
    const search = new URLSearchParams({
      source: pick(rand, ['v61-cockpit', '']),
      period: pick(rand, ['2025', '']),
      handoff: pick(rand, ['h-1', '']),
    }).toString();
    const parsed = parseHandoff(search);
    if (parsed.active) assert.equal(parsed.invalid, true, search);
    assert.equal(parsed.summary !== '', parsed.active && !parsed.invalid, search);
  }
});

test('property: parsing arbitrary query strings never throws', () => {
  const rand = lcg(555);
  for (let round = 0; round < 500; round += 1) {
    const raw = Array.from({length: Math.floor(rand() * 12)}, () =>
      pick(rand, ['%', '=', '&', '?', 'anchor', '2025', ';;', ' ', '手', '+', '#'])).join('');
    const parsed = parseHandoff(raw);
    assert.equal(typeof parsed.active, 'boolean');
    assert.equal(typeof parsed.invalid, 'boolean');
  }
});

test('property: session storage keys are stable and collision-free per handoff', () => {
  const rand = lcg(8080);
  const seen = new Set();
  for (let round = 0; round < 200; round += 1) {
    const handoff = {source: pick(rand, ['v61-cockpit', '']), anchor: `OPP-0${Math.floor(rand() * 3)}`, period: '2025', handoffId: `h-${round}`};
    const key = handoffSessionStorageKey(handoff);
    const conversation = handoffConversationStorageKey(handoff);
    assert.equal(key, handoffSessionStorageKey({...handoff}));
    assert.notEqual(key, conversation);
    seen.add(key);
  }
  assert.equal(seen.size, 200);
  // No handoff id means "not a handoff card": both keys must be empty, not shared.
  assert.equal(handoffSessionStorageKey({anchor: 'OPP-01'}), '');
  assert.equal(handoffConversationStorageKey({anchor: 'OPP-01'}), '');
});

test('property: resolveHandoffSession is idempotent for the same stored session', () => {
  const rand = lcg(13);
  for (let round = 0; round < 100; round += 1) {
    const handoff = {anchor: 'OPP-01', period: '2025', handoffId: `h-${round}`};
    const key = handoffSessionStorageKey(handoff);
    const storage = {getItem: name => (name === key ? `session-${round}` : null), setItem() {}};
    const first = resolveHandoffSession(handoff, storage);
    const second = resolveHandoffSession(handoff, storage);
    assert.deepEqual(second, first);
  }
});
