; Copyright 2026 emirzhan
; SPDX-License-Identifier: Apache-2.0
Unicode true
RequestExecutionLevel user
SetCompressor /SOLID zlib
Name "DocCheck"
VIProductVersion "${NUMERIC_VERSION}"
VIAddVersionKey /LANG=1033 "ProductName" "DocCheck"
VIAddVersionKey /LANG=1033 "CompanyName" "emirzhan"
VIAddVersionKey /LANG=1033 "FileDescription" "DocCheck Setup"
VIAddVersionKey /LANG=1033 "LegalCopyright" "Copyright (c) 2026 emirzhan"
VIAddVersionKey /LANG=1033 "FileVersion" "${BUILD_VERSION}"
VIAddVersionKey /LANG=1033 "ProductVersion" "${BUILD_VERSION}"
VIAddVersionKey /LANG=1033 "Comments" "${LICENSE_NAME}"
OutFile "..\release\DocCheck-Setup-Windows-x64.exe"
InstallDir "$LOCALAPPDATA\Programs\DocCheck"
Icon "..\assets\doccheck.ico"
UninstallIcon "..\assets\doccheck.ico"
!include "MUI2.nsh"
!include "x64.nsh"
!include "FileFunc.nsh"
!define KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\DocCheck"
!insertmacro MUI_PAGE_WELCOME
!define MUI_LICENSEPAGE_TEXT_TOP "${LICENSE_NAME}"
!insertmacro MUI_PAGE_LICENSE "..\build\installer-license.txt"
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"
!insertmacro MUI_LANGUAGE "English"
LangString MissingRuntime ${LANG_ENGLISH} "Install the latest Microsoft Visual C++ v14 Redistributable x64 before DocCheck.$\r$\nhttps://aka.ms/vc14/vc_redist.x64.exe"
LangString MissingRuntime ${LANG_RUSSIAN} "Перед установкой DocCheck установите последнюю версию Microsoft Visual C++ v14 Redistributable x64.$\r$\nhttps://aka.ms/vc14/vc_redist.x64.exe"

Function .onInit
  ${IfNot} ${RunningX64}
    Abort
  ${EndIf}
  ; Check the native runtime before changing an existing installation. No network access.
  !if ${NSIS_PTR_SIZE} == 4
    StrCpy $0 "$WINDIR\Sysnative"
  !else
    StrCpy $0 "$SYSDIR"
  !endif
  IfFileExists "$0\vcruntime140.dll" 0 missing
  IfFileExists "$0\vcruntime140_1.dll" 0 missing
  IfFileExists "$0\msvcp140.dll" 0 missing
  IfFileExists "$0\msvcp140_1.dll" 0 missing
  IfFileExists "$0\msvcp140_2.dll" done
  missing:
    MessageBox MB_OK|MB_ICONSTOP "$(MissingRuntime)" /SD IDOK
    SetErrorLevel 1603
    Abort
  done:
FunctionEnd

Section "DocCheck"
  SetOutPath "$INSTDIR"
  !include "..\build\obsolete.nsh"
  File /r "..\dist\DocCheck\*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  ${GetParameters} $0
  ${GetOptions} $0 "/TEST" $1
  IfErrors 0 done
  CreateShortcut "$SMPROGRAMS\DocCheck.lnk" "$INSTDIR\DocCheck.exe"
  WriteRegStr HKCU "${KEY}" "DisplayName" "DocCheck"
  WriteRegStr HKCU "${KEY}" "DisplayIcon" "$INSTDIR\DocCheck.exe"
  WriteRegStr HKCU "${KEY}" "Publisher" "emirzhan"
  WriteRegStr HKCU "${KEY}" "DisplayVersion" "${BUILD_VERSION}"
  WriteRegStr HKCU "${KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  done:
SectionEnd

Section "Uninstall"
  ${GetParameters} $0
  ${GetOptions} $0 "/TEST" $1
  IfErrors 0 files
  Delete "$SMPROGRAMS\DocCheck.lnk"
  DeleteRegKey HKCU "${KEY}"
  files:
  !include "..\build\files.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
