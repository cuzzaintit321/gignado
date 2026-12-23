const test = require('node:test');
const assert = require('node:assert/strict');
require('../extension/engine.js');

const e = globalThis.GigEngine;
const raw = { id: '1', title: 'Demo', amount: 25, minutes: 30, url: 'https://example.com/one' };

test('normalizes valid opportunity', () => {
  const normalized = e.normalize(raw, 'demo');
  assert.equal(normalized.id, 'demo|1');
  assert.equal(normalized.title, 'Demo');
  assert.equal(normalized.url, 'https://example.com/one');
  assert.equal(normalized.amount, 25);
  assert.equal(normalized.minutes, 30);
});

test('rejects invalid payout, blank title, and unsafe or credentialed URL', () => {
  assert.equal(e.normalize({ ...raw, amount: -1 }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, amount: Number.NaN }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, amount: Number.POSITIVE_INFINITY }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, title: '   ' }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, url: 'javascript:alert(1)' }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, url: 'data:text/html,hi' }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, url: 'https://user:pass@example.com/one' }, 'demo'), null);
  assert.equal(e.normalize({ ...raw, url: 'https://example.com/' + 'a'.repeat(2000) }, 'demo'), null);
});

test('truncates long titles and normalizes non-positive minutes to null', () => {
  const longTitle = 'A'.repeat(350);
  const normalized = e.normalize({ ...raw, title: longTitle, minutes: 0 }, 'demo');
  assert.equal(normalized.title.length, 300);
  assert.equal(normalized.minutes, null);
});

test('filters payout and hourly rate', () => {
  const g = e.normalize(raw, 'demo');
  assert.equal(e.matches(g, { minimum: 5, hourly: 40 }), true);
  assert.equal(e.matches(g, { minimum: 30, hourly: 0 }), false);
  assert.equal(e.matches(g, { minimum: 5, hourly: 60 }), false);
});

test('unknown or zero duration cannot pass hourly filter and handles missing prefs', () => {
  assert.equal(e.matches(e.normalize({ ...raw, minutes: null }, 'demo'), { minimum: 5, hourly: 1 }), false);
  assert.equal(e.matches({ amount: 10, minutes: 0 }, { minimum: 5, hourly: 10 }), false);
  assert.equal(e.matches(null, { minimum: 0, hourly: 0 }), false);
  assert.equal(e.matches(e.normalize(raw, 'demo'), null), true);
});
