"""Vòng đời giao diện: chế độ một tiến trình (dự phòng) và agent thường trú.

- ``run_once``: xử lý một link rồi thoát, hoặc mở cửa sổ cài đặt (như bản 1.0). Dùng khi agent chưa
  chạy hoặc bị tắt trong cấu hình.
- ``run_resident``: agent thường trú. Giữ engine trong RAM, nhận link qua IPC (Windows) hoặc Apple Event
  (macOS), hiển thị lần lượt từng màn hình đệm, tự nạp lại cấu hình khi file thay đổi và tự cập nhật
  danh sách đen mỗi ngày trên luồng nền.
"""
from __future__ import annotations

import collections
import logging
import os
import sys
import threading
import time
from pathlib import Path
from collections.abc import Callable
from concurrent.futures import Future
from typing import TYPE_CHECKING, Any, Final

from .. import guardian, license, logdb, platforms
from ..config import SETTINGS_KEYS, Config, config_stamp, load_config, load_rules, config_lock, update_config
from ..messages import msg
from ..platforms import Caller, detect_caller
from ..platforms import window as osw
from ..engine import Engine, Result
from ..tier1 import BlacklistError, last_update_success, update_due, update_from_sources
from . import agent as agent_mod
from . import ipc
from . import webui as webui_mod
from .handler import LinkHandler, SecondsFor, forwards_unchecked
from .webui import WebUI, WebUIError

if TYPE_CHECKING:
    import tkinter as tk

    from ..mascot import MascotRunner
    from ..ui import SettingsActions

__all__ = ["AutoUpdater", "build_handler", "run_once", "run_resident"]

_LOG = logging.getLogger("chotto")

_MAC_EVENT_WAIT_MS: Final[int] = 2500
_POLL_MS: Final[int] = 50
_MAX_OVERFLOW: Final[int] = 20            # macOS: số link Apple Event giữ lại khi agent đang tắt
_AUTO_UPDATE_FIRST_MS: Final[int] = 2 * 60 * 1000       # để máy khởi động xong rồi mới tải
_AUTO_UPDATE_EVERY_MS: Final[int] = 15 * 60 * 1000
_AUTO_UPDATE_FIRST_RUN_EVERY_MS: Final[int] = 5 * 60 * 1000   # chưa có lần cập nhật thành công nào: hỏi lại dày hơn (khớp tier1._FIRST_RETRY_S)
_AUTO_UPDATE_FIRST_RUN_MS: Final[int] = 10 * 1000          # chưa có danh sách đen nào (cài mới): tải ngay, đừng để 2 phút đầu không có Tầng 1


def _record_desktop(cfg: Config) -> Callable[[Result, str, int], bool]:
    """Hàm ghi nhật ký cho Desktop theo cấu hình lưu giữ."""
    def record(result: Result, decision: str, dwell_ms: int) -> bool:
        return logdb.record(result, decision, dwell_ms, "desktop", cfg["log_retention_days"])

    return record


def save_settings(values: dict[str, Any], pin_verified: bool = False) -> bool:
    """Lưu các khóa của cửa sổ cài đặt lên cấu hình mới nhất trên đĩa (không ghi đè trình duyệt đã lưu).

    Đọc, kiểm chốt Guardian và ghi trong cùng một khóa (``update_config``): chốt xét trên chính bản cấu hình sắp ghi,
    không tin bản người gọi đã xem (cửa sổ khác có thể vừa bật Guardian Mode).

    Args:
        values: Các khóa muốn đổi.
        pin_verified: Người gọi đã kiểm đúng PIN giám hộ cho lần lưu này.

    Returns:
        ``False`` (không ghi gì) nếu thay đổi cần PIN mà ``pin_verified`` sai.

    Raises:
        OSError: Không ghi được ``config.json``.
    """
    from ..config import validate_config

    def change(cfg: dict[str, Any]) -> bool:
        live = validate_config(cfg)
        cfg.update({key: values[key] for key in SETTINGS_KEYS if key in values})
        if not pin_verified and guardian.needs_pin(live, validate_config(cfg)):
            _LOG.warning("Lưu cài đặt cần PIN giám hộ (Guardian Mode vừa bật?): không lưu")
            return False
        return True

    return update_config(change)


