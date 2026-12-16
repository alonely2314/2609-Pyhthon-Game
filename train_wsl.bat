@echo off
setlocal
cd /d "%~dp0" || exit /b 1
rem Forward options as positional arguments, not as part of the shell command.
wsl.exe -d Ubuntu-24.04 --exec bash -lc "exec ~/tf-gpu/bin/python -u tools/train_windows.py --device gpu \"$@\"" train_wsl %*
exit /b %ERRORLEVEL%
