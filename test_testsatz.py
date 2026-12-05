"""
Tests für den Testsatz (Phase 3). Die Übersetzung wird simuliert.
"""

import csv
import io
import sys
from pathlib import Path

from streamlit.testing.v1 import AppTest

PROJEKT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJEKT))
import testsatz  # noqa: E402
import translator as tr  # noqa: E402


def _simuliert(text, quelle, ziel, textart="email", formell=True, **_):
    return tr.Ergebnis(text=f"[{ziel}] {text}", modell="mistral-small-2603",
                       token_eingabe=100, token_ausgabe=50)


def test_testsatz_ist_vollstaendig_und_gueltig():
    faelle = testsatz.laden()
    assert len(faelle) >= 10
    assert len({f["id"] for f in faelle}) == len(faelle)          # eindeutige IDs
    for f in faelle:
        assert f["quelle"] in tr.SPRACHEN and f["ziel"] in tr.SPRACHEN
        assert f["quelle"] != f["ziel"]
        assert f["textart"] in tr.TEXTARTEN
        assert f["formell"] in ("ja", "nein")
        assert f["text"].strip()
    # alle vier Sprachen kommen als Ausgangs- oder Zielsprache vor (A02)
    assert {f["quelle"] for f in faelle} | {f["ziel"] for f in faelle} == set(tr.SPRACHEN)


def test_ausfuehren_maskiert_und_sammelt_ergebnisse():
    faelle = [f for f in testsatz.laden() if f["id"] == "T10"]
    erg = testsatz.ausfuehren(faelle, uebersetzer=_simuliert, pause_sekunden=0)
    zeile = erg[0]
    assert "rezeption@hotel-seeblick.de" not in zeile["gesendeter_text"]
    assert "[E-MAIL]" in zeile["gesendeter_text"] and "[TELEFON]" in zeile["gesendeter_text"]
    assert zeile["uebersetzung_mistral"].startswith("[en] ")
    assert zeile["modell"] == "mistral-small-2603" and zeile["fehler"] == ""


def test_fehler_brechen_durchlauf_nicht_ab():
    aufrufe = []

    def wechselnd(text, quelle, ziel, *a, **k):
        aufrufe.append(1)
        if len(aufrufe) == 1:
            raise tr.UebersetzungsFehler("Zu viele Anfragen.")
        return _simuliert(text, quelle, ziel)

    erg = testsatz.ausfuehren(testsatz.laden()[:3], uebersetzer=wechselnd, pause_sekunden=0)
    assert len(erg) == 3
    assert erg[0]["fehler"] == "Zu viele Anfragen." and erg[1]["fehler"] == ""


def test_csv_fuer_excel():
    erg = testsatz.ausfuehren(testsatz.laden()[:2], uebersetzer=_simuliert, pause_sekunden=0)
    daten = testsatz.als_csv(erg)
    assert daten.startswith("﻿".encode("utf-8"))              # BOM für Excel
    zeilen = list(csv.DictReader(io.StringIO(daten.decode("utf-8-sig")), delimiter=";"))
    assert len(zeilen) == 2 and list(zeilen[0]) == testsatz.SPALTEN
    assert zeilen[0]["uebersetzung_deepl"] == ""                     # Spalte zum Ausfüllen


def test_testsatz_in_der_oberflaeche(monkeypatch):
    monkeypatch.setattr(tr, "uebersetzen", _simuliert)
    monkeypatch.setattr(testsatz.time, "sleep", lambda *_: None)
    app = AppTest.from_file(str(PROJEKT / "app.py"), default_timeout=60).run()
    app.button(key="testsatz_start").click().run()
    assert any("Beispiele übersetzt" in s.value for s in app.success)
    assert app.get("download_button")[-1].proto.label.startswith("Ergebnisse herunterladen")