_BROWSER_KEYS: Final[tuple[str, ...]] = ("browser_progid", "browser_command", "browser_bundle_id")


def install_action(lang: str = "vi") -> str:
    """Tác vụ cài đặt. Tiếng Việt trả câu hướng dẫn chi tiết theo hệ điều hành, tiếng Anh trả câu ngắn.

    Raises:
        PlatformSetupError: Không đăng ký được.
        OSError: Không lưu được cấu hình.
    """
    scratch: dict[str, Any] = dict(load_config())
    detail = platforms.install(scratch)               # chạy ngoài khóa (có thể chậm); chỉ ghi lại trình duyệt đã ghi nhớ
    update_config(lambda cfg: cfg.update({key: scratch[key] for key in _BROWSER_KEYS}))
    return detail if lang == "vi" else msg(lang, "installed")


def handler_released(wait_s: float = 0.0) -> bool:
    """CHOTTO đã thôi nhận link chưa (đợi tối đa ``wait_s`` giây: macOS hỏi người dùng, trả lời có thể đến sau).

    Không biết (``None``) thì coi như CHƯA: giữ agent để link từ Zalo vẫn được bảo vệ.
    """
    deadline = time.monotonic() + wait_s
    while True:
        if platforms.handler_released() is True:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.5)


def finish_uninstall() -> bool:
    """Sau khi gỡ đăng ký: CHOTTO hết nhận link thì tắt tự khởi động và trả ``True`` (người gọi tắt agent); người dùng từ
    chối đổi trình duyệt (macOS) hay không biết chắc thì giữ nguyên agent và tự khởi động.
    """
    if handler_released(_RELEASE_WAIT_S if sys.platform == "darwin" else 0.0):
        platforms.disable_autostart()
        return True
    _LOG.warning("Đã gỡ đăng ký nhưng chưa chắc CHOTTO hết nhận link (người dùng từ chối?): giữ agent chạy")
    return False


_RELEASE_WAIT_S: Final[float] = 60.0      # macOS: thời gian chờ người dùng trả lời hộp thoại đổi trình duyệt


def uninstall_action(lang: str = "vi", stop_agent: bool = True, pin_verified: bool = False) -> str:
    """Tác vụ gỡ đăng ký: gỡ handler, tắt tự khởi động và tắt agent đang chạy (nếu CHOTTO thật sự hết nhận link).

    ``stop_agent=False``: cửa sổ ứng dụng HTML gọi (nó là tiến trình con của agent, tắt agent ngay thì
    cửa sổ đóng theo); agent tự tắt khi cửa sổ đó đóng (``settings_closed`` kèm ``quit``).

    Raises:
        guardian.PinRequired: Guardian Mode đang bật (xét lúc thực hiện, trong khóa cấu hình) mà chưa kiểm PIN.
    """
    with config_lock():                                  # không ai bật Guardian xen giữa lúc kiểm và lúc gỡ
        cfg = load_config()
        if cfg["guardian_enabled"] and not pin_verified:
            raise guardian.PinRequired("Cần mã PIN giám hộ để hủy đăng ký")
        detail = platforms.uninstall(cfg)
    if stop_agent and finish_uninstall():
        agent_mod.stop_agent()
    return detail if lang == "vi" else msg(lang, "uninstalled")


def update_action(lang: str = "vi") -> str:
    """Tác vụ cập nhật danh sách đen."""
    count = update_from_sources(load_rules(), log=lambda line: _LOG.info("%s", line))
    return msg(lang, "updated", count=count) if count else msg(lang, "unchanged")


