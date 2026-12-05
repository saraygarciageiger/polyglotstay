"""
PolyglotStay – Demonstrator eines KI-gestützten Sprachübersetzers für kleine Hotels
==================================================================================

Benutzeroberfläche (läuft im Browser). Start mit:   streamlit run app.py
Die eigentliche Übersetzung erledigt translator.py.
"""

import os

import streamlit as st
from dotenv import load_dotenv

import testsatz
import translator as tr

load_dotenv()  # liest den API-Schlüssel aus der Datei .env (Anforderung A13)

# Online-Betrieb (Streamlit Community Cloud): Schlüssel aus den geschützten "Secrets".
try:
    if not os.getenv("MISTRAL_API_KEY") and "MISTRAL_API_KEY" in st.secrets:
        os.environ["MISTRAL_API_KEY"] = st.secrets["MISTRAL_API_KEY"]
except Exception:  # keine Secrets-Datei vorhanden (lokaler Betrieb)
    pass

st.set_page_config(page_title="PolyglotStay", page_icon="🏨", layout="wide")

# ---------------------------------------------------------------------------
# Kopfbereich
# ---------------------------------------------------------------------------
st.title("🏨 PolyglotStay")
st.caption(
    "Demonstrator eines KI-gestützten Sprachübersetzers für die schriftliche "
    "Gästekommunikation kleiner Hotels · Modell: Mistral Small 4 (EU-Verarbeitung)"
)
st.info(
    "Bitte keine personenbezogenen Gästedaten eingeben (Namen, Adressen, Telefonnummern, "
    "Zahlungsdaten). Jede Übersetzung muss vor dem Versand von Mitarbeitenden geprüft werden.",
    icon="ℹ️",
)

# ---------------------------------------------------------------------------
# Einstellungen (Seitenleiste)
# ---------------------------------------------------------------------------
codes = list(tr.SPRACHEN.keys())
with st.sidebar:
    st.header("Einstellungen")
    quelle = st.selectbox(
        "Ausgangssprache", codes, index=0, format_func=lambda c: tr.SPRACHEN[c]
    )
    ziel = st.selectbox(
        "Zielsprache", codes, index=1, format_func=lambda c: tr.SPRACHEN[c]
    )
    textart = st.selectbox(
        "Art des Textes", list(tr.TEXTARTEN.keys()), format_func=lambda k: tr.TEXTARTEN[k]
    )
    formell = st.radio("Anrede", ["formell (Sie)", "informell (du)"]) == "formell (Sie)"
    hinweis_anfuegen = st.checkbox("Hinweis „maschinell übersetzt“ anfügen", value=True)

    # Falls keine .env-Datei angelegt wurde, kann der Schlüssel hier eingegeben werden.
    # Er wird nur für diese Sitzung im Arbeitsspeicher gehalten, nicht gespeichert (A13).
    api_schluessel = os.getenv("MISTRAL_API_KEY", "")
    if not api_schluessel:
        st.divider()
        api_schluessel = st.text_input(
            "API-Schlüssel von Mistral AI", type="password",
            help="Wird nicht gespeichert. Alternativ dauerhaft in der Datei .env hinterlegen.",
        )
    st.divider()
    st.caption(
        "Glossar: Feste Hotelbegriffe aus daten/glossar.csv werden automatisch verwendet."
    )

# ---------------------------------------------------------------------------
# Eingabe und Ausgabe nebeneinander
# ---------------------------------------------------------------------------
links, rechts = st.columns(2)

with links:
    st.subheader(f"Originaltext ({tr.SPRACHEN[quelle]})")
    eingabe = st.text_area(
        "Text eingeben", height=300, max_chars=5000, label_visibility="collapsed",
        placeholder="z. B. Sehr geehrte Damen und Herren, vielen Dank für Ihre Anfrage …",
    )

    funde = tr.personenbezogene_daten_finden(eingabe) if eingabe else []
    maskieren = False
    if funde:
        st.warning(
            "Möglicherweise personenbezogene Daten gefunden: " + ", ".join(funde) + ".",
            icon="⚠️",
        )
        maskieren = st.checkbox("Vor dem Senden durch Platzhalter ersetzen", value=True)

    uebersetzen_geklickt = st.button("Übersetzen", type="primary", width="stretch")

