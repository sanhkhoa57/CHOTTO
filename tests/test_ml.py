"""Tầng 2.5: model ML (backend numpy, fail-open, luật nền tảng, gộp điểm chống cộng trùng, cổng Tầng 3)."""
from __future__ import annotations

import dataclasses
import hashlib
import importlib.util
import json
import logging
import os
import shutil
import sys
import tempfile
import threading
import unittest
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

import zero_day_gap  # noqa: E402

from chotto import guardian, tier2  # noqa: E402
from chotto.config import DEFAULTS, SETTINGS_KEYS, load_rules, validate_config  # noqa: E402
from chotto.engine import Engine, Tier3Job, combine_ml  # noqa: E402
from chotto.ml import url_features, url_model  # noqa: E402
from chotto.ml.url_model import META_FILE, MODEL_FILE, UrlModel  # noqa: E402
from chotto.tier3 import AgeInfo  # noqa: E402
from chotto.viewmodel import tier_breakdown  # noqa: E402

RULES = load_rules()
PHISH_SITE = "https://sites.google.com/view/hotro-gereina/"
CLEAN_SITE = "https://sites.google.com/view/lophoc-toan-10a/home"
THRESHOLDS = {"fpr_0.01": 0.5, "fpr_0.001": 0.9}
CAP = DEFAULTS["ml_confirm_points"]
STRONG, MODERATE, SOFT = DEFAULTS["ml_points_strong"], DEFAULTS["ml_points_moderate"], DEFAULTS["ml_points_host_only_soft"]
PLAIN_URL = "https://abcshop-online.com/san-pham/ao-thun"   # Tầng 2 chấm 0, không tin cậy, không phải IP/rút gọn


class FakeModel(UrlModel):
    """Model giả trả điểm cố định (kiểm phần quy đổi điểm mà không cần file model)."""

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


def engine(model: UrlModel | None, age: Any = None, **cfg: object) -> Engine:
    settings: dict[str, Any] = dict(DEFAULTS, tier3_enabled=False)
    settings.update(cfg)
    return Engine(settings, RULES, blacklist=NoBlacklist(),  # type: ignore[arg-type]
                  age_lookup=age or (lambda h: None), model=model)


def codes(result: object) -> set[str]:
    return {str(s["code"]) for s in result.signals}  # type: ignore[attr-defined]


def ml_signal(result: object) -> dict[str, Any] | None:
    return next((s for s in result.signals if s["code"] == "ml"), None)  # type: ignore[attr-defined]


def rules_score(url: str) -> int:
    return engine(None, ml_enabled=False).inspect(url).score


@contextmanager
def forced_tier2(points: int) -> Iterator[None]:
    """Ép điểm Tầng 2 về đúng ``points`` (một dấu hiệu ``tld``), giữ nguyên phần còn lại của kết quả thật."""
    real = tier2.analyze

    def fake(*args: Any, **kwargs: Any) -> tier2.Tier2Result:
        result = real(*args, **kwargs)
        signal = tier2.Signal("tld", points, f"Đuôi .test điểm {points}")
        return dataclasses.replace(result, score=points, signals=(signal,))

    with mock.patch.object(tier2, "analyze", fake):
        yield


class CombineTest(unittest.TestCase):
    """Quy tắc 2: sàn điểm + phần bù giảm chấn, không cộng thẳng."""

    def test_examples_from_design_note(self) -> None:
        self.assertEqual(combine_ml(0, 45, 12), 45)     # Tầng 2 mù: AI làm sàn
        self.assertEqual(combine_ml(35, 45, 12), 47)    # không thành 80
        self.assertEqual(combine_ml(18, 15, 12), 30)    # soft + một dấu hiệu Tầng 2 vừa chạm WARN
        self.assertEqual(combine_ml(65, 45, 12), 77)
        self.assertEqual(combine_ml(95, 45, 12), 100)
        self.assertEqual(combine_ml(40, 0, 12), 40)     # AI không nghi: giữ nguyên

    def test_monotone_and_never_above_linear_sum(self) -> None:
        for base in range(0, 101, 5):
            for raw in range(0, 101, 5):
                got = combine_ml(base, raw, CAP)
                self.assertGreaterEqual(got, max(base, min(raw, 100)))
                self.assertLessEqual(got, min(100, base + raw))
                if base < 100:
                    self.assertLessEqual(combine_ml(base, raw, CAP), combine_ml(base + 5, raw, CAP))
                self.assertLessEqual(got, combine_ml(base, raw + 5, CAP))


