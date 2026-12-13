"""Unit tests for the standalone Chotto Launcher."""
from __future__ import annotations

import datetime
import os
import tempfile
import unittest
from pathlib import Path

from Launcher.license_crypto import (
    generate_keypair,
    get_machine_id,
    sign_token,
    verify_token,
)
from Launcher.profile import ProfileStore
from Launcher.registry import list_apps


class TestLicenseCrypto(unittest.TestCase):
    def test_sign_and_verify_valid_token(self) -> None:
        kp = generate_keypair()
        mid = get_machine_id()
        now = 1_700_000_000
        token = sign_token(
            user_id="u_1",
            tier="pro",
            machine_id=mid,
            expires_at=now + 3600,
            private_key_b64=kp.private_key_b64,
            issued_at=now,
        )
        state = verify_token(token, kp.public_key_b64, machine_id=mid, now=now + 10)
        self.assertTrue(state.valid)
        self.assertEqual(state.tier, "pro")
        self.assertEqual(state.user_id, "u_1")

    def test_tampered_payload_is_rejected(self) -> None:
        kp = generate_keypair()
        mid = get_machine_id()
        now = 1_700_000_000
        token = sign_token(
            user_id="u_1",
            tier="pro",
            machine_id=mid,
            expires_at=now + 3600,
            private_key_b64=kp.private_key_b64,
            issued_at=now,
        )
        payload_b64, sig_b64 = token.split(".")
        tampered = f"{payload_b64[:-2]}AA.{sig_b64}"
        state = verify_token(tampered, kp.public_key_b64, machine_id=mid, now=now + 10)
        self.assertFalse(state.valid)
        self.assertEqual(state.tier, "free")

    def test_machine_mismatch_is_rejected(self) -> None:
        kp = generate_keypair()
        now = 1_700_000_000
        token = sign_token(
            user_id="u_1",
            tier="ultra",
            machine_id="machine_a",
            expires_at=now + 3600,
            private_key_b64=kp.private_key_b64,
            issued_at=now,
        )
        state = verify_token(token, kp.public_key_b64, machine_id="machine_b", now=now + 10)
        self.assertFalse(state.valid)
        self.assertEqual(state.reason, "Machine ID mismatch")

    def test_expired_and_rollback_tokens_are_rejected(self) -> None:
        kp = generate_keypair()
        mid = get_machine_id()
        now = 1_700_000_000
        token = sign_token(
            user_id="u_1",
            tier="pro",
            machine_id=mid,
            expires_at=now + 60,
            private_key_b64=kp.private_key_b64,
            issued_at=now,
        )
        expired = verify_token(token, kp.public_key_b64, machine_id=mid, now=now + 120)
        self.assertFalse(expired.valid)
        self.assertEqual(expired.reason, "Token expired")

        rollback = verify_token(
            token,
            kp.public_key_b64,
            machine_id=mid,
            now=now + 10,
            last_seen_ts=now + 1000,
        )
        self.assertFalse(rollback.valid)
        self.assertEqual(rollback.reason, "System clock rollback detected")


class TestRegistry(unittest.TestCase):
    def test_app_catalog_detects_chotto_link(self) -> None:
        apps = list_apps()
        ids = {a["app_id"]: a for a in apps}
        self.assertIn("chotto-link", ids)
        self.assertIn(ids["chotto-link"]["status"], ("not_installed", "installed"))

    def test_store_product_id(self) -> None:
        from Launcher.registry import store_product_id

        self.assertEqual(store_product_id("https://apps.microsoft.com/detail/9NG5N5HX0JZK"), "9NG5N5HX0JZK")
        self.assertIsNone(store_product_id("https://apps.microsoft.com/"))

    def test_source_checkout_counts_only_in_dev_mode(self) -> None:
        from unittest import mock

        from Launcher import registry

        entry = registry.ECOSYSTEM_APPS[0]
        with mock.patch.object(registry, "_has_protocol_handler", return_value=False):
            with mock.patch.dict("os.environ", {"CHOTTO_LAUNCHER_DEV": ""}):
                self.assertEqual(registry.detect_status(entry), "not_installed")
            with mock.patch.dict("os.environ", {"CHOTTO_LAUNCHER_DEV": "1"}):
                self.assertEqual(registry.detect_status(entry), "dev")

    @unittest.skipUnless(os.name == "nt", "os.startfile is Windows only")
    def test_broken_link_handler_opens_the_store_page(self) -> None:
        from unittest import mock

        from Launcher import registry

        with mock.patch.object(registry, "_has_protocol_handler", return_value=True), \
                mock.patch("os.startfile", side_effect=[OSError("no app"), None]) as start:
            self.assertEqual(registry.launch_app("chotto-link"), {"ok": True, "launched": "store_app"})
        self.assertIn("9NG5N5HX0JZK", start.call_args.args[0])


