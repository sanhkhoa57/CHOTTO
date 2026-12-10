"""CloudBackend against a fake license server, and the loopback sign-in."""
from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from Launcher import cloud
from Launcher.license_crypto import generate_keypair, get_machine_id, sign_token

OTHER = "f" * 32


class FakeServer:
    def __init__(self) -> None:
        self.keys = generate_keypair()
        self.bound: str | None = None
        self.pro = False
        self.offline = False
        self.calls: list[str] = []

    def me(self) -> dict[str, Any]:
        device = {"machine_id": self.bound, "device_name": "PC", "bound_at": None} if self.bound else None
        return {"tier": "pro" if self.pro else "free", "expires_at": None, "device": device,
                "device_changes_left": 2, "server_time": "2026-12-11T00:00:00.400Z"}

    def __call__(self, method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, Any]]:
        if self.offline:
            raise OSError("no network")
        path = urllib.parse.urlsplit(url).path.rsplit("/", 1)[-1]
        self.calls.append(path)
        data = json.loads(body) if body else {}
        if path == "token":
            return 200, {"access_token": "a", "refresh_token": "r", "expires_in": 3600,
                         "user": {"id": "u1", "email": "me@example.com"}}
        if path == "set-plan":
            self.pro = data["tier"] == "pro"
        if path == "remove-device":
            self.bound = None
        if path == "sync-token":
            if self.bound not in (None, data["machine_id"]):
                return 409, {"error": "device_conflict", "device": self.me()["device"]}
            self.bound = data["machine_id"]
            token = sign_token(user_id="u1", tier="pro" if self.pro else "free", machine_id=self.bound,
                               expires_at=int(time.time()) + 60, private_key_b64=self.keys.private_key_b64)
            return 200, {**self.me(), "token": token}
        return 200, self.me()


def browser(url: str) -> None:
    """Plays Google + Supabase: send the code back to the loopback port."""
    redirect = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["redirect_to"][0]
    threading.Thread(target=lambda: urllib.request.urlopen(redirect + "?code=abc", timeout=5).read()).start()


class CloudBackendTest(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.server = FakeServer()
        self.slept: list[float] = []
        self.backend = cloud.CloudBackend(
            self.dir, transport=self.server, open_url=browser, public_key=self.server.keys.public_key_b64,
            protect=lambda b: b[::-1], unprotect=lambda b: b[::-1], sleep=self.slept.append)

    def test_login_switch_plan_and_logout(self) -> None:
        res = self.backend.login()
        self.assertTrue(res["ok"], res)
        self.assertEqual(res["state"]["user"]["email"], "me@example.com")
        self.assertTrue(res["state"]["is_current_device_registered"])
        res = self.backend.set_plan("pro")
        self.assertEqual((res["state"]["tier"], res["state"]["token_valid"]), ("pro", True))
        self.assertIsNone(self.backend.logout()["state"]["user"])
        self.assertFalse((self.dir / "session.bin").exists())

    def test_conflict_drops_the_token_and_does_not_rebind_by_itself(self) -> None:
        self.backend.login()
        self.server.bound = OTHER
        res = self.backend.sync()
        self.assertEqual(res["error"], "device_conflict")
        self.assertEqual((res["state"]["last_token"], res["state"]["tier"]), ("", "free"))
        self.server.bound = None
        self.backend.sync()
        self.assertIsNone(self.server.bound)
        self.assertTrue(self.backend.issue_token()["ok"])
        self.assertEqual(self.server.bound, get_machine_id())

    def test_removing_the_other_machine_takes_the_slot(self) -> None:
        self.server.bound = OTHER
        self.assertEqual(self.backend.login()["error"], "device_conflict")
        self.assertTrue(self.backend.remove_device(OTHER)["ok"])
        self.assertEqual(self.server.bound, get_machine_id())

    def test_removing_this_machine_stays_removed(self) -> None:
        self.backend.login()
        self.backend.remove_device(get_machine_id())
        self.backend.sync()
        self.assertIsNone(self.server.bound)

    def test_offline_keeps_the_token(self) -> None:
        self.backend.login()
        self.server.offline = True
        res = self.backend.sync()
        self.assertEqual(res["error"], "offline")
        self.assertTrue(res["state"]["token_valid"])

    def test_token_from_another_key_is_refused(self) -> None:
        self.server.keys = generate_keypair()
        res = self.backend.login()
        self.assertEqual(res["error"], "bad_token")
        self.assertEqual(res["state"]["last_token"], "")

    def test_plan_change_waits_for_a_new_server_second(self) -> None:
        self.backend.login()
        self.backend.set_plan("pro")
        self.assertEqual(len(self.slept), 1)
        self.assertAlmostEqual(self.slept[0], 0.65, places=2)     # 0.400 s -> next second (+0.05)

    def test_plan_change_while_detached_does_not_rebind(self) -> None:
        self.backend.login()
        self.server.bound = OTHER
        self.backend.sync()                                         # device_conflict: detached
        self.server.bound = None
        res = self.backend.set_plan("pro")
        self.assertTrue(res["ok"], res)
        self.assertIsNone(self.server.bound)
        self.assertEqual((res["state"]["tier"], res["state"]["license_active"]), ("pro", False))
        self.assertEqual(res["state"]["device_changes_left"], 2)

    def test_garbage_token_is_invalid_not_a_crash(self) -> None:
        from Launcher.license_crypto import verify_token

        for junk in ("é.AA", "a.b.c", "", "x" * 5000, "e30.AA"):
            self.assertFalse(verify_token(junk, self.server.keys.public_key_b64, machine_id="0" * 32).valid, junk)

    def test_token_issued_in_the_future_is_invalid(self) -> None:
        from Launcher.license_crypto import verify_token

        now = int(time.time())
        tok = sign_token(user_id="u1", tier="pro", machine_id="0" * 32, expires_at=now + 7200,
                         private_key_b64=self.server.keys.private_key_b64, issued_at=now + 3600)
        self.assertFalse(verify_token(tok, self.server.keys.public_key_b64, machine_id="0" * 32, now=now).valid)

    def test_sign_in_times_out_without_a_callback(self) -> None:
        with self.assertRaises(cloud.CloudError) as caught:
            cloud.wait_for_code(lambda _url: None, lambda redirect: redirect, threading.Event(), timeout=0.1)
        self.assertEqual(caught.exception.code, "login_timeout")


if __name__ == "__main__":
    unittest.main()
