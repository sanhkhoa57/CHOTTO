"""Scorer, policy, cache, integration (với stub Engine/Result)."""
import tempfile
import unittest
from pathlib import Path

from collections.abc import Callable, Mapping
from typing import Any

from chotto.config import load_rules
from chotto.engine import Result
from chotto.sandbox import integration, policy, scorer
from chotto.sandbox.cache import VerdictCache
from chotto.sandbox.inspector import SandboxInspector
from chotto.sandbox.models import FetchError, FetchResult, SandboxVerdict, Signal

from ._helpers import FakeFetcher, page

TH = {"friction": 30, "high": 60}


class FakeEngine:
    """Thay Engine thật: có cfg, rules (rules.json thật) và inspect_fast trả engine.Result thật."""

    def __init__(self, cfg: Mapping[str, Any], scorer_fn: Callable[[str], int]) -> None:
        self.cfg = cfg
        self.rules = load_rules()
        self._fn = scorer_fn

    def inspect_fast(self, url: str) -> tuple[Result, None]:
        s = self._fn(url)
        return Result(url=url, final_url=url, host="", score=s,
                      level="HIGH" if s >= 60 else "WARN" if s >= 30 else "SAFE"), None


def trusted(h: str) -> bool:
    return h in ("google.com", "www.google.com")


class ScorerTest(unittest.TestCase):
    def test_never_lowers(self) -> None:
        for base in range(0, 101, 7):
            for red in (None, 0, 40, 90):
                for pts in (0, 10, 60):
                    self.assertGreaterEqual(scorer.combine(base, red, pts), base)

    def test_cap_and_dedupe(self) -> None:
        sigs = [Signal("A", 40, ""), Signal("A", 40, ""), Signal("B", 30, ""), Signal("C", -5, "")]
        self.assertEqual(scorer.sandbox_points(sigs, 60), 60)
        self.assertEqual(scorer.sandbox_points(sigs[:2], 60), 40)

    def test_levels(self) -> None:
        self.assertEqual(scorer.level_for(29, TH), "SAFE")
        self.assertEqual(scorer.level_for(30, TH), "WARN")
        self.assertEqual(scorer.level_for(60, TH), "HIGH")
        self.assertEqual(scorer.max_level("BLOCKED", "WARN"), "BLOCKED")


class PolicyTest(unittest.TestCase):
    def skip(self, url: str, score: int, level: str = "SAFE") -> str | None:
        return policy.skip_reason(url, score, level, thresholds=TH, is_trusted=trusted)

    def test_branches(self) -> None:
        self.assertEqual(self.skip("https://www.google.com/", 20), "trusted")
        self.assertIsNone(self.skip("https://sites.google.com/view/hotro-garena", 0))  # nền tảng: không tin cậy
        self.assertIsNone(self.skip("https://bit.ly/x", 0))
        self.assertEqual(self.skip("https://a.example.com/", 65, "HIGH"), "already_blocked")
        self.assertEqual(self.skip("https://a.example.com/", 100, "BLOCKED"), "already_blocked")
        self.assertIsNone(self.skip("https://a.example.com/", 15))
        self.assertEqual(self.skip("https://a.example.com/", 5), "below_grey")
        self.assertEqual(self.skip("ftp://a.example.com/", 20), "bad_scheme")
        self.assertEqual(policy.skip_reason("https://a.example.com/", 20, "SAFE", thresholds=TH,
                                            is_trusted=trusted, enabled=False), "disabled")


class CacheTest(unittest.TestCase):
    def test_roundtrip_and_ttl(self) -> None:
        now = [1000.0]
        with tempfile.TemporaryDirectory() as d:
            c = VerdictCache(Path(d) / "c.sqlite3", clock=lambda: now[0])
            v = SandboxVerdict(True, None, 10, None, 25, 35, "WARN", (Signal("SB_X", 25, "lý do"),), ("lý do",),
                               "https://a/")
            c.put("https://a/", v)
            got = c.get("https://a/")
            assert got is not None
            self.assertTrue(got.from_cache)
            self.assertEqual(got.signals[0].code, "SB_X")
            now[0] += 31 * 60
            self.assertIsNone(c.get("https://a/"))
            raw = (Path(d) / "c.sqlite3").read_bytes()
            self.assertNotIn(b"https://a/\x00", raw.replace(b"https://a/", b"https://a/\x00", 0))
            c.close()

    def test_inspector_uses_cache_and_rebases(self) -> None:
        url = "https://vcb-xacminh.top/login"
        ff = FakeFetcher(page("phish_vcb.html", url))
        ins = SandboxInspector(fetcher=ff, cache=VerdictCache(None))  # type: ignore[arg-type]
        v1 = ins.inspect(url, 20)
        v2 = ins.inspect(url, 35, "WARN")
        ins.close()
        self.assertEqual(ff.calls, 1)
        self.assertTrue(v2.from_cache)
        self.assertEqual(v2.final_score, min(100, 35 + v1.sandbox_points))


class IntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        integration._inspectors.clear()

    def engine(self, fr: FetchResult, **cfg: object) -> Any:
        eng = FakeEngine({"sandbox_min_score": 10, **cfg}, lambda u: 50 if "scam" in u else 0)
        ins = integration.build_inspector(eng)  # type: ignore[arg-type]
        ins.fetcher = FakeFetcher(fr)  # type: ignore[assignment]
        integration._inspectors[eng] = ins
        return eng

    def test_apply_raises_level(self) -> None:
        url = "https://vcb-xacminh.top/login"
        eng = self.engine(page("phish_vcb.html", url))
        r = Result(url=url, final_url=url, host="vcb-xacminh.top", score=20, level="SAFE", reasons=["Lý do cũ"],
                   signals=[{"code": "tld", "points": 20, "reason": "x", "brand": ""}])
        out = integration.apply_sandbox(eng, r)
        self.assertIsNot(out, r)
        self.assertEqual(out.level, "HIGH")
        self.assertEqual(out.score, 80)
        self.assertLessEqual(len(out.reasons), 4)
        self.assertTrue(out.reasons[0] != "Lý do cũ")  # lý do sandbox lên đầu khi đổi mức
        sb = [s for s in out.signals if s["code"].startswith("SB_")]
        self.assertTrue(sb)
        for s in sb:
            self.assertEqual(set(s), {"code", "points", "reason", "brand"})
            self.assertIsInstance(s["brand"], str)
        self.assertEqual(r.score, 20)  # không sửa object cũ

    def test_apply_skip_trusted(self) -> None:
        url = "https://www.google.com/"
        eng = self.engine(page("phish_vcb.html", url))
        r = Result(url=url, final_url=url, host="www.google.com", score=20, level="SAFE")
        self.assertIs(integration.apply_sandbox(eng, r), r)

    def test_apply_disabled(self) -> None:
        url = "https://vcb-xacminh.top/login"
        eng = self.engine(page("phish_vcb.html", url), sandbox_enabled=False)
        r = Result(url=url, final_url=url, host="", score=20, level="SAFE")
        self.assertIs(integration.apply_sandbox(eng, r), r)

    def test_apply_fail_open(self) -> None:
        url = "https://x.example.com/"
        eng = self.engine(FetchResult(url, url, error=FetchError.TIMEOUT))
        r = Result(url=url, final_url=url, host="", score=25, level="SAFE")
        out = integration.apply_sandbox(eng, r)
        self.assertEqual((out.score, out.level), (25, "SAFE"))

    def test_apply_never_raises(self) -> None:
        class Broken:
            cfg = property(lambda self: 1 / 0)
        r = Result(url="https://a.example.com/", final_url="", host="", score=20, level="SAFE")
        self.assertIs(integration.apply_sandbox(Broken(), r), r)  # type: ignore[arg-type]

    def test_redirect_uses_engine_rescore(self) -> None:
        url = "https://bit.ly/abc"
        from chotto.sandbox.models import Hop
        html = "<html><body><p>Xin chao</p></body></html>"
        fr = FetchResult(url, "https://scam.top/", (Hop(url, 301, "start"), Hop("https://scam.top/", 200, "http")),
                         200, "text/html", body=html.encode(), text=html)
        eng = self.engine(fr)
        out = integration.apply_sandbox(eng, Result(url=url, final_url=url, host="bit.ly", score=0, level="SAFE"))
        self.assertEqual(out.score, 50)   # điểm của tên miền đích, sandbox không cộng thêm
        self.assertEqual(out.level, "WARN")
        self.assertIn("SB_REDIRECT_CROSS", [s["code"] for s in out.signals])


if __name__ == "__main__":
    unittest.main()
