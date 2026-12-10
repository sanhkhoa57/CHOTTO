"""Ranh giới kiến trúc: lõi thẩm định không được phụ thuộc giao diện, dịch vụ hay code hệ điều hành.

Lõi (Tầng 1/2/2.5/3, phân tích URL, cấu hình, lời khuyên) phải chạy được một mình: launcher gọi nó trước khi có giao
diện, `main.py check` in kết quả không cần cửa sổ, và tool sinh vector cho Android/extension nạp nó trong tiến trình trần.
Test đọc mã nguồn bằng `ast` (không import), nên bắt cả import muộn đặt trong hàm.
"""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "chotto"

# Module lõi (đường dẫn tương đối so với chotto/). Thư mục = mọi file .py bên trong.
CORE: tuple[str, ...] = (
    "core", "ml",
    "engine.py", "tier1.py", "tier2.py", "tier3.py",
    "advisor.py", "plain.py", "util.py", "config.py",
)

# Lõi không được import các module này (kể cả module con của chúng).
FORBIDDEN_INTERNAL: tuple[str, ...] = (
    "chotto.service", "chotto.webhost", "chotto.viewmodel", "chotto.shield", "chotto.messages",
    "chotto.ui", "chotto.ui_shield", "chotto.ui_guardian", "chotto.ui_text",
    "chotto.mascot", "chotto.platforms", "chotto.guardian", "chotto.logdb", "chotto.community",
    "chotto.ecosystem",
    "chotto.license",              # gói Free/Pro: lớp dịch vụ/giao diện gọi license.gate(cfg) trước khi dựng Engine
)
# Thư viện giao diện bên thứ ba.
FORBIDDEN_EXTERNAL: tuple[str, ...] = ("tkinter", "webview", "PIL")

# Ngoại lệ ĐÃ BIẾT, có chủ ý (file, module bị import). Thêm vào đây phải ghi lý do; đừng thêm để cho test qua.
KNOWN_EXCEPTIONS: frozenset[tuple[str, str]] = frozenset({
    # config._fail_closed: config.json hỏng mà còn PIN giám hộ thì giữ Bảo vệ Gia đình BẬT (import muộn, chống vòng).
    ("chotto/config.py", "chotto.guardian"),
})


def _core_files() -> list[Path]:
    files: list[Path] = []
    for entry in CORE:
        path = PKG / entry
        files.extend(sorted(path.rglob("*.py")) if path.is_dir() else [path])
    return files


def _module_name(path: Path) -> tuple[str, bool]:
    """Tên module đầy đủ của file và file đó có phải ``__init__.py`` (package) không."""
    parts = list(path.relative_to(ROOT).with_suffix("").parts)
    is_pkg = parts[-1] == "__init__"
    if is_pkg:
        parts.pop()
    return ".".join(parts), is_pkg


def _imports(path: Path) -> set[str]:
    """Mọi tên module mà file import (import tương đối đã đổi thành tuyệt đối)."""
    module, is_pkg = _module_name(path)
    package = module if is_pkg else module.rpartition(".")[0]
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"), str(path))):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                parts = package.split(".")
                base_parts = parts[: len(parts) - (node.level - 1)]
                base = ".".join(base_parts + ([node.module] if node.module else []))
            else:
                base = node.module or ""
            found.add(base)
            found.update(f"{base}.{alias.name}" for alias in node.names)   # "from . import x": x có thể là module
    return found


def _hits(name: str, prefixes: tuple[str, ...]) -> bool:
    return any(name == prefix or name.startswith(prefix + ".") for prefix in prefixes)


class CoreBoundaryTests(unittest.TestCase):
    def test_core_list_points_at_real_files(self) -> None:
        # Đổi tên/dời file lõi mà quên sửa CORE thì test này báo, thay vì lặng lẽ không kiểm gì.
        for entry in CORE:
            self.assertTrue((PKG / entry).exists(), f"chotto/{entry} không còn tồn tại: sửa CORE trong test này")
        self.assertGreater(len(_core_files()), len(CORE))

    def test_core_does_not_import_ui_service_or_os_code(self) -> None:
        bad: list[str] = []
        seen_exceptions: set[tuple[str, str]] = set()
        for path in _core_files():
            rel = path.relative_to(ROOT).as_posix()
            for name in sorted(_imports(path)):
                if not (_hits(name, FORBIDDEN_INTERNAL) or _hits(name, FORBIDDEN_EXTERNAL)):
                    continue
                allowed = next(((f, m) for f, m in KNOWN_EXCEPTIONS if f == rel and _hits(name, (m,))), None)
                if allowed:
                    seen_exceptions.add(allowed)
                else:
                    bad.append(f"{rel} -> {name}")
        self.assertEqual(bad, [], "Lõi thẩm định đang phụ thuộc lớp ngoài:\n" + "\n".join(bad))
        # Ngoại lệ không còn dùng thì xóa khỏi danh sách, kẻo nó thành lỗ hổng cho phụ thuộc mới.
        self.assertEqual(seen_exceptions, set(KNOWN_EXCEPTIONS), "KNOWN_EXCEPTIONS có mục thừa")

    def test_relative_imports_are_resolved(self) -> None:
        # Tự kiểm bộ phân giải: engine.py dùng "from .config import ..." nên phải thấy chotto.config.
        self.assertIn("chotto.config", _imports(PKG / "engine.py"))
        self.assertIn("chotto.paths", _imports(PKG / "core" / "psl.py"))


class InnerCoreTests(unittest.TestCase):
    """Tầng trong cùng (phân tích URL/PSL, hàm tiện ích, model ML) không biết gì về cấu hình người dùng."""

    # Module của chotto mà tầng trong cùng được phép dùng (ngoài chính nó).
    LEAVES: tuple[str, ...] = ("chotto.paths", "chotto.identity")

    def _chotto_imports(self, path: Path) -> set[str]:
        return {name for name in _imports(path) if name == "chotto" or name.startswith("chotto.")}

    def test_core_package_only_uses_itself_and_leaf_modules(self) -> None:
        bad = [f"{p.relative_to(ROOT).as_posix()} -> {n}"
               for p in sorted((PKG / "core").rglob("*.py")) for n in sorted(self._chotto_imports(p))
               if not _hits(n, ("chotto.core", *self.LEAVES))]
        self.assertEqual(bad, [], "\n".join(bad))

    def test_util_and_ml_do_not_read_user_config(self) -> None:
        files = [PKG / "util.py", *sorted((PKG / "ml").rglob("*.py"))]
        bad = [f"{p.relative_to(ROOT).as_posix()} -> {n}"
               for p in files for n in sorted(self._chotto_imports(p)) if _hits(n, ("chotto.config",))]
        self.assertEqual(bad, [], "\n".join(bad))

    def test_leaf_modules_import_nothing_from_chotto(self) -> None:
        for leaf in self.LEAVES:
            path = PKG / (leaf.split(".", 1)[1] + ".py")
            self.assertEqual(self._chotto_imports(path), set(), leaf)


if __name__ == "__main__":
    sys.exit(unittest.main())
