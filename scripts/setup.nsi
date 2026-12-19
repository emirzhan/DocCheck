; Copyright 2026 emirzhan
; SPDX-License-Identifier: LicenseRef-PolyForm-Internal-Use-1.0.0
Unicode true
RequestExecutionLevel user
SetCompressor /SOLID zlib
Name "DocCheck"
VIProductVersion "0.9.0.0"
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

Function .onInit
  ${IfNot} ${RunningX64}
    Abort
  ${EndIf}
FunctionEnd

Section "DocCheck"
  SetOutPath "$INSTDIR"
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
