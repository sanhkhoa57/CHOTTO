"""Cloud backend: Google sign-in (Supabase Auth, loopback + PKCE) and the license API.

The session (refresh token, license token) is stored encrypted with DPAPI in the
Launcher data folder. Tokens and codes are never logged.
"""
from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import platform
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, Callable, Final, Iterator

from chotto.config import file_lock
from chotto.platforms import dpapi

from .license_crypto import Tier, get_machine_id, launcher_data_dir, verify_token

# All three are public values (the publishable key is meant to ship inside apps).
SUPABASE_URL: Final = "https://yqynlcziavcmrqpsmxhn.supabase.co"
PUBLISHABLE_KEY: Final = "sb_publishable_GTJI3NmIQaGZ_GqLrK_Xng_dfDY6P88"
LICENSE_PUBLIC_KEY: Final = "_lgSAjZcRGET9ttrGF41KE9Mq7glBHK2I_eET9mKOhQ"

LOGIN_TIMEOUT_S: Final = 180.0
HTTP_TIMEOUT_S: Final = 20.0
#: How long an action waits for another Launcher process (the background renewal) to finish with the session.
SESSION_LOCK_TIMEOUT_S: Final = 120.0

#: (method, url, headers, body) -> (status, parsed JSON object). OSError = no network.
Transport = Callable[[str, str, dict[str, str], bytes | None], tuple[int, dict[str, Any]]]

_DONE_PAGE: Final = (
    "<!doctype html><meta charset='utf-8'><title>CHOTTO</title>"
    "<body style='font-family:Segoe UI,sans-serif;background:#000;color:#fff;text-align:center;padding:80px'>"
    "<h2>{title}</h2><p>{body}</p></body>"
)


class CloudError(Exception):
    """A failed request; ``code`` is shown to the UI (translated in app.js)."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def urllib_transport(method: str, url: str, headers: dict[str, str], body: bytes | None) -> tuple[int, dict[str, Any]]:
    request = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=HTTP_TIMEOUT_S) as response:
            status, raw = response.status, response.read(256 * 1024)
    except urllib.error.HTTPError as error:
        status, raw = error.code, error.read(256 * 1024)
    try:
        data = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        data = {}
    return status, data if isinstance(data, dict) else {}


def pkce_pair() -> tuple[str, str]:
    """(verifier, S256 challenge) of RFC 7636."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return verifier, base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def wait_for_code(
    open_url: Callable[[str], Any],
    build_url: Callable[[str], str],
    cancel: threading.Event,
    timeout: float = LOGIN_TIMEOUT_S,
) -> str:
    """Listen on a loopback port, open the browser, return the OAuth ``code``."""
    result: dict[str, str] = {}

    class Callback(BaseHTTPRequestHandler):
        timeout = 5  # a browser preconnect that never sends a request must not stall the loop (and Cancel)

        def do_GET(self) -> None:  # noqa: N802 - http.server naming
            parts = urllib.parse.urlsplit(self.path)
            query = urllib.parse.parse_qs(parts.query)
            code = query.get("code", [""])[0]
            failed = "error" in query
            if parts.path != "/callback" or not (code or failed):
                self.send_error(404)
                return
            if code:
                result["code"] = code
                title, text = "Đăng nhập xong", "Quay lại CHOTTO Launcher. You can close this tab."
            else:
                result["error"] = "login_cancelled"
                title, text = "Chưa đăng nhập", "Quay lại CHOTTO Launcher để thử lại. Sign-in was not completed."
            page = _DONE_PAGE.format(title=title, body=text).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, format: str, *args: Any) -> None:  # the URL holds the code
            return

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        server.timeout = 0.25
        open_url(build_url(f"http://127.0.0.1:{server.server_port}/callback"))
        deadline = time.monotonic() + timeout
        while not result:
            if cancel.is_set():
                raise CloudError("login_cancelled")
            if time.monotonic() > deadline:
                raise CloudError("login_timeout")
            server.handle_request()
    if "code" not in result:
        raise CloudError(result["error"])
    return result["code"]


