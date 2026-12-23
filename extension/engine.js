globalThis.GigEngine = {
  normalize(raw, source) {
    if (
      !raw ||
      typeof raw.title !== 'string' ||
      typeof raw.url !== 'string' ||
      typeof raw.amount !== 'number' ||
      !Number.isFinite(raw.amount) ||
      raw.amount < 0
    ) {
      return null;
    }

    const title = raw.title.trim().slice(0, 300);
    if (!title) {
      return null;
    }

    let url;
    try {
      url = new URL(raw.url);
      if (!['https:', 'http:'].includes(url.protocol) || url.username || url.password || url.href.length > 2000) {
        return null;
      }
    } catch {
      return null;
    }

    const minutes =
      typeof raw.minutes === 'number' && Number.isFinite(raw.minutes) && raw.minutes > 0
        ? raw.minutes
        : null;

    return {
      id: `${source}|${String(raw.id || url.href)}`,
      title,
      url: url.href,
      amount: raw.amount,
      minutes,
      source,
    };
  },

  matches(g, p) {
    if (!g || !Number.isFinite(g.amount)) {
      return false;
    }
    const min = p && Number.isFinite(p.minimum) && p.minimum >= 0 ? p.minimum : 0;
    const hourly = p && Number.isFinite(p.hourly) && p.hourly > 0 ? p.hourly : 0;
    if (g.amount < min) {
      return false;
    }
    if (!hourly) {
      return true;
    }
    return (
      typeof g.minutes === 'number' &&
      Number.isFinite(g.minutes) &&
      g.minutes > 0 &&
      (g.amount * 60) / g.minutes >= hourly
    );
  },
};
