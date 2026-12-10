'use strict';

// "Đẩy lên Cây Canh Gác": app CHOTTO gửi tên miền điểm cao từ nhật ký của người dùng (sau khi họ bấm và xác nhận).
// Mỗi tên miền thành một lá xanh dương "Chưa xác định" trên cây, rụng đúng 2 ngày sau lần đẩy đầu tiên.
//   POST { client: <UUID ẩn danh>, reports: [{ domain, signals: [mã], score, ts }] }
//     -> 200 { results: [{ domain, status: 'added'|'refreshed'|'rejected', reason? }] }
//   GET  -> 200 { leaves: [{ domain, t, expires, reports }] }   (lá còn sống; trang cây đọc)
//   DELETE ?domain= (khóa quản trị) -> gỡ một lá
// Chỉ tra DNS (A/AAAA/CNAME), KHÔNG BAO GIỜ gửi yêu cầu HTTP tới tên miền được báo.

const { createHash, timingSafeEqual } = require('node:crypto');
const { isIP, BlockList } = require('node:net');
const dns = require('node:dns');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');

const MIN_SCORE = 80;                 // phải khớp chotto/community.py PUSH_MIN_SCORE: chỉ nhận điểm LỚN HƠN
const LEAF_LIFE_S = 2 * 86400;        // lá xanh rụng đúng 2 ngày sau lần đẩy đầu tiên
const RECHECK_S = 86400;              // lá còn sống được tra lại DNS mỗi 24 giờ
const RECHECK_BATCH = 8;              // số lá tra lại tối đa trong một lượt GET
const DNS_TIMEOUT_MS = 2000;
const MAX_REPORTS = 20;               // tên miền mỗi lần gửi
const DEVICE_DAY_LIMIT = 30;          // tên miền mỗi máy (mã ẩn danh) mỗi ngày
const SOURCE_DAY_LIMIT = 100;         // mã máy do người gửi tự chọn, nên giới hạn thêm theo địa chỉ mạng
const MAX_LEAVES = 1000;              // lá xanh sống tối đa: đầy thì từ chối lá mới ('full'); trang cây vẽ đúng chừng này
const RECHECK_EVERY_S = 60;           // tra lại DNS nhiều nhất một lượt mỗi phút (GET kèm query lạ vượt được CDN)
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i;
const SIGNAL = /^[a-z0-9_]{1,40}$/;
const LABEL = /^(?!-)[a-z0-9-]{1,63}(?<!-)$/;
const TLD = /^(?:[a-z]{2,63}|xn--[a-z0-9-]{1,59})$/;
// Tên dành riêng / nội bộ (RFC 6761, 6762, 7686, 8375, 9476) và chính trang Chotto.
const INTERNAL = ['localhost', 'local', 'localdomain', 'internal', 'intranet', 'lan', 'home', 'corp', 'private',
  'test', 'example', 'invalid', 'onion', 'arpa', 'alt', 'chotto.id.vn'];

// Địa chỉ không được phép: nội bộ, loopback, link-local, CGNAT, multicast, dành riêng.
// Hai danh sách riêng: BlockList so IPv4 với cả luật IPv6 dạng ánh xạ, nên ::ffff:0:0/96 chung một danh sách
// sẽ chặn MỌI địa chỉ IPv4.
const BLOCKED_V4 = new BlockList();
for (const [net, bits] of [['0.0.0.0', 8], ['10.0.0.0', 8], ['100.64.0.0', 10], ['127.0.0.0', 8],
  ['169.254.0.0', 16], ['172.16.0.0', 12], ['192.0.0.0', 24], ['192.0.2.0', 24], ['192.168.0.0', 16],
  ['198.18.0.0', 15], ['198.51.100.0', 24], ['203.0.113.0', 24], ['224.0.0.0', 4], ['240.0.0.0', 4]]) {
  BLOCKED_V4.addSubnet(net, bits, 'ipv4');
}
const BLOCKED_V6 = new BlockList();
for (const [net, bits] of [['::', 128], ['::1', 128], ['::ffff:0:0', 96], ['64:ff9b:1::', 48], ['100::', 64],
  ['2001:db8::', 32], ['fc00::', 7], ['fe80::', 10], ['fec0::', 10], ['ff00::', 8]]) {
  BLOCKED_V6.addSubnet(net, bits, 'ipv6');
}

