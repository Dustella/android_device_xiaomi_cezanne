@echo off
rem LineageOS for Redmi K30 Ultra (cezanne) - fastboot installer.
rem Run with the phone in bootloader fastboot mode (Volume Down + Power).
setlocal EnableExtensions EnableDelayedExpansion
cd /d "%~dp0"

if not defined FASTBOOT set "FASTBOOT=fastboot"
"%FASTBOOT%" --version >nul 2>&1 || (echo fastboot not found. Install Android platform-tools. & exit /b 1)

echo Checking SHA-256 of images...
for /f "usebackq tokens=1,2" %%a in ("SHA256SUMS") do (
    set "want=%%a"
    set "file=%%b"
    set "file=!file:/=\!"
    set "got="
    for /f "delims=" %%h in ('certutil -hashfile "!file!" SHA256 ^| findstr /v ":"') do if not defined got set "got=%%h"
    set "got=!got: =!"
    if /i not "!got!"=="!want!" (echo Checksum mismatch: !file! & exit /b 1)
)

set "product="
"%FASTBOOT%" getvar product > "%TEMP%\cezanne_getvar.txt" 2>&1
for /f "tokens=2 delims=: " %%i in ('findstr /b "product:" "%TEMP%\cezanne_getvar.txt"') do set "product=%%i"
if /i not "%product%"=="cezanne" (echo Connected device reports product "%product%", expected "cezanne". Aborting. & exit /b 1)
set "unlocked="
"%FASTBOOT%" getvar unlocked > "%TEMP%\cezanne_getvar.txt" 2>&1
for /f "tokens=2 delims=: " %%i in ('findstr /b "unlocked:" "%TEMP%\cezanne_getvar.txt"') do set "unlocked=%%i"
del "%TEMP%\cezanne_getvar.txt" >nul 2>&1
if /i not "%unlocked%"=="yes" (echo Bootloader is not unlocked. Aborting. & exit /b 1)

set "boot=images\boot.img"
set "vbmeta=images\vbmeta.img"
set "choice=1"
if not exist "images\boot-sukisu.img" goto :wipe_prompt
echo.
echo Choose the boot image:
echo   1) Standard kernel (no root)
echo   2) Kernel with SukiSU (KernelSU) root integrated
set "choice="
set /p "choice=Enter 1 or 2: "
if defined choice set "choice=!choice: =!"
if "%choice%"=="2" (
    set "boot=images\boot-sukisu.img"
    set "vbmeta=images\vbmeta-sukisu.img"
) else if not "%choice%"=="1" (
    echo Invalid choice.
    exit /b 1
)

:wipe_prompt

echo.
echo Wipe data? Required when installing for the first time or coming from MIUI or another ROM.
echo This erases ALL apps, accounts and files on the phone.
set "wipe="
set /p "wipe=Type WIPE to erase data, or press Enter to keep data: "
if defined wipe set "wipe=!wipe: =!"

echo.
echo About to flash %boot% to cezanne.
if "%wipe%"=="WIPE" echo userdata and metadata will be erased.
set "go="
set /p "go=Continue? [y/N] "
if defined go set "go=!go: =!"
if /i not "%go%"=="y" (echo Cancelled. & exit /b 1)

call :flash dtbo images\dtbo.img || exit /b 1
call :flash vbmeta %vbmeta% || exit /b 1
call :flash vbmeta_system images\vbmeta_system.img || exit /b 1
call :flash vbmeta_vendor images\vbmeta_vendor.img || exit /b 1
call :flash recovery images\recovery.img || exit /b 1
call :flash boot %boot% || exit /b 1
call :flash super images\super.img || exit /b 1
if "%wipe%"=="WIPE" (
    "%FASTBOOT%" erase metadata || exit /b 1
    "%FASTBOOT%" erase userdata || exit /b 1
)
"%FASTBOOT%" reboot
echo.
echo Done. The first boot takes a few minutes.
if "%choice%"=="2" echo Install the SukiSU manager app after boot to manage root.
exit /b 0

:flash
"%FASTBOOT%" flash %1 %2 || (echo Flash %1 failed. & exit /b 1)
exit /b 0
