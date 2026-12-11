"""Dựng gói MSIX của Chotto Launcher (x64) để cài thử.

    python platforms/PC/windows/build_launcher_msix.py --sign [--inno]

Kết quả: ``dist/ChottoLauncher-<phiên bản>-x64.msix`` (+ ``dist/ChottoLauncher-Setup-<phiên bản>.exe`` khi ``--inno``). Dùng chung công cụ với ``build_msix.py`` (Windows SDK, chứng chỉ tự ký
``CN=CHOTTO Dev`` đã tin cậy trên máy này). Ảnh tile sinh từ biểu tượng ứng dụng
``Launcher/web/assets/chotto-app-icon.png`` (cùng hình với ``launcher.ico``) bằng Pillow.
Dựng riêng trong ``build/launcher-msix`` (không đụng bản dựng của CHOTTO).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import build_msix as common  # noqa: E402  (run, sdk_tool, check_architecture, sign)

ROOT = common.ROOT
WORK = ROOT / "build" / "launcher-msix"
STAGE = WORK / "stage"
VERSION = "1.0.3.0"   # đổi cùng #define AppVersion trong launcher.iss
EXE = "ChottoLauncher"
RENEW_EXE = "ChottoLauncherRenew"   # bản sao exe cho StartupTask; tên khớp RENEW_EXE_STEM trong Launcher/main.py
TILE_BG = "#09182f"   # màu nền của chotto-app-icon.png, khớp BackgroundColor trong manifest

# (tên file, rộng, cao) của ảnh tile tham chiếu trong manifest
TILES = (("StoreLogo.png", 50, 50), ("Square44x44Logo.png", 44, 44), ("Square71x71Logo.png", 71, 71),
         ("Square150x150Logo.png", 150, 150), ("Square310x310Logo.png", 310, 310),
         ("Wide310x150Logo.png", 310, 150), ("SplashScreen.png", 620, 300))

MANIFEST = """<?xml version="1.0" encoding="utf-8"?>
<Package
  xmlns="http://schemas.microsoft.com/appx/manifest/foundation/windows10"
  xmlns:uap="http://schemas.microsoft.com/appx/manifest/uap/windows10"
  xmlns:desktop="http://schemas.microsoft.com/appx/manifest/desktop/windows10"
  xmlns:rescap="http://schemas.microsoft.com/appx/manifest/foundation/windows10/restrictedcapabilities"
  IgnorableNamespaces="uap desktop rescap">
  <Identity Name="{name}" Publisher="{publisher}" Version="{version}" ProcessorArchitecture="x64" />
  <Properties>
    <DisplayName>Chotto Launcher</DisplayName>
    <PublisherDisplayName>{publisher_name}</PublisherDisplayName>
    <Logo>Assets\\StoreLogo.png</Logo>
    <Description>Sign in and open the Chotto apps.</Description>
  </Properties>
  <Dependencies>
    <TargetDeviceFamily Name="Windows.Desktop" MinVersion="10.0.17763.0" MaxVersionTested="10.0.26100.0" />
  </Dependencies>
  <Resources>
    <Resource Language="en-us" />
    <Resource Language="vi-vn" />
  </Resources>
  <Applications>
    <Application Id="Launcher" Executable="{exe}.exe" EntryPoint="Windows.FullTrustApplication">
      <uap:VisualElements DisplayName="Chotto Launcher" Description="Sign in and open the Chotto apps"
        BackgroundColor="#09182f" Square150x150Logo="Assets\\Square150x150Logo.png" Square44x44Logo="Assets\\Square44x44Logo.png">
        <uap:DefaultTile Wide310x150Logo="Assets\\Wide310x150Logo.png" Square71x71Logo="Assets\\Square71x71Logo.png"
          Square310x310Logo="Assets\\Square310x310Logo.png" ShortName="Chotto" />
        <uap:SplashScreen Image="Assets\\SplashScreen.png" BackgroundColor="#09182f" />
      </uap:VisualElements>
      <Extensions>
        <!-- Gia hạn vé ngầm khi đăng nhập Windows (không mở cửa sổ, xong thì thoát). StartupTask không nhận tham số:
             {renew_exe}.exe là bản sao của {exe}.exe, Launcher/main.py nhận ra tên này (= chạy với cờ renew). -->
        <desktop:Extension Category="windows.startupTask" Executable="{renew_exe}.exe" EntryPoint="Windows.FullTrustApplication">
          <desktop:StartupTask TaskId="ChottoLauncherRenew" Enabled="true" DisplayName="Chotto Launcher (license renewal)" />
        </desktop:Extension>
      </Extensions>
    </Application>
  </Applications>
  <Capabilities>
    <Capability Name="internetClient" />
    <rescap:Capability Name="runFullTrust" />
  </Capabilities>