// Địa chỉ của chính máy chủ (giao diện mạng + SERVER_IPS cấu hình thêm, cách nhau bằng dấu phẩy).
function ownAddresses() {
  const own = new Set((process.env.SERVER_IPS || '').split(',').map((s) => s.trim().toLowerCase()).filter(Boolean));
  try {
    for (const list of Object.values(os.networkInterfaces())) {
      for (const item of list || []) own.add(String(item.address).toLowerCase());
    }
  } catch { /* không đọc được: vẫn còn danh sách chặn */ }
  return own;
}

function isBlockedIp(address, own = ownAddresses()) {
  const type = isIP(address);
  if (!type) return true;
  const blocked = type === 4 ? BLOCKED_V4.check(address, 'ipv4') : BLOCKED_V6.check(address, 'ipv6');
  return blocked || own.has(address.toLowerCase());
}

// null nếu hợp lệ, ngược lại là lý do từ chối. Chỉ nhận chữ thường ASCII/punycode, không dấu chấm cuối.
function domainProblem(domain) {
  if (typeof domain !== 'string' || domain.length < 4 || domain.length > 253) return 'invalid';
  if (isIP(domain) || /^[\d.]+$/.test(domain)) return 'ip';
  const labels = domain.split('.');
  if (labels.length < 2 || !labels.every((l) => LABEL.test(l)) || !TLD.test(labels.at(-1))) return 'invalid';
  if (INTERNAL.some((name) => domain === name || domain.endsWith(`.${name}`))) return 'internal';
  return null;
}

// Tên miền chính thống/phổ biến (cùng dữ liệu app dùng: chotto/data/popular_vn.txt + rules.json): điểm do máy gửi
// tự khai nên máy chủ không cho tên miền thật (và tên miền con của nó) thành lá "chưa xác định" trên trang công khai.
function loadProtected(dir = path.join(__dirname, '..', 'chotto', 'data')) {
  const names = new Set();
  try {
    for (const line of fs.readFileSync(path.join(dir, 'popular_vn.txt'), 'utf8').split('\n')) {
      const name = line.split('\t')[0].trim().toLowerCase();
      if (name && !name.startsWith('#')) names.add(name);
    }
    const rules = JSON.parse(fs.readFileSync(path.join(dir, 'rules.json'), 'utf8'));
    for (const name of rules.trusted_domains || []) names.add(String(name).toLowerCase());
    for (const brand of rules.brands || []) for (const name of brand.domains || []) names.add(String(name).toLowerCase());
  } catch {
    return null;                       // thiếu dữ liệu: từ chối hết (không mặc định chấp nhận)
  }
  return names;
}
const PROTECTED = loadProtected();

function isProtected(domain, names = PROTECTED) {
  if (!names) return true;
  const labels = domain.split('.');
  for (let i = 0; i < labels.length - 1; i++) if (names.has(labels.slice(i).join('.'))) return true;
  return false;
}

function scoreOk(score) {
  return Number.isInteger(score) && score > MIN_SCORE && score <= 100;
}

const NO_RECORD = new Set(['ENOTFOUND', 'ENODATA', 'NXDOMAIN']);

// 'ok' | 'nxdomain' (không có bản ghi) | 'private' (trỏ về địa chỉ cấm) | 'dns_timeout' | 'dns_failed'.
// Quá giờ thì từ chối (không mặc định chấp nhận).
async function checkDns(domain, resolver, timeoutMs = DNS_TIMEOUT_MS, own = ownAddresses()) {
  let timer;
  const late = new Promise((resolve) => { timer = setTimeout(() => resolve('dns_timeout'), timeoutMs); });
  const settle = (task) => Promise.resolve().then(task).then((value) => ({ value }), (error) => ({ error }));
  const work = Promise.all([
    settle(() => resolver.resolve4(domain)),
    settle(() => resolver.resolve6(domain)),
    settle(() => resolver.resolveCname(domain))
  ]).then(([a, aaaa, cname]) => {
    const addresses = [...(a.value || []), ...(aaaa.value || [])].map(String);
    if (addresses.some((ip) => isBlockedIp(ip, own))) return 'private';
    if (addresses.length || (cname.value || []).length) return 'ok';
    const codes = [a, aaaa, cname].map((r) => r.error && r.error.code);
    if (codes.some((code) => code === 'ETIMEOUT')) return 'dns_timeout';
    return codes.every((code) => NO_RECORD.has(code)) ? 'nxdomain' : 'dns_failed';
  });
  try {
    return await Promise.race([work, late]);
  } finally {
    clearTimeout(timer);
    if (resolver.cancel) resolver.cancel();
  }
}

