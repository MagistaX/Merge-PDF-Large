@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "app.py" goto incomplete
if not exist "setup_local.py" goto incomplete
if exist "python\python.exe" goto checkpackages
if not exist "runtime\python.zip" goto source
call :unpack python 95786ec4d1d30f7ed7ac59cfbef177f0685efa28c41a6c433bf38cef9583a006
if errorlevel 1 goto unpackerror
:checkpackages
if exist "packages\pikepdf\__init__.py" goto portable
if not exist "runtime\packages.zip" goto incomplete
call :unpack packages e738b17285720e31d36c4bbfb72bd102d6560921b2034e735987023fef05320d
if errorlevel 1 goto unpackerror
:portable
set "TCL_LIBRARY=%CD%\python\tcl\tcl8.6"
set "TK_LIBRARY=%CD%\python\tcl\tk8.6"
"python\python.exe" -I -B setup_local.py
if errorlevel 1 goto setuperror
goto launch
:source
if not exist ".venv\Scripts\python.exe" goto missing
:launch
".venv\Scripts\python.exe" -I -B -c "import tkinter, pikepdf, pypdfium2, PIL.Image"
if errorlevel 1 goto dependency
if /i "%~1"=="--check" goto success
".venv\Scripts\python.exe" -I -B app.py
if errorlevel 1 goto apperror
:success
popd
exit /b 0

:unpack
echo Preparing the bundled %~1 files for offline use...
set "FOLIO_BUNDLE=%~1"
set "FOLIO_SHA=%~2"
powershell.exe -NoLogo -NoProfile -NonInteractive -Command "$ErrorActionPreference='Stop'; try { Add-Type -AssemblyName System.IO.Compression.FileSystem; $base=(Get-Location).ProviderPath; $name=$env:FOLIO_BUNDLE; $zip=[IO.Path]::Combine($base,'runtime',$name+'.zip'); if ((Get-FileHash -LiteralPath $zip -Algorithm SHA256).Hash -ne $env:FOLIO_SHA) { throw 'Archive checksum mismatch. Download a fresh copy.' }; $tmp=[IO.Path]::Combine($base,[guid]::NewGuid().ToString('N')); [IO.Compression.ZipFile]::ExtractToDirectory($zip,$tmp); [IO.Directory]::Move($tmp,[IO.Path]::Combine($base,$name)); exit 0 } catch { Write-Host $_.Exception.Message; exit 1 }"
exit /b %errorlevel%

:missing
echo No local Python runtime or virtual environment was found.
echo Include runtime\python.zip and runtime\packages.zip from the repository,
echo or follow Run from source in README.md to set up a developer environment.
goto failed
:incomplete
echo Required Folio files are missing. Extract the complete ZIP into a new folder.
goto failed
:unpackerror
echo Could not unpack the offline runtime. See the error above.
echo Try a new writable folder with a short path, or use the Win64 release.
goto failed
:setuperror
echo Could not create the local environment. Check write access and free disk space.
goto failed
:dependency
echo A Python dependency failed to load. See the import error above.
echo For a source-only checkout, install requirements.txt in your virtual environment.
goto failed
:apperror
echo Folio stopped with an error. See the details above.
:failed
if /i not "%~1"=="--check" set /p "closePrompt=Press Enter to close..."
popd
exit /b 1
