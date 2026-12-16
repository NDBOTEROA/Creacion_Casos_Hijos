; Instalador de AutoCase para Windows (NSIS 3).
; Instala por usuario en %LOCALAPPDATA%\Programs\AutoCase y registra la
; aplicación en "Aplicaciones instaladas" / "Programas y características"
; con el nombre exacto AutoCase.

Unicode true

!include "MUI2.nsh"
!include "LogicLib.nsh"

!define APP_NAME "AutoCase"
!ifndef APP_VERSION
!define APP_VERSION "1.4.1"
!endif
!define APP_PUBLISHER "Nilson Daniel Botero Alzate"
!define APP_EXE "AutoCase.exe"
!define APP_SOURCE "..\dist\AutoCase"
!define APP_ICON "..\images\icon.ico"
!define APP_URL "https://github.com/NDBOTEROA/Creacion_Casos_Hijos"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_NAME}"

Name "${APP_NAME}"
Caption "${APP_NAME} ${APP_VERSION}"
BrandingText "${APP_NAME} ${APP_VERSION}"
OutFile "..\dist\AutoCase-Setup-${APP_VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\${APP_NAME}"
InstallDirRegKey HKCU "Software\${APP_NAME}" "InstallDir"
RequestExecutionLevel user
Icon "${APP_ICON}"
UninstallIcon "${APP_ICON}"

!define MUI_ABORTWARNING
!define MUI_ICON "${APP_ICON}"
!define MUI_UNICON "${APP_ICON}"
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Ejecutar ${APP_NAME}"
!define MUI_FINISHPAGE_LINK "Sitio del proyecto en GitHub"
!define MUI_FINISHPAGE_LINK_LOCATION "${APP_URL}"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "SpanishInternational"

LangString DESC_APP ${LANG_SPANISHINTERNATIONAL} "Instala ${APP_NAME}, la aplicación para crear casos hijos en Aranda."
LangString DESC_DESKTOP ${LANG_SPANISHINTERNATIONAL} "Crea un acceso directo a ${APP_NAME} en el escritorio."

Section "${APP_NAME}" SEC_APP
    SectionIn RO
    SetOutPath "$INSTDIR"
    SetOverwrite on
    ; En instalaciones anteriores se copiaba un único AutoCase.exe. Se elimina
    ; la carpeta _internal para no dejar archivos de la versión anterior.
    RMDir /r "$INSTDIR\_internal"
    File /r "${APP_SOURCE}\*.*"
    WriteUninstaller "$INSTDIR\Uninstall.exe"

    CreateDirectory "$SMPROGRAMS"
    CreateShortCut "$SMPROGRAMS\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0

    WriteRegStr HKCU "Software\${APP_NAME}" "InstallDir" "$INSTDIR"
    WriteRegStr HKCU "Software\${APP_NAME}" "Version" "${APP_VERSION}"

    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "${APP_PUBLISHER}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE},0"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" "$\"$INSTDIR\Uninstall.exe$\""
    WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" "$\"$INSTDIR\Uninstall.exe$\" /S"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "URLInfoAbout" "${APP_URL}"
    WriteRegStr HKCU "${UNINSTALL_KEY}" "Comments" "Automatización de casos hijos en Aranda"
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
    WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
SectionEnd

; El acceso directo en el escritorio viene preseleccionado; la persona puede
; desmarcarlo en la página de componentes si no lo quiere.
Section "Acceso directo en el escritorio" SEC_DESKTOP
    CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_APP} $(DESC_APP)
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} $(DESC_DESKTOP)
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
    Delete "$INSTDIR\${APP_EXE}"
    Delete "$INSTDIR\Uninstall.exe"
    Delete "$SMPROGRAMS\${APP_NAME}.lnk"
    Delete "$DESKTOP\${APP_NAME}.lnk"
    RMDir /r "$INSTDIR"
    DeleteRegKey HKCU "${UNINSTALL_KEY}"
    DeleteRegKey HKCU "Software\${APP_NAME}"
SectionEnd
