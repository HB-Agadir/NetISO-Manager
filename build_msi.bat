@echo off
rem Builds dist\NetISOManager-<version>-x64.msi (the app, its launcher and the user guides)
rem and dist\NetISOManager-<version>-portable.zip (the same program folder, nothing to install).
rem Needs Python 3 and the WiX command line tool with its firewall extension:
rem   dotnet tool install --global wix --version 5.0.2
rem   wix extension add -g WixToolset.Firewall.wixext/5.0.2
setlocal
cd /d "%~dp0"
set VERSION=2.2.0
if not exist build_env\Scripts\python.exe python -m venv build_env || exit /b 1
build_env\Scripts\python.exe -m pip install --disable-pip-version-check pyinstaller PySide6-Essentials==6.12.0 sounddevice || exit /b 1
build_env\Scripts\python.exe -m PyInstaller --noconfirm --clean --onedir --windowed ^
    --name "NetISO Manager" --icon "%~dp0app\icon.ico" --paths "%~dp0app" --add-data "%~dp0app\icon.ico;." --add-data "%~dp0app\stub.xex;." --add-data "%~dp0app\guide.json;." ^
    --add-data "%~dp0docs;docs" --add-data "%~dp0app\plugin;plugin" --add-data "%~dp0app\ui;ui" --distpath "%~dp0dist\onedir" ^
    --workpath "%~dp0build_env\work" --specpath "%~dp0build_env" ^
    "%~dp0app\NetISOManagerQt.pyw" || exit /b 1
rem Software OpenGL and unused drawing and image plugins: the window only needs plain widgets.
for %%F in (opengl32sw.dll plugins\platforms\qdirect2d.dll plugins\imageformats\qtiff.dll plugins\imageformats\qwebp.dll) do del /q "%~dp0dist\onedir\NetISO Manager\_internal\PySide6\%%F"
wix build -arch x64 -ext WixToolset.Firewall.wixext -d Version=%VERSION% -d "Source=%~dp0dist\onedir\NetISO Manager" -d "Icon=%~dp0app\icon.ico" ^
    -o "%~dp0dist\NetISOManager-%VERSION%-x64.msi" "%~dp0installer\NetISOManager.wxs" || exit /b 1
powershell -NoProfile -Command "Compress-Archive -Force -Path '%~dp0dist\onedir\NetISO Manager' -DestinationPath '%~dp0dist\NetISOManager-%VERSION%-portable.zip'" || exit /b 1
