"""
PolyglotStay – Übersetzungslogik
================================

Dieses Modul enthält alles, was mit dem Sprachmodell zu tun hat:
  1. den Prompt (die Arbeitsanweisung an das Modell) zusammenbauen,
  2. das Modell über die Programmierschnittstelle (API) von Mistral AI aufrufen,
  3. das Ergebnis und den Verbrauch (Token, Kosten) zurückgeben.

Die Benutzeroberfläche (app.py) ruft nur die Funktion `uebersetzen()` auf.
"""

from __future__ import annotations

import csv
import os
import re
from dataclasses import dataclass
from pathlib import Path

import requests

# ---------------------------------------------------------------------------
# Grundeinstellungen
# ---------------------------------------------------------------------------

# EU-Endpunkt: Die Verarbeitung der Texte findet in der EU statt (Anforderung A14).
STANDARD_ENDPUNKT = "https://api.eu.mistral.ai/v1/chat/completions"

# Mistral Small 4 – Apache-2.0-Lizenz (Anforderung A09).
STANDARD_MODELL = "mistral-small-latest"

# Listenpreise Mistral Small 4 in US-Dollar je 1 Million Token,
# EU-Endpunkt mit Aufschlag Faktor 1,1 (Stand: November 2026).
PREIS_EINGABE_USD = 0.15 * 1.1
PREIS_AUSGABE_USD = 0.60 * 1.1

# Niedrige Temperatur = möglichst gleichbleibende, sachliche Übersetzungen.
TEMPERATUR = 0.2

# Erneuter Versuch, falls das Modell keine gültige Übersetzung liefert (Version 3).
WIEDERHOLUNGEN = 1

# Typische Sätze der Arbeitsanweisung; tauchen sie in der Ausgabe auf, ist sie ungültig.
_ANWEISUNGS_MERKMALE = (
    "You are a professional translator",
    "Your only task is translation",
    "Translate the text between <text>",
    "Use these fixed hotel terms",
)

# Abbruch, falls die API nicht antwortet (Sekunden).
TIMEOUT_SEKUNDEN = 60

SPRACHEN = {
    "de": "Deutsch",
    "en": "Englisch",
    "es": "Spanisch",
    "fr": "Französisch",
}

SPRACHEN_ENGLISCH = {
    "de": "German",
    "en": "English",
    "es": "Spanish",
    "fr": "French",
}

TEXTARTEN = {
    "email": "E-Mail (an oder von Gästen)",
    "buchung": "Buchungs- oder Reservierungsbestätigung",
    "hausinfo": "Hausinformation (z. B. Check-in, Frühstück, WLAN)",
    "frei": "Sonstiger Text",
}

# Beschreibung der Textart für die Arbeitsanweisung an das Modell (englisch).
TEXTARTEN_ENGLISCH = {
    "email": "an email to or from a hotel guest",
    "buchung": "a booking or reservation confirmation",
    "hausinfo": "hotel information for guests (e.g. check-in, breakfast, Wi-Fi)",
    "frei": "other hotel-related text",
}

# Hinweis zur maschinellen Übersetzung in der jeweiligen Zielsprache (Anforderung A05).
KI_HINWEIS = {
    "de": "Hinweis: Dieser Text wurde mit KI-Unterstützung übersetzt und von unserem Team geprüft.",
    "en": "Note: This text was translated with the help of AI and reviewed by our team.",
    "es": "Nota: Este texto se ha traducido con ayuda de IA y ha sido revisado por nuestro equipo.",
    "fr": "Remarque : ce texte a été traduit à l'aide de l'IA et vérifié par notre équipe.",
}

GLOSSAR_DATEI = Path(__file__).parent / "daten" / "glossar.csv"


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------

@dataclass
class Ergebnis:
    """Was nach einer Übersetzung an die Oberfläche zurückgegeben wird."""

    text: str
    modell: str
    token_eingabe: int
    token_ausgabe: int
    versuche: int = 1

    @property
    def kosten_usd(self) -> float:
        return (
            self.token_eingabe * PREIS_EINGABE_USD
            + self.token_ausgabe * PREIS_AUSGABE_USD
        ) / 1_000_000


class UebersetzungsFehler(Exception):
    """Verständliche Fehlermeldung für die Oberfläche."""


def glossar_laden(pfad: Path = GLOSSAR_DATEI) -> list[dict[str, str]]:
    """Liest das Hotel-Glossar (feste Fachbegriffe je Sprache) aus einer CSV-Datei."""
    if not pfad.exists():
        return []
    with pfad.open(encoding="utf-8") as datei:
        return [zeile for zeile in csv.DictReader(datei, delimiter=";")]


