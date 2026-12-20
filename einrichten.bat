@echo off
setlocal
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo  HARMONIE-Job einrichten (GitHub Actions)
echo ============================================================

where git >nul 2>nul
if errorlevel 1 (
  echo git fehlt, wird installiert ...
  winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
  echo.
  echo Git wurde installiert. Bitte dieses Fenster schliessen und einrichten.bat NOCH EINMAL starten.
  pause
  exit /b 0
)
where gh >nul 2>nul
if errorlevel 1 (
  echo GitHub-Konsole fehlt, wird installiert ...
  winget install --id GitHub.cli -e --source winget --accept-package-agreements --accept-source-agreements
  echo.
  echo Die GitHub-Konsole wurde installiert. Bitte dieses Fenster schliessen und einrichten.bat NOCH EINMAL starten.
  pause
  exit /b 0
)

gh auth status >nul 2>nul
if errorlevel 1 (
  echo Anmeldung bei GitHub ^(Browser oeffnet sich, Code eingeben^) ...
  gh auth login --hostname github.com --git-protocol https --web --scopes repo,workflow
  if errorlevel 1 goto fehler
)
gh auth setup-git >nul 2>nul

for /f "delims=" %%u in ('gh api user --jq .login') do set GHUSER=%%u
if "%GHUSER%"=="" goto fehler
echo Angemeldet als %GHUSER%

if not exist .git (
  git init -q -b main
)
git config user.name "harmonie-job" >nul
git config user.email "harmonie-job@users.noreply.github.com" >nul
git add -A
git commit -q -m "HARMONIE-Job" >nul 2>nul

gh repo view %GHUSER%/harmonie-job >nul 2>nul
if errorlevel 1 (
  echo Repo wird angelegt ...
  gh repo create harmonie-job --public --source . --remote origin --push
  if errorlevel 1 goto fehler
) else (
  echo Repo gibt es schon, wird aktualisiert ...
  git remote remove origin >nul 2>nul
  git remote add origin https://github.com/%GHUSER%/harmonie-job.git
  git push -f -u origin main
  if errorlevel 1 goto fehler
)

echo Erster Lauf wird gestartet ...
gh workflow run harmonie.yml --repo %GHUSER%/harmonie-job
timeout /t 8 >nul
gh run watch --repo %GHUSER%/harmonie-job --exit-status
if errorlevel 1 (
  echo.
  echo Der erste Lauf ist fehlgeschlagen. Protokoll: https://github.com/%GHUSER%/harmonie-job/actions
  goto ende
)

echo.
echo ============================================================
echo  FERTIG. Die Daten liegen unter:
echo  https://raw.githubusercontent.com/%GHUSER%/harmonie-job/daten/harmonie-es.json
echo  Diese Adresse bitte an Claude schreiben.
echo ============================================================
goto ende

:fehler
echo.
echo Es ist ein Fehler aufgetreten. Bitte den Text oben an Claude schicken.
:ende
pause
