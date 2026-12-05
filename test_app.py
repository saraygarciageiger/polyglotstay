"""
Integrationstest der Benutzeroberfläche mit dem Streamlit-Testwerkzeug (AppTest).
Die Übersetzung wird simuliert, damit kein API-Schlüssel nötig ist.
"""

import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJEKT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJEKT))
import translator as tr  # noqa: E402


def _app_mit_simulierter_uebersetzung(monkeypatch):
    def simuliert(text, quelle, ziel, textart="email", formell=True, **_):
        return tr.Ergebnis(text=f"[{ziel}] {text}", modell="mistral-small-2603",
                           token_eingabe=150, token_ausgabe=80)
    monkeypatch.setattr(tr, "uebersetzen", simuliert)
    return AppTest.from_file(str(PROJEKT / "app.py"), default_timeout=30).run()


def test_ablauf_uebersetzen_pruefen_freigeben(monkeypatch):
    app = _app_mit_simulierter_uebersetzung(monkeypatch)
    app.text_area[0].input("Vielen Dank für Ihre Buchung.").run()
    app.button[0].click().run()

    ausgabe = app.text_area[1].value
    assert ausgabe.startswith("[en] Vielen Dank für Ihre Buchung.")
    assert tr.KI_HINWEIS["en"] in ausgabe          # Kennzeichnung (A05)
    assert app.get("download_button")[0].disabled   # noch nicht freigegeben

    app.checkbox(key="geprueft_1").check().run()   # Freigabe durch Mitarbeitende
    assert not app.get("download_button")[0].disabled


def test_warnung_bei_personenbezogenen_daten(monkeypatch):
    app = _app_mit_simulierter_uebersetzung(monkeypatch)
    app.text_area[0].input("Kontakt: max@beispiel.de").run()
    assert any("personenbezogene" in w.value for w in app.warning)
    app.button[0].click().run()
    assert "max@beispiel.de" not in app.text_area[1].value
    assert "[E-MAIL]" in app.text_area[1].value


def test_fehlermeldung_wird_angezeigt(monkeypatch):
    def fehler(*_, **__):
        raise tr.UebersetzungsFehler("Kein API-Schlüssel gefunden.")
    monkeypatch.setattr(tr, "uebersetzen", fehler)
    app = AppTest.from_file(str(PROJEKT / "app.py"), default_timeout=30).run()
    app.text_area[0].input("Hallo").run()
    app.button[0].click().run()
    assert any("API-Schlüssel" in e.value for e in app.error)
