; Instalator LinkGrabber (wersja .pyw) – Inno Setup 6.7
; Wymaga Pythona 3.10+ i FFmpeg: jeśli ich brak, instalator pobiera je z oficjalnych źródeł
; (python.org, GitHub/gyan.dev), sprawdza sumy SHA-256 i instaluje. Bez nich instalacja nie ruszy dalej.

#define AppName "LinkGrabber"
#define AppVersion "1.0.0"
#define AppAuthor "Dariusz Olszewski"

#define PyVer "3.15.2"
#define PyFile "python-3.15.2-amd64.exe"
#define PyUrl "https://www.python.org/ftp/python/3.15.2/python-3.15.2-amd64.exe"
#define PySha "06e225a228191b0f4d1dcf6905fbb21bf9f6970d13a2ec63137ab9bee76f15aa"

#define FfVer "9.1"
#define FfFile "ffmpeg-9.1-essentials_build.7z"
#define FfUrl "https://github.com/GyanD/codexffmpeg/releases/download/9.1/ffmpeg-9.1-essentials_build.7z"
#define FfSha "835b9a733445ba7a56a37a26cf7bde84e2f3ce7da2a8ec984276bb2abb1b922c"
; rozmiary plików w bajtach – tylko do wyliczenia pozostałego czasu pobierania
#define PySize "37694360"
#define FfSize "36671021"