def export_action(path: str, lang: str = "vi") -> str:
    """Tác vụ xuất nhật ký ra ``path`` (cửa sổ HTML, Tk và lệnh ``export-log`` đều qua đây).

    Raises:
        OSError: Không ghi được, hoặc ``path`` nằm trong thư mục dữ liệu của CHOTTO (đè lên ``config.json`` hay
            ``guardian.bin`` là phá được Bảo vệ Gia đình mà không cần PIN).
    """
    target = Path(path).resolve()
    if _inside_data_dir(target):
        raise OSError(f"Không được ghi vào thư mục dữ liệu của CHOTTO: {target}")
    return msg(lang, "exported", count=logdb.export_csv(target), path=str(target))


def _inside_data_dir(target: Path) -> bool:
    """``target`` nằm trong thư mục dữ liệu: so theo định danh trên đĩa (``samefile``), nên chữ hoa/thường khác
    (APFS, NTFS không phân biệt) hay đường dẫn vòng vẫn bị nhận ra."""
    from ..config import data_dir

    home = data_dir()
    for folder in (target, *target.parents):
        try:
            if folder.exists() and os.path.samefile(folder, home):
                return True
        except OSError:
            continue
    return False


def clear_log_action(lang: str = "vi", pin_verified: bool = False) -> str:
    """Tác vụ xóa toàn bộ nhật ký quyết định.

    Raises:
        guardian.PinRequired: Guardian Mode đang bật mà chưa kiểm PIN (xóa nhật ký là giấu hoạt động).
    """
    with config_lock():
        if load_config()["guardian_enabled"] and not pin_verified:
            raise guardian.PinRequired("Cần mã PIN giám hộ để xóa nhật ký")
        logdb.clear()
        from .. import tier3

        tier3.clear_cache()                        # cache tuổi tên miền cũng chứa tên miền đã gặp; lỗi thì báo như xóa nhật ký lỗi
    return msg(lang, "cleared")


def _pump(root: tk.Tk | None) -> Callable[[], None]:
    """Hàm cho vòng lặp Tk xử lý sự kiện trong lúc chờ giao diện HTML (không có Tk: không làm gì)."""
    def pump() -> None:
        if root is None:
            return
        try:
            root.update()
        except Exception:  # noqa: BLE001 - Tk đã bị hủy: chờ tiếp bằng event.wait
            _LOG.debug("Không cập nhật được Tk", exc_info=True)

    return pump


def make_webui() -> WebUI | None:
    """Giao diện HTML của phiên này; ``None`` khi người dùng ép dùng Tk (``CHOTTO_UI=tk``)."""
    return WebUI() if webui_mod.enabled() else None


