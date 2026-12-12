@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
where conda >nul 2>&1
if errorlevel 1 (
    echo Open Miniconda Prompt or Anaconda Prompt, then run this script again.
    pause
    exit /b 1
)
if not exist ".conda-tf210\python.exe" (
    echo Run setup_training_windows.bat first.
    pause
    exit /b 1
)
call conda run --no-capture-output --prefix "%CD%\.conda-tf210" python -u tools\train_windows.py --device gpu %*
set "TRAIN_EXIT=%ERRORLEVEL%"
echo.
echo Training command exited with code %TRAIN_EXIT%. See training_runs for logs.
pause
exit /b %TRAIN_EXIT%
