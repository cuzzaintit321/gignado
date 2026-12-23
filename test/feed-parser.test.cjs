const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const assert = require('node:assert/strict');
require('../extension/feed-parser.js');

const p = globalThis.GigFeeds;
const testDir = __dirname;

test('JSON array parsing and non-array rejection', () => {
  assert.deepEqual(p.parse('[{"amount":5}]', 'json'), [{ amount: 5 }]);
  assert.throws(() => p.parse('{"amount":5}', 'json'), /Expected JSON array/);
});

test('RSS explicit USD reward and duration parsing', () => {
  const a = p.parse(
    '<rss><channel><item><title>Study</title><link>https://example.com/study</link><description>Reward: USD 25. Duration: 30 minutes</description></item></channel></rss>',
    'rss'
  );
  assert.equal(a.length, 1);
  assert.equal(a[0].amount, 25);
  assert.equal(a[0].minutes, 30);
});

test('RSS CDATA and tag stripping without reviving entity-encoded tags', () => {
  const a = p.parse(
    '<rss><channel><item><title><![CDATA[Study &amp; <b>Interview</b>]]></title><link>https://example.com/s</link><description>Payout: US$15.50 &lt;script&gt;alert(1)&lt;/script&gt;</description></item></channel></rss>',
    'rss'
  );
  assert.equal(a.length, 1);
  assert.equal(a[0].title, 'Study &  Interview');
  assert.equal(a[0].amount, 15.5);
});

test('unknown payout or hourly rate label skipped', () => {
  assert.equal(
    p.parse('<rss><item><title>Study</title><link>https://example.com</link><description>Worth $25</description></item></rss>', 'rss').length,
    0
  );
  assert.equal(
    p.parse('<rss><item><title>Study</title><link>https://example.com</link><description>Reward: USD 25 per hour</description></item></rss>', 'rss').length,
    0
  );
});

test('rejects DTD, oversized feeds, unsupported formats, and non-strings', () => {
  assert.throws(() => p.parse('<!DOCTYPE rss><rss></rss>', 'rss'));
  assert.throws(() => p.parse('<!ENTITY x "y"><rss></rss>', 'rss'));
  assert.throws(() => p.parse('[]', 'xml'), /Unsupported feed format/);
  assert.throws(() => p.parse(null, 'json'), /Expected text feed/);
  assert.throws(() => p.parse('x'.repeat(2_000_001), 'json'), /Feed exceeds 2 MB/);
});

test('handles many unclosed item tags without catastrophic backtracking', () => {
  const malformed = '<rss><channel>' + '<item>'.repeat(5000) + '</channel></rss>';
  const start = Date.now();
  const res = p.parse(malformed, 'rss');
  assert.deepEqual(res, []);
  assert.ok(Date.now() - start < 1000);
});

test('repository fixture feeds parse cleanly', () => {
  const jsonText = fs.readFileSync(path.join(testDir, 'feed.json'), 'utf8');
  const rssText = fs.readFileSync(path.join(testDir, 'feed.xml'), 'utf8');
  assert.equal(p.parse(jsonText, 'json').length, 2);
  assert.equal(p.parse(rssText, 'rss').length, 1);
});
