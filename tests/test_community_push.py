"""Đẩy lên Cây Canh Gác: phía app (chotto/community.py, AppApi) và máy chủ (api/community-push.js chạy bằng Node)."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock, patch

from chotto import community, logdb
from chotto.webhost import AppApi

ROOT = Path(__file__).resolve().parent.parent
NOW = 1_800_000_000


def _row(host: str, score: int, level: str = "HIGH", signals: str = "typosquat,lure", ts: float = NOW) -> None:
    with logdb._connect() as con, con:
        con.execute("INSERT INTO decisions (ts, host, score, level, tier, decision, dwell_ms, source, signals) "
                    "VALUES (?, ?, ?, ?, 2, 'cancel', 0, 'desktop', ?)", (ts, host, score, level, signals))


def _hosts() -> list[str]:
    with logdb._connect() as con:
        return sorted(str(h) for (h,) in con.execute("SELECT host FROM decisions"))


class FakeServer:
    """Thay cho máy chủ thật: ghi lại nội dung gửi, trả kết quả dựng sẵn hoặc ném lỗi."""

    def __init__(self, status: int = 200, reply: Any = None, error: Exception | None = None) -> None:
        self.status, self.reply, self.error = status, reply, error
        self.bodies: list[dict[str, Any]] = []

    def __call__(self, url: str, body: bytes) -> tuple[int, bytes]:
        self.bodies.append(json.loads(body))
        if self.error is not None:
            raise self.error
        reply = self.reply
        if reply is None:      # mặc định: nhận hết
            reply = {"results": [{"domain": r["domain"], "status": "added"} for r in self.bodies[-1]["reports"]]}
        return self.status, json.dumps(reply).encode()


class AppSideTest(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        env = patch.dict(os.environ, {"CHOTTO_DATA_DIR": self.folder.name})
        env.start()
        self.addCleanup(env.stop)
        _row("cao.top", 95)
        _row("cao.top", 40, level="WARN")            # dòng thứ hai của cùng tên miền: cũng phải bị xóa khi đẩy
        _row("bien.xyz", 81)
        _row("nguong.vn", 80)
        _row("thap.vn", 30, level="WARN")
        _row("den.icu", 0, level="BLOCKED", signals="blacklist")

    def test_threshold(self) -> None:
        self.assertEqual(community.PUSH_MIN_SCORE, 80)
        self.assertFalse(community.eligible(80, "HIGH"))
        self.assertFalse(community.eligible(12, "WARN"))
        self.assertTrue(community.eligible(81, "HIGH"))
        self.assertTrue(community.eligible(0, "BLOCKED"))            # danh sách đen tính 100

    def test_threshold_matches_server(self) -> None:
        js = (ROOT / "api/community-push.js").read_text("utf-8")
        self.assertEqual(int(re.search(r"const MIN_SCORE = (\d+);", js).group(1)), community.PUSH_MIN_SCORE)
        self.assertEqual(int(re.search(r"const MAX_REPORTS = (\d+);", js).group(1)), community.PUSH_MAX_DOMAINS)
        # Máy chủ nhận tối đa bao nhiêu lá xanh thì trang cây vẽ đủ bấy nhiêu (không có lá "đã đẩy" mà không hiện).
        page = (ROOT / "community/community.js").read_text("utf-8")
        self.assertEqual(re.search(r"const MAX_LEAVES = (\d+);", js).group(1), re.search(r"const BLUE_MAX = (\d+);", page).group(1))

    def test_rows_at_or_below_80_are_not_sent(self) -> None:
        server = FakeServer()
        outcome = community.push(["nguong.vn", "thap.vn"], post=server)
        self.assertEqual(server.bodies, [])                          # không có gì đủ điều kiện: không gửi
        self.assertEqual(sorted(outcome.rejected), [("nguong.vn", "score"), ("thap.vn", "score")])
        self.assertIn("nguong.vn", _hosts())

    def test_rows_above_80_are_sent(self) -> None:
        reports, _origin, skipped = community.build_reports(["bien.xyz", "cao.top", "den.icu", "nguong.vn"], now=NOW)
        sent = {r["domain"]: r["score"] for r in reports}
        self.assertEqual(sent, {"bien.xyz": 81, "cao.top": 95, "den.icu": 100})
        self.assertEqual(skipped, [("nguong.vn", "score")])

    def test_payload_has_only_allowed_fields(self) -> None:
        # Ghi qua logdb.record như thật, từ một link có đường dẫn và query.
        url = "https://login.ngan-hang.top/xac-nhan/otp?token=abc123&phone=0901234567"
        result = SimpleNamespace(signals=[{"code": "lure"}, {"code": "typosquat"}], display_domain="ngan-hang.top",
                                 host="login.ngan-hang.top", score=90, level="HIGH", tier_reached=2, url=url)
        self.assertTrue(logdb.record(result, "cancel", 1200, "desktop"))  # type: ignore[arg-type]
        server = FakeServer()
        community.push(["ngan-hang.top"], post=server)
        body = server.bodies[0]
        self.assertEqual(set(body), {"client", "reports"})
        self.assertTrue(re.fullmatch(r"[0-9a-f-]{36}", body["client"]))
        (report,) = body["reports"]
        self.assertEqual(set(report), {"domain", "signals", "score", "ts"})
        self.assertEqual(report["domain"], "ngan-hang.top")
        self.assertEqual(report["signals"], ["lure", "typosquat"])
        raw = json.dumps(body)
        for leak in ("/", "?", "token", "abc123", "0901234567", "xac-nhan", "login."):
            self.assertNotIn(leak, raw)

    def test_device_id_is_random_local_and_resettable(self) -> None:
        first = community.device_id()
        self.assertEqual(community.device_id(), first)
        self.assertTrue((Path(self.folder.name) / "community_device.json").exists())
        second = community.reset_device_id()
        self.assertNotEqual(first, second)
        self.assertEqual(community.device_id(), second)

    def test_success_deletes_only_pushed_domains(self) -> None:
        outcome = community.push(["cao.top", "bien.xyz"], post=FakeServer())
        self.assertIsNone(outcome.error)
        self.assertEqual(sorted(outcome.accepted), ["bien.xyz", "cao.top"])
        self.assertEqual(outcome.deleted, 3)                          # cả hai dòng của cao.top
        self.assertEqual(_hosts(), ["den.icu", "nguong.vn", "thap.vn"])

    def test_server_rejection_keeps_rejected_rows(self) -> None:
        reply = {"results": [{"domain": "cao.top", "status": "refreshed"},
                             {"domain": "bien.xyz", "status": "rejected", "reason": "nxdomain"}]}
        outcome = community.push(["cao.top", "bien.xyz"], post=FakeServer(reply=reply))
        self.assertEqual(outcome.accepted, ["cao.top"])
        self.assertEqual(outcome.rejected, [("bien.xyz", "nxdomain")])
        self.assertIn("bien.xyz", _hosts())
        self.assertNotIn("cao.top", _hosts())

    def test_failures_delete_nothing(self) -> None:
        before = _hosts()
        cases = [FakeServer(error=OSError("mất mạng")), FakeServer(status=503, reply={"error": "unavailable"}),
                 FakeServer(status=429, reply={"error": "limit"}), FakeServer(status=200, reply={"oops": 1}),
                 FakeServer(status=400, reply={"error": "invalid_request"})]
        for server, error in zip(cases, ["network", "server", "limit", "server", "server"]):
            with self.subTest(error=error):
                outcome = community.push(["cao.top", "bien.xyz"], post=server)
                self.assertEqual((outcome.error, outcome.accepted, outcome.deleted), (error, [], 0))
                self.assertEqual(_hosts(), before)

    def test_app_api_cancel_sends_and_deletes_nothing(self) -> None:
        api = AppApi(MagicMock())
        before = _hosts()
        with patch.object(community, "_post") as post:
            prep = api.push_prepare(["cao.top", "nguong.vn"])
            self.assertTrue(prep["ok"])
            self.assertEqual(prep["count"], 1)
            self.assertIn("2", prep["body"])                          # nhắc lá rụng sau 2 ngày
            api.push_cancel()                                         # người dùng bấm Hủy
            reply = api.push(prep["token"])
            self.assertFalse(reply["ok"])
            self.assertFalse(api.push("bịa-ra")["ok"])               # không qua hộp xác nhận thì không gửi
            post.assert_not_called()
        self.assertEqual(_hosts(), before)

    def test_app_api_confirmed_push_and_message(self) -> None:
        api = AppApi(MagicMock())
        prep = api.push_prepare(["cao.top", "bien.xyz", "thap.vn"])
        self.assertTrue(prep["ok"])
        self.assertEqual(api.push_prepare(["thap.vn"])["ok"], False)     # chỉ dòng điểm thấp: không cho đẩy
        prep = api.push_prepare(["cao.top", "bien.xyz", "thap.vn"])
        reply_body = {"results": [{"domain": "cao.top", "status": "added"},
                                  {"domain": "bien.xyz", "status": "rejected", "reason": "private"}]}
        with patch.object(community, "_post", FakeServer(reply=reply_body)):
            reply = api.push(prep["token"])
        self.assertTrue(reply["ok"])
        self.assertEqual(reply["accepted"], 1)
        self.assertIn("1", reply["message"])
        self.assertIn("bien.xyz", reply["message"])
        self.assertIn("thap.vn", reply["message"])
        self.assertFalse(api.push(prep["token"])["ok"])              # mã một lần đã dùng

    def test_delete_failure_is_reported(self) -> None:
        import sqlite3
        from chotto import webhost
        with patch.object(community.logdb, "delete_hosts", side_effect=sqlite3.OperationalError("locked")):
            outcome = community.push(["cao.top"], post=FakeServer())
        self.assertEqual((outcome.accepted, outcome.delete_failed), (["cao.top"], True))
        self.assertIn("cao.top", _hosts())
        message = webhost._push_message(outcome, "vi")
        self.assertIn("chưa xóa được", message)


SCRIPT = r"""
const push = require(process.argv[1]);
const NOW = 1800000000;
const cases = JSON.parse(process.argv[2]);

