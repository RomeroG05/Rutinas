; Instalador de Rutinas para Windows (Inno Setup 6).
; Compilar desde la raíz del proyecto, después de PyInstaller:
;   ISCC.exe /DAppVersion=1.0.0 packaging\windows\rutinas.iss
#ifndef AppVersion
  #define AppVersion "1.1.0"
#endif

[Setup]
AppId={{6F1D3C2A-8B4E-4E7A-9C51-2D7A9B3E6C10}
AppName=Rutinas
AppVersion={#AppVersion}
AppVerName=Rutinas {#AppVersion}
AppPublisher=RomeroG05
AppPublisherURL=https://github.com/RomeroG05/Rutinas-Repetici-n
AppSupportURL=https://github.com/RomeroG05/Rutinas-Repetici-n/issues
; Se instala solo para el usuario actual: no pide permisos de administrador.
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
DefaultDirName={autopf}\Rutinas
DisableProgramGroupPage=yes
DisableDirPage=auto
OutputDir=..\..\build\installer
OutputBaseFilename=Rutinas-Setup-{#AppVersion}
SetupIconFile=..\..\assets\rutinas.ico
UninstallDisplayIcon={app}\Rutinas.exe
UninstallDisplayName=Rutinas
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\..\build\dist\Rutinas\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\Rutinas"; Filename: "{app}\Rutinas.exe"; Comment: "Graba y repite rutinas del PC"
Name: "{autodesktop}\Rutinas"; Filename: "{app}\Rutinas.exe"; Tasks: desktopicon; Comment: "Graba y repite rutinas del PC"

[Run]
Filename: "{app}\Rutinas.exe"; Description: "{cm:LaunchProgram,Rutinas}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
; Cierra Rutinas si sigue abierta antes de borrar sus archivos.
Filename: "{sys}\taskkill.exe"; Parameters: "/F /IM Rutinas.exe"; Flags: runhidden; RunOnceId: "CerrarRutinas"

; Las rutinas guardadas (%LOCALAPPDATA%\Rutinas) se conservan al desinstalar.

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { Al actualizar, cierra la versión abierta para poder reemplazar sus archivos. }
  Exec(ExpandConstant('{sys}\taskkill.exe'), '/F /IM Rutinas.exe', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
