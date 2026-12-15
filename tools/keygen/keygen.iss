; Bộ cài CHOTTO Keygen (cho người bán). KHÔNG đóng kèm khóa ký.
[Setup]
AppId={{6F0B6C2E-9A57-4E0C-9B55-6B7B1D2F4C31}
AppName=CHOTTO Keygen
AppVersion=1.0.0
DefaultDirName={localappdata}\Programs\CHOTTO Keygen
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
OutputDir=..\..\dist
OutputBaseFilename=CHOTTO-Keygen-Setup
SetupIconFile=..\..\platforms\PC\windows\chotto.ico
Compression=lzma2
SolidCompression=yes

[Files]
Source: "..\..\build\keygen\dist\CHOTTO-Keygen\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{userprograms}\CHOTTO Keygen"; Filename: "{app}\CHOTTO-Keygen.exe"
Name: "{userdesktop}\CHOTTO Keygen"; Filename: "{app}\CHOTTO-Keygen.exe"

[Run]
Filename: "{app}\CHOTTO-Keygen.exe"; Description: "Mở CHOTTO Keygen"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{userappdata}\ChottoKeygen"
