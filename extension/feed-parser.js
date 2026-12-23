// Restricted RSS 2.0 subset: plain item title, link and optional description.
(() => {
  const MAX_FEED_CHARS = 2_000_000;
  const MAX_ITEMS = 500;
  const ENTITY_MAP = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'" };

  function stripCdata(input) {
    let out = '';
    let pos = 0;
    while (pos < input.length) {
      const start = input.indexOf('<![CDATA[', pos);
      if (start === -1) {
        out += input.slice(pos);
        break;
      }
      out += input.slice(pos, start);
      const end = input.indexOf(']]>', start + 9);
      if (end === -1) {
        out += input.slice(start);
        break;
      }
      out += input.slice(start + 9, end);
      pos = end + 3;
    }
    return out;
  }

  function decode(input) {
    return stripCdata(input)
      .replace(/<[^>]*>/g, ' ')
      .replace(/&(amp|lt|gt|quot|apos);/g, (_, key) => ENTITY_MAP[key])
      .trim();
  }

  function extractTagBlocks(text, tagName, limit) {
    const lower = text.toLowerCase();
    const openPrefix = '<' + tagName;
    const closeTag = '</' + tagName + '>';
    const blocks = [];
    let pos = 0;

    while (pos < text.length) {
      const start = lower.indexOf(openPrefix, pos);
      if (start === -1) break;
      const boundary = lower[start + openPrefix.length];
      if (boundary !== '>' && !/\s/.test(boundary || '')) {
        pos = start + openPrefix.length;
        continue;
      }
      const openEnd = lower.indexOf('>', start + openPrefix.length);
      if (openEnd === -1) break;
      const closeIdx = lower.indexOf(closeTag, openEnd + 1);
      if (closeIdx === -1) break;
      blocks.push(text.slice(openEnd + 1, closeIdx));
      pos = closeIdx + closeTag.length;
      if (limit && blocks.length >= limit) break;
    }
    return blocks;
  }

  globalThis.GigFeeds = {
    parse(text, format) {
      if (typeof text !== 'string') {
        throw Error('Expected text feed');
      }
      if (text.length > MAX_FEED_CHARS) {
        throw Error('Feed exceeds 2 MB');
      }
      if (format !== 'json' && format !== 'rss') {
        throw Error('Unsupported feed format');
      }
      if (format === 'json') {
        const data = JSON.parse(text);
        if (!Array.isArray(data)) {
          throw Error('Expected JSON array');
        }
        return data;
      }

      if (/<!DOCTYPE|<!ENTITY/i.test(text)) {
        throw Error('DTD and entities are not supported');
      }
      if (!/<rss(?:\s|>)/i.test(text)) {
        throw Error('Expected RSS 2.0');
      }

      const out = [];
      for (const itemXml of extractTagBlocks(text, 'item')) {
        const field = (tag) => decode(extractTagBlocks(itemXml, tag, 1)[0] || '');
        const title = field('title');
        const url = field('link');
        const desc = field('description');
        // Only explicit USD payout labels, never arbitrary dollar amounts or hourly rates.
        const pay = (title + ' ' + desc).match(
          /\b(?:payout|reward|compensation)\s*:\s*(?:USD\s*\$?|US\$)\s*(\d+(?:\.\d{1,2})?)(?![\d,]|\.\d|\s*(?:\/|per\b|an?\s+hour\b))/i
        );
        if (!title || !url || !pay) {
          continue;
        }
        const duration = (title + ' ' + desc).match(/\bduration\s*:\s*(\d+)\s*(?:min(?:utes?)?)\b/i);
        out.push({
          id: field('guid') || url,
          title,
          url,
          amount: Number(pay[1]),
          minutes: duration ? Number(duration[1]) : null,
        });
        if (out.length >= MAX_ITEMS) {
          break;
        }
      }
      return out;
    },
  };
})();