class TestBridge(unittest.TestCase):
    def setUp(self) -> None:
        from unittest import mock

        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"CHOTTO_DATA_DIR": tmp.name, "CHOTTO_LAUNCHER_DATA_DIR": tmp.name})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_bootstrap_without_pro(self) -> None:
        from Launcher.main import LauncherAPI

        data = LauncherAPI().bootstrap()
        state = data["state"]
        self.assertRegex(state.pop("pc_code"), r"^([0-9A-F]{4}-){3}[0-9A-F]{4}$")
        self.assertEqual(state, {"tier": "free", "has_key": False, "key": None, "profile": None})
        self.assertIn("chotto-link", [app["app_id"] for app in data["apps"]])

    def test_key_unlocks_pro_for_every_app(self) -> None:
        from unittest import mock

        from chotto import license
        from Launcher.main import LauncherAPI
        from tools import make_pro_key

        pair = generate_keypair()
        until = datetime.date.today() + datetime.timedelta(days=30)
        key = make_pro_key.make_key(pair.private_key_b64, license.pc_code(), until)
        api = LauncherAPI()
        with mock.patch.object(license, "PRO_KEY_PUBLIC", pair.public_key_b64):
            self.assertEqual(api.activate_key("CHOTTO-sai")["error"], "bad_key")
            self.assertEqual(api.bootstrap()["state"]["tier"], "free")
            with mock.patch.object(license, "atomic_write_text", side_effect=OSError("full")):
                self.assertEqual(api.activate_key(key)["error"], "key_not_saved")
            res = api.activate_key(f" {key}\n")
            self.assertTrue(res["ok"])
            self.assertEqual(res["state"]["tier"], "pro")
            self.assertNotIn(key, repr(res))
            self.assertTrue(license.is_pro())          # what CHOTTO asks, from the same shared folder
            for use_pro in (False, True, False):
                state = api.set_plan(use_pro)["state"]
                self.assertEqual((state["tier"], state["has_key"]), ("pro" if use_pro else "free", True))
                self.assertEqual(license.is_pro(), use_pro)
            self.assertEqual(api.activate_key(key)["state"]["tier"], "pro")      # typing a key again means Pro
            with mock.patch.object(license, "atomic_write_text", side_effect=OSError("full")):
                self.assertEqual(api.set_plan(False)["error"], "plan_not_saved")
            with mock.patch.object(license, "remove_key", side_effect=OSError("busy")):
                self.assertEqual(api.remove_key()["error"], "key_not_removed")
            state = api.remove_key()["state"]
            self.assertEqual((state["tier"], state["has_key"]), ("free", False))
            self.assertEqual(api.set_plan(True)["error"], "no_key")

    def test_free_choice_can_be_taken_back_while_guardian_is_on(self) -> None:
        from unittest import mock

        from chotto import license
        from chotto.config import DEFAULTS
        from Launcher.main import LauncherAPI
        from tools import make_pro_key

        pair = generate_keypair()
        api = LauncherAPI()
        with mock.patch.object(license, "PRO_KEY_PUBLIC", pair.public_key_b64), \
                mock.patch.object(license, "load_config", return_value={**DEFAULTS, "guardian_enabled": True}):
            api.activate_key(make_pro_key.make_key(pair.private_key_b64, license.pc_code(),
                                                   datetime.date.today()))
            self.assertEqual(api.set_plan(False)["state"]["tier"], "free")      # so "Use Pro" stays clickable
            self.assertTrue(license.is_pro())                                   # CHOTTO itself keeps Pro on
            self.assertEqual(api.set_plan(True)["state"]["tier"], "pro")
            self.assertFalse(license.paused())

    def test_profile_needs_no_account(self) -> None:
        from Launcher.main import LauncherAPI

        api = LauncherAPI()
        self.assertEqual(api.save_profile("  ", "mascot")["error"], "bad_profile")
        self.assertEqual(api.save_profile(" An  Nhiên ", "mascot")["state"]["profile"],
                         {"nickname": "An Nhiên", "avatar": "mascot"})

    def test_profile_of_the_old_google_account_is_kept(self) -> None:
        (self.dir / "profile.json").write_text('{"u-123": {"nickname": "Khoa", "avatar": "security"}}', "utf-8")
        profiles = ProfileStore(self.dir)
        self.assertEqual(profiles.get(), {"nickname": "Khoa", "avatar": "security"})
        profiles.save("K", "mascot")
        self.assertNotIn("u-123", (self.dir / "profile.json").read_text("utf-8"))


if __name__ == "__main__":
    unittest.main()