function defaultResolver() {
  return new dns.promises.Resolver({ timeout: DNS_TIMEOUT_MS, tries: 1 });
}

const sha256 = (value) => createHash('sha256').update(value).digest('hex');

// ---- kho Redis (Upstash REST) ----
// z: tên miền -> lúc rụng (giây); h: tên miền -> {t, checked, score, signals}; dev:<tên miền>: các máy đã báo.
const PUSH = `
  local alive = tonumber(redis.call('ZSCORE', KEYS[1], ARGV[1]) or '0') > tonumber(ARGV[2])
  if alive and redis.call('SISMEMBER', KEYS[3], ARGV[5]) == 1 then return 'refreshed' end
  if not alive and redis.call('ZCOUNT', KEYS[1], '(' .. ARGV[2], '+inf') >= tonumber(ARGV[8]) then return 'full' end
  if tonumber(redis.call('GET', KEYS[4]) or '0') >= tonumber(ARGV[6]) then return 'limit' end
  if tonumber(redis.call('GET', KEYS[5]) or '0') >= tonumber(ARGV[7]) then return 'limit' end
  if redis.call('INCR', KEYS[4]) == 1 then redis.call('EXPIRE', KEYS[4], 86400) end
  if redis.call('INCR', KEYS[5]) == 1 then redis.call('EXPIRE', KEYS[5], 86400) end
  local status = 'refreshed'
  local expires = tonumber(redis.call('ZSCORE', KEYS[1], ARGV[1]) or '0')
  if expires <= tonumber(ARGV[2]) then
    redis.call('DEL', KEYS[3])
    expires = tonumber(ARGV[3])
    redis.call('ZADD', KEYS[1], expires, ARGV[1])
    redis.call('HSET', KEYS[2], ARGV[1], ARGV[4])
    status = 'added'
  end
  redis.call('SADD', KEYS[3], ARGV[5])
  redis.call('EXPIREAT', KEYS[3], expires)
  return status
`;

// Gỡ lá chỉ khi nó vẫn là lá đã đọc (cùng lúc rụng): lá tạo lại giữa chừng không bị lượt tra cũ xóa nhầm.
const DROP_IF = `
  if redis.call('ZSCORE', KEYS[1], ARGV[1]) ~= ARGV[2] then return 0 end
  redis.call('ZREM', KEYS[1], ARGV[1])
  redis.call('HDEL', KEYS[2], ARGV[1])
  redis.call('DEL', KEYS[3])
  return 1
`;