def build_handler(cfg: Config, root: tk.Tk | None, web: WebUI | None = None,
                  notify: Callable[[str, str], None] | None = None) -> LinkHandler:
    """Dựng ``LinkHandler``: giao diện HTML nếu có, không được thì Tk, cuối cùng là hộp thoại hệ thống."""
    from .. import ui

    rules: dict[str, Any] = {}
    offered = [""]                      # PIN giao diện gửi kèm quyết định "mở"; dùng đúng một lần

    def policy_of(level: str) -> guardian.OpenPolicy:
        # Chặt nhất giữa cấu hình của handler và file trên đĩa (có thể vừa bật Guardian khi cảnh báo đang mở).
        return guardian.strictest(guardian.open_policy(cfg, level), guardian.open_policy(load_config(), level))

    def guard_of(level: str, lang: str) -> dict[str, str] | None:
        policy = policy_of(level)
        if policy == "allow":
            return None
        return guardian.screen_info(policy, load_config()["guardian_contact"] or cfg["guardian_contact"], lang)

    def authorize() -> bool:
        pin, offered[0] = offered[0], ""
        return bool(pin) and guardian.verify_pin(pin).ok

    def offer(pin: str) -> None:
        offered[0] = pin

    def view_of(result: Result, checking: bool) -> dict[str, Any]:
        from ..shield import shield_view
        from ..viewmodel import tier_breakdown

        if not rules:
            rules.update(load_rules())
        # Điểm rủi ro chỉ hiện ở Desktop (to, nhìn là hiểu); view dùng chung với tiện ích không có khóa này.
        view = {**shield_view(result, checking, rules, cfg["ui_language"]), "score": max(0, min(100, int(result.score))),
                "tiers": tier_breakdown(result, cfg["ui_language"])}
        info = guard_of(result.level, cfg["ui_language"])
        if info is not None:
            view["guardian"] = info
            view["actions"] = {**view["actions"], "copyText": ""}       # chép nguyên địa chỉ là đường lách
        return view

    def present(result: Result, seconds_for: SecondsFor, pending: Future[Result] | None) -> tuple[bool, int, Result]:
        offered[0] = ""
        if web is not None:
            try:
                return web.present(view_of, result, seconds_for, pending, _pump(root), on_pin=offer)
            except WebUIError:
                _LOG.warning("Giao diện HTML không dùng được, chuyển sang Tk", exc_info=True)
        if root is None:
            raise RuntimeError("Không có giao diện Tk")
        return ui.show_friction(root, result, seconds_for, pending, guard_of=guard_of, on_pin=offer)

    return LinkHandler(
        cfg=cfg,
        engine_factory=lambda: Engine(license.gate(cfg)),          # gói Free: Tầng 2.5 tắt
        present=present,
        open_url=lambda target: platforms.open_in_real_browser(target, cfg),
        alert=lambda message: ui.native_alert("CHOTTO", message),
        record=_record_desktop(cfg),
        notify=notify,
        policy=policy_of,
        authorize=authorize,
    )


def _settings_actions() -> SettingsActions:
    """Các tác vụ nút bấm của cửa sổ cài đặt."""
    from .. import ui

    from ..ui_text import lang

    # ngôn ngữ đọc lúc bấm nút (người dùng có thể vừa đổi ở cửa sổ HTML)
    return ui.SettingsActions(install=lambda: install_action(lang()),
                              uninstall=lambda verified: uninstall_action(lang(), pin_verified=verified),
                              update_blacklist=lambda: update_action(lang()), export_log=lambda path: export_action(path, lang()))


def _create_root() -> tk.Tk | None:
    """Tạo cửa sổ gốc Tk ẩn; ``None`` nếu máy không có Tk/không có màn hình."""
    try:
        import tkinter as tk

        created = tk.Tk()
        created.withdraw()
    except Exception:  # noqa: BLE001 - không có Tk: vẫn xử lý link với chính sách fail-safe
        _LOG.exception("Không khởi tạo được Tk")
        return None
    from ..platforms import window as osw

    # macOS: tiến trình Tk (agent, nhân vật, launcher) không chiếm icon Dock; icon CHOTTO thuộc cửa sổ ứng dụng (ui-host).
    osw.hide_from_dock()
    return created


def run_once(url: str | None = None, force: bool = False, gui: bool = False, caller: Caller | None = None) -> int:
    """Chế độ một tiến trình: xử lý ``url`` (và link đến thêm qua Apple Event) rồi thoát, hoặc mở cài đặt.

    Args:
        url: Link nhận qua argv; ``None`` để mở cửa sổ cài đặt.
        force: Bỏ qua bước nhận diện Zalo.
        gui: macOS: mở cài đặt ngay thay vì chờ Apple Event.
        caller: Nguồn gọi đã đo sẵn (launcher đo trước khi thử gửi cho agent).

    Returns:
        Mã thoát tiến trình.
    """
    from .. import ui

    ui.enable_dpi_awareness()
    cfg = load_config()
    if url and not force and caller is None:
        caller = detect_caller(cfg)        # phải đo TRƯỚC khi tạo cửa sổ
    if url and forwards_unchecked(cfg, caller, force):
        # Mở thẳng không cần giao diện: đừng dựng Tk/WebView2 (agent vừa được bật cũng đang dựng WebView2,
        # hai tiến trình khởi động cùng lúc thì một bên lỗi E_ABORT).
        build_handler(cfg, None).handle(url, caller, force)
        return 0
    root = _create_root()
    web = make_webui()
    if web is not None:
        web.start()                        # khởi động lạnh song song với việc thẩm định
    try:
        return _run_once_ui(url, force, gui, caller, cfg, root, web)
    finally:
        if web is not None:
            web.stop()


