# PolyglotStay – Installations- und Bedienungsanleitung

PolyglotStay ist ein Demonstrator eines KI-gestützten Sprachübersetzers für die schriftliche
Gästekommunikation kleiner Hotels. Er übersetzt Texte zwischen **Deutsch, Englisch, Spanisch und
Französisch** mit dem Sprachmodell **Mistral Small 4** und läuft als kleine Anwendung im Browser.

---

## 1. Was wird benötigt?

| Was | Wozu | Kosten |
|---|---|---|
| Computer mit Windows 10/11 oder macOS und Internetzugang | Betrieb der Anwendung | – |
| Python ab Version 3.11 | Programmiersprache, in der der Demonstrator geschrieben ist | kostenlos |
| Konto bei Mistral AI mit API-Schlüssel | Zugang zum Sprachmodell | wenige Cent für alle Tests |

## 2. Python installieren (einmalig)

**Windows**
1. https://www.python.org/downloads/ öffnen und die aktuelle Version herunterladen.
2. Installationsdatei starten. **Wichtig:** unten das Häkchen bei **„Add python.exe to PATH“** setzen.
3. „Install Now“ klicken.

**macOS**
1. https://www.python.org/downloads/ öffnen, die aktuelle Version für macOS herunterladen und installieren.

## 3. API-Schlüssel bei Mistral AI anlegen (einmalig)

1. https://console.mistral.ai öffnen und ein Konto anlegen.
2. Im Bereich **Billing** den kostenpflichtigen Tarif mit Zahlungsmittel aktivieren.
   Grund: Nur so kann der Nutzung der Texte zum Modelltraining widersprochen werden (Anforderung A17).
3. Unter **Admin → Privacy** die Option zur Verwendung der Daten für Modellverbesserung **deaktivieren**.
4. Unter **API Keys** einen neuen Schlüssel erzeugen und kopieren. Der Schlüssel wird nur einmal
   angezeigt. Er ist wie ein Passwort zu behandeln und darf nicht weitergegeben werden.

> Hinweis: Die Bezeichnungen der Menüpunkte können sich bei Mistral AI ändern.

## 4. Schlüssel hinterlegen

Es gibt zwei Möglichkeiten:

- **Einfach:** Anwendung starten (Schritt 5) und den Schlüssel links im Feld
  „API-Schlüssel von Mistral AI“ einfügen. Er gilt nur, solange das Fenster offen ist.
- **Dauerhaft:** Im Ordner `PolyglotStay` die Datei `.env.example` kopieren, die Kopie in `.env`
  umbenennen, mit einem Texteditor öffnen und hinter `MISTRAL_API_KEY=` den Schlüssel einfügen.

## 5. Anwendung starten

**Windows:** Im Ordner `PolyglotStay` doppelt auf **`start_windows.bat`** klicken.

**macOS:** Rechtsklick auf **`start_mac.command`** → **Öffnen** → **Öffnen** bestätigen.

Beim ersten Start werden die benötigten Programmbibliotheken automatisch installiert (einige Minuten).
Danach öffnet sich der Browser mit der Adresse `http://localhost:8501`.

Zum Beenden das schwarze Fenster (Eingabeaufforderung bzw. Terminal) schließen.

<details>
<summary>Alternative: Start über die Kommandozeile</summary>

```bash
cd PolyglotStay
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS:  source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```
</details>

## 6. Bedienung

1. Links **Ausgangssprache**, **Zielsprache**, **Art des Textes** und **Anrede** wählen.
2. Den Text in das linke Feld einfügen. Keine Namen, Adressen, Telefonnummern oder Zahlungsdaten
   eingeben; Platzhalter wie `[NAME]` verwenden. Erkennt die Anwendung E-Mail-Adressen,
   Telefonnummern oder IBAN, erscheint eine Warnung und die Daten werden vor dem Senden ersetzt.
