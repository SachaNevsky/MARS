@echo off
setlocal

echo ========================================
echo Setting up analysis_demo environments
echo ========================================
echo.

where py >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python launcher "py" was not found.
    echo Please install Python 3.12 and Python 3.9 from python.org.
    pause
    exit /b 1
)

echo Checking Python 3.12...
py -3.12 --version
if errorlevel 1 (
    echo ERROR: Python 3.12 was not found.
    echo Please install Python 3.12.
    pause
    exit /b 1
)

echo Checking Python 3.9...
py -3.9 --version
if errorlevel 1 (
    echo ERROR: Python 3.9 was not found.
    echo Please install Python 3.9.
    pause
    exit /b 1
)

echo.
echo Creating Python 3.12 environment for 2D pose and biomechanics...
py -3.12 -m venv .venvs\pose2d_py312
if errorlevel 1 (
    echo ERROR: Failed to create pose2d_py312 environment.
    pause
    exit /b 1
)

echo.
echo Installing 2D pose requirements...
.venvs\pose2d_py312\Scripts\python.exe -m pip install --upgrade pip
.venvs\pose2d_py312\Scripts\python.exe -m pip install -r requirements\requirements_pose2d_py312.txt
if errorlevel 1 (
    echo ERROR: Failed to install 2D pose requirements.
    pause
    exit /b 1
)

echo.
echo Creating Python 3.9 environment for PoseFormerV2...
py -3.9 -m venv .venvs\poseformer_py39
if errorlevel 1 (
    echo ERROR: Failed to create poseformer_py39 environment.
    pause
    exit /b 1
)

echo.
echo Installing PoseFormerV2 requirements...
.venvs\poseformer_py39\Scripts\python.exe -m pip install --upgrade pip
.venvs\poseformer_py39\Scripts\python.exe -m pip install -r requirements\requirements_poseformer_py39.txt
if errorlevel 1 (
    echo ERROR: Failed to install PoseFormerV2 requirements.
    pause
    exit /b 1
)

echo.
echo ========================================
echo Setup complete.
echo ========================================
echo.
echo You can now run:
echo run_full_pipeline.bat
echo.
pause