class FailOpenTest(unittest.TestCase):
    def test_missing_model_scores_none_and_engine_runs(self) -> None:
        with tempfile.TemporaryDirectory() as empty:
            model = UrlModel(Path(empty))
            self.assertIsNone(model.score("https://vcb-digibanks.top/xac-nhan"))
            self.assertFalse(model.available)
            with_ml = engine(model, ml_platform_rule=False).inspect("https://vcb-digibanks.top/xac-nhan")
        without_ml = engine(None, ml_enabled=False).inspect("https://vcb-digibanks.top/xac-nhan")
        self.assertEqual((with_ml.score, with_ml.level, with_ml.signals),
                         (without_ml.score, without_ml.level, without_ml.signals))

    def test_disabled_tier_matches_rules_only_and_never_calls_model(self) -> None:
        model = FakeModel(0.99)
        for url in (PHISH_SITE, PLAIN_URL, "https://abc-shop.xyz/"):
            on = engine(model, ml_enabled=False).inspect(url)
            off = engine(None, ml_enabled=False).inspect(url)
            self.assertEqual((on.score, on.signals), (off.score, off.signals), url)
        self.assertEqual(model.calls, [])

    def test_missing_numpy_is_ignored(self) -> None:
        with mock.patch.dict(sys.modules, {"numpy": None}):
            model = UrlModel(url_model.model_dir())
            with self.assertLogs("chotto.ml.url_model", "INFO"):
                self.assertIsNone(model.score("https://example.com/"))
            self.assertIsNone(model.score("https://example.com/"))   # chỉ thử nạp (và ghi log) một lần

    def test_feature_version_mismatch_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            meta = {"feature_version": url_features.FEATURE_VERSION + 1, "thresholds": THRESHOLDS}
            Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
            Path(folder, MODEL_FILE).write_bytes(b"not a model")
            model = UrlModel(Path(folder))
            with self.assertLogs("chotto.ml.url_model", "WARNING"):
                self.assertIsNone(model.score("https://example.com/"))
            self.assertIsNone(model.score("https://example.com/"))

    def test_broken_model_file_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            blob = b"not a model"
            meta = {"feature_version": url_features.FEATURE_VERSION, "thresholds": THRESHOLDS,
                    "numpy": {"file": MODEL_FILE, "sha256": hashlib.sha256(blob).hexdigest()}}
            Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
            Path(folder, MODEL_FILE).write_bytes(blob)
            with self.assertLogs("chotto.ml.url_model", "WARNING"):
                self.assertIsNone(UrlModel(Path(folder)).score("https://example.com/"))

    def test_char_version_mismatch_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            meta = {"version": 3, "feature_version": url_features.FEATURE_VERSION,
                    "char_version": url_features.CHAR_VERSION + 1, "thresholds": THRESHOLDS,
                    "cnn": {"file": "cnn.onnx"}, "ensemble": {"w": 0.5}}
            Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
            with self.assertLogs("chotto.ml.url_model", "WARNING"):
                self.assertIsNone(UrlModel(Path(folder)).score("https://example.com/"))

    def test_missing_model_file_is_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            meta = {"feature_version": url_features.FEATURE_VERSION, "char_version": url_features.CHAR_VERSION,
                    "thresholds": THRESHOLDS, "numpy": {"file": "khong-co.npz", "sha256": "00"}}
            Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
            self.assertIsNone(UrlModel(Path(folder)).score("https://example.com/"))

    def test_char_encode_shape(self) -> None:
        ids = url_features.char_encode("https://Example.com/" + "a" * 500)
        self.assertEqual(len(ids), url_features.CHAR_MAXLEN)
        self.assertEqual(ids[0], ord("e") - 30)
        self.assertEqual(url_features.char_encode("x.vn")[-1], 0)

    def test_env_var_overrides_model_dir(self) -> None:
        with mock.patch.dict(os.environ, {"CHOTTO_ML_DIR": "/khong/ton/tai"}):
            self.assertEqual(url_model.model_dir(), Path("/khong/ton/tai"))
            self.assertFalse(url_model.installed())


