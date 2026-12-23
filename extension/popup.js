const $ = (id) => document.getElementById(id);
let saved = [];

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

function render() {
  $('results').replaceChildren();
  for (const item of saved) {
    if (!item || !Number.isFinite(item.amount)) continue;
    const href = safeHttpUrl(item.url);
    if (!href) continue;
    const li = document.createElement('li');
    const a = document.createElement('a');
    a.href = href;
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
    a.textContent = '$' + item.amount.toFixed(2) + ' — ' + item.label;
    li.append(a);
    $('results').append(li);
  }
}

async function init() {
  const data = await chrome.storage.local.get({ saved: [], minimum: 5 });
  saved = data.saved;
  $('min').value = data.minimum;
  render();
}

$('scan').onclick = async () => {
  $('scan').disabled = true;
  try {
    const minimum = Number($('min').value);
    if (!Number.isFinite(minimum) || minimum < 0) {
      throw Error('Enter a valid minimum.');
    }
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (!tab?.id) {
      throw Error('No active tab available.');
    }
    if (tab.url) {
      const tabUrl = new URL(tab.url);
      if (!['https:', 'http:'].includes(tabUrl.protocol)) {
        throw Error('Open an HTTP or HTTPS page to scan.');
      }
    }
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      args: [minimum],
      func: (minPayout) => {
        const out = [];
        for (const a of document.querySelectorAll('a[href]')) {
          const label = (a.innerText || '').trim().replace(/\s+/g, ' ');
          if (!label || label.length > 300) continue;
          const match = label.match(/\$\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)(?![\d.])/);
          if (!match) continue;
          const amount = Number(match[1].replace(/,/g, ''));
          let url;
          try {
            url = new URL(a.href, location.href);
          } catch {
            continue;
          }
          if (
            Number.isFinite(amount) &&
            amount >= minPayout &&
            ['https:', 'http:'].includes(url.protocol) &&
            !url.username &&
            !url.password
          ) {
            out.push({ label, amount, url: url.href });
          }
          if (out.length >= 100) break;
        }
        return out;
      },
    });
    const map = new Map(saved.map((x) => [x.url + '|' + x.label, x]));
    for (const item of result || []) {
      map.set(item.url + '|' + item.label, item);
    }
    saved = [...map.values()].slice(-500);
    await chrome.storage.local.set({ saved, minimum });
    render();
    $('status').textContent = (result?.length || 0) + ' candidates found.';
  } catch (e) {
    $('status').textContent = e.message;
  } finally {
    $('scan').disabled = false;
  }
};

$('clear').onclick = async () => {
  saved = [];
  await chrome.storage.local.set({ saved });
  render();
  $('status').textContent = 'Saved candidates cleared.';
};

$('dashboard').onclick = () => chrome.tabs.create({ url: chrome.runtime.getURL('dashboard.html') });

init().catch((e) => {
  $('status').textContent = e.message;
});