if uebersetzen_geklickt:
    text = tr.personenbezogene_daten_maskieren(eingabe) if maskieren else eingabe
    with st.spinner("Übersetzung läuft …"):
        try:
            st.session_state["ergebnis"] = tr.uebersetzen(
                text, quelle, ziel, textart, formell, api_schluessel=api_schluessel or None
            )
            st.session_state["ziel"] = ziel
            st.session_state["nr"] = st.session_state.get("nr", 0) + 1
            st.session_state.pop("fehler", None)
        except tr.UebersetzungsFehler as fehler:
            st.session_state["fehler"] = str(fehler)
            st.session_state.pop("ergebnis", None)

with rechts:
    st.subheader(f"Übersetzung ({tr.SPRACHEN[ziel]})")

    if "fehler" in st.session_state:
        st.error(st.session_state["fehler"], icon="❌")

    ergebnis = st.session_state.get("ergebnis")
    if ergebnis:
        endtext = ergebnis.text
        if hinweis_anfuegen:
            endtext += "\n\n" + tr.KI_HINWEIS[st.session_state["ziel"]]

        # Mitarbeitende können die Übersetzung direkt korrigieren.
        bearbeitet = st.text_area(
            "Übersetzung prüfen und bei Bedarf korrigieren", value=endtext, height=300
        )

        # Für jede neue Übersetzung muss die Freigabe erneut gesetzt werden.
        geprueft = st.checkbox(
            "Ich habe die Übersetzung geprüft und freigegeben.",
            key=f"geprueft_{st.session_state.get('nr', 0)}",
        )
        st.download_button(
            "Freigegebene Übersetzung herunterladen (.txt)",
            data=bearbeitet,
            file_name="uebersetzung.txt",
            disabled=not geprueft,  # Freigabe durch Menschen (Anforderung A05)
            width="stretch",
        )
        if geprueft:
            st.code(bearbeitet, language=None, wrap_lines=True)  # mit Kopier-Symbol oben rechts
            st.caption("Text über das Kopier-Symbol oben rechts in die E-Mail übernehmen.")

        st.caption(
            f"Modell: {ergebnis.modell} · Token: {ergebnis.token_eingabe} Eingabe / "
            f"{ergebnis.token_ausgabe} Ausgabe · geschätzte Kosten: "
            f"{ergebnis.kosten_usd:.5f} US-Dollar"
        )
    else:
        st.write("Hier erscheint die Übersetzung.")

# ---------------------------------------------------------------------------
# Testsatz für Phase 3: alle Beispiele auf einmal übersetzen
# ---------------------------------------------------------------------------
st.divider()
with st.expander("🧪 Testsatz ausführen (Beispielübersetzungen für Phase 3)"):
    faelle = testsatz.laden()
    st.write(
        f"Übersetzt alle {len(faelle)} Beispiele aus daten/testsatz.csv nacheinander und "
        "speichert die Ergebnisse als Datei für Excel. Dauer: etwa 1–2 Minuten; "
        "Kosten: deutlich unter 1 Cent."
    )
    if st.button("Testsatz jetzt übersetzen", key="testsatz_start"):
        balken = st.progress(0.0, text="Starte …")

        def _fortschritt(nr, gesamt, zeile):
            balken.progress(nr / gesamt, text=f"{nr}/{gesamt}: {zeile['id']} {zeile['szenario']}")

        st.session_state["testsatz"] = testsatz.ausfuehren(
            faelle, api_schluessel=api_schluessel or None, fortschritt=_fortschritt
        )
    ergebnisse = st.session_state.get("testsatz")
    if ergebnisse:
        fehler = [z for z in ergebnisse if z["fehler"]]
        if fehler:
            st.error(f"{len(fehler)} Beispiel(e) mit Fehler: {fehler[0]['fehler']}", icon="❌")
        else:
            st.success(f"Alle {len(ergebnisse)} Beispiele übersetzt.", icon="✅")
        st.dataframe(
            [{k: z[k] for k in ("id", "szenario", "richtung", "uebersetzung_mistral")}
             for z in ergebnisse],
            hide_index=True,
        )
        st.download_button(
            "Ergebnisse herunterladen (testsatz_ergebnisse.csv)",
            data=testsatz.als_csv(ergebnisse),
            file_name="testsatz_ergebnisse.csv",
            mime="text/csv",
            key="testsatz_download",
        )

st.divider()
st.caption(
    "Demonstrator für Studienzwecke. Grenzen: nur Deutsch, Englisch, Spanisch, Französisch; "
    "keine gesprochene Sprache; keine Anbindung an Hotelsoftware. Die Texte werden nicht "
    "gespeichert."
)
