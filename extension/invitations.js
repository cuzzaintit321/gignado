const $ = (id) => document.getElementById(id);
let timer = null;
let token = '';
const seen = new Set();
let busy = false;
let baseline = false;

async function poll() {
  if (busy || !token) return;
  busy = true;
  try {
    const r = await fetch('http://127.0.0.1:8091/v1/invitations', {
      headers: { Authorization: 'Bearer ' + token },
      credentials: 'omit',
      redirect: 'error',
      signal: AbortSignal.timeout(10000),
    });
    if (!r.ok) throw Error('HTTP ' + r.status);
    const rows = await r.json();
    if (!Array.isArray(rows)) throw Error('Invalid feed payload');
    const { prefs } = await chrome.storage.local.get({ prefs: { minimum: 5, hourly: 0 } });
    $('items').replaceChildren();

    for (const g of rows) {
      if (!g || !Number.isFinite(g.amount) || typeof g.title !== 'string') continue;
      if (g.amount < prefs.minimum || (prefs.hourly > 0 && (!g.minutes || (g.amount * 60) / g.minutes < prefs.hourly))) {
        continue;
      }
      let u;
      try {
        u = new URL(g.url);
      } catch {
        continue;
      }
      if (u.protocol !== 'https:' || u.username || u.password) continue;

      const li = document.createElement('li');
      const a = document.createElement('a');
      a.href = u.href;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      a.textContent = '$' + g.amount.toFixed(2) + ' — ' + g.title;
      li.append(a);
      $('items').append(li);

      if (baseline && !seen.has(g.id)) {
        await chrome.notifications
          .create({
            type: 'basic',
            iconUrl: 'icons/icon128.png',
            title: 'GigNado opportunity',
            message: a.textContent.slice(0, 200),
          })
          .catch(() => {});
      }
      seen.add(g.id);
    }

    baseline = true;
    $('status').textContent = 'Checked ' + new Date().toLocaleTimeString();
  } catch (e) {
    $('status').textContent = e.message;
  } finally {
    busy = false;
  }
}

$('start').onclick = async () => {
  if (timer) return;
  const v = $('token').value.trim();
  if (v.length < 32) {
    $('status').textContent = 'Enter a valid feed token (at least 32 characters).';
    return;
  }
  if (!(await chrome.permissions.request({ origins: ['http://127.0.0.1/*'] }))) {
    $('status').textContent = 'Local server permission denied.';
    return;
  }
  token = v;
  $('token').value = '';
  baseline = false;
  seen.clear();
  timer = setInterval(poll, 60000);
  await poll();
};

$('stop').onclick = () => {
  clearInterval(timer);
  timer = null;
  token = '';
  $('status').textContent = 'Stopped';
};
