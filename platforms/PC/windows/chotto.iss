; CHOTTO – bộ cài Windows (Inno Setup 6). Biên dịch bằng platforms/PC/windows/build_windows.bat (cần đã có dist\CHOTTO).
; Luồng cho người dùng: bấm đúp Setup -> chọn thư mục -> Install -> Finish. Có sẵn biểu tượng trên Desktop. Giao diện bộ cài dùng tiếng Anh.
; Không cần quyền quản trị: cài vào thư mục của người dùng, đúng với việc CHOTTO ghi cấu hình vào HKCU.
#ifndef AppVersion
  #define AppVersion "1.6.1"
#endif

[Setup]
AppId={{7C1E4B52-5D0A-4F6B-9A83-2E4C5B9D1F70}
AppName=CHOTTO
AppVersion={#AppVersion}
AppVerName=CHOTTO {#AppVersion}
AppPublisher=CHOTTO
DefaultDirName={localappdata}\Programs\CHOTTO
DisableProgramGroupPage=yes
DisableReadyPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
OutputDir=..\..\..\dist
OutputBaseFilename=CHOTTO-Setup-{#AppVersion}
SetupIconFile=chotto.ico
UninstallDisplayIcon={app}\CHOTTO.exe
UninstallDisplayName=CHOTTO
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"

[Files]
Source: "pick_dir.ps1"; DestDir: "{tmp}"; Flags: dontcopy
Source: "..\..\..\dist\CHOTTO\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion
Source: "..\..\..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\..\..\THIRD_PARTY_NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autodesktop}\CHOTTO"; Filename: "{app}\CHOTTO.exe"; IconFilename: "{app}\CHOTTO.exe"
Name: "{autoprograms}\CHOTTO"; Filename: "{app}\CHOTTO.exe"; IconFilename: "{app}\CHOTTO.exe"

[Registry]
; chotto-link:// = Chotto Launcher mở app / gửi vé bản quyền (chotto/license.py). Khóa RIÊNG, không dùng ProgId ChottoURL.
Root: HKCU; Subkey: "Software\Classes\chotto-link"; ValueType: string; ValueName: ""; ValueData: "URL:CHOTTO Link"; Flags: uninsdeletekey
Root: HKCU; Subkey: "Software\Classes\chotto-link"; ValueType: string; ValueName: "URL Protocol"; ValueData: ""
Root: HKCU; Subkey: "Software\Classes\chotto-link\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: """{app}\CHOTTO.exe"",0"
Root: HKCU; Subkey: "Software\Classes\chotto-link\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\CHOTTO.exe"" ""%1"""

[Run]
Filename: "{app}\CHOTTO.exe"; Description: "Launch CHOTTO"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\CHOTTO.exe"; Parameters: "agent-stop"; Flags: runhidden; RunOnceId: "StopAgent"
Filename: "{app}\CHOTTO.exe"; Parameters: "uninstall"; Flags: runhidden; RunOnceId: "Unregister"
; AI Local: tắt llama-server còn chạy (chỉ bản nằm trong thư mục CHOTTO: _internal\llama_engine đóng sẵn hoặc local_ai cũ,
; không đụng llama.cpp khác của người dùng) để xóa được file.
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Get-Process llama-server -ErrorAction SilentlyContinue | Where-Object {{ $_.Path -like '{app}\*' -or $_.Path -like '{userappdata}\CHOTTO\local_ai\*' } | Stop-Process -Force"""; Flags: runhidden waituntilterminated; RunOnceId: "StopLocalAI"

[UninstallDelete]
; File do app tự tạo lúc chạy (Inno chỉ tự xóa file nó cài): model GGUF + engine llama.cpp + log. Bản dự phòng ở %APPDATA% cũng xóa.
Type: filesandordirs; Name: "{app}\local_ai"
; Dữ liệu người dùng (cấu hình, nhật ký, danh sách đen, Guardian...) nằm trong {app}\data; bản cũ ở %APPDATA%\CHOTTO.
; Gỡ cài đặt = xóa sạch, cài lại không còn gì.
Type: filesandordirs; Name: "{app}\data"
Type: filesandordirs; Name: "{userappdata}\CHOTTO"
Type: dirifempty; Name: "{app}"

[Code]
// Cài đè lên bản cũ: tắt agent đang chạy nền để file không bị khóa.
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
  OldExe, LegacyData: String;
begin
  if CurStep = ssInstall then
  begin
    LegacyData := ExpandConstant('{userappdata}\CHOTTO');
    OldExe := ExpandConstant('{app}\CHOTTO.exe');
    if FileExists(OldExe) then
    begin
      Exec(OldExe, 'agent-stop', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      // llama-server (AI Local) đang chạy giữ file trong {app}\_internal\llama_engine: tắt để chép đè được.
      Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -Command "Get-Process llama-server -ErrorAction SilentlyContinue | ' +
           'Where-Object { $_.Path -like ''' + ExpandConstant('{app}') + '\*'' } | Stop-Process -Force"',
           '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
      Sleep(1500);
      // Cập nhật từ bản cũ (dữ liệu ở %APPDATA%\CHOTTO): dời vào {app}\data để giữ cài đặt của người dùng.
      if DirExists(LegacyData) and not DirExists(ExpandConstant('{app}\data')) then
        RenameFile(LegacyData, ExpandConstant('{app}\data'));
    end
    else if DirExists(LegacyData) then
      // Cài mới (thư mục app đã bị xóa hoặc chưa từng có): dữ liệu sót lại của lần cài trước bỏ hết.
      DelTree(LegacyData, True, True, True);
  end;
end;

// Nút "Browse...": mở hộp thoại kiểu Explorer (thanh địa chỉ, thư mục hay dùng) thay cho hộp dạng cây của Inno Setup.
procedure BrowseClick(Sender: TObject);
var
  ResultCode: Integer;
  OutFile, Chosen: String;
  Lines: TArrayOfString;
begin
  ExtractTemporaryFile('pick_dir.ps1');
  OutFile := ExpandConstant('{tmp}\chotto_dir.txt');
  DeleteFile(OutFile);
  if Exec('powershell.exe',
          '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ' + AddQuotes(ExpandConstant('{tmp}\pick_dir.ps1')) +
          ' -Start ' + AddQuotes(WizardForm.DirEdit.Text) + ' -Out ' + AddQuotes(OutFile),
          '', SW_HIDE, ewWaitUntilTerminated, ResultCode) then
  begin
    if LoadStringsFromFile(OutFile, Lines) and (GetArrayLength(Lines) > 0) then
    begin
      Chosen := RemoveBackslashUnlessRoot(Trim(Lines[0]));
      if Chosen <> '' then
      begin
        // Cài vào thư mục con CHOTTO để file không lẫn với thư mục người dùng vừa chọn (và gỡ cài đặt không đụng tới file khác).
        if CompareText(ExtractFileName(Chosen), 'CHOTTO') <> 0 then
          Chosen := AddBackslash(Chosen) + 'CHOTTO';
        WizardForm.DirEdit.Text := Chosen;
      end;
    end;
  end
  else
  begin
    // Không chạy được PowerShell: dùng hộp chọn thư mục có sẵn của Inno Setup.
    Chosen := WizardForm.DirEdit.Text;
    if BrowseForFolder('Choose a folder to install CHOTTO', Chosen, True) then
      WizardForm.DirEdit.Text := Chosen;
  end;
end;

procedure InitializeWizard;
begin
  WizardForm.DirBrowseButton.OnClick := @BrowseClick;
end;