class PlatformRuleTest(unittest.TestCase):
    def test_rule_catches_fake_garena_support_page(self) -> None:
        self.assertIsNotNone(url_features.platform_rule(PHISH_SITE))
        self.assertIsNone(url_features.platform_rule(CLEAN_SITE))

    def test_engine_flags_fake_page_on_trusted_platform(self) -> None:
        result = engine(FakeModel(None)).inspect(PHISH_SITE)
        self.assertIn("platform_abuse", codes(result))
        self.assertNotEqual(result.level, "SAFE")
        self.assertEqual(engine(FakeModel(None)).inspect(CLEAN_SITE).level, "SAFE")

    def test_platform_rule_and_brand_signal_count_once(self) -> None:
        """Luật nền tảng và combosquat cùng nói 'giả Vietcombank': chỉ giữ bên điểm cao hơn."""
        url = "https://vcb-login.github.io/"
        rules_only = engine(None, ml_enabled=False).inspect(url)
        self.assertIn("combosquat", codes(rules_only))
        result = engine(FakeModel(None)).inspect(url)
        self.assertIn("platform_abuse", codes(result))
        self.assertNotIn("combosquat", codes(result))
        self.assertEqual(result.score, rules_only.score - 40 + 60)

    def test_rule_can_be_switched_off(self) -> None:
        self.assertNotIn("platform_abuse", codes(engine(FakeModel(None), ml_platform_rule=False).inspect(PHISH_SITE)))


