@echo off
REM PolyglotStay starten (Windows). Doppelklick genuegt.
cd /d "%~dp0"
if not exist .venv (
    echo Erster Start: Programmumgebung wird eingerichtet. Das dauert einige Minuten ...
    py -3 -m venv .venv || python -m venv .venv
    call .venv\Scripts\activate.bat
    python -m pip install --upgrade pip
    python -m pip install -r requirements.txt
) else (
    call .venv\Scripts\activate.bat
)
echo PolyglotStay wird im Browser geoeffnet. Zum Beenden dieses Fenster schliessen.
python -m streamlit run app.py
pause
