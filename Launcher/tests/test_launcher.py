"""Unit tests for the standalone Chotto Launcher."""
from __future__ import annotations

import tempfile
import time
import unittest
from pathlib import Path

from Launcher.backend import LocalDevBackend, PLAN_DEVICE_LIMITS
from Launcher.license_crypto import (
    generate_keypair,
    get_machine_id,
    sign_token,
    verify_token,
)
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


class TestLocalDevBackend(unittest.TestCase):
    def test_login_upgrade_and_device_management(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            backend = LocalDevBackend(Path(tmp))
            res = backend.login("tester@chotto.app")
            self.assertTrue(res["ok"])
            self.assertEqual(res["state"]["tier"], "free")

            up = backend.set_plan("pro")
            self.assertTrue(up["ok"])
            self.assertEqual(up["state"]["tier"], "pro")
            self.assertTrue(up["state"]["token_valid"])
            self.assertTrue(up["state"]["is_current_device_registered"])

            mid = up["state"]["current_machine_id"]
            rem = backend.remove_device(mid)
            self.assertTrue(rem["ok"])
            self.assertFalse(rem["state"]["is_current_device_registered"])
            self.assertEqual(rem["state"]["last_token"], "")

            out = backend.logout()
            self.assertTrue(out["ok"])
            self.assertIsNone(out["state"]["user"])

    def test_single_device_limit_for_all_tiers(self) -> None:
        self.assertEqual(PLAN_DEVICE_LIMITS, {"free": 1, "pro": 1, "ultra": 1})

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


if __name__ == "__main__":
    unittest.main()
