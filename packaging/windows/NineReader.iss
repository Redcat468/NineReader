; Installeur Windows de NineReader (Inno Setup 6).
; Compilé par packaging/windows/build.py, qui assemble d'abord build/windows/NineReader/ :
;   ISCC.exe /DAppVersion=1.0.0 /DSourceDir=...\build\windows\NineReader /DOutputDir=...\build\windows NineReader.iss
;
; Installation par utilisateur, sans droits administrateur, dans %LOCALAPPDATA%\Programs\NineReader.
; Les données (config.json, data\, module d'amélioration) vivent dans %LOCALAPPDATA%\NineReader :
; une mise à jour remplace le programme sans y toucher. La bibliothèque de BD n'est jamais touchée.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir AddBackslash(SourcePath) + "..\..\build\windows\NineReader"
#endif
#ifndef OutputDir
  #define OutputDir AddBackslash(SourcePath) + "..\..\build\windows"
#endif
#define AppName "NineReader"
#define Port "8420"
; Commande de lancement de l'icône : doit être EXACTEMENT celle de commande_auto() dans tray/__main__.py
; (sinon le menu « Lancer avec Windows » de l'icône n'apparaît pas coché).
#define TrayExe "{app}\runtime\pythonw.exe"
#define TrayScript "{app}\tray\__main__.py"

[Setup]
AppId={{2003C8F5-B8BD-4446-B217-9290DBBC63FE}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=NineReader
AppPublisherURL=https://github.com/Redcat468/NineReader
AppSupportURL=https://github.com/Redcat468/NineReader/issues
AppUpdatesURL=https://github.com/Redcat468/NineReader/releases
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\{#AppName}
DisableProgramGroupPage=yes
DefaultGroupName={#AppName}
UsePreviousAppDir=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#OutputDir}
OutputBaseFilename=NineReader-Setup-{#AppVersion}
SetupIconFile={#SourceDir}\NineReader.ico
UninstallDisplayIcon={app}\NineReader.ico
UninstallDisplayName={#AppName}
WizardStyle=modern
Compression=lzma2/max
SolidCompression=yes
; les processus NineReader sont arrêtés par le script ([Code]) avant de remplacer les fichiers
CloseApplications=no
RestartApplications=no
#if FileExists(AddBackslash(SourceDir) + "LICENSE")
LicenseFile={#SourceDir}\LICENSE
#endif

[Languages]
; l'anglais en premier : langue par défaut si Windows n'est ni en français ni en anglais
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[CustomMessages]
english.GroupStartup=Startup and network:
english.TaskAutostart=Start NineReader with Windows
english.TaskFirewall=Allow tablets on the private network (firewall rule for port {#Port}, asks for administrator approval)
english.FirewallFailed=The firewall rule was not created. Tablets may not be able to reach the server.%n%nYou can add it later from an administrator command prompt:%nnetsh advfirewall firewall add rule name="NineReader" dir=in action=allow protocol=TCP localport={#Port} profile=private
english.DeleteData=Also delete NineReader's data?%n%n%1%n%nSettings, database, covers and the enhancement module will be removed. Your comics library is never touched.
french.GroupStartup=Démarrage et réseau :
french.TaskAutostart=Lancer NineReader avec Windows
french.TaskFirewall=Autoriser les tablettes du réseau privé (règle de pare-feu pour le port {#Port}, demande une autorisation administrateur)
french.FirewallFailed=La règle de pare-feu n'a pas été créée. Les tablettes risquent de ne pas pouvoir joindre le serveur.%n%nVous pourrez l'ajouter plus tard depuis une invite de commandes administrateur :%nnetsh advfirewall firewall add rule name="NineReader" dir=in action=allow protocol=TCP localport={#Port} profile=private
french.DeleteData=Supprimer aussi les données de NineReader ?%n%n%1%n%nRéglages, base de données, couvertures et module d'amélioration seront effacés. Votre bibliothèque de BD n'est jamais touchée.

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:TaskAutostart}"; GroupDescription: "{cm:GroupStartup}"
Name: "firewall"; Description: "{cm:TaskFirewall}"; GroupDescription: "{cm:GroupStartup}"

[InstallDelete]
; mise à jour : on repart de dossiers de code propres (aucune donnée ici, elles sont dans %LOCALAPPDATA%\NineReader)
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\server"
Type: filesandordirs; Name: "{app}\tri"
Type: filesandordirs; Name: "{app}\tray"
Type: filesandordirs; Name: "{app}\web"
Type: filesandordirs; Name: "{app}\assets"
Type: filesandordirs; Name: "{app}\tools"
Type: filesandordirs; Name: "{app}\apk"
Type: files; Name: "{app}\enhance\*.py"
Type: filesandordirs; Name: "{app}\enhance\__pycache__"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{#TrayExe}"; Parameters: """{#TrayScript}"""; WorkingDir: "{app}"; IconFilename: "{app}\NineReader.ico"; AppUserModelID: "NineReader.Tray"
Name: "{autodesktop}\{#AppName}"; Filename: "{#TrayExe}"; Parameters: """{#TrayScript}"""; WorkingDir: "{app}"; IconFilename: "{app}\NineReader.ico"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{#TrayExe}"" ""{#TrayScript}"""; Tasks: autostart; Flags: uninsdeletevalue

[Run]
Filename: "{#TrayExe}"; Parameters: """{#TrayScript}"""; WorkingDir: "{app}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; fichiers créés à l'exécution (caches Python, journal du module) : dossiers propres à NineReader uniquement
Type: filesandordirs; Name: "{app}\runtime"
Type: filesandordirs; Name: "{app}\server"
Type: filesandordirs; Name: "{app}\tri"
Type: filesandordirs; Name: "{app}\tray"
Type: filesandordirs; Name: "{app}\web"
Type: filesandordirs; Name: "{app}\assets"
Type: filesandordirs; Name: "{app}\tools"
Type: filesandordirs; Name: "{app}\apk"
Type: filesandordirs; Name: "{app}\enhance"

[Code]
const
  CleRun = 'Software\Microsoft\Windows\CurrentVersion\Run';
  NomRegle = 'NineReader';

function DossierDonnees: String;
begin
  Result := ExpandConstant('{localappdata}\NineReader');
end;

{ Arrête (sans ménagement) les processus dont l'exécutable est sous Dossier : icône, serveur, tri, module. }
procedure ArreterProcessusSous(const Dossier: String);
var
  D, Commande: String;
  Code: Integer;
begin
  D := AddBackslash(Dossier);
  StringChangeEx(D, '''', '''''', True);   { apostrophe dans le chemin : doublée pour PowerShell }
  Commande := '-NoProfile -NonInteractive -ExecutionPolicy Bypass -Command "' +
    '$d = ''' + D + '''; ' +
    '$p = Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath -and $_.ExecutablePath.StartsWith($d, [StringComparison]::OrdinalIgnoreCase) }; ' +
    'if ($p) { $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }; Start-Sleep -Milliseconds 1000 }"';
  if not Exec(ExpandConstant('{sys}\WindowsPowerShell\v1.0\powershell.exe'), Commande, '', SW_HIDE,
              ewWaitUntilTerminated, Code) then
    Log('Arrêt des processus impossible : ' + SysErrorMessage(Code));
end;

procedure ArreterNineReader;
begin
  ArreterProcessusSous(ExpandConstant('{app}\runtime'));
  { environnement du module d'amélioration (venv créé à partir du runtime) }
  ArreterProcessusSous(DossierDonnees + '\enhance');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
begin
  Result := '';
  if DirExists(ExpandConstant('{app}\runtime')) then
    ArreterNineReader;
end;

{ Règle de pare-feu : une seule demande UAC (suppression d'une éventuelle ancienne règle + création). }
procedure CreerRegleParefeu;
var
  Code: Integer;
begin
  if not ShellExec('runas', ExpandConstant('{cmd}'),
      '/c netsh advfirewall firewall delete rule name="' + NomRegle + '" >nul 2>&1 & ' +
      'netsh advfirewall firewall add rule name="' + NomRegle + '" dir=in action=allow protocol=TCP localport={#Port} profile=private',
      '', SW_HIDE, ewWaitUntilTerminated, Code) or (Code <> 0) then
  begin
    Log('Règle de pare-feu non créée, code ' + IntToStr(Code));
    SuppressibleMsgBox(CustomMessage('FirewallFailed'), mbInformation, MB_OK, IDOK);
  end;
end;

procedure SupprimerLancementAuto;
var
  Valeur: String;
begin
  { seulement si la valeur « NineReader » pointe vers ce dossier d'installation }
  if RegQueryStringValue(HKCU, CleRun, 'NineReader', Valeur) and
     (Pos(Lowercase(ExpandConstant('{app}\')), Lowercase(Valeur)) > 0) then
    RegDeleteValue(HKCU, CleRun, 'NineReader');
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
  begin
    { mise à jour avec « Lancer avec Windows » décoché : on retire l'ancienne valeur }
    if not WizardIsTaskSelected('autostart') then
      SupprimerLancementAuto;
    if WizardIsTaskSelected('firewall') then
      CreerRegleParefeu;
  end;
end;

function RegleParefeuExiste: Boolean;
var
  Code: Integer;
begin
  { lecture des règles : pas besoin de droits administrateur ; code 0 = règle trouvée }
  Result := Exec(ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall show rule name="' + NomRegle + '"', '',
                 SW_HIDE, ewWaitUntilTerminated, Code) and (Code = 0);
end;

procedure SupprimerDonnees;
var
  D: String;
begin
  { uniquement ce que NineReader crée : jamais la bibliothèque, même si elle était rangée ici }
  D := DossierDonnees;
  DeleteFile(D + '\config.json');
  DeleteFile(D + '\config.json.tmp');
  DelTree(D + '\data', True, True, True);
  DelTree(D + '\enhance', True, True, True);
  if not RemoveDir(D) then
    Log('Dossier de données conservé (non vide) : ' + D);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Code: Integer;
begin
  if CurUninstallStep = usUninstall then
  begin
    ArreterNineReader;
    { lancement avec Windows activé depuis l'icône (pas forcément par l'installeur) }
    SupprimerLancementAuto;
    { règle de pare-feu : sa suppression demande une autorisation administrateur (UAC).
      Désinstallation silencieuse : on ne fait pas surgir de demande UAC, la règle reste (inoffensive :
      elle n'ouvre le port qu'aux réseaux privés, et plus rien n'y écoute). }
    if (not UninstallSilent) and RegleParefeuExiste then
      if not ShellExec('runas', ExpandConstant('{sys}\netsh.exe'),
                       'advfirewall firewall delete rule name="' + NomRegle + '"', '', SW_HIDE,
                       ewWaitUntilTerminated, Code) then
        Log('Règle de pare-feu conservée (UAC refusé ?) : ' + SysErrorMessage(Code));
  end;
  if CurUninstallStep = usPostUninstall then
  begin
    { « Non » par défaut, et toujours « Non » en mode silencieux }
    if DirExists(DossierDonnees) and (not UninstallSilent) then
      if MsgBox(FmtMessage(CustomMessage('DeleteData'), [DossierDonnees]), mbConfirmation,
                MB_YESNO or MB_DEFBUTTON2) = IDYES then
        SupprimerDonnees;
  end;
end;
