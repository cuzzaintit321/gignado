importScripts('engine.js', 'feed-parser.js');

const MAX_FEED_BYTES = 2_000_000;
let busy = false;

async function readTextWithLimit(res, maxBytes) {
  const contentLength = Number(res.headers.get('content-length'));
  if (Number.isFinite(contentLength) && contentLength > maxBytes) {
    throw Error('Feed exceeds 2 MB');
  }
  if (!res.body || typeof res.body.getReader !== 'function') {
    const text = await res.text();
    if (text.length > maxBytes) {
      throw Error('Feed exceeds 2 MB');
    }
    return text;
  }

  const reader = res.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel().catch(() => {});
        throw Error('Feed exceeds 2 MB');
      }
      chunks.push(value);
    }
  } finally {
    reader.releaseLock();
  }

  const merged = new Uint8Array(total);
  let offset = 0;
  for (const chunk of chunks) {
    merged.set(chunk, offset);
    offset += chunk.byteLength;
  }
  return new TextDecoder().decode(merged);
}

async function poll() {
  if (busy) return;
  busy = true;
  try {
    const {
      feeds = [],
      prefs = { minimum: 5, hourly: 0 },
      opportunities = [],
      seen = [],
    } = await chrome.storage.local.get(['feeds', 'prefs', 'opportunities', 'seen']);

    const known = new Set(seen);
    const items = new Map(opportunities.map((g) => [g.id, g]));
    const errors = [];
    const fresh = [];

    for (const feed of feeds) {
      if (!feed || !feed.enabled) continue;
      try {
        const format = feed.format || 'json';
        if (format !== 'json' && format !== 'rss') {
          throw Error('Unsupported feed format');
        }
        const u = new URL(feed.url);
        if (u.protocol !== 'https:' || u.username || u.password) {
          throw Error('HTTPS feed required');
        }
        if (!(await chrome.permissions.contains({ origins: [u.origin + '/*'] }))) {
          throw Error('Permission missing');
        }
        const res = await fetch(u.href, {
          credentials: 'omit',
          redirect: 'error',
          signal: AbortSignal.timeout(15000),
        });
        if (!res.ok) {
          throw Error('HTTP ' + res.status);
        }
        const text = await readTextWithLimit(res, MAX_FEED_BYTES);
        const body = GigFeeds.parse(text, format);
        for (const raw of body.slice(0, 500)) {
          const g = GigEngine.normalize(raw, u.href);
          if (!g || !GigEngine.matches(g, prefs)) continue;
          if (!known.has(g.id)) {
            fresh.push(g);
            known.add(g.id);
          }
          items.set(g.id, { ...g, foundAt: items.get(g.id)?.foundAt || Date.now() });
        }
      } catch (e) {
        errors.push((feed.url || 'unknown') + ': ' + (e?.message || 'Error'));
      }
    }

    await chrome.storage.local.set({
      opportunities: [...items.values()].slice(-1000),
      seen: [...known].slice(-5000),
      lastPoll: Date.now(),
      errors,
    });

    if (fresh.length) {
      await chrome.action.setBadgeText({ text: String(Math.min(fresh.length, 99)) });
      await chrome.notifications
        .create({
          type: 'basic',
          iconUrl: 'icons/icon128.png',
          title: 'GigNado',
          message: fresh.length + ' new matching opportunities',
        })
        .catch(async (e) => {
          await chrome.storage.local.set({ notificationError: e.message });
        });
    }
  } finally {
    busy = false;
  }
}

chrome.runtime.onInstalled.addListener(() => chrome.alarms.create('poll', { periodInMinutes: 5 }));
chrome.runtime.onStartup.addListener(() => chrome.alarms.create('poll', { periodInMinutes: 5 }));
chrome.alarms.onAlarm.addListener((a) => {
  if (a.name === 'poll') poll().catch(console.error);
});
chrome.runtime.onMessage.addListener((m, s, reply) => {
  if (s?.id !== chrome.runtime.id || !m || typeof m !== 'object') {
    return;
  }
  if (m.type === 'poll') {
    poll().then(
      () => reply({ ok: true }),
      (e) => reply({ error: e?.message || 'Poll failed' })
    );
    return true;
  }
});
