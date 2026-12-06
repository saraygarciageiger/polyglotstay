"""
PolyglotStay – Testsatz für Phase 3
===================================

Übersetzt alle Beispiele aus daten/testsatz.csv nacheinander mit dem
Demonstrator und speichert die Ergebnisse als CSV-Datei (für Excel).

Die Datei enthält leere Spalten für den Vergleich mit DeepL
(Übersetzung von deepl.com hineinkopieren) und für eigene Anmerkungen.
"""

from __future__ import annotations

import csv
import io
import time
from pathlib import Path
from typing import Callable

import translator as tr

TESTSATZ_DATEI = Path(__file__).parent / "daten" / "testsatz.csv"

SPALTEN = [
    "id", "szenario", "richtung", "textart", "anrede", "pruefziel",
    "originaltext", "gesendeter_text", "uebersetzung_mistral",
    "modell", "versuche", "token_eingabe", "token_ausgabe", "kosten_usd", "dauer_s",
    "fehler", "uebersetzung_deepl", "anmerkungen",
]


def laden(pfad: Path = TESTSATZ_DATEI) -> list[dict[str, str]]:
    """Liest die Testfälle (Trennzeichen Semikolon, UTF-8)."""
    with pfad.open(encoding="utf-8", newline="") as datei:
        return list(csv.DictReader(datei, delimiter=";"))


def ausfuehren(
    faelle: list[dict[str, str]],
    api_schluessel: str | None = None,
    fortschritt: Callable[[int, int, dict], None] | None = None,
    pause_sekunden: float = 1.0,
    uebersetzer: Callable = None,
) -> list[dict[str, object]]:
    """Übersetzt alle Fälle. Fehler einzelner Fälle brechen den Durchlauf nicht ab."""
    uebersetzer = uebersetzer or tr.uebersetzen
    ergebnisse = []
    for nummer, fall in enumerate(faelle, start=1):
        formell = fall["formell"].strip().lower() in ("ja", "true", "1")
        gesendet = tr.personenbezogene_daten_maskieren(fall["text"])  # wie in der App (A12)
        zeile = {
            "id": fall["id"],
            "szenario": fall["szenario"],
            "richtung": f'{tr.SPRACHEN[fall["quelle"]]} → {tr.SPRACHEN[fall["ziel"]]}',
            "textart": tr.TEXTARTEN[fall["textart"]],
            "anrede": "formell" if formell else "informell",
            "pruefziel": fall["pruefziel"],
            "originaltext": fall["text"],
            "gesendeter_text": gesendet,
            "uebersetzung_mistral": "", "modell": "", "versuche": "", "token_eingabe": "",
            "token_ausgabe": "", "kosten_usd": "", "dauer_s": "", "fehler": "",
            "uebersetzung_deepl": "", "anmerkungen": "",
        }
        start = time.perf_counter()
        try:
            erg = uebersetzer(gesendet, fall["quelle"], fall["ziel"], fall["textart"],
                              formell, api_schluessel=api_schluessel)
            zeile.update({
                "uebersetzung_mistral": erg.text,
                "modell": erg.modell,
                "versuche": getattr(erg, "versuche", 1),
                "token_eingabe": erg.token_eingabe,
                "token_ausgabe": erg.token_ausgabe,
                "kosten_usd": f"{erg.kosten_usd:.6f}",
            })
        except tr.UebersetzungsFehler as fehler:
            zeile["fehler"] = str(fehler)
        zeile["dauer_s"] = f"{time.perf_counter() - start:.1f}"
        ergebnisse.append(zeile)
        if fortschritt:
            fortschritt(nummer, len(faelle), zeile)
        if pause_sekunden and nummer < len(faelle):
            time.sleep(pause_sekunden)  # schont das Anfragelimit der API
    return ergebnisse


def als_csv(ergebnisse: list[dict[str, object]]) -> bytes:
    """CSV mit Semikolon und BOM, damit Excel Umlaute und Spalten korrekt erkennt."""
    puffer = io.StringIO()
    schreiber = csv.DictWriter(puffer, fieldnames=SPALTEN, delimiter=";")
    schreiber.writeheader()
    schreiber.writerows(ergebnisse)
    return puffer.getvalue().encode("utf-8-sig")
