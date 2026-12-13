"""Gói bản quyền trong CHOTTO (``chotto/license.py``): kiểm vé ngoại tuyến, chotto-link://, khóa Tầng 2.5 ở gói Free."""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ.setdefault("CHOTTO_DATA_DIR", tempfile.mkdtemp(prefix="chotto-test-"))

from chotto import identity, license  # noqa: E402
from chotto.config import DEFAULTS, data_dir  # noqa: E402
from Launcher.license_crypto import generate_keypair, get_machine_id, sign_token  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "data" / "license_vectors.json").read_text("utf-8"))
KEYS = generate_keypair()
MID = license.machine_id()


def token(tier: str = "pro", iat: int | None = None, ttl: int = 7 * 86400, mid: str = MID) -> str:
    now = int(time.time()) if iat is None else iat
    return sign_token(user_id="u1", tier=tier, machine_id=mid, expires_at=now + ttl,  # type: ignore[arg-type]
                      private_key_b64=KEYS.private_key_b64, issued_at=now)


class VerifyTests(unittest.TestCase):
    def test_server_vectors_verify(self) -> None:
        for case in VECTORS["cases"]:
            ok = license.verify(case["token"], mid=case["mid"], now=case["iat"], public_key=VECTORS["public_key_b64"])
            self.assertTrue(ok.valid, ok.reason)
            self.assertEqual(ok.tier, case["tier"])

    def test_rejections(self) -> None:
        case = VECTORS["cases"][0]
        pub, tok, mid, iat, exp = VECTORS["public_key_b64"], case["token"], case["mid"], case["iat"], case["exp"]
        payload, sig = tok.split(".")
        self.assertEqual(license.verify(tok, mid="0" * 32, now=iat, public_key=pub).reason, "machine")
        self.assertEqual(license.verify(tok, mid=mid, now=exp, public_key=pub).reason, "expired")
        self.assertEqual(license.verify(payload + "A." + sig, mid=mid, now=iat, public_key=pub).reason, "signature")
        self.assertEqual(license.verify(tok, mid=mid, now=iat, public_key=KEYS.public_key_b64).reason, "signature")
        self.assertEqual(license.verify(tok, mid=mid, now=iat - 3600, public_key=pub).reason, "clock")
        self.assertEqual(license.verify(tok, mid=mid, now=iat + 10, last_seen=iat + 7200, public_key=pub).reason, "clock")
        for junk in ("", "abc", "a.b.c", "x" * 5000, "é.é"):
            self.assertFalse(license.verify(junk, mid=mid, now=iat, public_key=pub).valid, junk)

    def test_same_machine_id_as_launcher(self) -> None:
        self.assertEqual(license.machine_id(), get_machine_id())


