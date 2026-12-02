'use strict';

const { createHash, timingSafeEqual } = require('node:crypto');
const { isIP } = require('node:net');

const PAGE_SIZE = 60;
const HISTORY_SIZE = 1000;
// Canonical stream IDs only (no leading zeros), so "01-0" and "1-0" can never split one message's report votes.
const ID = /^(?:0|[1-9]\d{0,18})-(?:0|[1-9]\d{0,18})$/;
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;

// The sender picks their own UUID, so only the per-address limits stop flooding.
const BURST_LIMIT = 5; // per address, every 10 seconds
const DAY_LIMIT = 200; // per address, 24 hours from its first message

// A link in an anti-scam room is most likely bait, even as plain text.
const LINK = new RegExp('(?:https?|hxxps?|ftp)://|www\\.|(?<![\\p{L}\\p{N}])(?:' +
  '(?:[a-z0-9-]+\\.)+(?:com|net|org|vn|info|biz|xyz|top|icu|cc|tk|ml|ga|cf|gq|io|co|me|ly|gl|gd|' +
  'app|dev|site|online|shop|store|live|club|vip|link|click|fun|pro|asia|ru|cn|us|uk|tv|ws|page|' +
  'id|sbs|cfd|buzz|win|bet|zip|mov|xn--[a-z0-9-]+)|(?:\\d{1,3}\\.){3}\\d{1,3})' +
  '(?![\\p{L}\\p{N}])', 'iu');
const RESERVED_NAME = /chotto|admin|quantri|moderator|^mod$/;

// Profanity and slurs (Vietnamese + English). Vietnamese words only match WITH their accents, because the
// unaccented spellings are ordinary words (lon/lớn, cac/các, deo/đeo). Checked on the cleaned, lowercased text.
const BAD_WORD = new RegExp('(?<![\\p{L}\\p{N}])(?:' + [
  'địt', 'đụ', 'đéo', 'lồn', 'buồi', 'cặc', 'đĩ', 'đ[ịi]t\\s*m[ẹe]', 'djt', 'dit\\s*(?:me|mie|con)', 'du\\s+ma',
  'đm', 'đcm', 'đkm', 'đmm', 'vcl', 'vkl', 'clgt', 'cmnr', 'óc\\s*chó',
  'fuck\\w*', 'motherfuck\\w*', 'shit', 'shitty', 'bitch\\w*', 'cunt\\w*', 'asshole\\w*', 'whore\\w*', 'slut\\w*',
  'nigg(?:a|er)s?', 'fag(?:got)?s?', 'retard(?:ed|s)?'
].join('|') + ')(?![\\p{L}\\p{N}])', 'iu');
const REPORTS_TO_HIDE = 3;   // distinct networks reporting one message hide it
const REPORT_DAY_LIMIT = 30; // reports per network per day

// Drops invisible and control characters (keeping the emoji joiner), flattens
// line breaks and caps stacked accents.
function clean(value) {
  return value.normalize('NFC')
    .replace(/\s+/g, ' ')
    .replace(/(?!‍)[\p{Cc}\p{Cf}]/gu, '')
    .replace(/(\p{M}{3})\p{M}+/gu, '$1')
    .trim();
}

const isBlank = (value) => !value.replace(/[\s\p{Default_Ignorable_Code_Point}\p{M}⠀]/gu, '');
const hasLink = (value) => LINK.test(value.normalize('NFKC').replace(/。/g, '.')
  .replace(/\p{Default_Ignorable_Code_Point}/gu, ''));
const isProfane = (value) => BAD_WORD.test(value.normalize('NFC').toLowerCase()
  .replace(/\p{Default_Ignorable_Code_Point}/gu, ''));
const isReservedName = (value) => RESERVED_NAME.test(value.normalize('NFKD').toLowerCase()
  .replace(/đ/g, 'd').replace(/[^a-z0-9]/g, ''));

const sha256 = (value) => createHash('sha256').update(value).digest('hex');
const authorOf = (client) => sha256(client).slice(0, 32);

// The sender's UUID stays private: readers only get its hash. Messages saved
// before this change still carry `client`.
const publicMessage = ({ id, client, author, name, text }) =>
  ({ id, author: author || authorOf(client), name, text });

// Check retries and posting limits inside the same operation as the append.
const SEND = `
  local previous = redis.call('GET', KEYS[2])
  if previous then return previous end
  if redis.call('EXISTS', KEYS[3]) == 1 then return false end
  if tonumber(redis.call('GET', KEYS[4]) or '0') >= ${BURST_LIMIT} then return false end
  if tonumber(redis.call('GET', KEYS[5]) or '0') >= ${DAY_LIMIT} then return 'day' end
  local count = redis.call('INCR', KEYS[4])
  if count == 1 then redis.call('EXPIRE', KEYS[4], 10) end
  local daily = redis.call('INCR', KEYS[5])
  if daily == 1 then redis.call('EXPIRE', KEYS[5], 86400) end
  local id = redis.call('XADD', KEYS[1], 'MAXLEN', ARGV[1], '*',
    'message', ARGV[2])
  redis.call('SET', KEYS[2], id, 'EX', 3600)
  redis.call('SET', KEYS[3], '1', 'EX', 1)
  return id
`;