def _run_once_ui(url: str | None, force: bool, gui: bool, caller: Caller | None, cfg: Config, root: tk.Tk | None,
                 web: WebUI | None) -> int:
    """Thân của ``run_once`` sau khi đã có cửa sổ gốc Tk (nếu có) và giao diện HTML (nếu có)."""
    from .. import ui

    handler = build_handler(cfg, root, web)
    if root is None:
        if url:
            handler.handle(url, caller, force)
            return 0
        if web is not None and web.open_settings(_pump(None)):
            while web.settings_open:
                time.sleep(0.2)
            return 0
        ui.native_alert("CHOTTO", "Không mở được giao diện CHOTTO (thiếu Tk).")
        return 1
    window: tk.Tk = root

    pending: collections.deque[tuple[str, Caller | None]] = collections.deque()
    state = {"busy": False, "settings": False, "handled": False}

    def drain() -> None:
        if state["busy"]:
            return
        state["busy"] = True
        try:
            while pending:
                link, link_caller = pending.popleft()
                handler.handle(link, link_caller, force)
        finally:
            state["busy"] = False
        if not state["settings"] and window.winfo_exists():
            window.destroy()

    def on_url(link: str, link_caller: Caller | None = None) -> None:
        state["handled"] = True
        if link_caller is None and not force:
            link_caller = detect_caller(cfg)
        pending.append((link, link_caller))
        window.after(0, drain)

    def open_settings() -> None:
        state["settings"] = True
        if web is not None and web.open_settings(_pump(window)):
            def watch() -> None:
                if web.settings_open or state["busy"]:
                    window.after(200, watch)
                elif window.winfo_exists():
                    window.destroy()             # cửa sổ ứng dụng HTML đã đóng: thoát như bản Tk

            window.after(200, watch)
            return
        ui.show_settings(window, cfg, save_settings, _settings_actions())

    if sys.platform == "darwin":
        window.createcommand("::tk::mac::LaunchURL", lambda link: on_url(str(link)))   # Apple Event kAEGetURL

    if url:
        window.after(10, lambda: on_url(url, caller))
    elif sys.platform == "darwin" and not gui:
        window.after(_MAC_EVENT_WAIT_MS, lambda: None if state["handled"] else open_settings())
    else:
        open_settings()
    window.mainloop()
    return 0


class AutoUpdater:
    """Tự cập nhật danh sách đen trên luồng nền khi đến hạn (mỗi ngày; thử lại sau 1 giờ nếu lỗi).

    Engine đang chạy tự thấy danh sách mới ở lần tra sau (file dấu vân tay đổi), không cần khởi động lại.
    """

    def __init__(self, enabled: Callable[[], bool], due: Callable[[], bool] = update_due,
                 run: Callable[[], int] | None = None) -> None:
        """Tạo bộ tự cập nhật.

        Args:
            enabled: Đọc cấu hình ``auto_update`` hiện hành.
            due: Đã đến hạn cập nhật chưa.
            run: Hàm cập nhật (mặc định: ``update_from_sources`` với bộ luật đóng gói).
        """
        self._enabled = enabled
        self._due = due
        self._run = run or (lambda: update_from_sources(load_rules(), log=lambda line: _LOG.info("%s", line)))
        self._thread: threading.Thread | None = None

    def _work(self) -> None:
        """Thân luồng nền: không bao giờ để lỗi thoát ra ngoài."""
        try:
            count = self._run()
            _LOG.info("Tự cập nhật danh sách đen: %s", f"{count} mục" if count else "không thay đổi")
        except BlacklistError:
            _LOG.exception("Tự cập nhật danh sách đen thất bại")
        except Exception:  # noqa: BLE001 - luồng nền của agent không được chết im lặng
            _LOG.exception("Lỗi không lường trước khi tự cập nhật danh sách đen")

    def tick(self) -> bool:
        """Kiểm tra và khởi chạy cập nhật nếu cần; ``True`` nếu vừa khởi chạy."""
        if self._thread is not None and self._thread.is_alive():
            return False
        try:
            if not self._enabled() or not self._due():
                return False
        except Exception:  # noqa: BLE001 - đọc cấu hình/trạng thái lỗi: bỏ qua lượt này
            _LOG.exception("Không kiểm tra được lịch tự cập nhật")
            return False
        self._thread = threading.Thread(target=self._work, name="chotto-auto-update", daemon=True)
        self._thread.start()
        return True

    def join(self, timeout: float | None = None) -> None:
        """Chờ lượt cập nhật đang chạy (dùng trong kiểm thử)."""
        if self._thread is not None:
            self._thread.join(timeout)


