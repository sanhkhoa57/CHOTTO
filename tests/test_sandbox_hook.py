"""Kiểm thử chỗ nối Tầng 4 (sandbox) vào LinkHandler: chỉ nâng mức, lỗi thì giữ kết quả cũ."""
import logging
import sys
import unittest
from dataclasses import replace
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from test_main import DANGEROUS, SAFE, Harness  # noqa: E402

from chotto.caller import Caller  # noqa: E402
from chotto.config import DEFAULTS, validate_config  # noqa: E402
from chotto.engine import Engine, Result  # noqa: E402
from chotto.service import app  # noqa: E402
from chotto.service.handler import raise_only  # noqa: E402


def _to_high(engine: Engine, result: Result) -> Result:
    signal = {"code": "SB_PASSWORD_FORM", "points": 60, "reason": "Trang yêu cầu nhập mật khẩu", "brand": ""}
    return replace(result, score=min(100, result.score + 60), level="HIGH",
                   signals=[*result.signals, signal], reasons=[*result.reasons, signal["reason"]])


def _to_safe(engine: Engine, result: Result) -> Result:
    return replace(result, score=0, level="SAFE", reasons=[], signals=[])


def _boom(engine: Engine, result: Result) -> Result:
    raise RuntimeError("sandbox hỏng")


def _harness(check, **kwargs) -> Harness:  # type: ignore[no-untyped-def]
    harness = Harness(**kwargs)
    harness.calls = []  # type: ignore[attr-defined]

    def spy(engine: Engine, result: Result) -> Result:
        harness.calls.append(result.url)  # type: ignore[attr-defined]
        return check(engine, result)

    harness.handler.sandbox = spy
    return harness


class SandboxHookTests(unittest.TestCase):
    def setUp(self) -> None:
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def test_safe_link_raised_by_sandbox_is_not_auto_opened(self) -> None:
        harness = _harness(_to_high, proceed=False)
        self.assertEqual(harness.handler.handle(SAFE, Caller(True)), "cancel")
        self.assertEqual(harness.opened, [])
        self.assertEqual(harness.presented[0][0].level, "HIGH")
        self.assertIn("SB_PASSWORD_FORM", [s["code"] for s in harness.presented[0][0].signals])

    def test_sandbox_error_keeps_safe_link_opening(self) -> None:
        harness = _harness(_boom)
        self.assertEqual(harness.handler.handle(SAFE, Caller(True)), "auto_open")
        self.assertEqual(harness.opened, [SAFE])

    def test_sandbox_cannot_lower_a_warning(self) -> None:
        harness = _harness(_to_safe, proceed=False)
        self.assertEqual(harness.handler.handle(DANGEROUS, Caller(True)), "cancel")
        self.assertEqual(harness.opened, [])
        self.assertNotEqual(harness.presented[0][0].level, "SAFE")
        self.assertEqual(harness.had_pending, [True])

    def test_sandbox_error_in_background_keeps_warning(self) -> None:
        harness = _harness(_boom, proceed=False)
        self.assertEqual(harness.handler.handle(DANGEROUS, Caller(True)), "cancel")
        self.assertNotEqual(harness.presented[0][0].level, "SAFE")

    def test_forwarded_link_is_not_sandboxed(self) -> None:
        harness = _harness(_to_high)
        self.assertEqual(harness.handler.handle(DANGEROUS, Caller(False, "winword.exe")), "forwarded")
        self.assertEqual(harness.calls, [])  # type: ignore[attr-defined]

    def test_no_sandbox_keeps_old_behaviour(self) -> None:
        harness = Harness()
        self.assertEqual(harness.handler.handle(SAFE, Caller(True)), "auto_open")

    def test_raise_only_keeps_original_open_url(self) -> None:
        base = Result(url="u", final_url="u", host="h", score=10, level="SAFE", open_url="https://a/")
        up = replace(base, score=70, level="HIGH", open_url="https://evil/")
        self.assertEqual(raise_only(base, up).open_url, "https://a/")
        self.assertIs(raise_only(up, base), up)
        self.assertIs(raise_only(base, replace(base, score=5)), base)


class LoadSandboxTests(unittest.TestCase):
    def setUp(self) -> None:
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

    def test_disabled_in_config(self) -> None:
        cfg = validate_config(dict(DEFAULTS, sandbox_enabled=False))
        with mock.patch.object(app.importlib, "import_module") as imp:
            self.assertIsNone(app.load_sandbox(cfg))
            imp.assert_not_called()

    def test_missing_package_is_ignored(self) -> None:
        cfg = validate_config(dict(DEFAULTS))
        with mock.patch.object(app.importlib, "import_module", side_effect=ImportError("x")):
            self.assertIsNone(app.load_sandbox(cfg))

    def test_package_without_entry_point_is_ignored(self) -> None:
        cfg = validate_config(dict(DEFAULTS))
        with mock.patch.object(app.importlib, "import_module", return_value=object()):
            self.assertIsNone(app.load_sandbox(cfg))

    def test_entry_point_is_returned(self) -> None:
        cfg = validate_config(dict(DEFAULTS))
        fake = mock.Mock(apply_sandbox=_to_high)
        with mock.patch.object(app.importlib, "import_module", return_value=fake):
            self.assertIs(app.load_sandbox(cfg), _to_high)


if __name__ == "__main__":
    unittest.main()
