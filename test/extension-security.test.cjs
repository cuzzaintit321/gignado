const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const assert = require('node:assert/strict');

const extDir = path.resolve(__dirname, '..', 'extension');

test('manifest enforces MV3, scoped permissions, and safe CSP', () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(extDir, 'manifest.json'), 'utf8'));
  assert.equal(manifest.manifest_version, 3);
  assert.ok(!manifest.permissions.includes('<all_urls>'));
  assert.ok(!manifest.permissions.includes('https://*/*'));
  assert.deepEqual(manifest.optional_host_permissions, ['https://*/*']);
  const csp = manifest.content_security_policy?.extension_pages || '';
  assert.match(csp, /script-src 'self'/);
  assert.match(csp, /object-src 'none'/);
  assert.doesNotMatch(csp, /unsafe-inline|unsafe-eval/);
});

test('extension scripts contain no unsafe DOM injection or dynamic eval sinks', () => {
  const jsFiles = fs.readdirSync(extDir).filter((f) => f.endsWith('.js'));
  assert.ok(jsFiles.length >= 6);
  const unsafePattern = /\b(innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval)\b|new\s+Function\b/;
  for (const file of jsFiles) {
    const content = fs.readFileSync(path.join(extDir, file), 'utf8');
    assert.doesNotMatch(content, unsafePattern, `Unsafe sink detected in ${file}`);
  }
});

test('extension HTML pages use rel="noopener noreferrer" on target="_blank" links', () => {
  const htmlFiles = fs.readdirSync(extDir).filter((f) => f.endsWith('.html'));
  for (const file of htmlFiles) {
    const content = fs.readFileSync(path.join(extDir, file), 'utf8');
    for (const match of content.matchAll(/<a\b[^>]*target=["']_blank["'][^>]*>/gi)) {
      assert.match(match[0], /rel=["'][^"']*noopener[^"']*noreferrer[^"']*["']/i, `Missing noopener noreferrer in ${file}: ${match[0]}`);
    }
  }
});