// Moderator delete, in one atomic step: live room, moderation queue, and the hidden list readers reconcile with.
const REMOVE = `
  local removed = redis.call('XDEL', KEYS[1], ARGV[1])
  local prefix = ARGV[1] .. ' '
  for _, row in ipairs(redis.call('LRANGE', KEYS[2], 0, 499)) do
    if string.sub(row, 1, #prefix) == prefix then
      redis.call('LREM', KEYS[2], 0, row)
      removed = 1
    end
  end
  redis.call('LPUSH', KEYS[3], ARGV[1])
  redis.call('LTRIM', KEYS[3], 0, 199)
  return removed
`;

// One report per network per message; enough distinct reports move the message to the flagged list for review.
const REPORT = `
  local entry = redis.call('XRANGE', KEYS[1], ARGV[1], ARGV[1])
  if #entry == 0 then return 'missing' end
  if redis.call('SISMEMBER', KEYS[2], ARGV[2]) == 1 then return 'duplicate' end
  if tonumber(redis.call('GET', KEYS[3]) or '0') >= ${REPORT_DAY_LIMIT} then return 'limit' end
  local daily = redis.call('INCR', KEYS[3])
  if daily == 1 then redis.call('EXPIRE', KEYS[3], 86400) end
  redis.call('SADD', KEYS[2], ARGV[2])
  redis.call('EXPIRE', KEYS[2], 604800)
  if redis.call('SCARD', KEYS[2]) >= ${REPORTS_TO_HIDE} then
    redis.call('LPUSH', KEYS[4], ARGV[1] .. ' ' .. entry[1][2][2])
    redis.call('LTRIM', KEYS[4], 0, 499)
    redis.call('LPUSH', KEYS[5], ARGV[1])
    redis.call('LTRIM', KEYS[5], 0, 199)
    redis.call('XDEL', KEYS[1], ARGV[1])
    return 'hidden'
  end
  return 'counted'
`;

async function command(url, token, parts) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify(parts),
    signal: AbortSignal.timeout(5000)
  });
  if (!response.ok) throw new Error('Redis request failed');
  const { result, error } = await response.json();
  if (error || result === undefined) throw new Error('Redis command failed');
  return result;
}

function redisStore(url, token) {
  const key = `chotto:community:${process.env.VERCEL_ENV || 'development'}`;
  return {
    async list(after, size) {
      const entries = await command(url, token, after
        ? ['XRANGE', key, `(${after}`, '+', 'COUNT', size]
        : ['XREVRANGE', key, '+', '-', 'COUNT', size]);
      if (!after) entries.reverse();
      return entries.map(([id, [, payload]]) => ({ ...JSON.parse(payload), id }));
    },
    append(message, nonce, source) {
      const sender = message.author;
      return command(url, token, ['EVAL', SEND, 5, key,
        `${key}:sent:${sender}:${nonce}`, `${key}:sender:${sender}`,
        `${key}:rate:${source}`, `${key}:day:${source}`, HISTORY_SIZE, JSON.stringify(message)]);
    },
    remove(id) {
      // Readers drop the row on their next poll (hidden list).
      return command(url, token, ['EVAL', REMOVE, 3, key, `${key}:flagged`, `${key}:hidden`, id]);
    },
    report(id, source) {
      return command(url, token, ['EVAL', REPORT, 5, key, `${key}:reports:${id}`, `${key}:reportday:${source}`,
        `${key}:flagged`, `${key}:hidden`, id, source]);
    },
    async flagged(offset = 0) {
      const rows = await command(url, token, ['LRANGE', `${key}:flagged`, offset, offset + 99]);
      // A malformed row is skipped instead of failing the whole page.
      return rows.flatMap((row) => {
        const space = row.indexOf(' ');
        const id = row.slice(0, space);
        try {
          return ID.test(id) ? [{ ...JSON.parse(row.slice(space + 1)), id }] : [];
        } catch {
          return [];
        }
      });
    },
    hidden() {
      return command(url, token, ['LRANGE', `${key}:hidden`, 0, 199]);
    }
  };
}

function isAdmin(req) {
  // Moderation: off until a long COMMUNITY_ADMIN_KEY is configured.
  const key = process.env.COMMUNITY_ADMIN_KEY || '';
  const given = req.headers.authorization || '';
  return key.length >= 24 && timingSafeEqual(Buffer.from(sha256(given)), Buffer.from(sha256(`Bearer ${key}`)));
}

