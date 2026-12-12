"""Unit tests for the standalone Chotto Launcher."""
from __future__ import annotations

import os
import unittest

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


if __name__ == "__main__":
    unittest.main()
