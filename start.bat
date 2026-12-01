@echo off
REM UTF-8 console, for the Turkish messages below
chcp 65001 >NUL
REM Palimpsest launcher (Windows). Double-click this file to start the app.
cd /d "%~dp0"
echo Starting Palimpsest...
REM If installed via git, pull updates automatically. --ff-only means this is
REM a no-op (not a merge) the moment a tracked file has local edits, and
REM GIT_TERMINAL_PROMPT=0 makes a missing/expired credential fail instantly
REM instead of hanging the launcher on a login prompt. projects\ and key.txt
REM are gitignored, so this never touches your books or your key.
if exist .git (
  echo Checking for updates...
  set GIT_TERMINAL_PROMPT=0
  git pull --ff-only --quiet >NUL 2>&1
)
REM Palimpsest keeps its libraries in its own environment, .venv in this folder (gitignored, so updates never
REM touch it), made once with Python 3.10+; libraries installed into the system Python by older versions are left
REM alone.
if not exist ".venv\Scripts\python.exe" (
  set "PY="
  py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >NUL 2>&1 && set "PY=py -3"
  if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 10))" >NUL 2>&1 && set "PY=python"
)
if not exist ".venv\Scripts\python.exe" if not defined PY (
  echo Palimpsest needs Python 3.10 or newer: https://www.python.org/downloads/
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  echo Setting up Palimpsest's own Python environment ^(.venv^), once.
  %PY% -m venv .venv
)
if not exist ".venv\Scripts\python.exe" (
  echo Could not create .venv.
  pause
  exit /b 1
)
REM Libraries: installed again whenever requirements.txt changes (its SHA-256 is kept in .venv after a good install).
set "WANT="
set "HAVE="
for /f "usebackq delims=" %%h in (`".venv\Scripts\python.exe" -c "import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], 'rb').read()).hexdigest())" requirements.txt`) do set "WANT=%%h"
if exist ".venv\requirements.sha256" set /p HAVE=<".venv\requirements.sha256"
REM If installing fails: a .venv that was fully installed once opens as it was (warned); a new one does not open.
if not "%WANT%"=="%HAVE%" (
  echo Installing the required libraries...
  ".venv\Scripts\python.exe" -m pip install --quiet --disable-pip-version-check -r requirements.txt
  if errorlevel 1 (
    if exist ".venv\requirements.sha256" (
      echo Yeni kütüphaneler kurulamadı; Palimpsest eski kurulumla açılıyor, bazı özellikler çalışmayabilir. Bir sonraki açılışta yeniden denenecek. / New libraries could not be installed; opening with the previous setup.
    ) else (
      echo Kütüphaneler kurulamadı, internet bağlantını kontrol edip yeniden aç. / Could not install the libraries; check your internet connection and open again.
      pause
      exit /b 1
    )
  ) else (
    >".venv\requirements.sha256" echo %WANT%
  )
)
REM The PDF reader's models (Marker): downloaded once, at the first start after installing, into
REM %USERPROFILE%\.palimpsest\models. Without internet the app still opens; PDF import waits for a start with internet.
REM (Not yet tried on a real Windows machine.)
if not exist "%USERPROFILE%\.palimpsest\models\.ready" (
  echo İlk açılış: PDF okuyucusunun modelleri iniyor ^(yaklaşık 150 MB, bir iki dakika; bir kez^). / First start: downloading the PDF reader's models ^(about 150 MB, a minute or two, once^).
  ".venv\Scripts\python.exe" marker_reader.py --models >NUL 2>&1
  if errorlevel 1 echo Modeller inemedi ^(internet yok mu?^). Palimpsest açılıyor; PDF içe aktarma, internete bağlıyken bir sonraki açılışta hazır olur. / Could not download the models ^(no internet?^); the app opens, PDF import will be ready after a start with internet.
)
".venv\Scripts\python.exe" server.py
pause
