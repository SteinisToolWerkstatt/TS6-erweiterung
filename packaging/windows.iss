[Setup]
AppId={{98604266-E70C-4D96-B3DB-0F59800461DE}
AppName=TS6-Kanalansage
AppVersion=0.1.0-beta.4
AppPublisher=SteinisToolWerkstatt
DefaultDirName={localappdata}\Programs\TS6-Kanalansage
DefaultGroupName=TS6-Kanalansage
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
DisableProgramGroupPage=yes
OutputDir=..\release
OutputBaseFilename=TS6-Kanalansage-0.1.0-beta.4-Windows-x64-Setup
Compression=lzma2/fast
SolidCompression=yes
UninstallDisplayIcon={app}\TS6-Kanalansage.exe

[Languages]
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[Files]
Source: "..\dist\TS6-Kanalansage\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\TS6-Kanalansage"; Filename: "{app}\TS6-Kanalansage.exe"

[Run]
Filename: "{app}\TS6-Kanalansage.exe"; Description: "TS6-Kanalansage starten"; Flags: postinstall nowait skipifsilent
