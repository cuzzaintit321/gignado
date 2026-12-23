const $ = (id) => document.getElementById(id);
const endpoint = 'http://127.0.0.1:8091/v1/license/verify';

async function render() {
  const { licenseState } = await chrome.storage.local.get('licenseState');
  const active = Boolean(licenseState?.active && licenseState.expires > Date.now() / 1000);
  $('plan').textContent = active
    ? 'Pro — last verified ' + new Date(licenseState.checkedAt).toLocaleString()
    : 'Free / not activated';
}

$('activate').onclick = async () => {
  const key = $('key').value.trim();
  if (key.length < 32 || key.length > 256) {
    $('status').textContent = 'Enter a valid license key.';
    return;
  }
  $('activate').disabled = true;
  $('remove').disabled = true;
  try {
    if (!(await chrome.permissions.request({ origins: ['http://127.0.0.1/*'] }))) {
      throw Error('Local server permission denied');
    }
    const res = await fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ key }),
      credentials: 'omit',
      redirect: 'error',
      signal: AbortSignal.timeout(10000),
    });
    if (!res.ok) {
      throw Error('Verification failed: HTTP ' + res.status);
    }
    const data = await res.json();
    const active =
      data?.active === true &&
      data?.plan === 'pro' &&
      Number.isFinite(data?.expires) &&
      data.expires > Date.now() / 1000;
    await chrome.storage.local.set({
      licenseState: { active, expires: active ? data.expires : null, checkedAt: Date.now() },
    });
    $('status').textContent = active ? 'License verified.' : 'License inactive.';
  } catch (e) {
    await chrome.storage.local.remove('licenseState');
    $('status').textContent = e.message;
  } finally {
    $('key').value = '';
    $('activate').disabled = false;
    $('remove').disabled = false;
    await render();
  }
};

$('remove').onclick = async () => {
  await chrome.storage.local.remove('licenseState');
  $('key').value = '';
  await chrome.permissions.remove({ origins: ['http://127.0.0.1/*'] });
  $('status').textContent = 'Local activation removed.';
  await render();
};

render();
