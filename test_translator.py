"""
Unit-Tests für translator.py
Start:  python -m pytest tests
Die Tests rufen die echte API NICHT auf, sondern simulieren ihre Antworten.
"""

import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import translator as tr  # noqa: E402


class FalscheAntwort:
    def __init__(self, status=200, daten=None):
        self.status_code = status
        self._daten = daten or {}

    def json(self):
        return self._daten


class FalscheSitzung:
    """Ersetzt requests.post und merkt sich die gesendete Anfrage."""

    def __init__(self, antwort=None, fehler=None):
        self.antwort, self.fehler, self.anfrage = antwort, fehler, None

    def post(self, url, **kwargs):
        self.anfrage = {"url": url, **kwargs}
        if self.fehler:
            raise self.fehler
        return self.antwort


GUTE_ANTWORT = {
    "model": "mistral-small-2603",
    "choices": [{"message": {"content": "  Dear guest, thank you for your enquiry.  "}}],
    "usage": {"prompt_tokens": 200, "completion_tokens": 100},
}


def test_erfolgreiche_uebersetzung():
    sitzung = FalscheSitzung(FalscheAntwort(200, GUTE_ANTWORT))
    erg = tr.uebersetzen("Sehr geehrter Gast, danke für Ihre Anfrage.", "de", "en",
                         api_schluessel="test", sitzung=sitzung)
    assert erg.text == "Dear guest, thank you for your enquiry."
    assert erg.modell == "mistral-small-2603"
    assert (erg.token_eingabe, erg.token_ausgabe) == (200, 100)
    assert erg.kosten_usd == pytest.approx((200 * 0.165 + 100 * 0.66) / 1_000_000)


def test_eu_endpunkt_und_schluessel_im_header():
    sitzung = FalscheSitzung(FalscheAntwort(200, GUTE_ANTWORT))
    tr.uebersetzen("Hallo", "de", "en", api_schluessel="geheim", sitzung=sitzung)
    assert sitzung.anfrage["url"].startswith("https://api.eu.mistral.ai")
    assert sitzung.anfrage["headers"]["Authorization"] == "Bearer geheim"
    assert sitzung.anfrage["json"]["temperature"] == tr.TEMPERATUR


def test_prompt_enthaelt_sprachen_anrede_und_glossar():
    nachrichten = tr.prompt_erstellen("Hallo", "de", "es", "buchung", True,
                                      [("Halbpension", "media pensión")])
    system = nachrichten[0]["content"]
    assert "from German" in system and "into Spanish" in system
    assert "usted" in system
    assert "Halbpension -> media pensión" in system
    assert nachrichten[1] == {"role": "user", "content": "Hallo"}


def test_informelle_anrede():
    system = tr.prompt_erstellen("Hi", "en", "de", "frei", False, [])[0]["content"]
    assert "'du'" in system


def test_glossar_wird_geladen_und_gefiltert():
    glossar = tr.glossar_laden()
    assert len(glossar) >= 10
    paare = tr.glossar_fuer_paar(glossar, "de", "fr")
    assert ("Halbpension", "demi-pension") in paare


@pytest.mark.parametrize("text, quelle, ziel, meldung", [
    ("", "de", "en", "Text"),
    ("Hallo", "de", "de", "gleich"),
    ("Hallo", "de", "it", "nicht unterstützt"),
    ("x" * 5001, "de", "en", "zu lang"),
])
def test_ungueltige_eingaben(text, quelle, ziel, meldung):
    with pytest.raises(tr.UebersetzungsFehler, match=meldung):
        tr.uebersetzen(text, quelle, ziel, api_schluessel="test",
                       sitzung=FalscheSitzung(FalscheAntwort(200, GUTE_ANTWORT)))


def test_fehlender_schluessel(monkeypatch):
    monkeypatch.delenv("MISTRAL_API_KEY", raising=False)
    with pytest.raises(tr.UebersetzungsFehler, match="API-Schlüssel"):
        tr.uebersetzen("Hallo", "de", "en")


@pytest.mark.parametrize("status, meldung", [
    (401, "ungültig"), (429, "Zu viele"), (500, "Code 500"),
])
def test_api_fehlercodes(status, meldung):
    with pytest.raises(tr.UebersetzungsFehler, match=meldung):
        tr.uebersetzen("Hallo", "de", "en", api_schluessel="test",
                       sitzung=FalscheSitzung(FalscheAntwort(status)))


def test_keine_verbindung():
    sitzung = FalscheSitzung(fehler=requests.ConnectionError())
    with pytest.raises(tr.UebersetzungsFehler, match="Verbindung"):
        tr.uebersetzen("Hallo", "de", "en", api_schluessel="test", sitzung=sitzung)


def test_unerwartete_antwort():
    with pytest.raises(tr.UebersetzungsFehler, match="Unerwartete"):
        tr.uebersetzen("Hallo", "de", "en", api_schluessel="test",
                       sitzung=FalscheSitzung(FalscheAntwort(200, {"choices": []})))


def test_personenbezogene_daten_erkennen_und_maskieren():
    text = "Bitte melden Sie sich unter anna.muster@mail.de oder +49 171 2345678."
    assert tr.personenbezogene_daten_finden(text) == ["E-Mail-Adresse", "Telefonnummer"]
    maskiert = tr.personenbezogene_daten_maskieren(text)
    assert "anna.muster" not in maskiert and "2345678" not in maskiert
    assert "[E-MAIL]" in maskiert and "[TELEFON]" in maskiert


def test_preise_und_uhrzeiten_sind_keine_telefonnummern():
    text = "Das Zimmer kostet 120 - 150 Euro, Check-in von 15:00 bis 22:00 Uhr am 12.11.2026."
    assert tr.personenbezogene_daten_finden(text) == []
    assert tr.personenbezogene_daten_maskieren(text) == text


def test_iban_wird_maskiert():
    text = "Überweisung an DE89 3704 0044 0532 0130 00 bitte."
    assert tr.personenbezogene_daten_finden(text) == ["Bankverbindung (IBAN)"]
    assert "[IBAN]" in tr.personenbezogene_daten_maskieren(text)


def test_ki_hinweis_fuer_alle_sprachen():
    assert set(tr.KI_HINWEIS) == set(tr.SPRACHEN)