</Package>
"""


def build_app() -> Path:
    common.run(sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--noconsole", "--onedir", "--name", EXE,
               "--icon", ROOT / "Launcher" / "web" / "assets" / "launcher.ico",
               "--distpath", WORK / "dist", "--workpath", WORK / "work", "--specpath", WORK,
               "--paths", ROOT,
               "--add-data", f"{ROOT / 'Launcher' / 'web'};web",      # main.py đọc web/ cạnh nó (_internal/web)
               "--collect-all", "webview", ROOT / "Launcher" / "main.py")
    return WORK / "dist" / EXE


def make_tiles(target: Path) -> None:
    from PIL import Image

    # Biểu tượng vuông nền xanh đêm: ô vuông dùng nguyên ảnh, ô chữ nhật đặt ảnh giữa nền cùng màu (TILE_BG).
    logo = Image.open(ROOT / "Launcher" / "web" / "assets" / "chotto-app-icon.png").convert("RGBA")
    target.mkdir(parents=True, exist_ok=True)
    for name, width, height in TILES:
        canvas = Image.new("RGBA", (width, height), TILE_BG)
        side = min(width, height)
        icon = logo.resize((side, side), Image.Resampling.LANCZOS)
        canvas.alpha_composite(icon, ((width - side) // 2, (height - side) // 2))
        canvas.save(target / name)


def stage(app: Path, args: argparse.Namespace) -> None:
    shutil.rmtree(STAGE, ignore_errors=True)
    shutil.copytree(app, STAGE)
    # Như build_msix.stage: chỉ giữ WebView2Loader x64, nhưng pywebview đòi đủ ba thư mục runtimes lúc import.
    for other in ("win-arm64", "win-x86"):
        folder = STAGE / "_internal" / "webview" / "lib" / "runtimes" / other
        shutil.rmtree(folder, ignore_errors=True)
        (folder / "native").mkdir(parents=True)
        (folder / "native" / "README.txt").write_text("x64 package: not needed.\n", "utf-8")
    shutil.rmtree(STAGE / "_internal" / "clr_loader" / "ffi" / "dlls" / "x86", ignore_errors=True)
    make_tiles(STAGE / "Assets")
    shutil.copy2(STAGE / f"{EXE}.exe", STAGE / f"{RENEW_EXE}.exe")   # StartupTask không có tham số (xem main.py)
    for notice in ("LICENSE", "THIRD_PARTY_NOTICES.txt"):
        shutil.copy2(ROOT / notice, STAGE / notice)
    (STAGE / "AppxManifest.xml").write_text(manifest(args), "utf-8")


def manifest(args: argparse.Namespace) -> str:
    return MANIFEST.format(name=args.identity_name, publisher=args.publisher,
                           publisher_name=args.publisher_display_name, version=VERSION, exe=EXE, renew_exe=RENEW_EXE)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--identity-name", default="Chotto.Launcher.Test")
    parser.add_argument("--publisher", default="CN=CHOTTO Dev")
    parser.add_argument("--publisher-display-name", default="CHOTTO")
    parser.add_argument("--sign", action="store_true", help="ký bằng chứng chỉ tự ký để cài thử")
    parser.add_argument("--skip-build", action="store_true", help=f"dùng lại build/launcher-msix/dist/{EXE}")
    parser.add_argument("--inno", action="store_true", help="dựng thêm bộ cài Inno (launcher.iss) từ cùng bản dựng")
    args = parser.parse_args()

    app = WORK / "dist" / EXE if args.skip_build else build_app()
    if not (app / "_internal" / "web" / "index.html").is_file():
        sys.exit("Bản dựng thiếu giao diện (_internal/web/index.html)")
    stage(app, args)
    common.check_architecture(STAGE)
    package = ROOT / "dist" / f"ChottoLauncher-{VERSION.rsplit('.', 1)[0]}-x64.msix"
    package.parent.mkdir(exist_ok=True)
    print("> makeappx pack ...")
    done = subprocess.run([str(common.sdk_tool("makeappx.exe")), "pack", "/o", "/d", str(STAGE), "/p", str(package)],
                          cwd=ROOT, capture_output=True, text=True, errors="replace")
    if done.returncode != 0:
        sys.exit(done.stdout[-4000:] + done.stderr[-4000:])
    if args.sign:
        common.sign(package, args.publisher)
    print(f"\nXong: {package} ({package.stat().st_size / 1e6:.1f} MB)")
    if args.inno:
        build_inno()
    return 0


def build_inno() -> None:
    """Bộ cài Inno từ CÙNG lần dựng PyInstaller (``launcher.iss``)."""
    candidates = [Path(base) / "Inno Setup 6" / "ISCC.exe" for base in (
        os.environ.get("ProgramFiles(x86)", ""), os.environ.get("ProgramFiles", ""),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "Programs"))]
    iscc = next((p for p in candidates if p.is_file()), None)
    if iscc is None:
        sys.exit("Chưa có Inno Setup 6 (winget install JRSoftware.InnoSetup)")
    short = VERSION.rsplit(".", 1)[0]
    common.run(iscc, "/Qp", f"/DAppVersion={short}", HERE / "launcher.iss")
    setup = ROOT / "dist" / f"ChottoLauncher-Setup-{short}.exe"
    print(f"Xong: {setup} ({setup.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    sys.exit(main())
