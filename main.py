#!/usr/bin/env python3
"""CHOTTO Desktop – điểm vào.

  main.py <url>                  : chế độ Default URL Handler (hệ điều hành truyền link vào argv)
  main.py --force <url>          : như trên nhưng BỎ QUA bước "có từ Zalo không" (để thử giao diện)
  main.py                        : mở cửa sổ cài đặt
  main.py agent                  : chạy agent thường trú (tự khởi động cùng hệ thống sau khi cài)
  main.py agent-status | agent-stop : xem trạng thái / tắt agent
  main.py ui-host                : tiến trình giao diện HTML (agent tự khởi chạy, nói chuyện qua stdin/stdout)
  main.py check <url>            : in kết quả thẩm định (JSON) - để kiểm thử
  main.py install | uninstall    : đăng ký / gỡ đăng ký handler (kèm tự khởi động agent)
  main.py log                    : in đường dẫn và 30 dòng cuối của chotto.log
  main.py update-blacklist       : nạp danh sách đen (Phishing.Database, malware-filter)
  main.py export-log <file.csv>  : xuất nhật ký quyết định

Khi được gọi với một link, tiến trình này chỉ là launcher mỏng: đo nguồn gọi ngay lập tức, giao link
cho agent qua IPC rồi thoát. Agent chưa chạy thì launcher tự xử lý link (như bản 1.0) và khởi động agent
cho lần sau. Các module nặng (engine, giao diện) chỉ được import khi thật sự cần để launcher khởi động nhanh.
Chính sách an toàn khi xử lý link: xem ``chotto/service/handler.py``.
"""
from __future__ import annotations

import argparse
import io
import json
import logging
import logging.handlers
import sys
import time
from pathlib import Path
from typing import Final

from chotto import platforms
from chotto.platforms import Caller, detect_caller
from chotto.config import data_dir, load_config, load_rules
from chotto.core.url import SUPPORTED_SCHEMES, URLParseError, get_scheme, parse_url
from chotto.identity import LINK_SCHEME, WIN_AGENT_EXE_STEM

_LOG = logging.getLogger("chotto")
_LOG_MAX_BYTES: Final[int] = 1_000_000
_LOG_BACKUPS: Final[int] = 3
_MAC_EVENT_WAIT_MS: Final[int] = 2500
_IPC_TIMEOUT_S: Final[float] = 1.5
_AGENT_START_WAIT_S: Final[float] = 6.0      # agent khởi động nguội thường < 1 giây


def setup_logging() -> None:
    """Ghi log UTF-8 xoay vòng (1 MB × 3) vào thư mục dữ liệu; lỗi mở file thì ghi ra stderr."""
    handler: logging.Handler
    try:
        handler = logging.handlers.RotatingFileHandler(
            data_dir() / "chotto.log", maxBytes=_LOG_MAX_BYTES, backupCount=_LOG_BACKUPS, encoding="utf-8"
        )
    except OSError:
        handler = logging.StreamHandler()
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(process)d %(name)s: %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)


def host_for_log(url: str) -> str:
    """Chỉ ghi host vào log (không ghi đường dẫn/tham số có thể chứa dữ liệu cá nhân)."""
    try:
        return parse_url(url).host
    except URLParseError:
        return "<không phân tích được>"


def _is_mac_bundle() -> bool:
    """``True`` khi đang chạy dưới dạng CHOTTO.app (macOS tự bảo đảm chỉ có một bản đang chạy)."""
    return sys.platform == "darwin" and bool(getattr(sys, "frozen", False))


def _hand_to_new_agent(url: str, caller: Caller | None, force: bool) -> bool:
    """Chờ agent vừa bật trả lời rồi giao link; ``False`` (tự xử lý) nếu quá ``_AGENT_START_WAIT_S``."""
    from chotto.service.agent import ping, send_open

    deadline = time.monotonic() + _AGENT_START_WAIT_S
    while time.monotonic() < deadline:
        time.sleep(0.1)
        if ping(0.5) is not None:
            return send_open(url, caller, force, _IPC_TIMEOUT_S)
    return False