class ScoringTest(unittest.TestCase):
    URL = "https://abc-shop.xyz/"          # Tầng 2: 18 (đuôi .xyz)

    def assert_combined(self, url: str, prob: float, raw: int, **cfg: object) -> None:
        base = rules_score(url)
        result = engine(FakeModel(prob), **cfg).inspect(url)
        self.assertEqual(result.score, combine_ml(base, raw, int(cfg.get("ml_confirm_points", CAP))), url)  # type: ignore[call-overload]
        signal = ml_signal(result)
        if result.score > base:
            assert signal is not None
            self.assertEqual(signal["points"], result.score - base)   # điểm THỰC đã góp vào tổng
            self.assertEqual(signal["raw"], raw)
        else:
            self.assertIsNone(signal)

    def test_strong_score(self) -> None:
        self.assert_combined(self.URL, 0.95, STRONG)
        self.assertNotEqual(engine(FakeModel(0.95)).inspect(self.URL).level, "SAFE")

    def test_moderate_and_low_scores(self) -> None:
        url = self.URL + "tai-khoan/xac-nhan"
        self.assert_combined(url, 0.6, MODERATE)
        self.assertEqual(engine(FakeModel(0.1)).inspect(url).score, rules_score(url))

    def test_host_only_modes(self) -> None:
        self.assert_combined(self.URL, 0.6, 0, ml_host_only_mode="strict")
        self.assert_combined(self.URL, 0.6, MODERATE, ml_host_only_mode="normal")
        self.assert_combined(self.URL, 0.6, SOFT, ml_host_only_mode="soft")
        self.assert_combined(self.URL, 0.95, STRONG, ml_host_only_mode="strict")
        self.assertIn("ml", codes(engine(FakeModel(0.6), ml_host_only_mode="strict").inspect(self.URL + "?id=1")))
        self.assert_combined(self.URL + "tai-khoan", 0.6, MODERATE, ml_host_only_mode="soft")   # có path

    def test_host_only_strict_sub_only_cuts_subdomains(self) -> None:
        for url, cut in (("https://abc-shop.xyz/", False), ("https://www.abc-shop.xyz/", False),
                         ("https://login.abc-shop.xyz/", True)):
            self.assert_combined(url, 0.6, 0 if cut else MODERATE, ml_host_only_mode="strict_sub")

    def test_messaging_id_links_are_not_scored(self) -> None:
        for url in ("https://wa.me/84901234567", "https://discord.gg/abcxyz", "https://t.me/abc123"):
            self.assertNotIn("ml", codes(engine(FakeModel(0.99)).inspect(url)), url)

    def test_invalid_config_values_fall_back_to_default(self) -> None:
        cfg = validate_config({"ml_host_only_mode": "lung-tung", "ml_confirm_points": 999, "ml_enabled": "co"})
        self.assertEqual(cfg["ml_host_only_mode"], DEFAULTS["ml_host_only_mode"])
        self.assertEqual(cfg["ml_confirm_points"], 100)
        self.assertIs(cfg["ml_enabled"], True)

    def test_inverted_point_order_falls_back_to_default(self) -> None:
        """Xác suất cao hơn không bao giờ được ít điểm hơn (Codex: strong=10, moderate=80 đảo mức rủi ro)."""
        cfg = validate_config({"ml_points_strong": 10, "ml_points_moderate": 80})
        for key in ("ml_points_strong", "ml_points_moderate", "ml_points_host_only_soft"):
            self.assertEqual(cfg[key], DEFAULTS[key])  # type: ignore[literal-required]
        self.assertEqual(validate_config({"ml_points_strong": 50})["ml_points_strong"], 50)

    def test_points_come_from_config(self) -> None:
        self.assert_combined(self.URL, 0.95, 40, ml_points_strong=40)
        self.assert_combined(self.URL, 0.95, STRONG, ml_confirm_points=0)

    def test_trusted_domains_are_not_scored_but_platform_pages_are(self) -> None:
        model = FakeModel(0.99)
        self.assertEqual(engine(model).inspect("https://vnexpress.net/").level, "SAFE")
        self.assertEqual(model.calls, [])
        engine(model).inspect(CLEAN_SITE)
        self.assertEqual(model.calls, [CLEAN_SITE])

    def test_opaque_id_links_and_shorteners_are_not_scored(self) -> None:
        model = FakeModel(0.99)
        for url in ("https://zalo.me/g/abc123", "https://bit.ly/3xYz"):
            with self.subTest(url=url):
                self.assertNotIn("ml", codes(engine(model).inspect(url)))
        self.assertEqual(model.calls, [])

    def test_clean_platform_page_drops_free_hosting(self) -> None:
        url = "https://lophoc-toan-10a.blogspot.com/"
        base = engine(None, ml_enabled=False).inspect(url)
        self.assertIn("free_hosting", codes(base))
        clean = engine(FakeModel(0.1)).inspect(url)
        self.assertNotIn("free_hosting", codes(clean))
        self.assertLess(clean.score, base.score)
        self.assertIn("free_hosting", codes(engine(FakeModel(0.6)).inspect(url)))       # model nghi ngờ: giữ
        self.assertIn("free_hosting", codes(engine(FakeModel(None)).inspect(url)))      # không có model: giữ
        self.assertIn("free_hosting", codes(engine(FakeModel(0.1), ml_overrides_free_hosting=False).inspect(url)))

    def test_no_double_counting_when_both_tiers_suspect(self) -> None:
        url = "https://vcb-digibanks.top/xac-nhan"           # Tầng 2: 70 (mạo danh + .top + từ dụ dỗ)
        base = rules_score(url)
        self.assertGreaterEqual(base, 30)
        result = engine(FakeModel(0.95)).inspect(url)
        self.assertEqual(result.score, min(100, base + CAP))                 # chỉ phần bù xác nhận
        self.assertLess(result.score, min(100, base + STRONG))               # không cộng thẳng 45
        signal = ml_signal(result)
        assert signal is not None
        self.assertEqual((signal["points"], signal["raw"]), (result.score - base, STRONG))
        self.assertEqual(sum(int(s["points"]) for s in result.signals), result.score)

    def test_ml_reason_and_texts(self) -> None:
        from chotto import advisor, plain, viewmodel  # noqa: PLC0415
        result = engine(FakeModel(0.95)).inspect(PLAIN_URL)
        signal = ml_signal(result)
        assert signal is not None
        self.assertIn("Bộ phân tích AI cục bộ", signal["reason"])
        self.assertIn("(95%)", signal["reason"])
        for code in ("ml", "platform_abuse"):
            self.assertIn(code, advisor.TIPS)
            self.assertIn(code, advisor.TIPS_EN)
            self.assertIn(code, plain.DETAILS["vi"])
            self.assertIn(code, plain.DETAILS["en"])
            self.assertIn(code, viewmodel._REASONS_EN)
        english = viewmodel._REASONS_EN["ml"](signal, signal["reason"])
        self.assertIn("on-device AI", english)
        self.assertIn("95%", english)

    def test_parity_tools_keep_ml_off(self) -> None:
        self.assertFalse(zero_day_gap.make_engine(RULES).cfg["ml_enabled"])
        for name in ("tests/test_parity.py", "tools/gen_engine_vectors.py", "tools/gen_view_vectors.py"):
            self.assertIn("ml_enabled=False", (ROOT / name).read_text("utf-8"), name)