3. **Übersetzen** klicken.
4. Die Übersetzung im rechten Feld prüfen und bei Bedarf korrigieren.
5. Häkchen bei **„Ich habe die Übersetzung geprüft und freigegeben“** setzen. Erst dann kann der Text
   heruntergeladen oder über das Kopier-Symbol übernommen werden.

## 7. Testsatz ausführen (Beispielübersetzungen für Phase 3)

1. Anwendung starten (Schritt 5) und den API-Schlüssel hinterlegen (Schritt 4).
2. Ganz unten den Bereich **„Testsatz ausführen“** aufklappen und **„Testsatz jetzt übersetzen“** klicken.
3. Nach etwa 1–2 Minuten **„Ergebnisse herunterladen“** klicken. Die Datei `testsatz_ergebnisse.csv`
   lässt sich mit Excel öffnen.
4. Für den Vergleich: jeden Originaltext auf https://www.deepl.com in dieselbe Zielsprache übersetzen
   und das Ergebnis in die Spalte `uebersetzung_deepl` kopieren.

Die Beispiele stehen in `daten/testsatz.csv` und können dort ergänzt werden.

## 8. Online-Betrieb ohne Installation (optional)

Die Anwendung kann kostenlos über **Streamlit Community Cloud** (https://streamlit.io/cloud) laufen:
Projektordner in ein GitHub-Repository hochladen, dort als App mit der Hauptdatei `app.py` anlegen und
den Schlüssel unter **Settings → Secrets** als `MISTRAL_API_KEY = "…"` eintragen. Der Schlüssel gehört
nie in den Programmcode.

## 9. Aufbau des Ordners

| Datei / Ordner | Inhalt |
|---|---|
| `app.py` | Benutzeroberfläche im Browser (Streamlit) |
| `translator.py` | Übersetzungslogik: Prompt, Aufruf des Sprachmodells, Datenschutzprüfung, Kosten |
| `testsatz.py` | Übersetzt alle Beispiele des Testsatzes und erzeugt die Ergebnisdatei |
| `daten/testsatz.csv` | 12 Beispieltexte aus dem Hotelalltag mit Prüfziel |
| `daten/glossar.csv` | Feste Hotelbegriffe in vier Sprachen; kann um eigene Begriffe ergänzt werden |
| `tests/` | Automatische Tests (Unit- und Integrationstests) |
| `requirements.txt` | Benötigte Programmbibliotheken mit festen Versionen |
| `.env.example` | Vorlage für den API-Schlüssel |
| `.streamlit/config.toml` | Darstellungseinstellungen |
| `start_windows.bat`, `start_mac.command` | Startdateien |

## 10. Tests ausführen

```bash
python -m pytest tests
```
Die Tests simulieren die Antworten des Sprachmodells und benötigen daher keinen API-Schlüssel.

## 11. Häufige Probleme

| Meldung | Lösung |
|---|---|
| „Kein API-Schlüssel gefunden“ | Schlüssel links eingeben oder Datei `.env` anlegen (Schritt 4). |
| „Der API-Schlüssel ist ungültig“ | Schlüssel neu kopieren; auf Leerzeichen am Anfang/Ende achten. |
| „Zu viele Anfragen“ | Einige Sekunden warten und erneut versuchen. |
| „python“ wird nicht gefunden (Windows) | Python neu installieren und „Add python.exe to PATH“ aktivieren. |
| Fehler mit Code 404 | Modell am EU-Endpunkt nicht verfügbar: in `.env` `MISTRAL_ENDPOINT=https://api.mistral.ai/v1/chat/completions` setzen. |

## 12. Technische Eckdaten

- Sprachmodell: Mistral Small 4 (Modellname `mistral-small-latest`, Apache-2.0-Lizenz)
- Schnittstelle: EU-Endpunkt `https://api.eu.mistral.ai/v1/chat/completions` (Verarbeitung in der EU)
- Temperatur 0,2 für gleichbleibende Übersetzungen
- Programmbibliotheken: Streamlit (Apache 2.0), Requests (Apache 2.0), python-dotenv (BSD-3-Clause), pytest (MIT)
- Es werden keine Texte gespeichert.
