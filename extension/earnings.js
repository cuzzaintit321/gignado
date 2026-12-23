const $ = (id) => document.getElementById(id);
let entries = [];

async function render() {
  ({ entries } = await chrome.storage.local.get({ entries: [] }));
  const validEntries = entries.filter((e) => e && Number.isFinite(e.amount) && e.amount > 0);
  const total = validEntries.reduce((s, e) => s + e.amount, 0);
  $('total').textContent = 'Total received: $' + total.toFixed(2);
  $('entries').replaceChildren();

  for (const e of validEntries.slice().reverse()) {
    const li = document.createElement('li');
    li.textContent =
      String(e.platform || 'Unknown') +
      ' — $' +
      e.amount.toFixed(2) +
      ' · ' +
      new Date(e.date).toLocaleDateString() +
      (e.minutes ? ' · ' + ((e.amount * 60) / e.minutes).toFixed(2) + ' USD/hr' : '');
    const b = document.createElement('button');
    b.textContent = 'Remove';
    b.onclick = async () => {
      await chrome.storage.local.set({ entries: entries.filter((x) => x.id !== e.id) });
      await render();
    };
    li.append(b);
    $('entries').append(li);
  }
}

$('entry').onsubmit = async (e) => {
  e.preventDefault();
  const amount = Number($('amount').value);
  const rawMinutes = $('minutes').value.trim();
  const minutes = rawMinutes ? Number(rawMinutes) : null;
  const platform = $('platform').value.trim().slice(0, 100);
  if (
    !platform ||
    !Number.isFinite(amount) ||
    amount <= 0 ||
    amount > 1_000_000 ||
    (minutes !== null && (!Number.isFinite(minutes) || minutes <= 0 || minutes > 10080))
  ) {
    return;
  }
  await chrome.storage.local.set({
    entries: [...entries, { id: crypto.randomUUID(), platform, amount, minutes, date: Date.now() }],
  });
  e.target.reset();
  await render();
};

render();