class _HandlerCache:
    """Giữ ``LinkHandler`` (và engine trong RAM); dựng lại khi ``config.json`` thay đổi."""

    def __init__(self, root: tk.Tk, web: WebUI | None = None,
                 notify: Callable[[str, str], None] | None = None) -> None:
        """Tạo bộ đệm cho cửa sổ gốc ``root`` (giao diện HTML ``web`` và người nghe ``notify`` nếu có)."""
        self._root = root
        self._web = web
        self._notify = notify
        self._stamp: tuple[tuple[int, int] | None, bool] | None = None
        self._handler: LinkHandler | None = None

    def get(self) -> LinkHandler:
        """Handler hiện hành (nạp lại khi cấu hình đổi hoặc gói Free/Pro đổi: Tầng 2.5 bật/tắt theo gói)."""
        stamp = (config_stamp(), license.is_pro())
        if self._handler is None or stamp != self._stamp:
            if self._handler is not None:
                _LOG.info("Cấu hình hoặc gói bản quyền thay đổi, nạp lại")
            self._stamp = stamp
            self._handler = build_handler(load_config(), self._root, self._web, self._notify)
        return self._handler

    @property
    def cfg(self) -> Config:
        """Cấu hình hiện hành."""
        return self.get().cfg


def _start_mascot(open_app: Callable[[], None], web: WebUI | None,
                  open_link: Callable[[str], None] | None = None, main_root: Any = None) -> MascotRunner | None:
    """Nhân vật taskbar (tự ẩn/hiện theo ``mascot_enabled``) trên luồng Tk riêng; lỗi bất kỳ chỉ ghi log, agent chạy tiếp.

    ``open_app`` và ``open_link`` (link từ mã QR người dùng xác nhận mở) được gọi từ luồng nhân vật nên chỉ được đặt cờ/xếp hàng
    (không đụng Tk của luồng chính).
    """
    try:
        from ..mascot import MascotRunner

        mascot = MascotRunner(open_app, open_link, main_root)
        if web is not None:
            def changed() -> None:
                mascot.request_reload()
                # Luồng riêng: hàm này chạy trên luồng đọc đường ống của giao diện (nhận cả quyết định ở màn cảnh báo),
                # mà SERVER.stop() phải đợi khóa của ensure() đang nạp model (tới 2 phút).
                threading.Thread(target=_stop_local_ai_unless_selected, name="chotto-local-ai-stop", daemon=True).start()

            web.on_config_changed = changed
        mascot.start()
        return mascot
    except Exception:  # noqa: BLE001 - phần trang trí không được làm chết agent
        _LOG.exception("Không khởi động được nhân vật taskbar")
        return None


def _stop_local_ai_unless_selected(force: bool = False) -> None:
    """Tắt ``llama-server`` của nhân vật khi thoát agent (``force``) hoặc khi chế độ AI không còn là ``local``/đổi model."""
    try:
        from ..mascot import local_ai

        def keep(model_id: str) -> bool:
            cfg = load_config()
            return not force and cfg["mascot_ai_mode"] == "local" and cfg["mascot_local_model"] == model_id

        local_ai.SERVER.stop_unless(keep)
    except Exception:  # noqa: BLE001 - chỉ là dọn dẹp
        _LOG.exception("Không tắt được AI Local")


