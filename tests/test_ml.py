"""Bước 2: model ML (fail-open, lệch phiên bản, luật nền tảng, quy đổi điểm, model thật nếu có)."""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import tempfile
import unittest
from collections.abc import Mapping
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

import zero_day_gap  # noqa: E402

from chotto.config import DEFAULTS, load_rules  # noqa: E402
from chotto.engine import Engine  # noqa: E402
from chotto.ml import url_features, url_model  # noqa: E402
from chotto.ml.url_model import META_FILE, MODEL_FILE, UrlModel  # noqa: E402

RULES = load_rules()
PHISH_SITE = "https://sites.google.com/view/hotro-gereina/"
CLEAN_SITE = "https://sites.google.com/view/lophoc-toan-10a/home"
THRESHOLDS = {"fpr_0.01": 0.5, "fpr_0.001": 0.9}


class FakeModel(UrlModel):
    """Model giả trả điểm cố định (kiểm phần quy đổi điểm mà không cần onnxruntime)."""

    def __init__(self, prob: float | None) -> None:
        super().__init__(Path("unused"))
        self.prob = prob
        self.calls: list[str] = []

    @property
    def thresholds(self) -> Mapping[str, float]:
        return THRESHOLDS

    def score(self, url: str) -> float | None:
        self.calls.append(url)
        return self.prob


class NoBlacklist:
    def lookup(self, host: str, path: str) -> None:
        return None

    def release(self) -> None:
        pass


def engine(model: UrlModel | None, **cfg: object) -> Engine:
    return Engine(dict(DEFAULTS, tier3_enabled=False, **cfg), RULES, blacklist=NoBlacklist(),  # type: ignore[arg-type]
                  age_lookup=lambda h: None, model=model)


def codes(result: object) -> set[str]:
    return {str(s["code"]) for s in result.signals}  # type: ignore[attr-defined]


class FailOpenTest(unittest.TestCase):
    def test_missing_model_scores_none_and_engine_runs(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            model = UrlModel(Path(empty))
            self.assertIsNone(model.score("https://vcb-digibanks.top/xac-nhan"))
            self.assertFalse(model.available)
            with_ml = engine(model).inspect("https://vcb-digibanks.top/xac-nhan")
        without_ml = engine(None, ml_enabled=False).inspect("https://vcb-digibanks.top/xac-nhan")
        self.assertEqual((with_ml.score, with_ml.level, with_ml.signals),
                         (without_ml.score, without_ml.level, without_ml.signals))

    def test_feature_version_mismatch_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            meta = {"feature_version": url_features.FEATURE_VERSION + 1, "thresholds": THRESHOLDS}
            Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
            Path(folder, MODEL_FILE).write_bytes(b"not a model")
            model = UrlModel(Path(folder))
            with self.assertLogs("chotto.ml.url_model", "WARNING"):
                self.assertIsNone(model.score("https://example.com/"))
            self.assertIsNone(model.score("https://example.com/"))   # chỉ thử nạp một lần

    def test_broken_model_file_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            meta = {"feature_version": url_features.FEATURE_VERSION, "thresholds": THRESHOLDS}
            Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
            Path(folder, MODEL_FILE).write_bytes(b"not a model")
            self.assertIsNone(UrlModel(Path(folder)).score("https://example.com/"))

    def test_env_var_overrides_model_dir(self) -> None:
        old = os.environ.get("CHOTTO_ML_DIR")
        os.environ["CHOTTO_ML_DIR"] = "/khong/ton/tai"
        try:
            self.assertEqual(url_model.model_dir(), Path("/khong/ton/tai"))
        finally:
            if old is None:
                del os.environ["CHOTTO_ML_DIR"]
            else:
                os.environ["CHOTTO_ML_DIR"] = old


class PlatformRuleTest(unittest.TestCase):
    def test_rule_catches_fake_garena_support_page(self) -> None:
        self.assertIsNotNone(url_features.platform_rule(PHISH_SITE))
        self.assertIsNone(url_features.platform_rule(CLEAN_SITE))

    def test_engine_flags_fake_page_on_trusted_platform(self) -> None:
        result = engine(FakeModel(None)).inspect(PHISH_SITE)
        self.assertIn("platform_abuse", codes(result))
        self.assertNotEqual(result.level, "SAFE")
        clean = engine(FakeModel(None)).inspect(CLEAN_SITE)
        self.assertEqual(clean.level, "SAFE")

    def test_rule_can_be_switched_off(self) -> None:
        self.assertNotIn("platform_abuse", codes(engine(FakeModel(None), ml_platform_rule=False).inspect(PHISH_SITE)))


class ScoringTest(unittest.TestCase):
    URL = "https://abc-shop.xyz/"

    def test_strong_score_adds_strong_points(self) -> None:
        base = engine(None, ml_enabled=False).inspect(self.URL)
        result = engine(FakeModel(0.95)).inspect(self.URL)
        self.assertIn("ml", codes(result))
        self.assertEqual(result.score, min(100, base.score + DEFAULTS["ml_points_strong"]))
        self.assertNotEqual(result.level, "SAFE")

    def test_moderate_and_low_scores(self) -> None:
        base = engine(None, ml_enabled=False).inspect(self.URL)
        self.assertEqual(engine(FakeModel(0.6)).inspect(self.URL).score, base.score + DEFAULTS["ml_points_moderate"])
        self.assertEqual(engine(FakeModel(0.1)).inspect(self.URL).score, base.score)

    def test_points_come_from_config(self) -> None:
        base = engine(None, ml_enabled=False).inspect(self.URL)
        self.assertEqual(engine(FakeModel(0.95), ml_points_strong=10).inspect(self.URL).score, base.score + 10)

    def test_trusted_domains_are_not_scored_but_platform_pages_are(self) -> None:
        model = FakeModel(0.99)
        self.assertEqual(engine(model).inspect("https://vnexpress.net/").level, "SAFE")
        self.assertEqual(model.calls, [])
        engine(model).inspect(CLEAN_SITE)
        self.assertEqual(model.calls, [CLEAN_SITE])

    def test_disabled_step_never_calls_model(self) -> None:
        model = FakeModel(0.99)
        result = engine(model, ml_enabled=False).inspect(PHISH_SITE)
        self.assertEqual(model.calls, [])
        self.assertFalse(codes(result) & {"ml", "platform_abuse"})

    def test_zero_day_study_keeps_ml_off(self) -> None:
        self.assertFalse(zero_day_gap.make_engine(RULES).cfg["ml_enabled"])


_REAL_DIR = url_model.model_dir()
_HAS_REAL = (_REAL_DIR / MODEL_FILE).exists() and importlib.util.find_spec("onnxruntime") is not None


@unittest.skipUnless(_HAS_REAL, "chưa có model thật trong chotto/data/ml hoặc chưa cài extra 'ml'")
class RealModelTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.model = UrlModel(_REAL_DIR)

    def test_model_loads_and_scores_in_range(self) -> None:
        self.assertTrue(self.model.available)
        prob = self.model.score(PHISH_SITE)
        assert prob is not None
        self.assertTrue(0.0 <= prob <= 1.0)
        self.assertIn("fpr_0.01", self.model.thresholds)

    def test_fake_support_page_is_flagged(self) -> None:
        self.assertNotEqual(engine(self.model).inspect(PHISH_SITE).level, "SAFE")

    def test_popular_sites_stay_safe(self) -> None:
        for url in ("https://www.garena.vn/", "https://vnexpress.net/"):
            with self.subTest(url=url):
                self.assertEqual(engine(self.model).inspect(url).level, "SAFE")


if __name__ == "__main__":
    unittest.main()