// DNS giả: mỗi tên miền một kịch bản.
const nx = () => Promise.reject(Object.assign(new Error('nx'), { code: 'ENOTFOUND' }));
const DNS = {
  'that.top':   { a: ['93.184.216.34'] },
  'cname.top':  { cname: ['edge.example.net'] },
  'v6.top':     { aaaa: ['2606:4700::1111'] },
  'noi-bo.top': { a: ['10.0.0.5'] },
  'loop.top':   { aaaa: ['::1'] },
  'link.top':   { a: ['169.254.169.254'] },
  'mapped.top': { aaaa: ['::ffff:127.0.0.1'] },
  'treo.top':   { hang: true },
  'servfail.top': { fail: 'ESERVFAIL' },
  'het-luot.top': { a: ['93.184.216.35'] },
  'con-song.top': { a: ['93.184.216.36'] },
  'loi-kho.top': { a: ['93.184.216.37'] },
};
function answer(domain, kind) {
  const d = DNS[domain];
  if (!d) return nx();
  if (d.hang) return new Promise(() => {});
  if (d.fail) return Promise.reject(Object.assign(new Error('x'), { code: d.fail }));
  return d[kind] ? Promise.resolve(d[kind]) : Promise.reject(Object.assign(new Error('nodata'), { code: 'ENODATA' }));
}
const resolver = {
  resolve4: (d) => answer(d, 'a'), resolve6: (d) => answer(d, 'aaaa'), resolveCname: (d) => answer(d, 'cname')
};