def run_resident(open_settings_after_ms: int | None = None, show_settings_now: bool = False) -> int:
    """Agent thường trú: chạy đến khi nhận lệnh tắt.

    Args:
        open_settings_after_ms: macOS: mở cửa sổ cài đặt nếu sau ngần ấy mili-giây chưa có link nào
            (người dùng tự mở CHOTTO.app). ``None`` để không tự mở.
        show_settings_now: Mở cửa sổ cài đặt ngay khi khởi động.

    Returns:
        Mã thoát: 0 khi tắt bình thường hoặc đã có agent khác, 1 khi không chạy được.
    """
    from .. import ui

    from ..ml import url_model

    ui.enable_dpi_awareness()
    url_model.preload(license.gate(load_config())["ml_enabled"])      # numpy phải nạp ở luồng chính, trước Tk (xem preload)
    root = _create_root()
    if root is None:
        return 1
    window: tk.Tk = root
    core = agent_mod.AgentCore()
    server: ipc.IPCServer | None = None
    try:
        candidate = ipc.IPCServer(core.handle)
        candidate.start()
        server = candidate
    except ipc.AgentAlreadyRunning:
        _LOG.info("Đã có agent khác đang chạy, thoát")
        window.destroy()
        return 0
    except ipc.IPCError:
        _LOG.exception("Không mở được kênh IPC")
        if sys.platform != "darwin":       # Windows không có kênh nào khác để nhận link: vô dụng nếu chạy tiếp
            window.destroy()
            return 1

    from ..platforms import selfclean

    selfclean.start_watchdog()                     # macOS: CHOTTO.app bị xóa thì dọn sạch dữ liệu rồi thoát
    web = make_webui()
    if web is not None:
        web.start()                    # giữ sẵn: màn hình đệm sau hiện trong khoảng 0,2 giây
    state: dict[str, Any] = {"busy": False, "handled": False, "settings": None}
    overflow: list[agent_mod.LinkRequest] = []     # macOS: link Apple Event đến khi agent đang tắt (drain xử lý trước khi tắt)
    open_flag = threading.Event()                  # nhân vật (luồng Tk riêng) xin mở ứng dụng: luồng chính tự xử lý ở drain
    # Link từ mã QR đi cùng hàng đợi với link bấm thật (force: luôn kiểm tra, link rủi ro vẫn hiện màn hình cảnh báo).
    def open_scanned(url: str) -> None:
        if not core.submit(agent_mod.LinkRequest(url, None, True)):
            _LOG.warning("Agent đang tắt hoặc bận: bỏ qua link từ mã QR")

    mascot = _start_mascot(open_flag.set, web, open_scanned, window)
    handlers = _HandlerCache(window, web, mascot.notify if mascot is not None else None)

    bg_watch: dict[str, Any] = {"stamp": None, "off": False}

    def background_turned_off() -> bool:
        """Windows: người dùng tắt "Chạy ngầm" (xem ``AppApi.save``). Chỉ tắt khi cửa sổ cài đặt của agent này đã đóng,
        không thì cửa sổ đang dùng biến mất ngay dưới tay người dùng."""
        if sys.platform != "win32":
            return False
        stamp = config_stamp()
        if stamp != bg_watch["stamp"]:
            bg_watch["stamp"] = stamp
            bg_watch["off"] = not load_config()["agent_enabled"]
        return bg_watch["off"] is True and not (web is not None and web.settings_open)

    def drain() -> None:
        if background_turned_off() and not core.quit_requested.is_set():
            _LOG.info("Đã tắt chạy ngầm: agent thoát")
            bg_watch["quit"] = True
            core.request_quit()
        if open_flag.is_set():
            open_flag.clear()
            window.after(0, open_settings)
        if core.quit_requested.is_set() and not state["busy"] and core.links.empty() and not overflow:
            shutdown()         # không bao giờ đóng ngang màn hình đệm người dùng đang cân nhắc, không bỏ link đang chờ
            return
        if not state["busy"]:
            state["busy"] = True
            try:
                # Kể cả khi đã có lệnh tắt: link trong hàng đợi đã được báo "ok" cho launcher, bỏ đi là mất link.
                # Hàng đợi rỗng thì lượt drain kế tiếp mới tắt.
                while not core.links.empty() or overflow:
                    request = core.links.get_nowait() if not core.links.empty() else overflow.pop(0)
                    state["handled"] = True
                    handlers.get().handle(request.url, request.caller, request.force)
            except Exception:  # noqa: BLE001 - agent không bao giờ được chết vì một link
                _LOG.exception("Agent xử lý link lỗi")
            finally:
                state["busy"] = False
        if window.winfo_exists():
            window.after(_POLL_MS, drain)

    def shutdown() -> None:
        if mascot is not None:
            mascot.stop()
        _stop_local_ai_unless_selected(force=True)
        if server is not None:
            server.stop()
        if bg_watch.get("quit") and load_config()["agent_enabled"]:
            # Người dùng bật lại chạy ngầm trong lúc agent này đang tắt: agent mới của họ gặp pipe còn bận nên đã thoát.
            _LOG.info("Chạy ngầm được bật lại lúc agent đang tắt: khởi động lại agent")
            platforms.spawn_agent()
        if window.winfo_exists():
            window.destroy()

    def open_settings() -> None:
        if web is not None and web.open_settings(_pump(window)):
            return
        existing = state["settings"]
        if existing is not None and existing.winfo_exists():
            existing.deiconify()
            existing.lift()
            return
        import tkinter as tk

        top = tk.Toplevel(window)
        state["settings"] = top
        ui.show_settings(top, handlers.cfg, save_settings, _settings_actions(), on_close=top.destroy)

    if sys.platform == "darwin":
        def on_url(link: object) -> None:
            caller = detect_caller(handlers.cfg)
            request = agent_mod.LinkRequest(str(link), caller, False)
            if core.submit(request):
                return
            # Agent đang tắt (hoặc hàng đợi đầy): link từ macOS không có launcher để thử lại. Không xử lý lồng tại đây
            # (có thể đang giữa một màn cảnh báo): để drain xử lý tuần tự trước khi tắt, giới hạn số lượng.
            if len(overflow) < _MAX_OVERFLOW:
                overflow.append(request)
            else:
                _LOG.warning("Quá nhiều link macOS chờ trong lúc agent tắt: bỏ link mới")

        window.createcommand("::tk::mac::LaunchURL", on_url)                 # Apple Event kAEGetURL
        window.createcommand("::tk::mac::ReopenApplication", open_settings)  # người dùng mở lại CHOTTO.app
        window.createcommand("::tk::mac::Quit", shutdown)                    # như cũ (đã thử trên Mac thật)

    updater = AutoUpdater(enabled=lambda: handlers.cfg["auto_update"])

    def auto_update() -> None:
        updater.tick()
        if window.winfo_exists():
            every = _AUTO_UPDATE_EVERY_MS if last_update_success() is not None else _AUTO_UPDATE_FIRST_RUN_EVERY_MS
            window.after(every, auto_update)

    window.after(_AUTO_UPDATE_FIRST_MS if last_update_success() is not None else _AUTO_UPDATE_FIRST_RUN_MS, auto_update)
    if show_settings_now:
        window.after(0, open_settings)
    elif open_settings_after_ms is not None:
        window.after(open_settings_after_ms, lambda: None if state["handled"] else open_settings())
    window.after(0, drain)
    _LOG.info("Agent sẵn sàng (pid %s)", os.getpid())
    try:
        window.mainloop()
    finally:
        if server is not None:
            server.stop()
        if web is not None:
            web.stop()
    return 0
