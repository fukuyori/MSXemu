#ifndef AppVersion
  #error AppVersion is required
#endif
#ifndef ReleaseDir
  #define ReleaseDir "..\dist\release"
#endif
[Setup]
AppId={{64A05891-34C1-48D4-9367-7A2396A1C596}
AppName=Sigma MSX1
AppVersion={#AppVersion}
AppPublisher=fukuyori
DefaultDirName={localappdata}\Programs\SigmaMSX1
DefaultGroupName=Sigma MSX1
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist\installer
OutputBaseFilename=sigma-msx1-{#AppVersion}-setup
LicenseFile=..\LICENSE
Compression=lzma2
SolidCompression=yes
#ifdef EnableSigning
SignTool=msx1
SignedUninstaller=yes
#endif
[Files]
Source: "{#ReleaseDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\Sigma MSX1"; Filename: "{code:SigmaPath}"; Parameters: """{app}\play.fs"""; WorkingDir: "{app}"
Name: "{group}\Manual"; Filename: "{app}\README.md"
[Code]
var SigmaPage: TInputFileWizardPage;
procedure InitializeWizard;
begin
  SigmaPage := CreateInputFilePage(wpSelectDir, 'FORTH Sigma',
    'Select your installed FORTH Sigma executable.',
    'Sigma MSX1 is tested with FORTH Sigma 0.15.2. The runtime is not bundled.');
  SigmaPage.Add('sigma.exe:', 'Sigma executable|sigma.exe', '.exe');
  SigmaPage.Values[0] := ExpandConstant('{autopf}\FORTH Sigma\sigma.exe');
end;
function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  if CurPageID = SigmaPage.ID then begin
    Result := FileExists(SigmaPage.Values[0]);
    if not Result then MsgBox('Select an installed sigma.exe.', mbError, MB_OK);
  end;
end;
function SigmaPath(Param: String): String;
begin
  Result := SigmaPage.Values[0];
end;
// User BIOS, cartridges and LOCALAPPDATA snapshots are not part of the installation.
