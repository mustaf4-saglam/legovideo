@echo off
setlocal
pushd "%~dp0"
set "APP="
if exist "%~dp0blender.exe" set "APP=%~dp0blender.exe"
for /f "delims=" %%A in ('dir /b /ad /o-n "%ProgramFiles%\Blender Foundation\Blender 5*" 2^>nul') do if not defined APP if exist "%ProgramFiles%\Blender Foundation\%%A\blender.exe" set "APP=%ProgramFiles%\Blender Foundation\%%A\blender.exe"
if not defined APP for %%A in (blender.exe) do set "APP=%%~$PATH:A"
if not defined APP goto missing
if exist "Hazir\Kadro.blend" goto open
"%APP%" --background --factory-startup --python-exit-code 1 --python "%~dp0park_blender.py"
if errorlevel 1 goto failed
if not exist "Hazir\Kadro.blend" goto failed
:open
start "" "%APP%" "%~dp0Hazir\Kadro.blend"
popd
exit /b 0
:missing
echo Blender 5 bulunamadi. Modeller icin BASLA.html dosyasini acabilirsiniz.
echo Blender: https://www.blender.org/download/
goto stop
:failed
echo Blender dosyalari hazirlanamadi. ZIP'i tamamen cikardiginizdan emin olun.
echo Mevcut projeleriniz korunur. Yukaridaki hata mesajini paylasabilirsiniz.
:stop
pause
popd
exit /b 1