def _epoch_ms(iso: Any) -> int:
    if not isinstance(iso, str):
        return 0
    try:
        return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).timestamp() * 1000)
    except ValueError:
        return 0


def _epoch(iso: Any) -> int:
    return _epoch_ms(iso) // 1000


class CloudBackend:
    """Same interface as ``LocalDevBackend``, backed by the real license server.

    ``get_state`` never touches the network; ``sync`` and the actions do.
    A machine that removed itself, or found another machine holding the account,
    is "detached": it does not bind again until the user asks.
    """

    def __init__(
        self,
        data_dir: Path | None = None,
        *,
        transport: Transport = urllib_transport,
        open_url: Callable[[str], Any] = webbrowser.open,
        public_key: str = LICENSE_PUBLIC_KEY,
        protect: Callable[[bytes], bytes] = dpapi.protect,
        unprotect: Callable[[bytes], bytes] = dpapi.unprotect,
        sleep: Callable[[float], Any] = time.sleep,
    ) -> None:
        self._sleep = sleep
        self._dir = data_dir or launcher_data_dir()
        self._dir.mkdir(parents=True, exist_ok=True)
        self._path = self._dir / "session.bin"
        self._lock_path = self._dir / "session.lock"
        self._transport = transport
        self._open_url = open_url
        self._public_key = public_key
        self._protect = protect
        self._unprotect = unprotect
        self._lock = threading.RLock()
        self._login_cancel = threading.Event()

    # --- storage ---------------------------------------------------------

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self._unprotect(self._path.read_bytes()).decode("utf-8"))
        except (OSError, ValueError):
            return {}
        return data if isinstance(data, dict) else {}

    def _save(self, session: dict[str, Any]) -> None:
        tmp = self._path.with_name(f"session.{os.getpid()}.{secrets.token_hex(4)}.tmp")
        tmp.write_bytes(self._protect(json.dumps(session).encode("utf-8")))
        tmp.replace(self._path)

    def _clear(self) -> None:
        self._path.unlink(missing_ok=True)

    @contextlib.contextmanager
    def _exclusive(self) -> Iterator[None]:
        """Session changes one at a time, across threads AND processes.

        The window and the background renewal (``--renew``) can run together; refresh tokens rotate, so two
        processes refreshing the same one at once could sign the user out. Raises ``TimeoutError``.
        """
        with self._lock, file_lock(self._lock_path, SESSION_LOCK_TIMEOUT_S):
            yield

    # --- HTTP ------------------------------------------------------------

    def _send(
        self, method: str, url: str, headers: dict[str, str], payload: dict[str, Any] | None
    ) -> tuple[int, dict[str, Any]]:
        body = None
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers = {**headers, "Content-Type": "application/json"}
        try:
            return self._transport(method, url, headers, body)
        except OSError as error:
            raise CloudError("offline") from error

    def _auth(self, grant: str, payload: dict[str, Any]) -> tuple[int, dict[str, Any]]:
        return self._send(
            "POST", f"{SUPABASE_URL}/auth/v1/token?grant_type={grant}", {"apikey": PUBLISHABLE_KEY}, payload
        )

    @staticmethod
    def _keep_tokens(session: dict[str, Any], data: dict[str, Any]) -> bool:
        access, refresh = data.get("access_token"), data.get("refresh_token")
        if not isinstance(access, str) or not isinstance(refresh, str):
            return False
        session["access_token"] = access
        session["refresh_token"] = refresh
        session["access_expires_at"] = int(time.time()) + int(data.get("expires_in") or 3600)
        return True

    def _refresh(self, session: dict[str, Any]) -> None:
        status, data = self._auth("refresh_token", {"refresh_token": session.get("refresh_token", "")})
        if status == 200 and self._keep_tokens(session, data):
            self._save(session)  # refresh tokens rotate: keep the new one at once
            return
        if status in (400, 401, 403):
            self._clear()
            raise CloudError("signed_out")
        raise CloudError("server_error")

    def _api(
        self, session: dict[str, Any], method: str, path: str, payload: dict[str, Any] | None = None
    ) -> tuple[int, dict[str, Any]]:
        if session.get("access_expires_at", 0) <= int(time.time()) + 60:
            self._refresh(session)
        for attempt in (1, 2):
            status, data = self._send(
                method,
                f"{SUPABASE_URL}/functions/v1/api{path}",
                {"Authorization": f"Bearer {session['access_token']}"},
                payload,
            )
            if status != 401:
                return status, data
            if attempt == 1:
                self._refresh(session)
        self._clear()
        raise CloudError("signed_out")

    def _session(self) -> dict[str, Any]:
        session = self._load()
        if not session.get("refresh_token"):
            raise CloudError("not_signed_in")
        return session

    # --- results ---------------------------------------------------------

    @staticmethod
    def _me(data: dict[str, Any]) -> dict[str, Any]:
        return {k: data.get(k) for k in ("tier", "expires_at", "device", "device_changes_left")}

    def _result(self, action: Callable[[], None]) -> dict[str, Any]:
        try:
            with self._exclusive():
                try:
                    action()
                except CloudError as error:
                    return {"ok": False, "error": error.code, "state": self.get_state()}
                return {"ok": True, "state": self.get_state()}
        except TimeoutError:
            return {"ok": False, "error": "busy", "state": self.get_state()}

    def get_state(self) -> dict[str, Any]:
        session = self._load()
        mid = get_machine_id()
        raw_me = session.get("me")
        me: dict[str, Any] = raw_me if isinstance(raw_me, dict) else {}
        token = session.get("token") or ""
        checked = verify_token(token, self._public_key, machine_id=mid) if token else None
        device = me.get("device") if isinstance(me.get("device"), dict) else None
        devices = []
        if device:
            devices.append({
                "machine_id": device.get("machine_id", ""),
                "name": device.get("device_name") or "Windows PC",
                "added_at": _epoch(device.get("bound_at")),
            })
        tier = me.get("tier")
        left = me.get("device_changes_left")
        return {
            "mode": "cloud",
            "user": session.get("user"),
            "tier": tier if tier in ("free", "pro", "ultra") else "free",
            "plan_expires_at": _epoch(me.get("expires_at")),
            "device_limit": 1,
            "current_machine_id": mid,
            "current_device_name": platform.node() or "Windows PC",
            "is_current_device_registered": bool(device and device.get("machine_id") == mid),
            "devices": devices,
            "last_token": token,
            "token_valid": bool(checked and checked.valid),
            # "tier" is the ACCOUNT's plan; this PC only has it while it holds a valid token.
            "license_active": bool(checked and checked.valid and checked.tier != "free"),
            "device_changes_left": left if isinstance(left, int) and not isinstance(left, bool) else None,
            "token_reason": checked.reason if checked else "not_issued",
            "public_key_b64": self._public_key,
        }

    # --- actions ---------------------------------------------------------

    def login(self, email: str = "") -> dict[str, Any]:
        """Google sign-in in the system browser. ``email`` is unused (dev backend only)."""
        self._login_cancel.set()  # a new click replaces a sign-in that is still waiting
        cancel = self._login_cancel = threading.Event()
        verifier, challenge = pkce_pair()

        def authorize_url(redirect: str) -> str:
            query = urllib.parse.urlencode({
                "provider": "google",
                "redirect_to": redirect,
                "code_challenge": challenge,
                "code_challenge_method": "s256",
                # Supabase forwards this to Google: always show the account chooser
                # instead of silently reusing the account signed in to the browser.
                "prompt": "select_account",
            })
            return f"{SUPABASE_URL}/auth/v1/authorize?{query}"

        try:
            code = wait_for_code(self._open_url, authorize_url, cancel)
        except CloudError as error:
            # A second click started a new sign-in: this one ends quietly (the UI shows no error for it).
            replaced = error.code == "login_cancelled" and cancel is not self._login_cancel
            return {"ok": False, "error": "login_replaced" if replaced else error.code, "state": self.get_state()}
        except OSError:
            return {"ok": False, "error": "login_failed", "state": self.get_state()}

        def finish() -> None:
            status, data = self._auth("pkce", {"auth_code": code, "code_verifier": verifier})
            session: dict[str, Any] = {}
            user = data.get("user")
            if status != 200 or not isinstance(user, dict) or not self._keep_tokens(session, data):
                raise CloudError("login_failed")
            session["user"] = {"email": user.get("email") or "?", "user_id": user.get("id", "")}
            self._save(session)
            self._sync_token(session)

        return self._result(finish)

    def logout(self) -> dict[str, Any]:
        self._login_cancel.set()
        try:
            with self._exclusive():
                return self._logout()
        except TimeoutError:
            return {"ok": False, "error": "busy", "state": self.get_state()}

    def _logout(self) -> dict[str, Any]:
        session = self._load()
        if session.get("access_token"):
            try:
                self._send(
                    "POST",
                    f"{SUPABASE_URL}/auth/v1/logout?scope=local",
                    {"apikey": PUBLISHABLE_KEY, "Authorization": f"Bearer {session['access_token']}"},
                    None,
                )
            except CloudError:
                pass  # offline: forgetting the session here is enough
        self._clear()
        return {"ok": True, "state": self.get_state()}

    def _sync_token(self, session: dict[str, Any]) -> None:
        mid = get_machine_id()
        status, data = self._api(
            session, "POST", "/sync-token", {"machine_id": mid, "device_name": platform.node()}
        )
        if status == 409 and data.get("error") == "device_conflict":
            # Another machine holds the account: drop this machine's token now.
            session.pop("token", None)
            session["detached"] = True
            session["me"] = {**(session.get("me") or {}), "tier": "free", "device": data.get("device")}
            self._save(session)
            raise CloudError("device_conflict")
        token = data.get("token")
        if status != 200 or not isinstance(token, str):
            raise CloudError("server_error")
        if not verify_token(token, self._public_key, machine_id=mid).valid:
            raise CloudError("bad_token")  # wrong key or a badly set computer clock
        session["token"] = token
        session["detached"] = False
        session["me"] = self._me(data)
        self._save(session)

    def sync(self) -> dict[str, Any]:
        """Background renewal: new token, or only the account state when detached."""

        def action() -> None:
            session = self._session()
            if not session.get("detached"):
                self._sync_token(session)
                return
            status, data = self._api(session, "GET", "/me")
            if status != 200:
                raise CloudError("server_error")
            session["me"] = self._me(data)
            self._save(session)

        return self._result(action)

    def set_plan(self, tier: Tier) -> dict[str, Any]:
        def action() -> None:
            session = self._session()
            status, data = self._api(session, "POST", "/set-plan", {"tier": tier})
            if status != 200:
                raise CloudError(str(data.get("error") or "server_error"))
            session["me"] = self._me(data)
            self._save(session)
            if session.get("detached"):
                return  # another PC holds the account: changing the plan must not take it back
            # CHOTTO breaks a same-second tie between two tokens in favour of the LOWER tier, so the token for
            # the new plan must carry a later second (server clock) than every token issued before the change.
            changed = _epoch_ms(data.get("server_time"))
            if changed:
                self._sleep(min(1.1, (1000 - changed % 1000) / 1000 + 0.05))
            self._sync_token(session)

        return self._result(action)

    def register_current_device(self, name: str | None = None) -> dict[str, Any]:
        return self._result(lambda: self._sync_token(self._session()))

    def issue_token(self) -> dict[str, Any]:
        return self._result(lambda: self._sync_token(self._session()))

    def remove_device(self, machine_id: str) -> dict[str, Any]:
        def action() -> None:
            session = self._session()
            status, data = self._api(session, "POST", "/remove-device", {"machine_id": machine_id})
            if status != 200:
                raise CloudError(str(data.get("error") or "server_error"))
            session["me"] = self._me(data)
            if machine_id == get_machine_id():
                session.pop("token", None)
                session["detached"] = True
                self._save(session)
            else:
                self._save(session)
                self._sync_token(session)  # take the free slot before the old machine does

        return self._result(action)
