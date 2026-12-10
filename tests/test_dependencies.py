"""requirements.txt (pip, CI) và pyproject.toml (uv) phải liệt kê cùng một bộ thư viện.

Hai file từng lệch: requirements.txt thiếu numpy nên bộ cài dựng trên CI không có Tầng 2.5.
"""
import re
import tomllib
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Có trong requirements.txt nhưng cố ý không có trong pyproject (chỉ tool dùng).
TOOLS_ONLY: frozenset[str] = frozenset({"cryptography"})


def _normalize(spec: str) -> str:
    """Bỏ khoảng trắng, đổi nháy kép thành nháy đơn, tên gói viết thường: so được hai cách viết."""
    spec = re.sub(r"\s+", "", spec).replace('"', "'")
    name = re.match(r"[A-Za-z0-9_.-]+", spec)
    assert name is not None, spec
    return name.group(0).lower().replace("_", "-") + spec[name.end():]


def _name(spec: str) -> str:
    return re.split(r"[<>=!~;\[]", spec, maxsplit=1)[0]


def _requirements() -> set[str]:
    lines = (ROOT / "requirements.txt").read_text("utf-8").splitlines()
    return {_normalize(line.split("#", 1)[0]) for line in lines if line.split("#", 1)[0].strip()}


def _pyproject() -> set[str]:
    data = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
    specs = list(data["project"]["dependencies"])
    for extra in data["project"].get("optional-dependencies", {}).values():
        specs.extend(extra)
    for group in data.get("dependency-groups", {}).values():
        specs.extend(s for s in group if isinstance(s, str))
    return {_normalize(s) for s in specs}


class DependencyFilesTests(unittest.TestCase):
    def test_same_packages_and_versions(self) -> None:
        req = {s for s in _requirements() if _name(s) not in TOOLS_ONLY}
        self.assertEqual(req, _pyproject())

    def test_ml_extra_is_in_requirements(self) -> None:
        # Không có numpy thì PyInstaller/py2app vẫn dựng xong, chỉ lặng lẽ thiếu Tầng 2.5: phải bắt ở đây.
        self.assertIn("numpy", {_name(s) for s in _requirements()})

    def test_build_tools_are_not_runtime_dependencies(self) -> None:
        data = tomllib.loads((ROOT / "pyproject.toml").read_text("utf-8"))
        runtime = {_name(_normalize(s)) for s in data["project"]["dependencies"]}
        self.assertFalse(runtime & {"mypy", "pyinstaller", "py2app", "setuptools"}, runtime)

    def test_normalize(self) -> None:
        self.assertEqual(_normalize('py2app>=0.28;   sys_platform == "darwin"'), "py2app>=0.28;sys_platform=='darwin'")
        self.assertEqual(_normalize("zxing_cpp>=2.3"), "zxing-cpp>=2.3")


if __name__ == "__main__":
    unittest.main()
