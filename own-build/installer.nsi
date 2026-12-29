; Installs Hidelark for the current Windows user. It needs no administrator rights and leaves
; Firefox and its settings alone.
; Build: makensis -DVERSION=162.0.2 -DPROGRAM=folder -DCHANGES=file.patch -DOUTPUT=Setup.exe installer.nsi
Unicode true
!include MUI2.nsh
!include x64.nsh
!include WinVer.nsh

!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Hidelark"
Name "Hidelark"
OutFile "${OUTPUT}"
RequestExecutionLevel user
SetCompressor /SOLID lzma
; The folder is fixed, because updating and removing empty it.
InstallDir "$LOCALAPPDATA\Programs\Hidelark"
VIProductVersion "${VERSION}.0"
VIAddVersionKey ProductName "Hidelark"
VIAddVersionKey FileDescription "Hidelark installer"
VIAddVersionKey FileVersion "${VERSION}"
VIAddVersionKey LegalCopyright "Built from Firefox source code, MPL 2.0. Not made or endorsed by Mozilla."

!define MUI_ICON "..\icon.ico"
!define MUI_UNICON "..\icon.ico"
!define MUI_WELCOMEPAGE_TITLE "Install Hidelark"
!define MUI_WELCOMEPAGE_TEXT "A private browser built from Firefox's source code. It is not made or endorsed by Mozilla.$\r$\n$\r$\nThis is a trial version:$\r$\n$\r$\n- It does not update itself. Install a new version when there is one, because old browsers have known security holes.$\r$\n- It does not warn you about dangerous websites the way Firefox does."
!define MUI_FINISHPAGE_RUN "$INSTDIR\hidelark.exe"
!define MUI_FINISHPAGE_RUN_TEXT "Open Hidelark"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

!macro CloseFirst
  ; Windows does not let anyone delete a program that is running.
  ${If} ${FileExists} "$INSTDIR\hidelark.exe"
    Delete "$INSTDIR\hidelark.exe"
    ${If} ${FileExists} "$INSTDIR\hidelark.exe"
      MessageBox MB_OK|MB_ICONEXCLAMATION "Close Hidelark first, then try again." /SD IDOK
      SetErrorLevel 2
      Abort
    ${EndIf}
  ${EndIf}
!macroend

Function .onInit
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Hidelark"
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "Hidelark needs 64-bit Windows 10 or newer." /SD IDOK
    SetErrorLevel 1
    Abort
  ${EndIf}
FunctionEnd

Section
  !insertmacro CloseFirst
  RMDir /r "$INSTDIR"
  SetOutPath "$INSTDIR"
  File /r "${PROGRAM}/*"
  File "/oname=hidelark-changes.patch" "${CHANGES}"
  File "SOURCE.txt"
  CreateShortcut "$SMPROGRAMS\Hidelark.lnk" "$INSTDIR\hidelark.exe"
  ; The older version's shortcut has the same name on the desktop, so give this one its own.
  CreateShortcut "$DESKTOP\Hidelark Browser.lnk" "$INSTDIR\hidelark.exe"
  WriteUninstaller "$INSTDIR\uninstall-hidelark.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "Hidelark"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${KEY}" "Publisher" "Hidelark"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\hidelark.exe"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\uninstall-hidelark.exe"'
  WriteRegStr HKCU "${KEY}" "QuietUninstallString" '"$INSTDIR\uninstall-hidelark.exe" /S'
  WriteRegDWORD HKCU "${KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${KEY}" "NoRepair" 1
SectionEnd

Function un.onInit
  StrCpy $INSTDIR "$LOCALAPPDATA\Programs\Hidelark"
FunctionEnd

Section "Uninstall"
  !insertmacro CloseFirst
  RMDir /r "$INSTDIR"
  Delete "$SMPROGRAMS\Hidelark.lnk"
  Delete "$DESKTOP\Hidelark Browser.lnk"
  DeleteRegKey HKCU "${KEY}"
  ; Bookmarks and saved sites stay in %APPDATA%\Hidelark, in case it is installed again.
SectionEnd