class StoreTests(unittest.TestCase):
    def setUp(self) -> None:
        patcher = mock.patch.object(license, "PUBLIC_KEY", KEYS.public_key_b64)
        patcher.start()
        self.addCleanup(patcher.stop)
        (data_dir() / "license.json").unlink(missing_ok=True)
        self.addCleanup(lambda: (data_dir() / "license.json").unlink(missing_ok=True))

    def test_no_file_is_free(self) -> None:
        self.assertFalse(license.is_pro())
        self.assertEqual(license.status().reason, "none")

    def test_sync_then_deactivate(self) -> None:
        self.assertEqual(license.handle_link(f"chotto-link://sync?token={token('pro')}"), (0, False))
        self.assertTrue(license.is_pro())
        self.assertEqual(license.handle_link(f"chotto-link://deactivate?mid={MID}"), (0, False))
        self.assertFalse(license.is_pro())

    def test_deactivate_needs_machine_id(self) -> None:
        license.store(token("pro"))
        for url in ("chotto-link://deactivate", "chotto-link://deactivate?mid=" + "0" * 32):
            self.assertEqual(license.handle_link(url), (1, False))      # trang web không biết mã máy
        self.assertTrue(license.is_pro())

    def test_same_second_tie_keeps_lower_tier(self) -> None:
        now = int(time.time())
        pro, free = token("pro", iat=now), token("free", iat=now)
        self.assertTrue(license.store(pro).valid)
        self.assertTrue(license.store(free).valid)                  # hạ gói cùng giây: nhận
        self.assertEqual(license.store(pro).reason, "stale")         # gửi lại vé Pro cùng giây: không lách được
        self.assertFalse(license.is_pro())

    def test_hand_edited_old_token_is_stale(self) -> None:
        now = int(time.time())
        license.store(token("free", iat=now))
        path = data_dir() / "license.json"
        data = json.loads(path.read_text("utf-8"))
        data["token"] = token("pro", iat=now - 60)
        path.write_text(json.dumps(data), "utf-8")
        self.assertEqual(license.status().reason, "stale")

    def test_last_seen_does_not_restore_replaced_token(self) -> None:
        now = int(time.time())
        pro = token("pro", iat=now)
        license.store(pro)
        license.store(token("free", iat=now + 1), now=now + 1)       # tiến trình khác vừa hạ gói
        license._touch_last_seen(pro, now + 7200)                  # lượt ghi last_seen cũ tới muộn
        self.assertFalse(license.is_pro(now + 2))
        self.assertEqual(json.loads((data_dir() / "license.json").read_text("utf-8"))["token"].split(".")[0],
                         token("free", iat=now + 1).split(".")[0])

    def test_deactivate_blocks_just_dropped_token(self) -> None:
        recent = token("pro", iat=int(time.time()) - 30)            # còn trong khoảng 5 phút lệch đồng hồ
        license.store(recent)
        license.deactivate()
        self.assertEqual(license.store(recent).reason, "stale")

    def test_free_token_is_not_pro(self) -> None:
        self.assertTrue(license.store(token("free")).valid)
        self.assertFalse(license.is_pro())

    def test_bad_token_keeps_old_one(self) -> None:
        license.store(token("pro"))
        self.assertEqual(license.handle_link("chotto-link://sync?token=forged.token"), (1, False))
        self.assertEqual(license.handle_link(f"chotto-link://sync?token={token('pro', mid='0' * 32)}"), (1, False))
        self.assertTrue(license.is_pro())

    def test_older_token_cannot_replace_newer(self) -> None:
        now = int(time.time())
        old_pro = token("pro", iat=now - 3600)
        self.assertTrue(license.store(token("free", iat=now)).valid)
        self.assertEqual(license.store(old_pro).reason, "stale")
        self.assertFalse(license.is_pro())

    def test_old_pro_token_refused_after_deactivate(self) -> None:
        old_pro = token("pro", iat=int(time.time()) - 3600)
        license.store(old_pro)
        license.deactivate()
        self.assertEqual(license.store(old_pro).reason, "stale")
        self.assertTrue(license.store(token("pro")).valid)        # đăng nhập lại ngay: vé mới vẫn nhận

    def test_expiry_and_clock_rollback_without_file_change(self) -> None:
        now = int(time.time())
        license.store(token("pro", iat=now, ttl=100))
        self.assertTrue(license.is_pro(now + 50))
        self.assertFalse(license.is_pro(now + 100))
        self.assertFalse(license.is_pro(now - 3600))

    def test_corrupt_file_is_free(self) -> None:
        (data_dir() / "license.json").write_text("{not json", "utf-8")
        self.assertFalse(license.is_pro())

    @mock.patch.object(license, "SOLD", True)
    def test_gate_turns_tier25_off_only_on_free(self) -> None:
        cfg: dict[str, Any] = dict(DEFAULTS)
        self.assertFalse(license.gate(cfg)["ml_enabled"])
        self.assertTrue(cfg["ml_enabled"])                       # không sửa cấu hình gốc
        license.store(token("pro"))
        self.assertTrue(license.gate(cfg)["ml_enabled"])
        license.store(token("free"))
        self.assertFalse(license.gate(cfg)["ml_enabled"])
        self.assertFalse(license.state_for_ui()["pro"])

    def test_nothing_is_locked_where_pro_is_not_sold(self) -> None:
        with mock.patch.object(license, "SOLD", False):              # macOS, Linux
            self.assertTrue(license.gate(dict(DEFAULTS))["ml_enabled"])
            state = license.state_for_ui()
        self.assertEqual((state["pro"], state["sold"], state["ml_locked"], state["mascot_locked"]), (False, False, False, False))

    def test_custom_character_needs_pro(self) -> None:
        from chotto.webhost import AppApi

        host = mock.Mock()
        api = AppApi(host)
        with mock.patch.object(license, "SOLD", True), mock.patch.object(license, "is_pro", return_value=False):
            self.assertTrue(license.custom_mascot_locked())
            self.assertFalse(api.save({"mascot_custom": True})["ok"])
            self.assertEqual(api.mascot_custom_pick(0), {"ok": False, "error": "pro_only"})
            host.ask_open_path.assert_not_called()
        with mock.patch.object(license, "SOLD", True), mock.patch.object(license, "is_pro", return_value=True):
            self.assertFalse(license.custom_mascot_locked())


class LinkTests(unittest.TestCase):
    def test_parse(self) -> None:
        self.assertEqual(license.parse_link("chotto-link://sync/?token=a.b"), ("sync", {"token": "a.b"}))
        self.assertEqual(license.parse_link("CHOTTO-LINK://Open"), ("open", {}))
        self.assertEqual(license.parse_link("https://sync?token=x"), ("", {}))
        self.assertEqual(license.handle_link("chotto-link://open"), (0, True))
        self.assertEqual(license.handle_link("chotto-link://wipe")[0], 2)

    def test_main_routes_before_http(self) -> None:
        import main

        with mock.patch("main.launch") as launch:
            self.assertEqual(main._run_command(f"chotto-link://deactivate?mid={MID}", None, False, False), 0)
            launch.assert_not_called()
        self.assertNotIn(identity.LINK_SCHEME, __import__("chotto.core.url", fromlist=["x"]).SUPPORTED_SCHEMES)

    def test_installers_register_the_scheme(self) -> None:
        win = ROOT / "platforms" / "PC" / "windows"
        self.assertIn(r'Subkey: "Software\Classes\chotto-link\shell\open\command"', (win / "chotto.iss").read_text("utf-8-sig"))
        self.assertIn('Protocol Name="chotto-link"', (win / "msix" / "AppxManifest.template.xml").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
