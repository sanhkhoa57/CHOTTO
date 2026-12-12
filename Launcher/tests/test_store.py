"""Buying Pro: the mock Store, what StoreBackend does with the Store's answers, and the page bridge."""
from __future__ import annotations

import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from chotto import license as reader
from Launcher import entitlement, store_iap
from Launcher.backend import REVOKE_AFTER_S, StoreBackend
from Launcher.profile import ProfileStore
from Launcher.store_iap import MicrosoftStore, MockStore, StoreError, open_store, owns_addon


class FakeStore:
    """The real Store's behaviour, scripted: ``owned`` is True, False or an error code."""

    source = "store"
    addon_id = "9PROADDON"

    def __init__(self, owned: bool | str = False) -> None:
        self.owned = owned
        self.purchase = "succeeded"
        self.price_error = False

    def check_pro_license(self) -> bool:
        if isinstance(self.owned, str):
            raise StoreError(self.owned)
        return self.owned

    def price(self) -> str:
        if self.price_error:
            raise StoreError("store_error")
        return "49.000 ₫"

    def purchase_pro(self, window: Any) -> None:
        if self.purchase != "succeeded":
            raise StoreError(self.purchase)
        self.owned = True


class Isolated(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        patcher = mock.patch.dict(os.environ, {"CHOTTO_DATA_DIR": tmp.name, "CHOTTO_LAUNCHER_DATA_DIR": tmp.name,
                                               store_iap.MOCK_ENV: ""})
        patcher.start()
        self.addCleanup(patcher.stop)


class OwnershipTests(unittest.TestCase):
    def test_matches_store_id_before_the_sku(self) -> None:
        self.assertTrue(owns_addon([("9OTHER/0010", True), ("9PRO/0010", True)], "9PRO"))
        self.assertFalse(owns_addon([("9PRO/0010", False)], "9PRO"))
        self.assertFalse(owns_addon([("9PROMAX/0010", True)], "9PRO"))
        self.assertFalse(owns_addon([("/0010", True)], ""))          # no Store ID yet: nobody owns it


class MicrosoftStoreTests(Isolated):
    def code(self, store: MicrosoftStore) -> str:
        with self.assertRaises(StoreError) as caught:
            store.check_pro_license()
        return caught.exception.code

    def test_refuses_without_addon_or_package(self) -> None:
        self.assertEqual(self.code(MicrosoftStore("")), "not_on_sale")
        with mock.patch.object(reader, "package_publisher_id", return_value=None):
            self.assertEqual(self.code(MicrosoftStore("9PRO")), "not_from_store")

    def test_any_winrt_failure_is_a_store_error(self) -> None:
        with mock.patch.object(reader, "package_publisher_id", return_value="x"), \
                mock.patch.object(MicrosoftStore, "_context", side_effect=RuntimeError("COM")), \
                self.assertLogs(store_iap.__name__, "WARNING"):
            self.assertEqual(self.code(MicrosoftStore("9PRO")), "store_error")

    def test_mock_needs_the_variable_and_a_test_build(self) -> None:
        self.assertIsInstance(open_store(), MicrosoftStore)
        with mock.patch.dict(os.environ, {store_iap.MOCK_ENV: "1"}):
            self.assertIsInstance(open_store(), MockStore)
            with mock.patch.object(reader, "mock_allowed", return_value=False):
                self.assertIsInstance(open_store(), MicrosoftStore)


@unittest.skipUnless(sys.platform == "win32", "the entitlement needs DPAPI")
class BackendTests(Isolated):
    def setUp(self) -> None:
        super().setUp()
        self.store = FakeStore()
        self.clock = 1_000_000
        self.backend = StoreBackend(self.store, self.dir, lambda: self.clock)

    def test_buying_unlocks_chotto_at_once(self) -> None:
        self.assertEqual(self.backend.sync()["state"],
                         {"tier": "free", "owned": False, "on_sale": True, "price": "49.000 ₫", "mock": False})
        res = self.backend.purchase(None)
        self.assertTrue(res["ok"])
        self.assertEqual(res["state"]["tier"], "pro")
        self.assertTrue(reader.is_pro())

    def test_owner_can_switch_between_free_and_pro(self) -> None:
        self.assertEqual(self.backend.set_plan(False)["error"], "not_owned")   # nothing bought yet
        self.backend.purchase(None)
        res = self.backend.set_plan(False)
        self.assertEqual((res["ok"], res["state"]["tier"], res["state"]["owned"]), (True, "free", True))
        self.assertFalse(reader.is_pro())
        self.assertTrue(reader.ml_locked() or not reader.SOLD)
        self.store.owned = True
        self.assertEqual(self.backend.sync()["state"]["tier"], "free")          # syncing does not undo the choice
        res = self.backend.set_plan(True)
        self.assertEqual((res["state"]["tier"], res["state"]["owned"]), ("pro", True))
        self.assertTrue(reader.is_pro())

    def test_purchase_errors_leave_free(self) -> None:
        for code in ("cancelled", "offline", "store_error", "not_on_sale"):
            self.store.purchase = code
            res = self.backend.purchase(None)
            self.assertEqual((res["ok"], res["error"], res["state"]["tier"]), (False, code, "free"))
        self.assertFalse(reader.is_pro())

    def test_owner_on_a_new_pc_gets_pro_back(self) -> None:
        self.store.owned = True
        self.assertEqual(self.backend.sync()["state"]["tier"], "pro")

    def test_existing_entitlement_is_not_rewritten(self) -> None:
        self.store.owned = True
        self.backend.sync()
        with mock.patch.object(entitlement, "grant") as grant:
            self.backend.sync()
            grant.assert_not_called()

    def test_store_errors_never_take_pro_away(self) -> None:
        self.backend.purchase(None)
        self.store.owned = "offline"
        for _ in range(3):
            self.clock += REVOKE_AFTER_S
            res = self.backend.sync()
            self.assertEqual((res["error"], res["state"]["tier"]), ("offline", "pro"))

    def test_revoked_only_after_three_days_of_not_owned(self) -> None:
        self.backend.purchase(None)
        self.store.owned = False
        self.backend.sync()
        self.clock += REVOKE_AFTER_S - 1
        self.assertEqual(self.backend.sync()["state"]["tier"], "pro")
        self.clock += 1
        self.assertEqual(self.backend.sync()["state"]["tier"], "free")
        self.assertFalse(reader.is_pro())
        self.assertFalse((self.dir / "not_owned_since.json").exists())

    def test_one_owned_answer_restarts_the_three_days(self) -> None:
        self.backend.purchase(None)
        for _ in range(4):
            self.store.owned = False
            self.backend.sync()
            self.clock += REVOKE_AFTER_S - 1
            self.store.owned = True
            self.backend.sync()
        self.assertTrue(reader.is_pro())

    def test_clock_going_back_restarts_the_three_days(self) -> None:
        self.backend.purchase(None)
        self.store.owned = False
        self.backend.sync()
        self.clock -= 10 * REVOKE_AFTER_S
        self.backend.sync()
        self.clock += REVOKE_AFTER_S
        self.assertEqual(self.backend.sync()["state"]["tier"], "free")

    def test_price_failure_is_not_an_error(self) -> None:
        self.store.price_error = True
        res = self.backend.sync()
        self.assertEqual((res["ok"], res["state"]["price"]), (True, ""))

    def test_unwritable_folder_is_reported(self) -> None:
        with mock.patch.object(entitlement, "grant", side_effect=PermissionError), \
                self.assertLogs("Launcher.backend", "WARNING"):
            self.assertEqual(self.backend.purchase(None)["error"], "grant_failed")

    def test_late_not_owned_answer_does_not_undo_a_purchase(self) -> None:
        self.backend = StoreBackend(MockStore(self.dir), self.dir)       # the mock revokes without waiting 3 days
        asked, answer = threading.Event(), threading.Event()

        def slow_check() -> bool:
            asked.set()
            answer.wait(5)
            return False

        with mock.patch.object(self.backend._store, "check_pro_license", slow_check):
            check = threading.Thread(target=self.backend.sync)
            check.start()
            asked.wait(5)
            buy = threading.Thread(target=self.backend.purchase, args=(None,))
            buy.start()
            answer.set()
            check.join(5)
            buy.join(5)
        self.assertTrue(reader.is_pro())

    def test_mock_buys_and_refunds_without_waiting(self) -> None:
        backend = StoreBackend(MockStore(self.dir), self.dir)
        self.assertEqual(backend.sync()["state"]["tier"], "free")
        self.assertEqual(backend.purchase(None)["state"]["tier"], "pro")
        self.assertEqual(backend.sync()["state"]["tier"], "pro")
        (self.dir / "mock_store.json").unlink()
        self.assertEqual(backend.sync()["state"]["tier"], "free")


class BridgeTests(Isolated):
    def test_bootstrap_does_not_ask_the_store(self) -> None:
        from Launcher.main import LauncherAPI

        api = LauncherAPI()
        with mock.patch.object(MicrosoftStore, "check_pro_license", side_effect=AssertionError):
            data = api.bootstrap()
        self.assertEqual(data["state"], {"tier": "free", "owned": False, "on_sale": bool(store_iap.PRO_ADDON_STORE_ID), "price": "",
                                         "mock": False, "profile": None})
        self.assertIn("chotto-link", [app["app_id"] for app in data["apps"]])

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
