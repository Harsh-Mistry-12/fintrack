[Setup]
AppName=Monthly Budget Tracker
AppVersion=1.0
AppPublisher=Logieagle Private Limited
AppId={{C8D9E0F1-A2B3-4567-8901-DEF234567890}
DefaultDirName={autopf}\MonthlyBudgetTracker
DefaultGroupName=Monthly Budget Tracker
OutputDir=d:\Harsh\Projects-test\MonthlyBudgetTracker\dist\installer
OutputBaseFilename=MonthlyBudgetTrackerSetup
PrivilegesRequired=lowest
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes

[Files]
; Entire PyInstaller folder output
Source: "d:\Harsh\Projects-test\MonthlyBudgetTracker\dist\MonthlyBudgetTracker\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Desktop shortcut
Name: "{autodesktop}\Monthly Budget Tracker"; Filename: "{app}\MonthlyBudgetTracker.exe"
; Start Menu shortcut
Name: "{group}\Monthly Budget Tracker"; Filename: "{app}\MonthlyBudgetTracker.exe"

[Run]
; Launch app after setup completes
Filename: "{app}\MonthlyBudgetTracker.exe"; Description: "Launch Monthly Budget Tracker"; Flags: nowait postinstall skipifsilent
