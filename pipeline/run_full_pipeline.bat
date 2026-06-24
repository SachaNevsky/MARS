@echo off
setlocal

echo ========================================
echo Running full analysis pipeline
echo ========================================
echo.

if not exist ".venvs\pose2d_py312\Scripts\python.exe" (
    echo ERROR: pose2d_py312 environment not found.
    echo Please run setup_envs_windows.bat first.
    pause
    exit /b 1
)

if not exist ".venvs\poseformer_py39\Scripts\python.exe" (
    echo ERROR: poseformer_py39 environment not found.
    echo Please run setup_envs_windows.bat first.
    pause
    exit /b 1
)

.venvs\pose2d_py312\Scripts\python.exe analysis_scripts\run_full_pipeline.py

if errorlevel 1 (
    echo.
    echo ========================================
    echo Pipeline failed.
    echo ========================================
    pause
    exit /b 1
)

echo.
echo ========================================
echo Pipeline complete.
echo ========================================