; Instalator LinkGrabber (wersja .pyw) – Inno Setup 6.7
; Wymaga Pythona 3.10+ i FFmpeg: jeśli ich brak, instalator pobiera je z oficjalnych źródeł
; (python.org, GitHub/gyan.dev), sprawdza sumy SHA-256 i instaluje. Bez nich instalacja nie ruszy dalej.
; Budowanie: zbuduj_instalator.bat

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
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
; domyślnie dla wszystkich użytkowników w C:\Program Files (/CURRENTUSER – tylko dla siebie)
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=commandline
UsedUserAreasWarning=no
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
LicenseFile=licencje.txt
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\assets\icon.ico
UninstallDisplayName={#AppName}
WizardStyle=modern dynamic
WizardImageFile=grafika\panel-164.png,grafika\panel-246.png,grafika\panel-328.png
WizardImageFileDynamicDark=grafika\panel-ciemny-164.png,grafika\panel-ciemny-246.png,grafika\panel-ciemny-328.png
WizardSmallImageFile=grafika\logo-55.png,grafika\logo-83.png,grafika\logo-110.png
WizardSmallImageFileDynamicDark=grafika\logo-55.png,grafika\logo-83.png,grafika\logo-110.png
DisableWelcomePage=no
WizardBackColor=#fcfaf7
WizardBackColorDynamicDark=#251b13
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
pl.InstallingPythonDesc=To może potrwać 1–2 minuty.
en.InstallingPythonDesc=This may take 1–2 minutes.
pl.PythonFailed=Nie udało się zainstalować Pythona (kod %1).%n%nKliknij „Instaluj”, aby spróbować ponownie.
en.PythonFailed=Python could not be installed (code %1).%n%nClick “Install” to try again.
pl.ExtractingFfmpeg=Rozpakowywanie FFmpeg…
en.ExtractingFfmpeg=Extracting FFmpeg…
pl.InstallingLibs=Instalowanie bibliotek (yt-dlp, Pillow…) – to może potrwać minutę…
en.InstallingLibs=Installing libraries (yt-dlp, Pillow…) – this may take a minute…
pl.LibsFailed=Nie udało się zainstalować bibliotek Pythona (kod %1).%nSzczegóły: %2%n%nSpróbować ponownie?
en.LibsFailed=The Python libraries could not be installed (code %1).%nDetails: %2%n%nTry again?
pl.FfmpegFailed=Nie udało się rozpakować FFmpeg:%n%1%n%nSpróbować ponownie?
en.FfmpegFailed=FFmpeg could not be extracted:%n%1%n%nTry again?
pl.AppRunning=LinkGrabber jest uruchomiony (może być schowany w zasobniku obok zegara).%n%nZamknij go, a potem kliknij OK.
en.AppRunning=LinkGrabber is running (it may be hidden in the tray next to the clock).%n%nClose it, then click OK.
pl.RemoveData=Usunąć też Twoje dane programu?%n%n• ustawienia i lista pobierania%n• baza linków, miniatury i kopie zapasowe%n• historia pobrań i obserwowane kanały%n%nPobrane pliki muzyki i filmów nie zostaną usunięte.
en.RemoveData=Also remove your program data?%n%n• settings and the download list%n• link database, thumbnails and backups%n• download history and followed channels%n%nYour downloaded music and video files will not be removed.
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
    if SuppressibleMsgBox(CustomMessage('AppRunning'), mbInformation, MB_OKCANCEL, IDOK) = IDCANCEL then begin
      Result := False;
      Exit;
    end;
  Result := True;
end;

procedure InitializeWizard;
begin
  DownloadPage := CreateDownloadPage(SetupMessage(msgWizardPreparing), SetupMessage(msgPreparingDesc), nil);
  DownloadPage.ShowBaseNameInsteadOfUrl := True;
  ProgressPage := CreateOutputProgressPage(SetupMessage(msgWizardPreparing), CustomMessage('InstallingPythonDesc'));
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
  if NeedPython and not FileExists(ExpandConstant('{tmp}\{#PyFile}')) then
    DownloadPage.Add('{#PyUrl}', '{#PyFile}', '{#PySha}');
  if NeedFfmpeg and not FileExists(ExpandConstant('{tmp}\{#FfFile}')) then
    DownloadPage.Add('{#FfUrl}', '{#FfFile}', '{#FfSha}');
  DownloadPage.Show;
  try
    try
      DownloadPage.Download;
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
  WizardForm.FilenameLabel.Caption := FileName;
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

function RunPip(Extra: String; var Code: Integer): Boolean;
var
  LogFile: String;
begin
  LogFile := ExpandConstant('{app}\instalacja-bibliotek.log');
  Result := Exec(ExpandConstant('{cmd}'),
    '/S /C ""' + PythonConsole + '" -m pip install --disable-pip-version-check --no-warn-script-location ' +
    '--upgrade ' + Extra + ' -r "' + ExpandConstant('{app}\requirements.txt') + '" > "' + LogFile + '" 2>&1"',
    ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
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
    if MsgBox(CustomMessage('AppRunning'), mbInformation, MB_OKCANCEL) = IDCANCEL then begin
      Result := False;
      Exit;
    end;
  Result := True;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  A: String;
begin
  if CurUninstallStep = usUninstall then
    RemoveAutostart;
  if CurUninstallStep = usPostUninstall then begin
    // dane są obok programu (instalacja „tylko dla mnie”) albo w %APPDATA% (Program Files)
    A := ExpandConstant('{userappdata}\{#AppName}');
    if not FileExists(A + '\ustawienia.json') then
      A := ExpandConstant('{app}');
    if FileExists(A + '\ustawienia.json') and (SuppressibleMsgBox(CustomMessage('RemoveData'), mbConfirmation, MB_YESNO or MB_DEFBUTTON2, IDNO) = IDYES) then begin
      DeleteFile(A + '\ustawienia.json');
      DeleteFile(A + '\lista.json');
      DeleteFile(A + '\linki.json');
      DeleteFile(A + '\pobrane.txt');
      DeleteFile(A + '\historia.json');
      DeleteFile(A + '\obserwowane.json');
      DelTree(A + '\miniatury', True, True, True);
      DelTree(A + '\kopie', True, True, True);
      RemoveDir(A);
    end;
    RemoveDir(ExpandConstant('{app}'));
  end;
end;