[Setup]
AppId={{6F3B2C1E-8A4D-4E8B-9C2A-7D1E5B4A9F30}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppAuthor}
AppCopyright=© 2026 {#AppAuthor}
VersionInfoVersion={#AppVersion}.0
VersionInfoCompany={#AppAuthor}
VersionInfoDescription={#AppName} – instalator
DefaultDirName={autopf}\{#AppName}
; zawsze pytaj o folder, zawsze z propozycją C:\Program Files\LinkGrabber (także przy aktualizacji)
DisableDirPage=no
UsePreviousAppDir=no
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; dla wszystkich użytkowników, zawsze w C:\Program Files
PrivilegesRequired=admin
#ifdef TEST
; tylko wersja testowa: instalacja bez uprawnień administratora (/CURRENTUSER) do folderu testowego
PrivilegesRequiredOverridesAllowed=commandline
#endif
UsedUserAreasWarning=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=licencje.txt
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\assets\icon.ico
UninstallDisplayName={#AppName}
; zawsze jasny wygląd – niezależnie od trybu ciemnego Windows; duża grafika tylko na stronie powitalnej
WizardStyle=modern
WizardImageFile=grafika\panel-164.png,grafika\panel-246.png,grafika\panel-328.png
WizardSmallImageFile=grafika\logo-55.png,grafika\logo-83.png,grafika\logo-110.png
DisableWelcomePage=no
WizardBackColor=#fcfaf7
ArchiveExtraction=enhanced/nopassword
Compression=lzma2/ultra64
SolidCompression=yes
OutputDir=.
OutputBaseFilename=LinkGrabber-{#AppVersion}-Setup
CloseApplications=no

[Messages]
pl.WizardSelectTasks=Skrót na pulpicie
pl.SelectTasksDesc=Czy utworzyć skrót do programu LinkGrabber na pulpicie?
pl.SelectTasksLabel2=Zaznacz pole poniżej, jeśli chcesz mieć skrót do programu [name] na pulpicie, i kliknij Dalej.
en.WizardSelectTasks=Desktop shortcut
en.SelectTasksDesc=Do you want a LinkGrabber shortcut on the desktop?
en.SelectTasksLabel2=Tick the box below if you want a [name] shortcut on the desktop, then click Next.

[Languages]
Name: "pl"; MessagesFile: "compiler:Languages\Polish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
pl.Need=Brakuje składników potrzebnych do działania programu.%nZostaną pobrane z oficjalnych źródeł i zainstalowane:
en.Need=Components required by the program are missing.%nThey will be downloaded from official sources and installed:
pl.NeedPython=Python {#PyVer} (python.org, ok. 36 MB)
en.NeedPython=Python {#PyVer} (python.org, about 36 MB)
pl.NeedFfmpeg=FFmpeg {#FfVer} (gyan.dev przez GitHub, ok. 35 MB)
en.NeedFfmpeg=FFmpeg {#FfVer} (gyan.dev via GitHub, about 35 MB)
pl.NeedLibs=Biblioteki: yt-dlp, Pillow, pystray, tkinterdnd2, darkdetect, sv-ttk, paramiko (PyPI)
en.NeedLibs=Libraries: yt-dlp, Pillow, pystray, tkinterdnd2, darkdetect, sv-ttk, paramiko (PyPI)
pl.FoundPython=Python: znaleziono %1
en.FoundPython=Python: found %1
pl.FoundFfmpeg=FFmpeg: znaleziono %1
en.FoundFfmpeg=FFmpeg: found %1
pl.DownloadFailed=Nie udało się pobrać wymaganych składników:%n%1%n%nSprawdź połączenie z internetem i kliknij „Instaluj”, aby spróbować ponownie.
en.DownloadFailed=Could not download the required components:%n%1%n%nCheck your internet connection and click “Install” to try again.
pl.InstallingPython=Instalowanie Pythona {#PyVer}…
en.InstallingPython=Installing Python {#PyVer}…
pl.InstallingPythonDesc=Python instaluje się w tle. To może potrwać 1–2 minuty – instalator działa, nie zamykaj go.
en.InstallingPythonDesc=Python is being installed in the background. This may take 1–2 minutes – the installer is working, don't close it.
pl.DownloadingTitle=Pobieranie składników z internetu
en.DownloadingTitle=Downloading components from the internet
pl.DownloadingDesc=Instalator pobiera brakujące składniki z oficjalnych stron (razem do ok. 70 MB). Przy wolnym łączu może to potrwać kilka minut – postęp widać poniżej, instalator się nie zawiesił.
en.DownloadingDesc=The installer is downloading the missing components from their official sites (up to about 70 MB in total). On a slow connection this may take a few minutes – the progress is shown below, the installer has not frozen.
pl.PythonFailed=Nie udało się zainstalować Pythona (kod %1).%n%nKliknij „Instaluj”, aby spróbować ponownie.
en.PythonFailed=Python could not be installed (code %1).%n%nClick “Install” to try again.
pl.ExtractingFfmpeg=Rozpakowywanie FFmpeg…
en.ExtractingFfmpeg=Extracting FFmpeg…
pl.DlRemaining=Pozostało ok. %1  ·  %2
en.DlRemaining=About %1 left  ·  %2
pl.DlStarting=Łączenie…
en.DlStarting=Connecting…
pl.PipStatus=%1  ·  trwa %2
en.PipStatus=%1  ·  %2 so far
pl.PipStatusNoSpeed=Trwa %1
en.PipStatusNoSpeed=%1 so far
pl.MinSec=%1 min %2 s
en.MinSec=%1 min %2 s
pl.Sec=%1 s
en.Sec=%1 s
pl.Details=Szczegóły ▾
en.Details=Details ▾
pl.HideDetails=Ukryj szczegóły ▴
en.HideDetails=Hide details ▴
pl.DetDone=gotowe: %1
en.DetDone=done: %1
pl.InstallingLibs=Pobieranie bibliotek z internetu (PyPI) – może potrwać kilka minut…
en.InstallingLibs=Downloading libraries from the internet (PyPI) – may take a few minutes…
pl.LibsFailed=Nie udało się zainstalować bibliotek Pythona (kod %1).%nSzczegóły: %2%n%nSpróbować ponownie?
en.LibsFailed=The Python libraries could not be installed (code %1).%nDetails: %2%n%nTry again?
pl.FfmpegFailed=Nie udało się rozpakować FFmpeg:%n%1%n%nSpróbować ponownie?
en.FfmpegFailed=FFmpeg could not be extracted:%n%1%n%nTry again?
pl.AppRunning=LinkGrabber jest uruchomiony (może być schowany w zasobniku obok zegara).%n%nZamknij go, a potem kliknij OK.
en.AppRunning=LinkGrabber is running (it may be hidden in the tray next to the clock).%n%nClose it, then click OK.
pl.RemoveDownloads=Usunąć też folder z pobranymi materiałami?%n%n%1%n%nZostanie usunięty cały ten folder ze wszystkim, co jest w środku. Tego nie da się cofnąć.%n%nDane programu i baza linków są usuwane zawsze.
en.RemoveDownloads=Also remove the folder with downloaded files?%n%n%1%n%nThe whole folder and everything in it will be deleted. This cannot be undone.%n%nProgram data and the link database are always removed.
pl.DownloadsKept=Folder pobranych materiałów to folder systemowy, więc nie został usunięty:%n%n%1
en.DownloadsKept=The download folder is a system folder, so it was not deleted:%n%n%1
pl.DesktopIcon=Tak, utwórz skrót na pulpicie
en.DesktopIcon=Yes, create a desktop shortcut
pl.Licenses=Licencje komponentów
en.Licenses=Component licenses
pl.Manual=Instrukcja (PDF)
en.Manual=Manual (PDF, Polish)
pl.Why=Dlaczego LinkGrabber (PDF)
en.Why=Why LinkGrabber (PDF, Polish)

[Tasks]
Name: "desktopicon"; Description: "{cm:DesktopIcon}"

[Files]
Source: "..\LinkGrabber.pyw"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\requirements.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\*"; DestDir: "{app}\assets"; Excludes: "*-zrodlo.webp"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "licencje.txt"; DestDir: "{app}"; DestName: "LICENCJE.txt"; Flags: ignoreversion
Source: "LinkGrabber-instrukcja.pdf"; DestDir: "{app}"; Flags: ignoreversion
Source: "LinkGrabber-dlaczego.pdf"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\serwer\lg_relay.py"; DestDir: "{app}\serwer"; Flags: ignoreversion
Source: "..\serwer\lgdb.py"; DestDir: "{app}\serwer"; Flags: ignoreversion
Source: "..\serwer\lg-relay.service"; DestDir: "{app}\serwer"; Flags: ignoreversion
Source: "..\serwer\instaluj.sh"; DestDir: "{app}\serwer"; Flags: ignoreversion
Source: "..\serwer\INSTRUKCJA.md"; DestDir: "{app}\serwer"; Flags: ignoreversion
Source: "..\serwer\ikona.png"; DestDir: "{app}\serwer"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{code:PythonW}"; Parameters: """{app}\LinkGrabber.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\icon.ico"; AppUserModelID: "{#AppName}"; Comment: "{#AppName} {#AppVersion}"
Name: "{autoprograms}\{#AppName} – {cm:Licenses}"; Filename: "{app}\LICENCJE.txt"
Name: "{autoprograms}\{#AppName} – {cm:Manual}"; Filename: "{app}\LinkGrabber-instrukcja.pdf"
Name: "{autoprograms}\{#AppName} – {cm:Why}"; Filename: "{app}\LinkGrabber-dlaczego.pdf"
Name: "{autodesktop}\{#AppName}"; Filename: "{code:PythonW}"; Parameters: """{app}\LinkGrabber.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\assets\icon.ico"; AppUserModelID: "{#AppName}"; Tasks: desktopicon

[Run]
Filename: "{code:PythonW}"; Parameters: """{app}\LinkGrabber.pyw"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: postinstall nowait skipifsilent runasoriginaluser

[UninstallDelete]
Type: filesandordirs; Name: "{app}\ffmpeg"
Type: filesandordirs; Name: "{app}\lib"
Type: filesandordirs; Name: "{userappdata}\{#AppName}\lib"
Type: filesandordirs; Name: "{app}\__pycache__"
Type: files; Name: "{app}\instalacja-bibliotek.log"

[Code]
var
  PyExeW: String;          // pythonw.exe użyty przez skróty
  NeedPython, NeedFfmpeg: Boolean;
  FoundFfmpeg: String;
  DownloadPage: TDownloadWizardPage;
  ProgressPage: TOutputProgressWizardPage;

{ ---------- Python ---------- }

function PyMinor(Key: String): Integer;
var
  S: String;
  I: Integer;
begin
  Result := -1;
  if Copy(Key, 1, 2) <> '3.' then
    Exit;
  S := Copy(Key, 3, Length(Key));
  I := 1;
  while (I <= Length(S)) and (S[I] >= '0') and (S[I] <= '9') do
    I := I + 1;
  if I <= Length(S) then
    Exit;   // „3.13t”, „3.12-32” itp. – pomijamy
  Result := StrToIntDef(S, -1);
end;

function PythonFromKey(Root: Integer; Key: String): String;
var
  P: String;
begin
  Result := '';
  if not RegQueryStringValue(Root, Key + '\InstallPath', 'WindowedExecutablePath', P) then
    if RegQueryStringValue(Root, Key + '\InstallPath', '', P) then
      P := AddBackslash(P) + 'pythonw.exe';
  if (P <> '') and FileExists(P) and FileExists(ExtractFilePath(P) + 'Lib\tkinter\__init__.py') then
    Result := P;
end;

function FindPython: String;
var
  Roots: array[0..2] of Integer;
  Names: TArrayOfString;
  R, I, M, Best: Integer;
  P: String;
begin
  Result := '';
  Best := -1;
  Roots[0] := HKCU; Roots[1] := HKLM64; Roots[2] := HKLM32;
  for R := 0 to 2 do
    if RegGetSubkeyNames(Roots[R], 'Software\Python\PythonCore', Names) then
      for I := 0 to GetArrayLength(Names) - 1 do begin
        M := PyMinor(Names[I]);
        if M >= 10 then begin
          P := PythonFromKey(Roots[R], 'Software\Python\PythonCore\' + Names[I]);
          if (P <> '') and (M > Best) then begin
            Best := M;
            Result := P;
          end;
        end;
      end;
end;

function PythonW(Param: String): String;
begin
  if PyExeW = '' then
    PyExeW := FindPython;
  Result := PyExeW;
end;

function PythonConsole: String;
begin
  Result := ExtractFilePath(PythonW('')) + 'python.exe';
end;

{ ---------- FFmpeg ---------- }

function FindFfmpeg: String;
var
  F, G: TFindRec;
  Pkgs, C: String;
begin
  Result := FileSearch('ffmpeg.exe', GetEnv('PATH'));
  if Result <> '' then Exit;
  C := ExpandConstant('{localappdata}\Microsoft\WinGet\Links\ffmpeg.exe');
  if FileExists(C) then begin Result := C; Exit; end;
  if FileExists('C:\ffmpeg\bin\ffmpeg.exe') then begin Result := 'C:\ffmpeg\bin\ffmpeg.exe'; Exit; end;
  // FFmpeg z winget (np. Gyan.FFmpeg): Packages\*FFmpeg*\<wersja>\bin\ffmpeg.exe
  Pkgs := ExpandConstant('{localappdata}\Microsoft\WinGet\Packages\');
  if FindFirst(Pkgs + '*FFmpeg*', F) then
    try
      repeat
        if FindFirst(Pkgs + F.Name + '\*', G) then
          try
            repeat
              C := Pkgs + F.Name + '\' + G.Name + '\bin\ffmpeg.exe';
              if (G.Name <> '.') and (G.Name <> '..') and FileExists(C) then begin
                Result := C;
                Exit;
              end;
            until not FindNext(G);
          finally
            FindClose(G);
          end;
      until not FindNext(F);
    finally
      FindClose(F);
    end;
end;

function FfmpegInApp(Dir: String): Boolean;
var
  F: TFindRec;
begin
  Result := False;
  if FindFirst(AddBackslash(Dir) + 'ffmpeg\*', F) then
    try
      repeat
        if (F.Name <> '.') and (F.Name <> '..') and
           FileExists(AddBackslash(Dir) + 'ffmpeg\' + F.Name + '\bin\ffmpeg.exe') then begin
          Result := True;
          Exit;
        end;
      until not FindNext(F);
    finally
      FindClose(F);
    end;
end;

{ ---------- kreator ---------- }

function AppIsRunning: Boolean;
begin
  Result := FindWindowByWindowName('{#AppName}') <> 0;
end;

function InitializeSetup: Boolean;
begin
  while AppIsRunning do
    // w trybie cichym (/SUPPRESSMSGBOXES) odpowiedź „Anuluj” – inaczej pętla nie skończyłaby się nigdy
    if SuppressibleMsgBox(CustomMessage('AppRunning'), mbInformation, MB_OKCANCEL, IDCANCEL) = IDCANCEL then begin
      Result := False;
      Exit;
    end;
  Result := True;
end;

{ ---------- postęp pobierania: na wierzchu tylko czas i prędkość, reszta pod „Szczegóły” ---------- }

var
  SpTick0, SpTick: DWord;          // pomiar prędkości (wygładzony)
  SpLastBytes: Int64;
  SpSpeed: Extended;               // bajty na sekundę
  DlTotal, DlDoneFiles, DlCurMax: Int64;
  DlCur, DlCaption: String;
  DlDetailsBtn, PipDetailsBtn: TNewButton;
  DlMemo, PipMemo: TNewMemo;
  DlInfo: TNewStaticText;          // „Pozostało ok. … · … MB/s” – zamiast etykiety Inno, która pokazuje nazwę pliku
  PipBase, PipLastN, PipLastM: Int64;
  PipNoRaw: Boolean;

function GetTickCount: DWord; external 'GetTickCount@kernel32.dll stdcall';

procedure SpeedReset;
begin
  SpTick0 := GetTickCount;
  SpTick := SpTick0;
  SpLastBytes := 0;
  SpSpeed := 0;
end;

{ Bytes – ile pobrano od początku. Prędkość liczona co pół sekundy. }
procedure SpeedUpdate(Bytes: Int64);
var
  Now: DWord;
  Inst: Extended;
begin
  Now := GetTickCount;
  if Now - SpTick < 500 then
    Exit;
  Inst := (Bytes - SpLastBytes) * 1000.0 / (Now - SpTick);
  if SpSpeed <= 0 then
    SpSpeed := Inst
  else
    SpSpeed := SpSpeed * 0.7 + Inst * 0.3;
  SpTick := Now;
  SpLastBytes := Bytes;
end;

function FmtDur(Secs: Integer): String;
begin
  if Secs < 0 then Secs := 0;
  if Secs >= 60 then
    Result := FmtMessage(CustomMessage('MinSec'), [IntToStr(Secs div 60), IntToStr(Secs mod 60)])
  else
    Result := FmtMessage(CustomMessage('Sec'), [IntToStr(Secs)]);
end;

function FmtSpeed(Bps: Extended): String;
begin
  if Bps >= 1048576 then
    Result := Format('%.1f MB/s', [Bps / 1048576])
  else
    Result := Format('%d KB/s', [Round(Bps / 1024)]);
end;

procedure AddDetail(M: TNewMemo; S: String);
begin
  if M = nil then Exit;
  M.Lines.Add(S);
  M.SelStart := Length(M.Text);   // przewiń na koniec
end;

procedure ToggleDetails(B: TNewButton; M: TNewMemo);
begin
  M.Visible := not M.Visible;
  if M.Visible then
    B.Caption := CustomMessage('HideDetails')
  else
    B.Caption := CustomMessage('Details');
end;

procedure DlDetailsClick(Sender: TObject);
begin
  ToggleDetails(DlDetailsBtn, DlMemo);
end;

procedure PipDetailsClick(Sender: TObject);
begin
  ToggleDetails(PipDetailsBtn, PipMemo);
end;

{ Przycisk „Szczegóły” (z prawej) i zwinięte pole z dziennikiem pod nim. }
procedure MakeDetails(Parent: TWinControl; Top: Integer; var B: TNewButton; var M: TNewMemo; OnClick: TNotifyEvent);
begin
  B := TNewButton.Create(WizardForm);
  B.Parent := Parent;
  B.Caption := CustomMessage('HideDetails');
  B.Width := WizardForm.CalculateButtonWidth([CustomMessage('Details'), CustomMessage('HideDetails')]);
  B.Height := WizardForm.CancelButton.Height;
  B.Top := Top;
  B.Left := Parent.ClientWidth - B.Width;
  B.Anchors := [akTop, akRight];
  B.Caption := CustomMessage('Details');
  B.OnClick := OnClick;
  M := TNewMemo.Create(WizardForm);
  M.Parent := Parent;
  M.Top := B.Top + B.Height + ScaleY(8);
  M.Left := 0;
  M.Width := Parent.ClientWidth;
  M.Height := Parent.ClientHeight - M.Top;
  M.Anchors := [akLeft, akTop, akRight, akBottom];
  M.ReadOnly := True;
  M.ScrollBars := ssVertical;
  M.WordWrap := False;
  M.Visible := False;
end;

function OnDownloadProgress(const Url, FileName: String; const Progress, ProgressMax: Int64): Boolean;
var
  Left: Int64;
begin
  if FileName <> DlCur then begin
    if DlCur <> '' then begin
      DlDoneFiles := DlDoneFiles + DlCurMax;
      AddDetail(DlMemo, FmtMessage(CustomMessage('DetDone'), [DlCur]));
    end;
    DlCur := FileName;
    DlCurMax := 0;
    AddDetail(DlMemo, FileName + '  ←  ' + Url);
  end;
  if ProgressMax > 0 then
    DlCurMax := ProgressMax;
  SpeedUpdate(DlDoneFiles + Progress);
  if SpSpeed > 0 then begin
    Left := DlTotal - DlDoneFiles - Progress;
    if Left < ProgressMax - Progress then
      Left := ProgressMax - Progress;
    DlCaption := FmtMessage(CustomMessage('DlRemaining'), [FmtDur(Round(Left / SpSpeed)), FmtSpeed(SpSpeed)]);
  end else
    DlCaption := CustomMessage('DlStarting');
  DlInfo.Caption := DlCaption;
  Result := True;
end;

{ ---------- grafika tylko na stronie powitalnej: strona końcowa bez panelu, teksty na całą szerokość }
function PlaceFull(Ctrl: TControl; Top: Integer): Integer;
begin
  Ctrl.Left := ScaleX(24);
  Ctrl.Width := WizardForm.FinishedPage.ClientWidth - ScaleX(48);
  Ctrl.Top := Top;
  if Ctrl is TNewStaticText then
    WizardForm.AdjustLabelHeight(TNewStaticText(Ctrl));
  Result := Ctrl.Top + Ctrl.Height;
end;

procedure LayoutFinished;
var
  Y: Integer;
begin
  Y := PlaceFull(WizardForm.FinishedHeadingLabel, WizardForm.FinishedHeadingLabel.Top);
  Y := PlaceFull(WizardForm.FinishedLabel, Y + ScaleY(12));
  if WizardForm.RunList.Visible then
    Y := PlaceFull(WizardForm.RunList, Y + ScaleY(12));
  if WizardForm.YesRadio.Visible then begin
    Y := PlaceFull(WizardForm.YesRadio, Y + ScaleY(12));
    PlaceFull(WizardForm.NoRadio, Y + ScaleY(4));
  end;
end;

procedure CurPageChanged(CurPageID: Integer);
begin
  if CurPageID = wpFinished then
    LayoutFinished;
end;

procedure InitializeWizard;
begin
  WizardForm.WizardBitmapImage2.Visible := False;
  DownloadPage := CreateDownloadPage(CustomMessage('DownloadingTitle'), CustomMessage('DownloadingDesc'), @OnDownloadProgress);
  DownloadPage.ShowBaseNameInsteadOfUrl := True;
  DlInfo := TNewStaticText.Create(WizardForm);
  DlInfo.Parent := DownloadPage.Surface;
  DlInfo.Left := DownloadPage.Msg2Label.Left;
  DlInfo.Top := DownloadPage.Msg2Label.Top;
  DlInfo.Width := DownloadPage.Msg2Label.Width;
  DlInfo.Anchors := [akLeft, akTop, akRight];
  DlInfo.AutoSize := False;
  DlInfo.Height := DownloadPage.Msg2Label.Height;
  DownloadPage.Msg2Label.Visible := False;
  MakeDetails(DownloadPage.Surface, DownloadPage.AbortButton.Top, DlDetailsBtn, DlMemo, @DlDetailsClick);
  ProgressPage := CreateOutputProgressPage(SetupMessage(msgWizardPreparing), CustomMessage('InstallingPythonDesc'));
  MakeDetails(WizardForm.InstallingPage, WizardForm.ProgressGauge.Top + WizardForm.ProgressGauge.Height + ScaleY(12),
    PipDetailsBtn, PipMemo, @PipDetailsClick);
  PipDetailsBtn.Visible := False;
end;

procedure Detect;
begin
  begin
    PyExeW := FindPython;
    NeedPython := PyExeW = '';
    FoundFfmpeg := FindFfmpeg;
    NeedFfmpeg := (FoundFfmpeg = '') and not FfmpegInApp(WizardDirValue);
#ifdef TEST
    // wersja testowa: udaje komputer bez Pythona i FFmpeg
    NeedPython := True;
    NeedFfmpeg := True;
    FoundFfmpeg := '';
#endif
    Log(Format('Python: %s (potrzebny: %d), FFmpeg: %s (potrzebny: %d)', [PyExeW, Ord(NeedPython), FoundFfmpeg, Ord(NeedFfmpeg)]));
  end;
end;


function UpdateReadyMemo(Space, NewLine, MemoUserInfoInfo, MemoDirInfo, MemoTypeInfo,
  MemoComponentsInfo, MemoGroupInfo, MemoTasksInfo: String): String;
var
  S: String;
begin
  Detect;
  S := MemoDirInfo + NewLine;
  if MemoTasksInfo <> '' then
    S := S + NewLine + MemoTasksInfo + NewLine;
  S := S + NewLine;
  if NeedPython or NeedFfmpeg then begin
    S := S + CustomMessage('Need') + NewLine;
    if NeedPython then S := S + Space + CustomMessage('NeedPython') + NewLine;
    if NeedFfmpeg then S := S + Space + CustomMessage('NeedFfmpeg') + NewLine;
    S := S + NewLine;
  end;
  if not NeedPython then
    S := S + FmtMessage(CustomMessage('FoundPython'), [PyExeW]) + NewLine;
  if (not NeedFfmpeg) and (FoundFfmpeg <> '') then
    S := S + FmtMessage(CustomMessage('FoundFfmpeg'), [FoundFfmpeg]) + NewLine;
  S := S + CustomMessage('NeedLibs') + NewLine;
  Result := S;
end;

function InstallPython: Boolean;
var
  Code: Integer;
begin
  ProgressPage.SetText(CustomMessage('InstallingPython'), '');
  ProgressPage.ProgressBar.Style := npbstMarquee;
  ProgressPage.Show;
  try
#ifdef TEST
    Code := 0;
    Result := FileExists(ExpandConstant('{tmp}\{#PyFile}'));   // test: bez uruchamiania instalatora Pythona
    Log('TEST: instalator Pythona pobrany: ' + IntToStr(Ord(Result)));
    if not Result then
#endif
    Result := Exec(ExpandConstant('{tmp}\{#PyFile}'),
      '/quiet InstallAllUsers=' + IntToStr(Ord(IsAdminInstallMode)) + ' PrependPath=1 Include_launcher=1 Include_tcltk=1 Include_pip=1 ' +
      'Include_test=0 Include_doc=0 Include_dev=0 Shortcuts=1',
      '', SW_HIDE, ewWaitUntilTerminated, Code) and ((Code = 0) or (Code = 3010));
  finally
    ProgressPage.Hide;
  end;
  if Result then begin
    PyExeW := FindPython;
    Result := PyExeW <> '';
  end;
  if not Result then
    SuppressibleMsgBox(FmtMessage(CustomMessage('PythonFailed'), [IntToStr(Code)]), mbCriticalError, MB_OK, IDOK);
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID <> wpReady then
    Exit;
  Detect;   // ponownie – w trybie cichym strona podsumowania nie jest budowana
  if not (NeedPython or NeedFfmpeg) then
    Exit;
  DownloadPage.Clear;
  DlTotal := 0;
  DlDoneFiles := 0;
  DlCur := '';
  if NeedPython and not FileExists(ExpandConstant('{tmp}\{#PyFile}')) then begin
    DownloadPage.Add('{#PyUrl}', '{#PyFile}', '{#PySha}');
    DlTotal := DlTotal + {#PySize};
  end;
  if NeedFfmpeg and not FileExists(ExpandConstant('{tmp}\{#FfFile}')) then begin
    DownloadPage.Add('{#FfUrl}', '{#FfFile}', '{#FfSha}');
    DlTotal := DlTotal + {#FfSize};
  end;
  DlInfo.Caption := CustomMessage('DlStarting');
  SpeedReset;
  DownloadPage.Show;
  try
    try
      DownloadPage.Download;
      if DlCur <> '' then
        AddDetail(DlMemo, FmtMessage(CustomMessage('DetDone'), [DlCur]));
      Log('Pobrano składniki do ' + ExpandConstant('{tmp}'));
    except
      if not DownloadPage.AbortedByUser then
        SuppressibleMsgBox(FmtMessage(CustomMessage('DownloadFailed'), [DownloadPage.LastBaseNameOrUrl + ': ' +
          GetExceptionMessage]), mbCriticalError, MB_OK, IDOK);
      Result := False;
      Exit;
    end;
  finally
    DownloadPage.Hide;
  end;
  if NeedPython then begin
    Result := InstallPython;
    if Result then
      NeedPython := False;
  end;
end;

{ ---------- po skopiowaniu plików: FFmpeg i biblioteki ---------- }

procedure Status(Msg: String; Marquee: Boolean);
begin
  WizardForm.StatusLabel.Caption := Msg;
  WizardForm.FilenameLabel.Caption := '';
  if Marquee then
    WizardForm.ProgressGauge.Style := npbstMarquee
  else
    WizardForm.ProgressGauge.Style := npbstNormal;
end;

function OnExtract(const ArchiveName, FileName: String; const Progress, ProgressMax: Int64): Boolean;
begin
  if ProgressMax > 0 then
    WizardForm.ProgressGauge.Position := Round(Progress * WizardForm.ProgressGauge.Max / ProgressMax);
  Result := True;
end;

procedure InstallFfmpeg;
var
  Done: Boolean;
begin
  Done := False;
  repeat
    Status(CustomMessage('ExtractingFfmpeg'), False);
    try
      ExtractArchive(ExpandConstant('{tmp}\{#FfFile}'), ExpandConstant('{app}\ffmpeg'), '', True, @OnExtract);
      Done := FfmpegInApp(ExpandConstant('{app}'));
      if not Done then
        RaiseException('ffmpeg.exe');
    except
      if SuppressibleMsgBox(FmtMessage(CustomMessage('FfmpegFailed'), [GetExceptionMessage]),
         mbError, MB_YESNO, IDNO) = IDNO then
        Done := True;
    end;
  until Done;
end;

{ Każda linia z pip trafia do dziennika, a czytelne kroki („Downloading yt_dlp… (3.2 MB)”) pod pasek postępu –
  przy wolnym łączu widać, że instalator pracuje, a nie stoi. }
procedure OnPipLine(const S: String; const Error, FirstLine: Boolean);
var
  L, R: String;
  I: Integer;
  N, M: Int64;
begin
  L := Trim(S);
  if Pos('Progress ', L) = 1 then begin
    // --progress-bar raw: „Progress 262144 of 3201786” – bajty bieżącego pliku
    R := Copy(L, 10, Length(L));
    I := Pos(' of ', R);
    if I > 0 then begin
      N := StrToInt64Def(Copy(R, 1, I - 1), 0);
      M := StrToInt64Def(Copy(R, I + 4, Length(R)), 0);
      if (N < PipLastN) or (M <> PipLastM) then
        PipBase := PipBase + PipLastN;      // zaczął się następny plik
      PipLastN := N;
      PipLastM := M;
      SpeedUpdate(PipBase + N);
    end;
  end else begin
    SaveStringToFile(ExpandConstant('{app}\instalacja-bibliotek.log'), S + #13#10, True);
    if L <> '' then
      AddDetail(PipMemo, L);
    if Pos('invalid choice', L) > 0 then
      PipNoRaw := True;                     // stary pip bez „--progress-bar raw”
  end;
  if SpSpeed > 0 then
    WizardForm.FilenameLabel.Caption := FmtMessage(CustomMessage('PipStatus'), [FmtSpeed(SpSpeed),
      FmtDur((GetTickCount - SpTick0) div 1000)])
  else
    WizardForm.FilenameLabel.Caption := FmtMessage(CustomMessage('PipStatusNoSpeed'), [FmtDur(
      (GetTickCount - SpTick0) div 1000)]);
end;

function RunPipWith(Extra, Bar: String; var Code: Integer): Boolean;
begin
  PipBase := 0;
  PipLastN := 0;
  PipLastM := 0;
  // -u: bez buforowania, żeby linie pojawiały się na bieżąco
  Result := ExecAndLogOutput(PythonConsole, '-u -m pip install --disable-pip-version-check --no-warn-script-location ' +
    '--progress-bar ' + Bar + ' --upgrade ' + Extra + ' -r "' + ExpandConstant('{app}\requirements.txt') + '"',
    ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code, @OnPipLine) and (Code = 0);
end;

function RunPip(Extra: String; var Code: Integer): Boolean;
begin
  PipNoRaw := False;
  Result := RunPipWith(Extra, 'raw', Code);
  if (not Result) and PipNoRaw then
    Result := RunPipWith(Extra, 'off', Code);
end;

function LibsWork: Boolean;
var
  Code: Integer;
begin
  Result := Exec(PythonConsole, '-c "import yt_dlp, PIL, pystray, tkinterdnd2, darkdetect, tkinter"',
    ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

procedure InstallLibs;
var
  Code: Integer;
  Done: Boolean;
begin
  Done := False;
  repeat
    Status(CustomMessage('InstallingLibs'), True);
    SpeedReset;
    PipDetailsBtn.Visible := True;
    // Python dla wszystkich użytkowników bywa tylko do odczytu – wtedy biblioteki do profilu (--user)
    if not RunPip('', Code) then
      RunPip('--user', Code);
    Log(Format('pip: kod %d', [Code]));
    if LibsWork then
      Done := True
    else if SuppressibleMsgBox(FmtMessage(CustomMessage('LibsFailed'), [IntToStr(Code),
        ExpandConstant('{app}\instalacja-bibliotek.log')]), mbError, MB_YESNO, IDNO) = IDNO then
      Done := True;
  until Done;
  Status('', False);
  PipDetailsBtn.Visible := False;
  PipMemo.Visible := False;
  PipDetailsBtn.Caption := CustomMessage('Details');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    if NeedFfmpeg then
      InstallFfmpeg;
    InstallLibs;
  end;
end;

{ ---------- odinstalowanie ---------- }

procedure RemoveAutostart;
var
  V: String;
begin
  // wpis autostartu programu (Ustawienia → „Uruchamiaj z systemem Windows”)
  if RegQueryStringValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'LinkGrabber', V) then
    if Pos(Lowercase(ExpandConstant('{app}')), Lowercase(V)) > 0 then
      RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'LinkGrabber');
end;

function InitializeUninstall: Boolean;
begin
  while AppIsRunning do
    if SuppressibleMsgBox(CustomMessage('AppRunning'), mbInformation, MB_OKCANCEL, IDCANCEL) = IDCANCEL then begin
      Result := False;
      Exit;
    end;
  Result := True;
end;

{ Folder pobierania z ustawień programu (wybiera go użytkownik) – '' gdy brak. }
function DownloadFolder(const Cfg: String): String;
var
  L: TArrayOfString;
  I, P: Integer;
  S: String;
begin
  Result := '';
  if not LoadStringsFromFile(Cfg, L) then
    Exit;
  for I := 0 to GetArrayLength(L) - 1 do begin
    S := Trim(L[I]);
    if Pos('"folder":', S) = 1 then begin
      S := Trim(Copy(S, 10, Length(S)));
      if (Length(S) > 0) and (S[Length(S)] = ',') then
        S := Copy(S, 1, Length(S) - 1);
      if (Length(S) >= 2) and (S[1] = '"') and (S[Length(S)] = '"') then begin
        S := Copy(S, 2, Length(S) - 2);
        StringChangeEx(S, '\\', #1, True);
        StringChangeEx(S, '\"', '"', True);
        StringChangeEx(S, '\/', '/', True);
        StringChangeEx(S, #1, '\', True);
        Result := RemoveBackslashUnlessRoot(S);
      end;
      Exit;
    end;
  end;
end;

{ Folder systemowy (dysk, profil, Pulpit, Dokumenty, Pobrane, Muzyka, Wideo, Obrazy, Windows, Program Files)
  nigdy nie jest usuwany w całości. }
function IsSystemFolder(const F: String): Boolean;
var
  U: String;
begin
  U := ExpandConstant('{%USERPROFILE}');
  Result := (Length(F) <= 3) or
    (CompareText(F, U) = 0) or
    (CompareText(F, U + '\Downloads') = 0) or
    (CompareText(F, U + '\Music') = 0) or
    (CompareText(F, U + '\Videos') = 0) or
    (CompareText(F, U + '\Pictures') = 0) or
    (CompareText(F, ExpandConstant('{userdocs}')) = 0) or
    (CompareText(F, ExpandConstant('{userdesktop}')) = 0) or
    (CompareText(F, ExpandConstant('{win}')) = 0) or
    (CompareText(F, ExpandConstant('{commonpf}')) = 0) or
    (CompareText(F, ExpandConstant('{userappdata}')) = 0) or
    (CompareText(F, ExpandConstant('{localappdata}')) = 0) or
    (CompareText(F, ExpandConstant('{app}')) = 0);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  A, F: String;
begin
  if CurUninstallStep = usUninstall then
    RemoveAutostart;
  if CurUninstallStep = usPostUninstall then begin
    A := ExpandConstant('{userappdata}\{#AppName}');
#ifdef TEST
    { test: dane z folderu testowego, nie prawdziwe dane użytkownika }
    A := ExpandConstant('{param:TESTDATA|}');
    if A = '' then Exit;
#endif
    F := DownloadFolder(A + '\ustawienia.json');
    if (F <> '') and DirExists(F) then begin
      if IsSystemFolder(F) then
        SuppressibleMsgBox(FmtMessage(CustomMessage('DownloadsKept'), [F]), mbInformation, MB_OK, IDOK)
      else if SuppressibleMsgBox(FmtMessage(CustomMessage('RemoveDownloads'), [F]), mbConfirmation,
          MB_YESNO or MB_DEFBUTTON1, IDNO) = IDYES then
        DelTree(F, True, True, True);
    end;
    { dane programu i baza linków – zawsze }
    DelTree(A, True, True, True);
    DelTree(ExpandConstant('{app}'), True, True, True);
  end;
end;