def launch(url: str, force: bool) -> int:
    """Launcher: đo nguồn gọi, giao link cho agent; agent không nhận thì tự xử lý.

    Returns:
        Mã thoát tiến trình.
    """
    started = time.perf_counter()
    cfg = load_config()
    caller = None if force else detect_caller(cfg)      # phải đo ngay, trước mọi việc khác
    if cfg["agent_enabled"]:
        try:
            from chotto.service.agent import send_open

            delivered = send_open(url, caller, force, _IPC_TIMEOUT_S)
        except Exception:  # noqa: BLE001 - mọi lỗi IPC ⇒ tự xử lý link, không bao giờ làm mất link
            _LOG.exception("Lỗi khi giao link cho agent")
            delivered = False
        if delivered:
            _LOG.info("Đã giao link cho agent sau %.0f ms", (time.perf_counter() - started) * 1000)
            return 0
        if not _is_mac_bundle() and platforms.spawn_agent():
            from chotto.service.handler import forwards_unchecked

            # Link cần cảnh báo: giao cho agent vừa bật thay vì tự dựng WebView2 song song với nó.
            if not forwards_unchecked(cfg, caller, force) and _hand_to_new_agent(url, caller, force):
                _LOG.info("Đã giao link cho agent vừa khởi động sau %.0f ms", (time.perf_counter() - started) * 1000)
                return 0
    from chotto.service.app import run_once

    return run_once(url, force, caller=caller)


