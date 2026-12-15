"""Dựng gói MSIX của CHOTTO cho Microsoft Store (x64).

Cần: Windows SDK (MakeAppx, MakePri, SignTool; ``winget install Microsoft.WindowsSDK.10.0.26100``), Pillow, PyInstaller.
Kết quả: ``dist/CHOTTO-<phiên bản>-x64.msix``; gói ký để cài thử thì thêm đuôi ``-test`` (không đè lên gói nộp Store).

Nộp Store: lấy Name / Publisher / PublisherDisplayName ở Partner Center > Product identity rồi chạy
    python platforms/PC/windows/build_msix.py --identity-name 12345Ten.CHOTTO --publisher "CN=XXXXXXXX-..." \
        --publisher-display-name "Tên nhà phát hành"
Gói nộp Store KHÔNG cần ký (Store tự ký). Muốn cài thử trên máy này: thêm ``--sign`` (tạo chứng chỉ tự ký trùng Publisher,
in lệnh tin cậy chứng chỉ; cần quyền Admin một lần), rồi mở file .msix.

Khác bản Inno: thư mục cài chỉ đọc (dữ liệu vào %APPDATA% ảo của gói, gỡ app là sạch), link http/https và tự khởi động
khai báo trong manifest (``chotto.platforms.windows.packaged_aumid``), engine AI Local đóng sẵn (``tools/fetch_llama_engine.py``).
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
MSIX = HERE / "msix"
WORK = ROOT / "build" / "msix"
STAGE = WORK / "stage"
PY = sys.executable


def run(*argv: str | Path) -> None:
    print(">", " ".join(str(a) for a in argv))
    subprocess.run([str(a) for a in argv], cwd=ROOT, check=True)


def sdk_tool(name: str) -> Path:
    """Bản mới nhất của công cụ Windows SDK (x64)."""
    base = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Windows Kits" / "10" / "bin"
    found = sorted(base.glob(f"10.*/x64/{name}"), key=lambda p: [int(x) for x in p.parts[-3].split(".")])
    if not found:
        sys.exit(f"Không thấy {name}. Cài Windows SDK: winget install Microsoft.WindowsSDK.10.0.26100")
    return found[-1]


def version() -> str:
    text = (ROOT / "chotto" / "__init__.py").read_text("utf-8")
    match = re.search(r'__version__\s*=\s*"(\d+)\.(\d+)\.(\d+)"', text)
    if not match:
        sys.exit("Không đọc được chotto.__version__")
    return ".".join(match.groups()) + ".0"          # MSIX cần 4 số; số cuối phải là 0 với Store


def package_path(name: str, ver: str, test: bool) -> Path:
    return ROOT / "dist" / f"{name}-{ver.rsplit('.', 1)[0]}-x64{'-test' if test else ''}.msix"


def build_app() -> Path:
    run(PY, ROOT / "tools" / "fetch_llama_engine.py")
    run(PY, ROOT / "tools" / "build_blacklist_snapshot.py")   # cài xong chặn được ngay, không chờ tải danh sách đen
    run(PY, ROOT / "tools" / "make_icon.py", "msix")
    run(PY, "-m", "PyInstaller", "--noconfirm", "--clean", "--noconsole", "--onedir", "--name", "CHOTTO",
        "--icon", HERE / "chotto.ico",
        "--distpath", WORK / "dist", "--workpath", WORK / "work", "--specpath", WORK,
        "--add-data", f"{ROOT / 'chotto' / 'data'};chotto/data",
        "--add-data", f"{ROOT / 'chotto' / 'web'};chotto/web",
        "--add-data", f"{ROOT / 'chotto' / 'mascot' / 'assets'};chotto/mascot/assets",
        "--add-data", f"{ROOT / 'build' / 'vendor' / 'llama_engine'};llama_engine",
        "--add-data", f"{ROOT / 'build' / 'vendor' / 'blacklist_snapshot'};chotto/data/blacklist_snapshot",
        "--hidden-import", "chotto.ml.npmodel",   # Tầng 2.5: numpy + model trong chotto/data/ml (nạp lười)
        "--collect-all", "webview", ROOT / "main.py")
    return WORK / "dist" / "CHOTTO"


def native_machine(path: Path) -> int | None:
    """Mã máy (``0x8664`` = x64) của file PE; ``None`` nếu không phải PE hoặc là assembly .NET IL-only (AnyCPU hợp lệ).

    Assembly mixed-mode (có mã native, cờ ILONLY tắt) vẫn bị tính theo mã máy: WACK coi đó là file của kiến trúc đó.
    """
    data = path.read_bytes()
    if data[:2] != b"MZ" or len(data) < 0x40:
        return None
    pe = int.from_bytes(data[0x3C:0x40], "little")
    if data[pe:pe + 4] != b"PE\0\0":
        return None
    u16 = lambda at: int.from_bytes(data[at:at + 2], "little")      # noqa: E731
    u32 = lambda at: int.from_bytes(data[at:at + 4], "little")      # noqa: E731
    machine, sections, opt_size = u16(pe + 4), u16(pe + 6), u16(pe + 20)
    opt = pe + 24
    directories = opt + (112 if u16(opt) == 0x20B else 96)
    clr_rva = u32(directories + 14 * 8)
    if not clr_rva:
        return machine
    table = opt + opt_size
    for index in range(sections):                                     # RVA -> vị trí trong file
        entry = table + 40 * index
        size, virtual, raw = max(u32(entry + 8), u32(entry + 16)), u32(entry + 12), u32(entry + 20)
        if virtual <= clr_rva < virtual + size:
            flags = u32(raw + (clr_rva - virtual) + 16)               # IMAGE_COR20_HEADER.Flags
            return None if flags & 0x1 else machine                    # COMIMAGE_FLAGS_ILONLY
    return machine


def check_architecture(root: Path) -> None:
    """WACK "Platform appropriate files": gói x64 không được chứa file native của kiến trúc khác."""
    wrong = [p for p in root.rglob("*") if p.suffix.lower() in (".exe", ".dll", ".pyd")
             and native_machine(p) not in (None, 0x8664)]
    if wrong:
        sys.exit("File native không phải x64 trong gói:\n" + "\n".join(str(p.relative_to(root)) for p in wrong))


def prune_llama_engine(internal: Path) -> None:
    """Bỏ phần thừa của engine AI Local (~45 MB, ít file native hơn cho WACK soát).

    PyInstaller 6 coi .exe/.dll trong ``--add-data`` là binary và chép phụ thuộc của chúng ra gốc ``_internal``; nhưng
    ``llama-server.exe`` nạp DLL nằm cạnh nó, nên bản ở gốc là thừa. ``local_ai`` chỉ gọi ``llama-server.exe``: các công cụ
    khác của llama.cpp (bench, cli, quantize...) và ``*-impl.dll`` riêng của chúng không cần.
    """
    engine = internal / "llama_engine"
    for dll in list(internal.glob("*.dll")):
        twin = engine / dll.name
        if twin.is_file() and twin.read_bytes() == dll.read_bytes():
            dll.unlink()
    for exe in engine.glob("*.exe"):
        if exe.name.lower() != "llama-server.exe":
            exe.unlink()
    for impl in engine.glob("*-impl.dll"):
        if impl.name.lower() != "llama-server-impl.dll":
            impl.unlink()


def stage(app: Path, args: argparse.Namespace, ver: str) -> None:
    shutil.rmtree(STAGE, ignore_errors=True)
    shutil.copytree(app, STAGE)
    # pywebview kèm WebView2Loader.dll cho mọi kiến trúc; gói x64 chỉ giữ bản x64 (WACK chặn file sai kiến trúc).
    # Nhưng pywebview (edgechromium.py) lúc import đòi CẢ BA thư mục runtimes/win-*/native tồn tại (thiếu là FileNotFoundError,
    # giao diện HTML chết, app lùi về Tk): giữ thư mục kèm một file chữ, vì MakeAppx bỏ thư mục rỗng.
    for other in ("win-arm64", "win-x86"):
        folder = STAGE / "_internal" / "webview" / "lib" / "runtimes" / other
        shutil.rmtree(folder, ignore_errors=True)
        (folder / "native").mkdir(parents=True)
        (folder / "native" / "README.txt").write_text("Gói x64: không cần file của kiến trúc này.\n", "utf-8")
    shutil.rmtree(STAGE / "_internal" / "clr_loader" / "ffi" / "dlls" / "x86", ignore_errors=True)   # tiến trình x64 không nạp
    prune_llama_engine(STAGE / "_internal")
    shutil.copy2(STAGE / "CHOTTO.exe", STAGE / "CHOTTOAgent.exe")     # StartupTask không có tham số (xem main.py)
    shutil.copytree(MSIX / "Assets", STAGE / "Assets")
    for name in ("LICENSE", "THIRD_PARTY_NOTICES.txt"):
        shutil.copy2(ROOT / name, STAGE / name)
    manifest = (MSIX / "AppxManifest.template.xml").read_text("utf-8")
    for key, value in (("IDENTITY_NAME", args.identity_name), ("PUBLISHER", args.publisher),
                       ("PUBLISHER_DISPLAY_NAME", args.publisher_display_name), ("VERSION", ver)):
        manifest = manifest.replace("{{" + key + "}}", value.replace("&", "&amp;").replace('"', "&quot;"))
    if "{{" in manifest:
        sys.exit("Manifest còn chỗ chưa điền")
    (STAGE / "AppxManifest.xml").write_text(manifest, "utf-8")


def make_pri() -> None:
    makepri = sdk_tool("makepri.exe")
    config = WORK / "priconfig.xml"
    run(makepri, "createconfig", "/cf", config, "/dq", "en-US", "/pv", "10.0.0", "/o")
    # Gói đơn (không phải bundle): bỏ phần tách resources.scale-200.pri để mọi ảnh tile nằm chung một resources.pri.
    text = config.read_text("utf-8")
    config.write_text(re.sub(r"\s*<packaging>.*?</packaging>", "", text, flags=re.S), "utf-8")
    for old in STAGE.glob("resources*.pri"):
        old.unlink()
    run(makepri, "new", "/pr", STAGE, "/cf", config, "/mn", STAGE / "AppxManifest.xml", "/of", STAGE / "resources.pri", "/o")


def sign(package: Path, publisher: str) -> None:
    # Một chứng chỉ cho mỗi Publisher: SignTool đòi Subject của chứng chỉ trùng Publisher trong manifest.
    pfx = WORK / f"test-signing-{hashlib.sha1(publisher.encode('utf-8')).hexdigest()[:10]}.pfx"
    password = "chotto-test"
    if not pfx.is_file():
        script = (
            f"$c = New-SelfSignedCertificate -Type Custom -Subject '{publisher}' -KeyUsage DigitalSignature "
            "-FriendlyName 'CHOTTO MSIX test' -CertStoreLocation Cert:\\CurrentUser\\My "
            "-TextExtension @('2.5.29.37={text}1.3.6.1.5.5.7.3.3', '2.5.29.19={text}'); "
            f"$p = ConvertTo-SecureString -String '{password}' -Force -AsPlainText; "
            f"Export-PfxCertificate -Cert $c -FilePath '{pfx}' -Password $p | Out-Null; "
            f"Export-Certificate -Cert $c -FilePath '{pfx.with_suffix('.cer')}' | Out-Null")
        run("powershell.exe", "-NoProfile", "-Command", script)
    run(sdk_tool("signtool.exe"), "sign", "/fd", "SHA256", "/f", pfx, "/p", password, package)
    print("\nCài thử lần đầu (PowerShell chạy bằng quyền Admin, một lần):")
    print(f"  Import-Certificate -FilePath '{pfx.with_suffix('.cer')}' -CertStoreLocation Cert:\\LocalMachine\\TrustedPeople")
    print(f"rồi mở {package}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--identity-name", default=os.environ.get("CHOTTO_MSIX_NAME", "CHOTTO.LinkGuard"))
    parser.add_argument("--publisher", default=os.environ.get("CHOTTO_MSIX_PUBLISHER", "CN=CHOTTO Dev"))
    parser.add_argument("--publisher-display-name", default=os.environ.get("CHOTTO_MSIX_PUBLISHER_NAME", "CHOTTO"))
    parser.add_argument("--sign", action="store_true", help="ký bằng chứng chỉ tự ký để cài thử (không dùng khi nộp Store)")
    parser.add_argument("--skip-build", action="store_true", help="dùng lại build/msix/dist/CHOTTO đã dựng")
    args = parser.parse_args()

    ver = version()
    app = WORK / "dist" / "CHOTTO" if args.skip_build else build_app()
    if not (app / "_internal" / "llama_engine" / "llama-server.exe").is_file():
        sys.exit("Bản dựng thiếu engine AI Local (_internal/llama_engine)")
    if not (app / "_internal" / "chotto" / "data" / "blacklist_snapshot" / "blacklist.fp").is_file():
        sys.exit("Bản dựng thiếu danh sách đen dựng sẵn (_internal/chotto/data/blacklist_snapshot)")
    stage(app, args, ver)
    check_architecture(STAGE)
    runtimes = STAGE / "_internal" / "webview" / "lib" / "runtimes"
    missing = [arch for arch in ("win-arm64", "win-x64", "win-x86") if not (runtimes / arch / "native").is_dir()]
    if missing:                                    # thiếu là giao diện HTML chết trong gói, app lùi về Tk (đã gặp 2026-12-02)
        sys.exit(f"Thiếu thư mục pywebview cần lúc import: {missing}")
    make_pri()
    package = package_path("CHOTTO", ver, args.sign)
    package.parent.mkdir(exist_ok=True)
    print("> makeappx pack ...")
    done = subprocess.run([str(sdk_tool("makeappx.exe")), "pack", "/o", "/d", str(STAGE), "/p", str(package)],
                          cwd=ROOT, capture_output=True, text=True, errors="replace")    # in từng file: chỉ hiện khi lỗi
    if done.returncode != 0:
        sys.exit(done.stdout[-4000:] + done.stderr[-4000:])
    if args.sign:
        sign(package, args.publisher)
    print(f"\nXong: {package} ({package.stat().st_size / 1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
