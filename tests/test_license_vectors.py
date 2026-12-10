"""Pins the license token format shared by Launcher (Python) and the license
server (server/supabase/functions/_shared/token.ts, tested with the same file
by server/tests/token.test.ts). Ed25519 is deterministic, so both sides must
produce identical tokens."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

from Launcher.license_crypto import (
    _b64u_encode,
    _ed25519_public_from_seed,
    _b64u_decode,
    sign_token,
    verify_token,
)

VECTORS = Path(__file__).resolve().parent / "data" / "license_vectors.json"


class LicenseVectorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.data = json.loads(VECTORS.read_text("utf-8"))

    def test_public_key_matches_seed(self) -> None:
        seed = _b64u_decode(self.data["private_key_b64"])
        self.assertEqual(_b64u_encode(_ed25519_public_from_seed(seed)), self.data["public_key_b64"])

    def test_python_signs_identical_tokens(self) -> None:
        self.assertGreaterEqual(len(self.data["cases"]), 3)
        for case in self.data["cases"]:
            token = sign_token(
                user_id=case["uid"],
                tier=case["tier"],
                machine_id=case["mid"],
                expires_at=case["exp"],
                private_key_b64=self.data["private_key_b64"],
                issued_at=case["iat"],
            )
            self.assertEqual(token, case["token"])

    def test_vectors_verify_offline(self) -> None:
        case = self.data["cases"][0]
        pub = self.data["public_key_b64"]
        ok = verify_token(case["token"], pub, machine_id=case["mid"], now=case["iat"] + 60)
        self.assertTrue(ok.valid, ok.reason)
        self.assertEqual(ok.tier, case["tier"])
        self.assertEqual(ok.user_id, case["uid"])
        self.assertFalse(verify_token(case["token"], pub, machine_id="0" * 32, now=case["iat"]).valid)
        self.assertFalse(verify_token(case["token"], pub, machine_id=case["mid"], now=case["exp"]).valid)
        payload, sig = case["token"].split(".")
        self.assertFalse(verify_token(payload + "A." + sig, pub, machine_id=case["mid"], now=case["iat"]).valid)


if __name__ == "__main__":
    unittest.main()