class TierBreakdownTest(unittest.TestCase):
    def test_popup_names_the_tiers_and_their_points(self) -> None:
        url = "https://vcb-digibanks.top/xac-nhan"
        self.assertEqual(tier_breakdown(engine(None, ml_enabled=False).inspect(url), "vi"),
                         "Phát hiện ở: Tầng 2 (dấu hiệu) +70")
        self.assertEqual(tier_breakdown(engine(FakeModel(0.95)).inspect(url), "vi"),
                         "Phát hiện ở: Tầng 2 (dấu hiệu) +70 · Tầng 2.5 (AI) +12")
        self.assertIn("Tier 2.5 (hosted-page rule)", tier_breakdown(engine(FakeModel(None)).inspect(PHISH_SITE), "en"))
        self.assertEqual(tier_breakdown(engine(None).inspect("https://vnexpress.net/"), "vi"), "")


class Tier3GateTest(unittest.TestCase):
    """Quy tắc 1: AI BẬT được Tầng 3 nhưng không TẮT được."""

    def fast(self, prob: float | None, url: str = PLAIN_URL, **cfg: object) -> tuple[Any, Tier3Job | None, Engine]:
        settings: dict[str, Any] = {"tier3_enabled": True, **cfg}
        eng = engine(FakeModel(prob), age=lambda h: AgeInfo(3650), **settings)
        result, job = eng.inspect_fast(url)
        return result, job, eng

    def test_rules_zero_and_ai_suspects_turns_tier3_on(self) -> None:
        self.assertEqual(rules_score(PLAIN_URL), 0)
        _, job, _ = self.fast(None)
        self.assertIsNone(job)                                     # chưa có AI: 0 < 10, Tầng 3 không chạy
        result, job, _ = self.fast(0.6)                            # AI vừa (30)
        self.assertGreaterEqual(result.score, 30)
        self.assertIsNotNone(job)

    def test_ai_above_tier3_high_still_runs_tier3_and_old_domain_clears(self) -> None:
        with forced_tier2(15):
            result, job, eng = self.fast(0.95, ml_points_strong=60)
        self.assertGreaterEqual(result.score, 60)                  # AI đẩy vượt 50
        self.assertEqual(result.level, "HIGH")
        assert job is not None                                     # nhưng t2 = 15 <= 50: Tầng 3 vẫn chạy
        self.assertEqual(job.score, result.score)
        final = eng.complete(job)
        self.assertEqual(final.domain_age_days, 3650)
        self.assertLess(final.score, result.score)                 # tên miền 10 năm: trừ điểm giải oan
        self.assertIn("age", codes(final))

    def test_rules_above_tier3_high_turns_tier3_off(self) -> None:
        for prob in (None, 0.1, 0.95):
            with self.subTest(prob=prob), forced_tier2(65):
                _, job, _ = self.fast(prob)
            self.assertIsNone(job)

    def test_tier3_switch_still_wins(self) -> None:
        _, job, _ = self.fast(0.95, tier3_enabled=False)
        self.assertIsNone(job)


class SettingsToggleTest(unittest.TestCase):
    def test_toggle_is_editable_and_guarded_by_pin(self) -> None:
        self.assertIn("ml_enabled", SETTINGS_KEYS)
        on = dict(DEFAULTS, guardian_enabled=True)
        self.assertTrue(guardian.needs_pin(on, dict(on, ml_enabled=False)))
        self.assertFalse(guardian.needs_pin(dict(on, ml_enabled=False), on))
        off = dict(DEFAULTS)
        self.assertFalse(guardian.needs_pin(off, dict(off, ml_enabled=False)))

    def test_ui_has_switch_and_texts(self) -> None:
        html = (ROOT / "chotto/web/app.html").read_text("utf-8")
        self.assertIn('data-key="ml_enabled"', html)
        i18n = (ROOT / "chotto/web/i18n.js").read_text("utf-8")
        self.assertEqual(i18n.count('"set.ml":'), 2)
        self.assertEqual(i18n.count('"tip.ml":'), 2)