def glossar_fuer_paar(glossar: list[dict[str, str]], quelle: str, ziel: str) -> list[tuple[str, str]]:
    """Wählt aus dem Glossar die Begriffspaare für die gewählte Sprachrichtung."""
    paare = []
    for eintrag in glossar:
        q, z = eintrag.get(quelle, "").strip(), eintrag.get(ziel, "").strip()
        if q and z:
            paare.append((q, z))
    return paare


# Einfache Muster für personenbezogene Daten (Anforderung A12).
_MUSTER_EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
_MUSTER_TELEFON_KANDIDAT = re.compile(r"(?:\+|\b00)?\d[\d \t/()-]{6,}\d")
_MUSTER_IBAN = re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}(?:\s?[A-Z0-9]{1,3})?\b")


def _telefon_treffer(text: str) -> list[re.Match]:
    """Telefonnummer = Zahlenfolge mit mindestens 8 Ziffern (Preise oder Uhrzeiten sind kürzer)."""
    return [
        t for t in _MUSTER_TELEFON_KANDIDAT.finditer(text)
        if sum(z.isdigit() for z in t.group()) >= 8
    ]


def personenbezogene_daten_finden(text: str) -> list[str]:
    """Gibt zurück, welche Arten personenbezogener Daten im Text vermutlich vorkommen."""
    funde = []
    if _MUSTER_EMAIL.search(text):
        funde.append("E-Mail-Adresse")
    if _MUSTER_IBAN.search(text):
        funde.append("Bankverbindung (IBAN)")
    elif _telefon_treffer(text):
        funde.append("Telefonnummer")
    return funde


def personenbezogene_daten_maskieren(text: str) -> str:
    """Ersetzt gefundene personenbezogene Daten durch Platzhalter, bevor der Text das Gerät verlässt."""
    text = _MUSTER_EMAIL.sub("[E-MAIL]", text)
    text = _MUSTER_IBAN.sub("[IBAN]", text)
    for treffer in reversed(_telefon_treffer(text)):
        text = text[: treffer.start()] + "[TELEFON]" + text[treffer.end():]
    return text


def prompt_erstellen(
    text: str,
    quelle: str,
    ziel: str,
    textart: str,
    formell: bool,
    glossar_paare: list[tuple[str, str]],
) -> list[dict[str, str]]:
    """Baut die Nachrichten (System- und Nutzerteil) für das Sprachmodell."""
    if quelle == ziel:
        raise UebersetzungsFehler("Ausgangs- und Zielsprache sind gleich.")

    anrede = (
        "Use the formal form of address (e.g. 'Sie' in German, 'usted' in Spanish, 'vous' in French)."
        if formell
        else "Use a friendly, informal form of address (e.g. 'du' in German, 'tú' in Spanish, 'tu' in French)."
    )

    # Version 2 (Phase 3): Im ersten Testlauf hat das Modell Gästeanfragen beantwortet
    # statt sie zu übersetzen und dabei Fakten erfunden. Die folgenden Regeln verhindern das.
    anweisungen = [
        "You are a professional translator for small hotels. Your only task is translation.",
        f"Translate the text between <text> and </text> from {SPRACHEN_ENGLISCH[quelle]} "
        f"into {SPRACHEN_ENGLISCH[ziel]}.",
        f"Text type: {TEXTARTEN_ENGLISCH[textart]}.",
        "The text may be a message from a guest that contains questions or requests. "
        "Never answer, reply to or comment on it - translate it exactly as written.",
        "Do not add, remove or invent any information (no prices, times, names, contact "
        "details or signatures that are not in the original).",
        anrede,
        "Keep the meaning, tone and formatting (line breaks, lists, dates, prices, times).",
        "Keep placeholders such as [E-MAIL], [TELEFON] or [NAME] unchanged.",
        "Output only the translation, without the <text> tags, explanations, comments "
        "or quotation marks.",
    ]
    if glossar_paare:
        liste = "\n".join(f"- {q} -> {z}" for q, z in glossar_paare)
        anweisungen.append("Use these fixed hotel terms where they occur:\n" + liste)

    return [
        {"role": "system", "content": "\n".join(anweisungen)},
        {"role": "user", "content": f"<text>\n{text}\n</text>"},
    ]


# ---------------------------------------------------------------------------
# Hauptfunktion
# ---------------------------------------------------------------------------

