; Chotto Launcher – bộ cài Windows (Inno Setup 6). Dựng bằng: python platforms/PC/windows/build_launcher_msix.py --sign --inno
; (dùng chung bản dựng PyInstaller build\launcher-msix\dist\ChottoLauncher với gói MSIX). Giao diện bộ cài tiếng Anh.
; Không cần quyền quản trị: cài vào thư mục của người dùng như CHOTTO.
#ifndef AppVersion
  #define AppVersion "1.0.3"
#endif

[Setup]
AppId={{28BC1DC1-D18E-456B-9CDA-28CE34822075}
AppName=Chotto Launcher
AppVersion={#AppVersion}
AppVerName=Chotto Launcher {#AppVersion}
AppPublisher=CHOTTO
DefaultDirName={localappdata}\Programs\Chotto Launcher
DisableProgramGroupPage=yes
DisableReadyPage=yes
PrivilegesRequired=lowest
OutputDir=..\..\..\dist
OutputBaseFilename=ChottoLauncher-Setup-{#AppVersion}
SetupIconFile=..\..\..\Launcher\web\assets\launcher.ico
UninstallDisplayIcon={app}\ChottoLauncher.exe
UninstallDisplayName=Chotto Launcher
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "..\..\..\build\launcher-msix\dist\ChottoLauncher\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; AppUserModelID khớp SetCurrentProcessExplicitAppUserModelID trong Launcher/main.py (ghim taskbar đúng một biểu tượng).
Name: "{autodesktop}\Chotto Launcher"; Filename: "{app}\ChottoLauncher.exe"; AppUserModelID: "Chotto.Security.Launcher"
Name: "{autoprograms}\Chotto Launcher"; Filename: "{app}\ChottoLauncher.exe"; AppUserModelID: "Chotto.Security.Launcher"

[Registry]
; Gia hạn vé ngầm mỗi lần đăng nhập Windows (không mở cửa sổ, xong thì thoát; xem RENEW_FLAG trong Launcher/main.py).
; Bản MSIX dùng desktop:StartupTask thay cho khóa này. Người dùng tắt được ở Task Manager > Startup apps.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "ChottoLauncherRenew"; ValueData: """{app}\ChottoLauncher.exe"" --renew"; Flags: uninsdeletevalue

[Run]
Filename: "{app}\ChottoLauncher.exe"; Description: "Launch Chotto Launcher"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Phiên đăng nhập (mã hóa DPAPI) + hồ sơ: gỡ cài = đăng xuất khỏi máy này. Vé đã gửi sang CHOTTO vẫn chạy tới hết hạn.
Type: filesandordirs; Name: "{localappdata}\ChottoLauncher"
Type: dirifempty; Name: "{app}"
