const $ = (id) => document.getElementById(id);
let feeds = [];

function safeHttpUrl(raw) {
  try {
    const u = new URL(raw);
    if (!['https:', 'http:'].includes(u.protocol) || u.username || u.password) {
      return null;
    }
    return u.href;
  } catch {
    return null;
  }
}

async function render() {
  const d = await chrome.storage.local.get({
    feeds: [],
    prefs: { minimum: 5, hourly: 0 },
    opportunities: [],
    saved: [],
    errors: [],
    lastPoll: 0,
  });
  feeds = d.feeds;
  $('minimum').value = d.prefs.minimum;
  $('hourly').value = d.prefs.hourly;
  $('feeds').replaceChildren();

  for (const f of feeds) {
    const li = document.createElement('li');
    li.textContent = (f.format || 'json').toUpperCase() + ' · ' + f.url + ' ';
    const b = document.createElement('button');
    b.textContent = 'Remove';
    b.onclick = async () => {
      await chrome.storage.local.set({ feeds: feeds.filter((x) => x.url !== f.url) });
      await render();
    };
    li.append(b);
    $('feeds').append(li);
  }

  $('items').replaceChildren();
  const candidates = [...d.opportunities, ...d.saved]
    .filter((g) => g && Number.isFinite(g.amount) && GigEngine.matches({ ...g, minutes: g.minutes ?? null }, d.prefs))
    .sort((a, b) => b.amount - a.amount);

  for (const g of candidates) {
    const href = safeHttpUrl(g.url);
    if (!href) continue;
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.textContent =
      '$' +
      g.amount.toFixed(2) +
      ' — ' +
      (g.title || g.label || 'Untitled') +
      (g.minutes ? ' · ' + g.minutes + ' min' : '');
    li.append(a);
    $('items').append(li);
  }

  $('status').textContent =
    (d.lastPoll ? 'Last check: ' + new Date(d.lastPoll).toLocaleString() : 'Not checked yet') +
    (d.errors.length ? ' ' + d.errors.join('; ') : '');
}

$('save').onclick = async () => {
  const minimum = Number($('minimum').value);
  const hourly = Number($('hourly').value);
  if (!Number.isFinite(minimum) || !Number.isFinite(hourly) || minimum < 0 || hourly < 0) {
    $('status').textContent = 'Enter valid non-negative filter values.';
    return;
  }
  await chrome.storage.local.set({ prefs: { minimum, hourly }, minimum });
  await render();
  $('status').textContent = 'Filters saved.';
};

$('add').onclick = async () => {
  try {
    const rawUrl = $('url').value.trim();
    if (rawUrl.length > 2000) {
      throw Error('URL is too long');
    }
    const format = $('format').value;
    if (format !== 'json' && format !== 'rss') {
      throw Error('Unsupported feed format');
    }
    const u = new URL(rawUrl);
    if (u.protocol !== 'https:' || u.username || u.password) {
      throw Error('Use an HTTPS URL without credentials');
    }
    if (!(await chrome.permissions.request({ origins: [u.origin + '/*'] }))) {
      throw Error('Permission denied');
    }
    if (!feeds.some((f) => f.url === u.href)) {
      await chrome.storage.local.set({
        feeds: [...feeds, { url: u.href, enabled: true, format }],
      });
    }
    $('url').value = '';
    await render();
  } catch (e) {
    $('status').textContent = e.message;
  }
};

$('poll').onclick = async () => {
  try {
    $('status').textContent = 'Checking…';
    const r = await chrome.runtime.sendMessage({ type: 'poll' });
    if (r?.error) throw Error(r.error);
    await render();
  } catch (e) {
    $('status').textContent = e.message;
  }
};

$('demo').onclick = async () => {
  const { opportunities = [] } = await chrome.storage.local.get({ opportunities: [] });
  const demo = [
    { id: '1', title: 'DEMO — Research interview', amount: 25, minutes: 30, url: 'https://example.com/interview' },
    { id: '2', title: 'DEMO — Usability test', amount: 15, minutes: 20, url: 'https://example.com/test' },
  ].map((x) => GigEngine.normalize(x, 'demo'));
  await chrome.storage.local.set({
    opportunities: [...opportunities.filter((x) => x.source !== 'demo'), ...demo],
  });
  await render();
};

$('removeDemo').onclick = async () => {
  const { opportunities = [] } = await chrome.storage.local.get({ opportunities: [] });
  await chrome.storage.local.set({
    opportunities: opportunities.filter((x) => x.source !== 'demo'),
  });
  await render();
};

render();
