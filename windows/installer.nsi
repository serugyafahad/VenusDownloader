Unicode True
Name "Venus"
OutFile "..\Venus-Setup.exe"
RequestExecutionLevel user
InstallDir "$LOCALAPPDATA\Programs\Venus"
Icon "..\assets\installer.ico"
UninstallIcon "..\assets\installer.ico"
VIProductVersion "0.3.0.0"
VIAddVersionKey "ProductName" "Venus"
VIAddVersionKey "FileDescription" "Venus Setup"
VIAddVersionKey "FileVersion" "0.3.0"
VIAddVersionKey "LegalCopyright" "Venus contributors"
SetCompressor zlib
CRCCheck force
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles
Section
 SetOutPath "$INSTDIR"
 File /r "..\portable\*.*"
 WriteUninstaller "$INSTDIR\Uninstall.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Venus" "DisplayName" "Venus"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Venus" "DisplayVersion" "0.3.0"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Venus" "DisplayIcon" "$INSTDIR\Venus.exe"
 WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Venus" "UninstallString" '"$INSTDIR\Uninstall.exe"'
 DetailPrint "Checking files, Qt, media tools and extractor..."
 nsExec::ExecToLog /TIMEOUT=120000 '"$INSTDIR\runtime\python.exe" -I "$INSTDIR\smoke.py"'
 Pop $0
 StrCmp $0 "0" passed
 MessageBox MB_ICONSTOP "Setup verification failed (code $0). Review $LOCALAPPDATA\Venus\verification.log if present. Use a fresh installer. Keep Windows security enabled." /SD IDOK
 SetErrorLevel 2
 Abort
 passed:
 CreateShortcut "$DESKTOP\Venus.lnk" "$INSTDIR\Venus.exe"
 CreateShortcut "$SMPROGRAMS\Venus.lnk" "$INSTDIR\Venus.exe"
SectionEnd
Section "Uninstall"
 Delete "$DESKTOP\Venus.lnk"
 Delete "$SMPROGRAMS\Venus.lnk"
 DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Venus"
 Delete "$INSTDIR\Uninstall.exe"
 Delete "$INSTDIR\Venus.exe"
 Delete "$INSTDIR\app.py"
 Delete "$INSTDIR\smoke.py"
 Delete "$INSTDIR\adapters.py"
 Delete "$INSTDIR\ui.py"
 Delete "$INSTDIR\processing.py"
 Delete "$INSTDIR\manager.py"
 Delete "$INSTDIR\guard.py"
 Delete "$INSTDIR\streams.py"
 Delete "$INSTDIR\diagnostics.py"
 Delete "$INSTDIR\updater.py"
 Delete "$INSTDIR\storage.py"
 Delete "$INSTDIR\welcome.py"
 Delete "$INSTDIR\DENO-LICENSE.txt"
 Delete "$INSTDIR\domains.txt"
 Delete "$INSTDIR\README.md"
 Delete "$INSTDIR\manifest.json"
 Delete "$INSTDIR\GPL-3"
 Delete "$INSTDIR\LGPL-3"
 RMDir /r "$INSTDIR\runtime"
 RMDir /r "$INSTDIR\assets"
 RMDir /r "$INSTDIR\__pycache__"
 RMDir "$INSTDIR"
SectionEnd
