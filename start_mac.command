#!/bin/bash
# PolyglotStay starten (macOS). Doppelklick genuegt.
cd "$(dirname "$0")"
if [ ! -d .venv ]; then
  echo "Erster Start: Programmumgebung wird eingerichtet. Das dauert einige Minuten ..."
  python3 -m venv .venv
  source .venv/bin/activate
  python -m pip install --upgrade pip
  python -m pip install -r requirements.txt
else
  source .venv/bin/activate
fi
echo "PolyglotStay wird im Browser geoeffnet. Zum Beenden dieses Fenster schliessen."
python -m streamlit run app.py