_HAS_REAL = url_model.installed()


@unittest.skipUnless(_HAS_REAL, "chưa có model trong chotto/data/ml hoặc chưa cài extra 'ml' (numpy)")
class RealModelTest(unittest.TestCase):
    model: UrlModel

    @classmethod
    def setUpClass(cls) -> None:
        cls.model = UrlModel(url_model.model_dir())

    def test_model_loads_and_scores_in_range(self) -> None:
        self.assertTrue(self.model.available)
        prob = self.model.score(PHISH_SITE)
        assert prob is not None
        self.assertTrue(0.0 <= prob <= 1.0)
        self.assertIn("fpr_0.01", self.model.thresholds)

    def test_numpy_backend_matches_onnxruntime_vectors(self) -> None:
        data = json.loads((ROOT / "tests/data/ml_vectors.json").read_text("utf-8"))
        self.assertEqual(data["model_version"], self.model.meta.get("version"))
        cut = self.model.thresholds
        bucket = lambda p: (p >= cut["fpr_0.01"]) + (p >= cut["fpr_0.001"])  # noqa: E731
        worst = 0.0
        for row in data["vectors"][::5]:   # 1/5 bộ đáp án (~500 URL) cho nhanh; công cụ chuyển đổi đã so đủ
            p = self.model.score(row["url"])
            assert p is not None
            worst = max(worst, abs(p - row["p"]), abs(self.model._p_lgbm(row["url"]) - row["p_lgbm"]))
            self.assertEqual(bucket(p), bucket(row["p"]), row["url"])
        self.assertLess(worst, 1e-5)

    def test_tampered_model_file_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            for name in (META_FILE, MODEL_FILE):
                shutil.copy2(url_model.model_dir() / name, Path(folder, name))
            with Path(folder, MODEL_FILE).open("ab") as fh:
                fh.write(b"x")
            with self.assertLogs("chotto.ml.url_model", "WARNING"):
                self.assertIsNone(UrlModel(Path(folder)).score(PHISH_SITE))

    def test_broken_meta_values_fail_open(self) -> None:
        """Meta hỏng (sha256 vẫn khớp) không được làm engine ném lỗi: ra đúng điểm luật như khi tắt AI."""
        url = "https://vcb-digibanks.top/xac-nhan"
        rules_only = engine(None, ml_enabled=False).inspect(url).score
        for key, value in (("thresholds", []), ("thresholds", {"fpr_0.01": "x"}), ("char_maxlen", "bad"),
                           ("char_maxlen", 0)):
            with self.subTest(key=key, value=value), tempfile.TemporaryDirectory() as folder:
                for name in (META_FILE, MODEL_FILE):
                    shutil.copy2(url_model.model_dir() / name, Path(folder, name))
                meta = json.loads(Path(folder, META_FILE).read_text("utf-8"))
                meta[key] = value
                Path(folder, META_FILE).write_text(json.dumps(meta), "utf-8")
                with self.assertLogs("chotto.ml.url_model", "WARNING"):
                    self.assertEqual(engine(UrlModel(Path(folder))).inspect(url).score, rules_only)

    def test_preload_imports_numpy_and_warms_model(self) -> None:
        """preload (gọi ở luồng chính trước WebView2/Tk) nạp numpy, nạp model nền, không ném lỗi."""
        url_model.preload(True)
        self.assertIn("numpy", sys.modules)
        for thread in threading.enumerate():           # chờ luồng nạp nền xong
            if thread.name == "chotto-ml-preload":
                thread.join(30)
        self.assertTrue(url_model.default_model()._loaded)
        with mock.patch.object(url_model, "installed", return_value=False):
            url_model.preload(True)                    # bản cài không có model: im lặng

    def test_fake_support_page_is_flagged(self) -> None:
        self.assertNotEqual(engine(self.model).inspect(PHISH_SITE).level, "SAFE")

    def test_popular_sites_stay_safe(self) -> None:
        for url in ("https://www.garena.vn/", "https://vnexpress.net/", "https://zalo.me/g/abc123"):
            with self.subTest(url=url):
                self.assertEqual(engine(self.model).inspect(url).level, "SAFE")


if __name__ == "__main__":
    logging.disable(logging.NOTSET)
    unittest.main()
