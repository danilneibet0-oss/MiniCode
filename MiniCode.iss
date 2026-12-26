; Скрипт Inno Setup для создания установочника MiniCode_Setup.exe
; Сначала запустите build_exe.bat, чтобы собралась папка dist\MiniCode

#define MyAppName "MiniCode"
#define MyAppVersion "1.2.6"
#define MyAppPublisher "Сердюков Данил Вадимович (MiniCode)"
#define MyAppURL "https://github.com/danilneibet0-oss/MiniCode"
#define MyAppExeName "MiniCode.exe"

[Setup]
AppId={{8D4F2E7B-5C3A-4F61-9A2B-7E1C4D5F6A80}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}/releases
VersionInfoVersion={#MyAppVersion}.0
VersionInfoCompany={#MyAppPublisher}
VersionInfoDescription=Установщик {#MyAppName} — лёгкий редактор кода
VersionInfoProductName={#MyAppName}
VersionInfoProductVersion={#MyAppVersion}
VersionInfoCopyright=Copyright (C) 2026 {#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DisableDirPage=no
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=no
AllowNoIcons=yes
LicenseFile=LICENSE.txt
SetupIconFile=assets\icon.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
OutputDir=installer
OutputBaseFilename=MiniCode_Setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
ArchitecturesInstallIn64BitMode=x64compatible
ChangesAssociations=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "russian"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "shellnew"; Description: "Добавить «MiniCode» в меню правой кнопки мыши → «Создать»"; GroupDescription: "Интеграция с Windows:"

[Registry]
; Добавляет пункт «Файл MiniCode» в контекстное меню «Создать» и ассоциирует расширение .mcode
Root: HKA; Subkey: "Software\Classes\.mcode"; ValueType: string; ValueName: ""; ValueData: "MiniCode.File"; Flags: uninsdeletevalue; Tasks: shellnew
Root: HKA; Subkey: "Software\Classes\.mcode\ShellNew"; ValueType: string; ValueName: "NullFile"; ValueData: ""; Flags: uninsdeletekey; Tasks: shellnew
Root: HKA; Subkey: "Software\Classes\MiniCode.File"; ValueType: string; ValueName: ""; ValueData: "Файл MiniCode"; Flags: uninsdeletekey; Tasks: shellnew
Root: HKA; Subkey: "Software\Classes\MiniCode.File\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\assets\file_icon.ico"; Tasks: shellnew
Root: HKA; Subkey: "Software\Classes\MiniCode.File\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Tasks: shellnew
; Отдельная иконка документа для файлов, открываемых по умолчанию через MiniCode («Открыть с помощью → Всегда»)
Root: HKA; Subkey: "Software\Classes\Applications\{#MyAppExeName}"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "{#MyAppName}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Applications\{#MyAppExeName}\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\assets\file_icon.ico"
Root: HKA; Subkey: "Software\Classes\Applications\{#MyAppExeName}\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""

[Files]
Source: "dist\MiniCode\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "assets\file_icon.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Удалить {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустить {#MyAppName}"; Flags: nowait postinstall skipifsilent

[Code]
procedure InitializeWizard;
begin
  { Отступ чекбоксов, чтобы они не обрезались слева при масштабировании Windows }
  WizardForm.TasksList.Offset := ScaleX(12);
  WizardForm.RunList.Offset := ScaleX(12);
end;
