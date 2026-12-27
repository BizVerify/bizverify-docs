// Run after npm run build with node --test tests/docs-links.test.mjs
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';

const dist = new URL('../dist/', import.meta.url);
const sitemap = readFileSync(new URL('sitemap-0.xml', dist), 'utf8');
const pages = new Set([...sitemap.matchAll(/<loc>([^<]+)<\/loc>/g)].map(match => match[1]));

test('the sitemap and generated links use canonical docs URLs', () => {
  assert.ok(pages.size, 'No pages in sitemap');
  const issues = [];
  for (const page of pages) {
    const { origin, pathname } = new URL(page);
    assert.equal(origin, 'https://docs.bizverify.co');
    assert.ok(pathname.endsWith('/'), page);
    const html = readFileSync(new URL(pathname.slice(1) + 'index.html', dist), 'utf8');
    assert.ok(html.includes('rel="canonical" href="' + page + '"'), page);
    for (const [, href] of html.matchAll(/<a\s[^>]*?\bhref="([^"]+)"/g)) {
      const link = new URL(href, page);
      if (link.origin !== origin || /\.[^/]+$/.test(link.pathname)) continue;
      if (!pages.has(origin + link.pathname)) issues.push(page + ' → ' + href);
    }
  }
  assert.deepEqual(issues, []);
});

test('docs omit unverified modification dates on shallow builds', () => {
  for (const file of ['sitemap-index.xml', 'sitemap-0.xml']) {
    assert.doesNotMatch(readFileSync(new URL(file, dist), 'utf8'), /<lastmod>/);
  }
  for (const page of pages) {
    const html = readFileSync(new URL(new URL(page).pathname.slice(1) + 'index.html', dist), 'utf8');
    assert.ok(!html.includes('Last updated: <time'), page);
  }
});