def _configure_streams() -> None:
    """Console Windows hay không in được tiếng Việt; với pythonw stream có thể là ``None``."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def _build_parser() -> argparse.ArgumentParser:
    """Bộ phân tích tham số dòng lệnh."""
    parser = argparse.ArgumentParser(prog="chotto", description="CHOTTO – Khoan đã! Kiểm tra link Zalo.")
    parser.add_argument("target", nargs="?", help="URL, hoặc lệnh: check, install, uninstall, log, agent, "
                                                  "agent-status, agent-stop, update-blacklist, export-log")
    parser.add_argument("argument", nargs="?", help="URL cho 'check' hoặc file CSV cho 'export-log'")
    parser.add_argument("--force", action="store_true", help="bỏ qua bước nhận diện Zalo")
    parser.add_argument("--gui", action="store_true", help="mở cửa sổ cài đặt ngay (macOS)")
    return parser


def _run_command(target: str | None, argument: str | None, force: bool, gui: bool) -> int:
    """Thực thi một lệnh CLI; trả về mã thoát.

    Raises:
        OSError, BlacklistError, PlatformSetupError, ValueError: Lỗi của lệnh (``main`` xử lý).
    """
    if target and get_scheme(target) == LINK_SCHEME:
        # Lệnh của Chotto Launcher (mở app / nhận vé / bỏ vé): rẽ TRƯỚC nhánh http/https, không bao giờ đi vào engine.
        from chotto.license import handle_link

        code, open_app = handle_link(target)
        return _run_command(None, None, False, True) if open_app else code
    if target and get_scheme(target) in SUPPORTED_SCHEMES:
        return launch(target, force)
    if target == "check" and argument:
        from chotto.engine import Engine
        from chotto.license import gate

        print(json.dumps(Engine(gate(load_config())).inspect(argument).to_dict(), ensure_ascii=False, indent=2))
    elif target == "install":
        from chotto.service.app import install_action

        print(install_action())
    elif target == "uninstall":
        from chotto.service.agent import stop_agent

        print(platforms.uninstall(load_config()))
        if sys.platform == "darwin":
            from chotto.service.app import finish_uninstall

            if not finish_uninstall():                # người dùng từ chối đổi trình duyệt: CHOTTO vẫn nhận link
                print("Chưa xác nhận được việc đổi trình duyệt: CHOTTO vẫn chạy để bảo vệ link.")
                return 1
        stop_agent()                                  # Windows: bộ gỡ cài đặt gọi lệnh này, luôn tắt agent
    elif target == "agent":
        from chotto.service.app import run_resident

        return run_resident(show_settings_now=gui)
    elif target == "ui-host":
        from chotto.webhost import run_host

        return run_host()
    elif target == "agent-status":
        from chotto.service.agent import ping

        info = ping()
        print(f"Agent đang chạy: phiên bản {info.get('version')}, pid {info.get('pid')}" if info
              else "Agent không chạy.")
        return 0 if info else 1
    elif target == "agent-stop":
        from chotto.service.agent import stop_agent

        stopped = stop_agent()
        print("Đã yêu cầu agent tắt." if stopped else "Agent không chạy.")
    elif target == "log":
        path = data_dir() / "chotto.log"
        print(f"File nhật ký: {path}")
        if path.exists():
            print("\n".join(path.read_text("utf-8", "replace").splitlines()[-30:]))
        else:
            print("(chưa có dòng nào: nghĩa là CHOTTO chưa từng được gọi)")
    elif target == "update-blacklist":
        from chotto.tier1 import update_from_sources

        print("Đang cập nhật danh sách đen…")
        count = update_from_sources(load_rules())
        print(f"Tổng cộng {count} mục." if count else "Không cập nhật; danh sách cũ được giữ nguyên.")
        return 0 if count else 1
    elif target == "export-log" and argument:
        from chotto.service.app import export_action

        print(export_action(argument))               # cùng chốt với giao diện (không ghi vào thư mục dữ liệu)
    elif target is None and _is_mac_bundle():
        # CHOTTO.app thường trú: mở bằng link thì không hiện cài đặt; người dùng tự mở app thì hiện.
        from chotto.service.app import run_resident

        if gui:
            return run_resident(show_settings_now=True)
        return run_resident(open_settings_after_ms=_MAC_EVENT_WAIT_MS)
    elif target is None:
        from chotto.service.app import run_once

        return run_once(None, False, gui)
    else:
        _build_parser().print_help()
        return 2
    return 0


def _trust_os_certificates() -> None:
    """HTTPS kiểm chứng chỉ bằng chính hệ điều hành (``truststore``) thay vì chỉ kho có sẵn của OpenSSL.

    Windows mới cài chưa có đủ chứng chỉ gốc (tự tải khi cần, như Edge làm): OpenSSL chỉ đọc kho có sẵn nên tải AI Local,
    danh sách đen, Tầng 3 báo CERTIFICATE_VERIFY_FAILED. Thiếu gói thì giữ cách cũ.
    """
    try:
        import truststore

        truststore.inject_into_ssl()
    except Exception:  # noqa: BLE001 - không có truststore: dùng kho chứng chỉ mặc định
        _LOG.warning("Không bật được truststore, dùng kho chứng chỉ mặc định", exc_info=True)


def _is_startup_alias() -> bool:
    """Đang chạy bằng ``CHOTTOAgent.exe`` (bản sao exe trong gói MSIX, xem ``platforms/PC/windows/build_msix.py``)."""
    return bool(getattr(sys, "frozen", False)) and Path(sys.executable).stem.lower() == WIN_AGENT_EXE_STEM


def main(argv: list[str]) -> int:
    """Điểm vào; trả về mã thoát."""
    _configure_streams()
    from chotto.platforms import selfclean

    selfclean.check_reinstall()          # macOS: tải lại CHOTTO.app (cùng phiên bản) thì xóa dữ liệu cũ, TRƯỚC khi mở log
    setup_logging()
    _trust_os_certificates()
    args, unknown = _build_parser().parse_known_args(argv[1:])
    if unknown:
        _LOG.info("Bỏ qua tham số không biết: %s", [a for a in unknown if not a.lower().startswith("http")])
    target: str | None = args.target
    if target is None and _is_startup_alias():
        # MSIX: StartupTask không truyền được tham số, nên gói kèm bản sao CHOTTOAgent.exe = "CHOTTO.exe agent".
        if not load_config().get("agent_enabled", True):
            return 0
        target = "agent"
    if target and get_scheme(target) == LINK_SCHEME:
        shown: str | None = target.split("?", 1)[0][:40]         # không bao giờ ghi vé (token) vào log
    elif target and get_scheme(target):
        shown = host_for_log(target) if load_config().get("log_decisions", True) else "<ẩn>"
    else:
        shown = target
    _LOG.info("KHOI DONG lệnh=%s", shown)
    try:
        return _run_command(target, args.argument, args.force, args.gui)
    except Exception as exc:
        from chotto.tier1 import BlacklistError      # import muộn: launcher không cần nạp Tầng 1

        if not isinstance(exc, (OSError, BlacklistError, platforms.PlatformSetupError, ValueError)):
            raise
        _LOG.exception("Lệnh '%s' lỗi", shown)            # URL: chỉ host (hoặc ẩn), không ghi đường dẫn/tham số
        print(f"Lỗi: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