def uebersetzen(
    text: str,
    quelle: str,
    ziel: str,
    textart: str = "email",
    formell: bool = True,
    api_schluessel: str | None = None,
    modell: str | None = None,
    endpunkt: str | None = None,
    sitzung: requests.Session | None = None,
) -> Ergebnis:
    """Übersetzt `text` von `quelle` nach `ziel` und gibt ein `Ergebnis` zurück."""
    text = (text or "").strip()
    if not text:
        raise UebersetzungsFehler("Bitte zuerst einen Text eingeben.")
    if len(text) > 5000:
        raise UebersetzungsFehler("Der Text ist zu lang (höchstens 5.000 Zeichen).")
    if quelle not in SPRACHEN or ziel not in SPRACHEN:
        raise UebersetzungsFehler("Diese Sprache wird vom Demonstrator nicht unterstützt.")

    api_schluessel = api_schluessel or os.getenv("MISTRAL_API_KEY", "")
    if not api_schluessel:
        raise UebersetzungsFehler(
            "Kein API-Schlüssel gefunden. Bitte die Datei .env anlegen (siehe Anleitung)."
        )
    modell = modell or os.getenv("MISTRAL_MODEL", STANDARD_MODELL)
    endpunkt = endpunkt or os.getenv("MISTRAL_ENDPOINT", STANDARD_ENDPUNKT)

    nachrichten = prompt_erstellen(
        text, quelle, ziel, textart, formell,
        glossar_fuer_paar(glossar_laden(), quelle, ziel),
    )

    http = sitzung or requests
    token_ein = token_aus = 0
    # Version 3 (Phase 3): Im zweiten Testlauf hat das Modell in einem Fall seine eigene
    # Arbeitsanweisung ausgegeben statt der Übersetzung. Solche Antworten werden erkannt
    # und einmal neu angefragt; bleibt der Fehler, erhält die Nutzerin eine Meldung.
    for versuch in range(1 + WIEDERHOLUNGEN):
        daten = _anfrage_senden(http, endpunkt, api_schluessel, modell, nachrichten)
        try:
            uebersetzung = daten["choices"][0]["message"]["content"].strip()
            # Falls das Modell die Markierungen mit ausgibt, werden sie entfernt.
            uebersetzung = re.sub(r"^\s*<text>\s*|\s*</text>\s*$", "", uebersetzung).strip()
        except (KeyError, IndexError, AttributeError) as fehler:
            raise UebersetzungsFehler("Unerwartete Antwort des Übersetzungsdienstes.") from fehler
        verbrauch = daten.get("usage", {})
        token_ein += int(verbrauch.get("prompt_tokens", 0))
        token_aus += int(verbrauch.get("completion_tokens", 0))
        if not anweisung_ausgegeben(uebersetzung):
            return Ergebnis(
                text=uebersetzung,
                modell=daten.get("model", modell),
                token_eingabe=token_ein,
                token_ausgabe=token_aus,
                versuche=versuch + 1,
            )
    raise UebersetzungsFehler(
        "Das Modell hat keine gültige Übersetzung geliefert. Bitte erneut versuchen."
    )


def anweisung_ausgegeben(text: str) -> bool:
    """Erkennt, ob das Modell (Teile) seiner Arbeitsanweisung statt einer Übersetzung ausgibt."""
    return any(merkmal in text for merkmal in _ANWEISUNGS_MERKMALE)


def _anfrage_senden(http, endpunkt, api_schluessel, modell, nachrichten) -> dict:
    """Schickt eine Anfrage an die Mistral-API und übersetzt HTTP-Fehler in Klartext."""
    try:
        antwort = http.post(
            endpunkt,
            headers={
                "Authorization": f"Bearer {api_schluessel}",
                "Content-Type": "application/json",
            },
            json={"model": modell, "messages": nachrichten, "temperature": TEMPERATUR},
            timeout=TIMEOUT_SEKUNDEN,
        )
    except requests.RequestException as fehler:
        raise UebersetzungsFehler(
            "Keine Verbindung zum Übersetzungsdienst. Bitte Internetverbindung prüfen."
        ) from fehler

    if antwort.status_code == 401:
        raise UebersetzungsFehler("Der API-Schlüssel ist ungültig.")
    if antwort.status_code == 429:
        raise UebersetzungsFehler("Zu viele Anfragen. Bitte kurz warten und erneut versuchen.")
    if antwort.status_code >= 400:
        raise UebersetzungsFehler(
            f"Der Übersetzungsdienst meldet einen Fehler (Code {antwort.status_code})."
        )
    return antwort.json()