// Kho giả có cùng ngữ nghĩa với Redis: lá rụng sau 2 ngày kể từ lần đẩy đầu, đẩy lại chỉ thêm máy báo.
function memoryStore(seed = []) {
  const leaves = new Map(seed.map((l) => [l.domain, { ...l, devices: new Set(['x']) }]));
  return {
    leaves,
    push(domain, meta, device, source, now) {
      if (domain === 'het-luot.top') return 'limit';
      if (domain === 'loi-kho.top') throw new Error('redis');
      const old = leaves.get(domain);
      if (old && old.expires > now) { old.devices.add(device); return 'refreshed'; }
      leaves.set(domain, { domain, meta, expires: now + push.LEAF_LIFE_S, devices: new Set([device]) });
      return 'added';
    },
    list(now) {
      for (const [d, l] of leaves) if (l.expires <= now) leaves.delete(d);
      return [...leaves.values()].map((l) => ({ domain: l.domain, expires: l.expires, meta: l.meta, reports: l.devices.size }));
    },
    markChecked(domain, meta) { if (leaves.has(domain)) leaves.get(domain).meta = meta; },
    drop(domain, expires) {
      if (domain === 'drop-loi.top') throw new Error('redis');
      const leaf = leaves.get(domain);
      if (!leaf || (expires !== undefined && leaf.expires !== expires)) return 0;
      leaves.delete(domain);
      return 1;
    }
  };
}

