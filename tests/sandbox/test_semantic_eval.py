"""Bộ đánh giá challenge set (tools/semantic_eval.py) và phần thu dữ liệu mới của collect_pages. Không mạng."""
import gzip
import json
import sqlite3
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import collect_pages  # noqa: E402
import semantic_eval  # noqa: E402

from chotto.sandbox.semantic import dedupe  # noqa: E402

PHISH = ("<title>Vietcombank - Xác thực</title><h1>Tài khoản của bạn bị tạm khóa</h1>"
         "<form><input placeholder='Số tài khoản'><input type='password' placeholder='Mật khẩu'>"
         "<input placeholder='Mã OTP'><button>Xác nhận</button></form><p>Vui lòng xác thực trong 24 giờ {n}</p>")
KITS = ("Hệ thống phát hiện đăng nhập bất thường từ thiết bị lạ, quý khách cần cập nhật thông tin để tiếp tục giao dịch",
        "Chúc mừng quý khách nhận được ưu đãi hoàn tiền tri ân khách hàng thân thiết, nhập thông tin để nhận ngay",
        "Tài khoản sẽ bị đình chỉ vĩnh viễn do vi phạm điều khoản dịch vụ ngân hàng điện tử nếu không xác minh")
ARTICLE = ("<title>Cảnh báo lừa đảo {n}</title><h1>Chiêu giả ngân hàng mới</h1><nav>Trang chủ</nav>"
           "<p>Kẻ gian giả Vietcombank, yêu cầu nạn nhân nhập mã OTP. Bài số {n} kể chi tiết vụ việc "
           "ở tỉnh thứ {n}, công an khuyến cáo người dân không cung cấp mật khẩu cho bất kỳ ai.</p>")
NEWS = ("<title>Tin thể thao số {n}</title><h1>Kết quả vòng {n}</h1>"
        "<p>Trận đấu thứ {n} diễn ra trên sân nhà với nhiều bàn thắng đẹp, đội bóng số {n} giành chiến thắng "
        "thuyết phục trước đối thủ, khán giả cổ vũ nhiệt tình suốt chín mươi phút.</p>")


class DedupeTest(unittest.TestCase):
    def test_near_duplicates_cluster(self) -> None:
        a = ("[BODY] tài khoản của bạn bị khóa vui lòng xác thực ngay trong hôm nay để tránh bị đình chỉ vĩnh viễn "
             "số tài khoản và mật khẩu cùng mã otp được gửi về điện thoại của bạn hãy nhập chính xác")
        b = a.replace("hôm nay", "ngày mai")       # cùng kit, đổi vài chữ
        c = "[BODY] kết quả bóng đá vòng đấu thứ năm với nhiều bàn thắng đẹp mắt của các cầu thủ trẻ"
        h = [dedupe.simhash(x) for x in (a, b, c)]
        cl = dedupe.clusters(h)
        self.assertEqual(cl[0], cl[1])
        self.assertNotEqual(cl[0], cl[2])
        # brute force xác nhận LSH không bỏ sót cặp nào trong ngưỡng
        import random
        rnd = random.Random(1)
        hs = [rnd.getrandbits(64) for _ in range(300)]
        hs += [x ^ (1 << rnd.randrange(64)) ^ (1 << rnd.randrange(64)) for x in hs[:100]]
        cl = dedupe.clusters(hs)
        for i in range(len(hs)):
            for j in range(i):
                if dedupe.hamming(hs[i], hs[j]) <= dedupe.MAX_DIST:
                    self.assertEqual(cl[i], cl[j])


class ParseTest(unittest.TestCase):
    def test_list_lines(self) -> None:
        lines = ["# chú thích", "0.0.0.0 scam-a.top", "https://scam-b.top/login?x=1", "scam-c.xyz/path",
                 "scam-a.top", "localhost", "||adblock.style^", "! bỏ", "không phải tên miền"]
        self.assertEqual(collect_pages.parse_list_lines(lines),
                         ["http://scam-a.top", "https://scam-b.top/login?x=1", "http://scam-c.xyz/path",
                          "http://adblock.style"])

    def test_sitemap(self) -> None:
        idx = "<sitemapindex><sitemap><loc>https://a.vn/s1.xml</loc></sitemap></sitemapindex>"
        self.assertEqual(collect_pages.parse_sitemap(idx), (["https://a.vn/s1.xml"], []))
        sm = "<urlset><url><loc> https://a.vn/tin/1?a=1&amp;b=2 </loc></url></urlset>"
        self.assertEqual(collect_pages.parse_sitemap(sm), ([], ["https://a.vn/tin/1?a=1&b=2"]))
        self.assertTrue(collect_pages.is_home("https://a.vn/"))
        self.assertFalse(collect_pages.is_home("https://a.vn/tin/1"))

    def test_ct_filter(self) -> None:
        now = time.time()
        recent = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now - 600))
        old = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(now - 86400 * 30))
        rows = [{"not_before": recent, "name_value": "vietcombank-hotro.top\n*.vietcombank-hotro.top"},
                {"not_before": recent, "name_value": "ebank.vietcombank.com.vn"},
                {"not_before": old, "name_value": "vcb-cu.top"}]
        self.assertEqual(collect_pages.filter_ct_rows(rows, now - 3600, ["vietcombank.com.vn"]),
                         ["vietcombank-hotro.top"])


class EvalTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        con = collect_pages.store_connect(self.d / "pages.sqlite3")
        t0 = time.time() - 86400
        rows = []
        for n in range(12):   # 3 kit, mỗi kit 4 tên miền
            rows.append((f"http://vcb{n}.top/", 1, PHISH.format(n=KITS[n % 3]), "phish", 0, t0 + n * 60))
        for n in range(30):
            rows.append((f"https://bao{n}.vn/canh-bao/{n}", 0, ARTICLE.format(n=n), "hn_article", 0, t0 + n))
            rows.append((f"https://tt{n}.vn/bong-da/{n}", 0, NEWS.format(n=n), "vn_page", 0, t0 + n))
        for url, label, html, grp, home, ts in rows:
            con.execute("INSERT INTO pages(url, final_url, label, source, fetched_at, status, error, text_sha, "
                        "html_gz, grp, is_home) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                        (url, url, label, "test", ts, 200, None, "x", gzip.compress(html.encode()), grp, home))
        con.execute("INSERT INTO pages(url, final_url, label, source, fetched_at, status, html_gz, grp) "
                    "VALUES('https://synth.vn/', 'https://synth.vn/', 1, 'synth-llm', 0, 200, ?, 'phish')",
                    (gzip.compress(PHISH.format(n=9).encode()),))
        con.commit()
        con.close()

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_build_split_audit_report(self) -> None:
        out = self.d / "c.jsonl.gz"
        semantic_eval.main(["build", "--store", str(self.d / "pages.sqlite3"), "--out", str(out)])
        rows = list(semantic_eval.read_jsonl(out))
        self.assertFalse(any(r["source"].startswith("synth") for r in rows))   # dữ liệu tổng hợp bị loại
        phish = [r for r in rows if r["label"] == 1]
        self.assertTrue(all(r["group"] == "phish:bank" for r in phish))
        self.assertEqual(len({r["cluster"] for r in phish}), 3)                 # 3 kit -> 3 cụm
        for c in {r["cluster"] for r in rows}:                                    # một cụm không vắt qua 2 tập
            self.assertEqual(len({r["split"] for r in rows if r["cluster"] == c} - {"dup"}), 1)
        self.assertTrue(all("Trang chủ" not in r["text"] for r in rows))         # menu đã bỏ
        self.assertTrue(any(r["split"] == "test" for r in rows if r["group"] == "hn_article"))
        semantic_eval.main(["audit", "--data", str(out)])
        # điểm giả: lừa đảo 0.9; bài báo 0.7 (nếu không gating sẽ bị báo nhầm); tin thể thao 0.1
        scores = self.d / "s.jsonl"
        semantic_eval.write_jsonl(scores, [{"id": r["id"], "p": 0.9 if r["label"] else
                                            0.7 if r["group"] == "hn_article" else 0.1} for r in rows])
        js = self.d / "r.json"
        semantic_eval.main(["report", "--data", str(out), "--scores", str(scores), "--json-out", str(js),
                            "--thr-split", "test", "--strict", "0.98"])
        rep = json.loads(js.read_text(encoding="utf-8"))
        self.assertGreater(rep["groups"]["hn_article"]["raw"], 0.9)
        self.assertEqual(rep["groups"]["hn_article"]["gated"], 0.0)            # gating loại bài báo cảnh báo
        self.assertEqual(rep["groups"]["phish:bank"]["gated"], 1.0)

    def test_metrics(self) -> None:
        self.assertAlmostEqual(semantic_eval.auc([1, 0, 1, 0], [0.9, 0.1, 0.8, 0.2]), 1.0)
        self.assertAlmostEqual(semantic_eval.average_precision([1, 0, 1], [0.9, 0.8, 0.1]), (1 + 2 / 3) / 2)
        thr = semantic_eval.threshold_at_fpr([i / 1000 for i in range(1000)], 0.005)
        self.assertEqual(sum(s >= thr for s in (i / 1000 for i in range(1000))), 5)
        self.assertEqual(semantic_eval.guess_scenario("Nhận kim cương Free Fire miễn phí"), "game")
        self.assertEqual(semantic_eval.lang_of("Tài khoản của bạn"), "vi")

    def test_old_store_migrated(self) -> None:
        p = self.d / "old.sqlite3"
        con = sqlite3.connect(p)
        con.execute("CREATE TABLE pages(url TEXT PRIMARY KEY, final_url TEXT, label INTEGER, source TEXT, "
                    "fetched_at REAL, status INTEGER, error TEXT, text_sha TEXT, html_gz BLOB)")
        con.commit()
        con.close()
        con = collect_pages.store_connect(p)
        cols = {r[1] for r in con.execute("PRAGMA table_info(pages)")}
        con.close()
        self.assertTrue({"grp", "is_home"} <= cols)


if __name__ == "__main__":
    unittest.main()