function sourceOf(req) {
  const forwarded = process.env.VERCEL === '1' ? req.headers['x-vercel-forwarded-for'] : '';
  const remote = typeof forwarded === 'string' ? forwarded.split(',')[0].trim() : '';
  return sha256(isIP(remote) ? remote : (req.socket?.remoteAddress || 'unknown'));
}

async function communityChat(req, res, localStore) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET' && req.method !== 'POST' && req.method !== 'DELETE') {
    res.setHeader('Allow', 'GET, POST, DELETE');
    return res.status(405).json({ error: 'method' });
  }

  const url = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL;
  const token = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN;
  if (!localStore && (!url || !token)) return res.status(503).json({ error: 'unconfigured' });
  const store = localStore || redisStore(url, token);

  try {
    if (req.method === 'DELETE') {
      if (!isAdmin(req)) return res.status(401).json({ error: 'unauthorized' });
      const { id } = req.query || {};
      if (typeof id !== 'string' || !ID.test(id)) return res.status(400).json({ error: 'invalid_id' });
      return res.status(200).json({ removed: Number(await store.remove(id)) || 0 });
    }

    if (req.method === 'GET' && (req.query || {}).flagged !== undefined) {
      // Reported messages awaiting review (newest first): GET ?flagged with the admin key.
      if (!isAdmin(req)) return res.status(401).json({ error: 'unauthorized' });
      const offset = Math.max(0, Math.min(400, Number.parseInt((req.query || {}).offset, 10) || 0));
      return res.status(200).json({ flagged: (await store.flagged(offset)).map(publicMessage) });
    }

    if (req.method === 'GET') {
      const { after } = req.query || {};
      if (after !== undefined && (typeof after !== 'string' || !ID.test(after))) {
        return res.status(400).json({ error: 'invalid_cursor' });
      }
      const entries = await store.list(after, after ? PAGE_SIZE + 1 : PAGE_SIZE);
      const more = entries.length > PAGE_SIZE;
      const messages = entries.slice(0, PAGE_SIZE).map(publicMessage);
      // IDs hidden by reports or the moderator: readers who already loaded them remove the rows.
      const hidden = store.hidden ? (await store.hidden()).filter((id) => ID.test(id)) : [];
      res.setHeader('Vercel-CDN-Cache-Control', 'public, s-maxage=2');
      return res.status(200).json({ messages, more, hidden });
    }

    if (req.headers['content-type']?.split(';')[0].trim().toLowerCase() !== 'application/json') {
      return res.status(415).json({ error: 'content_type' });
    }
    let body = req.body;
    if (typeof body === 'string') {
      try { body = JSON.parse(body); } catch { body = null; }
    }
    const { client, nonce, name, text, report } = body || {};
    if (report !== undefined) {
      if (typeof report !== 'string' || !ID.test(report)) return res.status(400).json({ error: 'invalid_id' });
      const outcome = await store.report(report, sourceOf(req));
      if (outcome === 'limit') return res.status(429).json({ error: 'report_limit' });
      return res.status(200).json({ reported: outcome !== 'missing', hidden: outcome === 'hidden' });
    }
    // Validate shape and size first, then clean and moderate the content.
    if (typeof client !== 'string' || !UUID.test(client) || typeof nonce !== 'string' ||
        !UUID.test(nonce) || typeof name !== 'string' || name.length > 28 ||
        typeof text !== 'string' || text.length > 500) {
      return res.status(400).json({ error: 'invalid_message' });
    }
    const content = clean(text);
    const nickname = isBlank(clean(name)) ? '' : clean(name);
    if (isBlank(content)) return res.status(400).json({ error: 'invalid_message' });
    if (hasLink(content) || hasLink(nickname)) return res.status(400).json({ error: 'link' });
    if (isReservedName(nickname)) return res.status(400).json({ error: 'reserved_name' });
    if (isProfane(content) || isProfane(nickname)) return res.status(400).json({ error: 'profanity' });
    const source = sourceOf(req);
    const author = authorOf(client.toLowerCase());
    const message = {
      author,
      name: nickname || `Khách ${author.slice(0, 4).toUpperCase()}`,
      text: content
    };
    const id = await store.append(message, nonce.toLowerCase(), source);
    if (id === 'day') return res.status(429).json({ error: 'daily_limit' });
    if (!id) {
      res.setHeader('Retry-After', '2');
      return res.status(429).json({ error: 'rate_limit' });
    }
    return res.status(200).json({ id });
  } catch {
    return res.status(503).json({ error: 'unavailable' });
  }
}

module.exports = (req, res) => communityChat(req, res);
module.exports.withStore = (store) => (req, res) => communityChat(req, res, store);
