@echo off
cd /d "%~dp0"
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python for Windows with Tcl/Tk enabled.
  pause
  exit /b 1
)
where ffmpeg >nul 2>nul
if errorlevel 1 echo WARNING: FFmpeg was not found on PATH. Import/export will not work until FFmpeg is installed.
python app.py
if errorlevel 1 pause
