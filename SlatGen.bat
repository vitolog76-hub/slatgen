@echo off
rem Avvio rapido di SlatGen su Windows (doppio clic).
rem Al primo avvio crea la venv e installa le dipendenze.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Creazione ambiente virtuale e installazione dipendenze...
    py -3 -m venv .venv 2>nul || python -m venv .venv
    if errorlevel 1 (
        echo.
        echo Python 3.10+ non trovato. Installalo da https://www.python.org/downloads/
        echo Ricordati di spuntare "Add python.exe to PATH".
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Installazione dipendenze non riuscita (serve connessione internet).
        pause
        exit /b 1
    )
)

".venv\Scripts\python.exe" -m streamlit run app.py
pause
