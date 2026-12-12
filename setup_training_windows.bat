@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
set "PYTHONUTF8=1"
where conda >nul 2>&1
if errorlevel 1 goto :no_conda
if exist ".conda-tf210\python.exe" goto :install_pip
call conda create --prefix "%CD%\.conda-tf210" -c conda-forge python=3.10 cudatoolkit=11.2 cudnn=8.1.0 pip -y
if errorlevel 1 goto :failed
:install_pip
call conda run --no-capture-output --prefix "%CD%\.conda-tf210" python -m pip install -r requirements-training.txt
if errorlevel 1 goto :failed
call conda run --no-capture-output --prefix "%CD%\.conda-tf210" python -c "import tensorflow as tf; print('TensorFlow:', tf.__version__); devices=tf.config.list_physical_devices('GPU'); print('GPU:', devices); assert devices, 'No GPU detected. Check driver and CUDA/cuDNN; see WINDOWS_TRAINING.md'"
if errorlevel 1 goto :failed
echo.
echo TensorFlow 2.10 native Windows GPU environment is ready.
echo Run train_windows.bat --quick first.
pause
exit /b 0
:no_conda
echo Open Miniconda Prompt or Anaconda Prompt, then run this script again.
echo See WINDOWS_TRAINING.md for prerequisites.
pause
exit /b 1
:failed
echo.
echo Setup or GPU check failed. Read the error above and WINDOWS_TRAINING.md.
pause
exit /b 1