// Dọn lá hết hạn rồi trả [tên miền, lúc rụng, meta, số máy đã báo, ...].
const LIST = `
  for _, d in ipairs(redis.call('ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])) do
    redis.call('HDEL', KEYS[2], d)
    redis.call('DEL', ARGV[3] .. d)
  end
  redis.call('ZREMRANGEBYSCORE', KEYS[1], '-inf', ARGV[1])
  local out = {}
  -- quá giới hạn thì trả lá MỚI nhất (hạn rụng xa nhất) để người vừa đẩy thấy lá của mình
  for _, d in ipairs(redis.call('ZREVRANGE', KEYS[1], 0, tonumber(ARGV[2]) - 1)) do
    table.insert(out, d)
    table.insert(out, redis.call('ZSCORE', KEYS[1], d))
    table.insert(out, redis.call('HGET', KEYS[2], d) or '{}')
    table.insert(out, redis.call('SCARD', ARGV[3] .. d))
  end
  return out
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
  const key = `chotto:blue:${process.env.VERCEL_ENV || 'development'}`;
  return {
    push(domain, meta, device, source, now) {
      return command(url, token, ['EVAL', PUSH, 5, `${key}:z`, `${key}:h`, `${key}:dev:${domain}`,
        `${key}:devday:${device}`, `${key}:srcday:${source}`,
        domain, now, now + LEAF_LIFE_S, JSON.stringify(meta), device, DEVICE_DAY_LIMIT, SOURCE_DAY_LIMIT, MAX_LEAVES]);
    },
    async list(now) {
      const flat = await command(url, token, ['EVAL', LIST, 2, `${key}:z`, `${key}:h`, now, MAX_LEAVES, `${key}:dev:`]);
      const leaves = [];
      for (let i = 0; i + 3 < flat.length; i += 4) {
        let meta = {};
        try { meta = JSON.parse(flat[i + 2]); } catch { /* meta hỏng: vẫn hiện lá */ }
        leaves.push({ domain: flat[i], expires: Number(flat[i + 1]), meta, reports: Number(flat[i + 3]) || 1 });
      }
      return leaves;
    },
    async markChecked(domain, meta) {
      // Chỉ ghi khi lá còn sống (HSET sau ZSCORE không cần nguyên tử: lá rụng giữa chừng thì LIST sau dọn).
      if (await command(url, token, ['ZSCORE', `${key}:z`, domain]) !== null) {
        await command(url, token, ['HSET', `${key}:h`, domain, JSON.stringify(meta)]);
      }
    },
    async claimRecheck() {
      return await command(url, token, ['SET', `${key}:recheck`, '1', 'NX', 'EX', RECHECK_EVERY_S]) === 'OK';
    },
    async drop(domain, expires) {
      if (expires !== undefined) {
        return command(url, token, ['EVAL', DROP_IF, 3, `${key}:z`, `${key}:h`, `${key}:dev:${domain}`, domain, String(expires)]);
      }
      const removed = await command(url, token, ['ZREM', `${key}:z`, domain]);
      await command(url, token, ['HDEL', `${key}:h`, domain]);
      await command(url, token, ['DEL', `${key}:dev:${domain}`]);
      return removed;
    }
  };
}

function isAdmin(req) {
  const key = process.env.COMMUNITY_ADMIN_KEY || '';
  const given = req.headers.authorization || '';
  return key.length >= 24 && timingSafeEqual(Buffer.from(sha256(given)), Buffer.from(sha256(`Bearer ${key}`)));
}

function sourceOf(req) {
  const forwarded = process.env.VERCEL === '1' ? req.headers['x-vercel-forwarded-for'] : '';
  const remote = typeof forwarded === 'string' ? forwarded.split(',')[0].trim() : '';
  return sha256(isIP(remote) ? remote : (req.socket?.remoteAddress || 'unknown'));
}

// Tra lại DNS các lá quá 24 giờ chưa tra: mất hết bản ghi (hoặc nay trỏ về địa chỉ cấm) thì rụng sớm.
// Quá giờ/lỗi máy chủ DNS thì giữ lá (lỗi tạm thời không phải bằng chứng tên miền đã chết).
async function recheck(store, leaves, now, lookup) {
  if (store.claimRecheck && !(await store.claimRecheck(now))) return leaves;
  const due = leaves.filter((leaf) => now - (Number(leaf.meta.checked) || 0) >= RECHECK_S).slice(0, RECHECK_BATCH);
  const dropped = new Set();
  await Promise.all(due.map(async (leaf) => {
    try {
      const verdict = await lookup(leaf.domain);
      if (verdict === 'nxdomain' || verdict === 'private') {
        // 0 = lá đã được đẩy lại giữa chừng (hạn rụng đổi): vẫn hiện
        if (Number(await store.drop(leaf.domain, leaf.expires)) > 0) dropped.add(leaf.domain);
      } else if (verdict === 'ok') {
        await store.markChecked(leaf.domain, { ...leaf.meta, checked: now });
      }
    } catch { /* lỗi Redis/DNS của một lá: giữ lá, lượt sau tra lại; không làm hỏng cả danh sách */ }
  }));
  return leaves.filter((leaf) => !dropped.has(leaf.domain));
}

async function communityPush(req, res, options = {}) {
  res.setHeader('Cache-Control', 'no-store');
  if (req.method !== 'GET' && req.method !== 'POST' && req.method !== 'DELETE') {
    res.setHeader('Allow', 'GET, POST, DELETE');
    return res.status(405).json({ error: 'method' });
  }
  const url = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL;
  const token = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN;
  if (!options.store && (!url || !token)) return res.status(503).json({ error: 'unconfigured' });
  const store = options.store || redisStore(url, token);
  const now = Math.floor((options.now ? options.now() : Date.now()) / 1000);
  // Mỗi lượt tra một Resolver riêng: cancel() khi quá giờ không được hủy lượt tra của tên miền khác.
  const lookup = (domain) => checkDns(domain, options.resolver || defaultResolver(), options.dnsTimeoutMs || DNS_TIMEOUT_MS);

  try {
    if (req.method === 'DELETE') {
      if (!isAdmin(req)) return res.status(401).json({ error: 'unauthorized' });
      const { domain } = req.query || {};
      if (domainProblem(domain)) return res.status(400).json({ error: 'invalid_domain' });
      return res.status(200).json({ removed: Number(await store.drop(domain)) || 0 });
    }

    if (req.method === 'GET') {
      const leaves = await recheck(store, await store.list(now), now, lookup);
      res.setHeader('Vercel-CDN-Cache-Control', 'public, s-maxage=60');
      return res.status(200).json({ leaves: leaves.map(({ domain, expires, meta, reports }) =>
        ({ domain, t: Number(meta.t) || expires - LEAF_LIFE_S, expires, reports })) });
    }

    if (req.headers['content-type']?.split(';')[0].trim().toLowerCase() !== 'application/json') {
      return res.status(415).json({ error: 'content_type' });
    }
    let body = req.body;
    if (typeof body === 'string') {
      try { body = JSON.parse(body); } catch { body = null; }
    }
    const { client, reports } = body || {};
    if (typeof client !== 'string' || !UUID.test(client) || !Array.isArray(reports) ||
        !reports.length || reports.length > MAX_REPORTS) {
      return res.status(400).json({ error: 'invalid_request' });
    }
    const device = sha256(`device:${client.toLowerCase()}`);    // chỉ lưu hash của mã máy
    const source = sourceOf(req);
    const seen = new Set();
    const results = await Promise.all(reports.map(async (item) => {
      const raw = item && typeof item.domain === 'string' ? item.domain.slice(0, 260) : '';
      const domain = raw.toLowerCase();
      const reject = (reason) => ({ domain: raw, status: 'rejected', reason });
      if (!item || typeof item !== 'object') return reject('invalid');
      const problem = domainProblem(domain);
      if (problem) return reject(problem);
      if (isProtected(domain)) return reject('protected');
      if (seen.has(domain)) return reject('duplicate');
      seen.add(domain);
      if (!scoreOk(item.score)) return reject('score');
      const signals = Array.isArray(item.signals) ? item.signals : null;
      if (!signals || signals.length > 20 || !signals.every((s) => typeof s === 'string' && SIGNAL.test(s))) {
        return reject('invalid');
      }
      if (!Number.isFinite(item.ts) || item.ts > now + 300 || item.ts < now - 90 * 86400) return reject('invalid');
      const verdict = await lookup(domain);
      if (verdict !== 'ok') return reject(verdict);
      let status;
      try {
        status = await store.push(domain, { t: now, checked: now, score: item.score, signals }, device, source, now);
      } catch {
        return reject('busy');         // lỗi kho của riêng tên miền này: các tên miền khác vẫn báo đúng kết quả
      }
      return status === 'limit' || status === 'full' ? reject(status) : { domain, status };
    }));
    return res.status(200).json({ results });
  } catch {
    return res.status(503).json({ error: 'unavailable' });
  }
}

module.exports = (req, res) => communityPush(req, res);
module.exports.withOptions = (options) => (req, res) => communityPush(req, res, options);
Object.assign(module.exports, { MIN_SCORE, LEAF_LIFE_S, MAX_LEAVES, MAX_REPORTS, domainProblem, isBlockedIp, isProtected, checkDns, scoreOk });