async function call(handle, method, body, headers = {}) {
  const out = {};
  const res = { setHeader() {}, status(code) { out.status = code; return res; }, json(data) { out.body = data; return res; } };
  await handle({ method, body, query: {}, socket: {}, headers: { 'content-type': 'application/json', ...headers } }, res);
  return out;
}

(async () => {
  const store = memoryStore([
    { domain: 'cu-mat.top', expires: NOW + 3600, meta: { t: NOW - 100000, checked: NOW - 90000 } },   // quá 24 giờ, mất DNS
    { domain: 'con-song.top', expires: NOW + 3600, meta: { t: NOW - 100000, checked: NOW - 90000 } }, // quá 24 giờ, còn DNS
    { domain: 'moi-tra.top', expires: NOW + 3600, meta: { t: NOW - 1000, checked: NOW - 1000 } },     // vừa tra: không tra lại
    { domain: 'treo.top', expires: NOW + 3600, meta: { t: NOW - 100000, checked: NOW - 90000 } },     // quá giờ khi tra lại: giữ
    { domain: 'drop-loi.top', expires: NOW + 3600, meta: { t: NOW - 100000, checked: NOW - 90000 } }, // mất DNS, kho lỗi khi gỡ
    { domain: 'het-han.top', expires: NOW - 1, meta: { t: NOW - 172801, checked: NOW - 1000 } }       // đủ 2 ngày: rụng
  ]);
  let clock = NOW * 1000;
  const handle = push.withOptions({ store, resolver, dnsTimeoutMs: 150, now: () => clock });
  const uuid = '22222222-2222-4222-8222-222222222222';
  const post = (reports, client = uuid) => call(handle, 'POST', { client, reports });
  const started = Date.now();
  const all = cases.map(([domain, score]) => ({ domain, score, signals: ['typosquat'], ts: NOW }));
  const parts = [await post(all.slice(0, push.MAX_REPORTS)), await post(all.slice(push.MAX_REPORTS))];
  const main = { status: Math.max(...parts.map((p) => p.status)),
    body: { results: parts.flatMap((p) => (p.body && p.body.results) || []) } };
  const elapsed = Date.now() - started;
  const again = await post([{ domain: 'that.top', score: 90, signals: [], ts: NOW }], '33333333-3333-4333-8333-333333333333');
  const bad = [await post([]), await post([{ domain: 'that.top', score: 90, signals: [], ts: NOW }], 'not-a-uuid'),
    await post(Array.from({ length: 21 }, (_, i) => ({ domain: `a${i}.top`, score: 90, signals: [], ts: NOW }))),
    await post([{ domain: 'that.top', score: 90, signals: ['<script>'], ts: NOW }]),
    await post([{ domain: 'that.top', score: 90, signals: [], ts: NOW + 86400 }])];
  const list = await call(handle, 'GET');
  clock += (push.LEAF_LIFE_S + 1) * 1000;                       // 2 ngày sau: lá đẩy hôm nay rụng hết
  const later = await call(handle, 'GET');
  console.log(JSON.stringify({ main, elapsed, again, bad, list, later }));
})();
"""

SERVER_CASES = [
    ("that.top", 81, "added", None),
    ("cname.top", 95, "added", None),
    ("v6.top", 100, "added", None),
    ("nguong.top", 80, "rejected", "score"),           # máy chủ tự kiểm ngưỡng
    ("thap.top", 30, "rejected", "score"),
    ("khong-co.top", 90, "rejected", "nxdomain"),
    ("noi-bo.top", 90, "rejected", "private"),
    ("loop.top", 90, "rejected", "private"),
    ("link.top", 90, "rejected", "private"),
    ("mapped.top", 90, "rejected", "private"),
    ("treo.top", 90, "rejected", "dns_timeout"),
    ("servfail.top", 90, "rejected", "dns_failed"),
    ("192.168.1.10", 90, "rejected", "ip"),
    ("router.local", 90, "rejected", "internal"),
    ("localhost", 90, "rejected", "invalid"),
    ("may.home.arpa", 90, "rejected", "internal"),
    ("chotto.id.vn", 90, "rejected", "internal"),
    ("http://x.top/a?b=1", 90, "rejected", "invalid"),
    ("a" * 64 + ".top", 90, "rejected", "invalid"),
    ("het-luot.top", 90, "rejected", "limit"),
    ("vietcombank.com.vn", 99, "rejected", "protected"),     # tên miền thật: điểm tự khai không đủ để thành lá
    ("ibanking.vietcombank.com.vn", 99, "rejected", "protected"),
    ("cong-an.gov.vn", 99, "rejected", "protected"),
    ("loi-kho.top", 90, "rejected", "busy"),                 # lỗi kho của riêng tên miền này: cả lô vẫn trả 200
]


@unittest.skipUnless(shutil.which("node"), "cần Node")
class ServerSideTest(unittest.TestCase):
    def test_api(self) -> None:
        run = subprocess.run(
            ["node", "-e", SCRIPT, str(ROOT / "api/community-push.js"),
             json.dumps([[d, s] for d, s, *_ in SERVER_CASES])],
            capture_output=True, text=True, encoding="utf-8", check=True, timeout=60)
        out = json.loads(run.stdout)

        self.assertEqual(out["main"]["status"], 200)
        results = out["main"]["body"]["results"]
        for (domain, _score, status, reason), got in zip(SERVER_CASES, results):
            with self.subTest(domain=domain):
                self.assertEqual((got["status"], got.get("reason")), (status, reason))
        self.assertLess(out["elapsed"], 2000)                        # tra DNS song song, có hạn giờ

        # Đẩy lại tên miền đã có lá xanh: không tạo lá mới, chỉ thêm số lần báo.
        self.assertEqual(out["again"]["body"]["results"], [{"domain": "that.top", "status": "refreshed"}])

        self.assertEqual([b["status"] for b in out["bad"][:3]], [400, 400, 400])
        self.assertEqual(out["bad"][3]["body"]["results"][0]["reason"], "invalid")    # mã tín hiệu lạ
        self.assertEqual(out["bad"][4]["body"]["results"][0]["reason"], "invalid")    # thời điểm ở tương lai

        leaves = {leaf["domain"]: leaf for leaf in out["list"]["body"]["leaves"]}
        self.assertNotIn("cu-mat.top", leaves)                      # tra lại 24 giờ: mất bản ghi -> rụng sớm
        self.assertNotIn("het-han.top", leaves)                     # đủ 2 ngày
        self.assertIn("treo.top", leaves)                           # quá giờ khi tra lại: chưa đủ bằng chứng, giữ
        self.assertEqual(out["list"]["status"], 200)                # lỗi kho của MỘT lá khi tra lại: không hỏng cả GET
        self.assertIn("drop-loi.top", leaves)
        self.assertIn("moi-tra.top", leaves)
        self.assertEqual(leaves["that.top"]["reports"], 2)
        self.assertEqual(set(leaves["that.top"]), {"domain", "t", "expires", "reports"})
        self.assertEqual(sorted(leaves), sorted(["that.top", "cname.top", "v6.top", "treo.top", "moi-tra.top", "con-song.top", "drop-loi.top"]))
        # Lá đẩy hôm nay rụng đúng sau 2 ngày, không phụ thuộc nguồn công khai.
        self.assertEqual(leaves["cname.top"]["expires"] - leaves["cname.top"]["t"], 2 * 86400)
        later = {leaf["domain"] for leaf in out["later"]["body"]["leaves"]}
        self.assertFalse(later & {"that.top", "cname.top", "v6.top"})


class PromotedLeavesTest(unittest.TestCase):
    def test_blue_leaves_found_in_public_list(self) -> None:
        import importlib.util

        spec = importlib.util.spec_from_file_location("bcl", ROOT / "community/tools/build_community_leaves.py")
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        text = json.dumps({"leaves": [{"domain": "a.top"}, {"domain": "b.top"}, {"bad": 1}]})
        self.assertEqual(module.promoted_blue({"b.top", "c.top"}, text), ["b.top"])


if __name__ == "__main__":
    unittest.main()
