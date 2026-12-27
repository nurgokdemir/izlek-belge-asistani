@echo off
setlocal
cd /d "%~dp0"
title Izlek - Yerel belge asistani
set "PYTHONUTF8=1"
set "TESSDATA_PREFIX=models"
set "IZLEK_COMPOSE=0"
if not exist ".venv\Scripts\python.exe" (
    echo Python 3.12 ile yerel ortam olusturuluyor...
    python.exe -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 12) and sys.maxsize > 2**32 else 1)" >nul 2>nul
    if errorlevel 1 (
        py -3.12-64 -m venv .venv
    ) else (
        python.exe -m venv .venv
    )
    if errorlevel 1 goto python_error
)
set "PY=.venv\Scripts\python.exe"
if exist ".venv\izlek-requirements.txt" (
    fc.exe /b requirements.txt .venv\izlek-requirements.txt >nul 2>nul
    if not errorlevel 1 goto start
)
echo Kutuphaneler kuruluyor. Ilk kurulum internet gerektirir.
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto install_error
copy /y requirements.txt .venv\izlek-requirements.txt >nul
:start
echo Ollama acik olmali. Gerekirse modelleri bir kez indirin.
echo ollama pull qwen2.5:1.5b
echo ollama pull nomic-embed-text
echo Siteyi kullanirken bu pencereyi acik birakin. http://localhost:8765/
"%PY%" -B -X utf8 -m izlek --open
if errorlevel 1 goto install_error
exit /b 0
:python_error
echo Python 3.12 x64 kurulu olmali. README.md dosyasina bakin.
pause
exit /b 1
:install_error
echo Izlek baslatilamadi. Hata ayrintilarini ve README.md dosyasini kontrol edin.
pause
exit /b 1
