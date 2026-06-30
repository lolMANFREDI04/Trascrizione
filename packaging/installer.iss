; Inno Setup script per l'app Trascrizione.
; Compilare dalla root del repo dopo la build PyInstaller:
;   ISCC packaging\installer.iss
; Produce: dist_installer\TrascrizioneSetup.exe

#define MyAppName "Trascrizione"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "ELMI Software"
#define MyAppExeName "Trascrizione.exe"

[Setup]
AppId={{B7E6F3A2-9C4D-4E51-9A77-1A2B3C4D5E6F}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\dist_installer
OutputBaseFilename=TrascrizioneSetup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequired=admin
PrivilegesRequiredOverridesAllowed=dialog commandline
WizardStyle=modern
SetupIconFile=icon.ico
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "Crea un'icona sul desktop"; GroupDescription: "Icone aggiuntive:"; Flags: unchecked
; Modelli aggiuntivi opzionali (i 2 base sono sempre scaricati, non disattivabili).
Name: "dl_medium"; Description: "Whisper Medium (~1.5 GB, qualita' migliore)"; GroupDescription: "Modelli aggiuntivi (scaricati durante l'installazione):"; Flags: unchecked
Name: "dl_large"; Description: "Whisper Large v3 (~3 GB, massima qualita')"; GroupDescription: "Modelli aggiuntivi (scaricati durante l'installazione):"; Flags: unchecked
Name: "dl_qwen3b"; Description: "Qwen2.5 3B (~2 GB, rielaborazione migliore)"; GroupDescription: "Modelli aggiuntivi (scaricati durante l'installazione):"; Flags: unchecked

[Files]
Source: "..\dist\Trascrizione\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
; Scarica i modelli ANCHE durante l'installazione. runasoriginaluser: il download
; avviene nel profilo dell'utente reale (%LOCALAPPDATA%), non in quello admin
; elevato, cosi' l'app li ritrova al primo avvio.
Filename: "{app}\{#MyAppExeName}"; Parameters: "--download-models"; StatusMsg: "Scaricamento modelli base (puo' richiedere alcuni minuti)..."; Flags: runasoriginaluser waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Parameters: "--download-models Systran/faster-whisper-medium:asr"; StatusMsg: "Scaricamento Whisper Medium..."; Tasks: dl_medium; Flags: runasoriginaluser waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Parameters: "--download-models Systran/faster-whisper-large-v3:asr"; StatusMsg: "Scaricamento Whisper Large v3..."; Tasks: dl_large; Flags: runasoriginaluser waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Parameters: "--download-models bartowski/Qwen2.5-3B-Instruct-GGUF:llm"; StatusMsg: "Scaricamento Qwen2.5 3B..."; Tasks: dl_qwen3b; Flags: runasoriginaluser waituntilterminated
Filename: "{app}\{#MyAppExeName}"; Description: "Avvia {#MyAppName}"; Flags: nowait postinstall skipifsilent
