"""Chotto Pro on this PC: asks the Store who owns it and keeps the entitlement file the other Chotto apps read."""
from __future__ import annotations

import json
import logging
import threading
import time
from pathlib import Path
from typing import Any, Callable, Final

from chotto import license as reader

from . import entitlement
from .license_crypto import launcher_data_dir
from .store_iap import Store, StoreError, open_store

_LOG = logging.getLogger(__name__)

#: The Store sometimes reports nothing owned for a paying customer. Pro is only taken away after it has said so for
#: this long without once saying the opposite.
REVOKE_AFTER_S: Final = 3 * 24 * 60 * 60


class StoreBackend:
    """Every answer is ``{"ok", "state"[, "error"]}``; ``error`` is a code translated in app.js."""

    def __init__(self, store: Store | None = None, data_dir: Path | None = None,
                 now: Callable[[], float] = time.time) -> None:
        self._store = store or open_store()
        self._now = now
        self._unowned_path = (data_dir or launcher_data_dir()) / "not_owned_since.json"
        self._price = ""
        self._lock = threading.Lock()  # a slow "not owned" answer must not undo a purchase that just went through

    def get_state(self) -> dict[str, Any]:
        """What this PC has right now, without asking the Store."""
        bought = reader.entitlement()
        return {
            "tier": bought.tier,        # the plan in use: "free" while owned-but-paused too
            "owned": bought.valid,      # bought Pro, whichever plan is in use
            "on_sale": bool(self._store.addon_id),
            "price": self._price,
            "mock": self._store.source == "mock",
        }

    def sync(self) -> dict[str, Any]:
        """Bring the entitlement in line with the Store. Any Store error leaves it as it is."""
        error = ""
        try:
            with self._lock:
                if self._store.check_pro_license():
                    self._grant()
                else:
                    self._not_owned()
            self._load_price()
        except StoreError as failure:
            error = failure.code
        except OSError:
            _LOG.warning("cannot update the Pro entitlement", exc_info=True)
            error = "grant_failed"
        return self._answer(error)

    def purchase(self, window: Any) -> dict[str, Any]:
        """Show the Store's purchase dialog; Pro is unlocked when this returns ``ok``."""
        try:
            self._store.purchase_pro(window)
            with self._lock:
                self._grant()
        except StoreError as failure:
            return self._answer(failure.code)
        except OSError:
            _LOG.warning("bought, but cannot write the Pro entitlement", exc_info=True)
            return self._answer("grant_failed")
        return self._answer()

    def set_plan(self, use_pro: bool) -> dict[str, Any]:
        """Owners only: run Pro or the Free plan on this PC. Nothing is bought or refunded."""
        try:
            with self._lock:
                if not reader.entitlement().valid:
                    return self._answer("not_owned")
                entitlement.grant(self._store.source, self._store.addon_id, paused=not use_pro)
        except OSError:
            _LOG.warning("cannot switch the plan", exc_info=True)
            return self._answer("grant_failed")
        return self._answer()

    def _load_price(self) -> None:
        if self._price or reader.entitlement().valid:
            return
        try:
            self._price = self._store.price()
        except StoreError:
            pass  # the page shows "one-time purchase" instead; the purchase dialog has the price anyway

    def _answer(self, error: str = "") -> dict[str, Any]:
        answer: dict[str, Any] = {"ok": not error, "state": self.get_state()}
        if error:
            answer["error"] = error
        return answer

    def _grant(self) -> None:
        self._unowned_path.unlink(missing_ok=True)
        if not reader.entitlement().valid:
            entitlement.grant(self._store.source, self._store.addon_id)

    def _not_owned(self) -> None:
        if not reader.entitlement().valid:
            self._unowned_path.unlink(missing_ok=True)
            return
        now = int(self._now())
        since = self._unowned_since()
        wait = 0 if self._store.source == "mock" else REVOKE_AFTER_S
        if since is None or since > now:  # first time, or the clock went back
            since = now
            self._unowned_path.write_text(json.dumps({"since": now}), "utf-8")
        if now - since >= wait:
            entitlement.revoke()
            self._unowned_path.unlink(missing_ok=True)

    def _unowned_since(self) -> int | None:
        try:
            data = json.loads(self._unowned_path.read_text("utf-8"))
        except (OSError, ValueError):
            return None
        since = data.get("since") if isinstance(data, dict) else None
        return since if isinstance(since, int) else None
