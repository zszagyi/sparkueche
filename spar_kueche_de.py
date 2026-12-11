import streamlit as st
from google import genai
from google.genai import types
from helpers import (
    erstelle_pdf,
    get_lokale_angebote,
    get_total_visitors,
    render_einkaufsliste_mit_logos,
    render_share_box,
    render_wochenplan_mit_bildern,
)

st.set_page_config(
    page_title="SparKüche PRO – KI Wochenplaner",
    page_icon="🛒",
    layout="wide",
)

if "visited" not in st.session_state:
    st.session_state.visited = True
    total_visits = get_total_visitors(True)
else:
    total_visits = get_total_visitors(False)

st.markdown(
    """
    <style>
    .main-header {
        background: linear-gradient(135deg, #0F766E 0%, #115E59 100%);
        padding: 22px 26px;
        border-radius: 14px;
        color: white;
        margin-bottom: 18px;
    }
    .main-header h1 { margin: 0; font-size: 28px; font-weight: 800; }
    .main-header p { margin: 6px 0 0 0; font-size: 15px; opacity: 0.92; }
    </style>
    <div class="main-header">
        <h1>🛒 SparKüche PRO – Dein KI-Wochenplaner</h1>
        <p>Plane günstige Familiengerichte aus echten Supermarkt-Angeboten in deiner Nähe & deinen Vorräten.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("📍 Standort & Radius")
    plz = st.text_input("Deutsche Postleitzahl (PLZ)", value="44359", max_chars=5).strip()
    radius_km = st.slider("Suchradius (km)", min_value=1, max_value=15, value=3, step=1)

    angebote_liste = []
    if len(plz) == 5 and plz.isdigit():
        with st.spinner("Suche echte Märkte & Angebote..."):
            angebote_liste = get_lokale_angebote(plz, radius_km)
        st.success(f"✅ {len(angebote_liste)} Treffer im Umkreis {radius_km} km")
        with st.expander("🏪 Gefundene Märkte & Angebote anzeigen", expanded=True):
            for zeile in angebote_liste:
                st.caption(f"• {zeile}")
    else:
        st.warning("Bitte eine gültige 5-stellige PLZ eingeben.")

    st.divider()
    st.subheader("👨‍👩‍👧‍👦 Haushalt & Vorlieben")
    personen = st.number_input("Anzahl Personen", min_value=1, max_value=10, value=2)
    tage = st.slider("Anzahl Tage", min_value=3, max_value=7, value=5)
    budget_eur = st.number_input("Wochenbudget ca. (€)", min_value=15, max_value=250, value=50, step=5)
    ernaehrung = st.selectbox(
        "Ernährungsweise",
        ["Alles (Klassisch)", "Vegetarisch", "Vegan", "Low Carb / Proteinreich", "Familienfreundlich & Schnell"],
    )

    st.divider()
    st.caption(f"👥 Besucher gesamt: **{total_visits}**")
    render_share_box("sidebar")
col1, col2 = st.columns([2, 1])
with col1:
    vorraete = st.text_area(
        "🧊 Was hast du noch im Kühlschrank / Vorratsschrank?",
        placeholder="z.B. 3 Eier, etwas Käse, Nudeln, Zwiebeln, Karotten...",
        height=95,
    )
with col2:
    ausschluss = st.text_area(
        "🚫 Allergien / Was möchtest du nicht essen?",
        placeholder="z.B. keine Pilze, laktosefrei, kein Schweinefleisch...",
        height=95,
    )

if st.button("✨ Wochenplan & Einkaufsliste jetzt erstellen", type="primary", use_container_width=True):
    if not (len(plz) == 5 and plz.isdigit()):
        st.error("Bitte gib links eine gültige 5-stellige deutsche Postleitzahl ein.")
    else:
        with st.spinner("Erstelle deinen persönlichen Spar-Wochenplan..."):
            try:
                client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
                live_models = []
                for m in client.models.list():
                    n = m.name.replace("models/", "")
                    if "flash" in n and not any(x in n for x in ["image", "audio", "tts", "embedding", "aqa", "2.0", "1.5"]):
                        live_models.append(n)
                candidates = sorted(live_models, reverse=True)[:3] + ["gemini-2.5-flash"]

                angebote_text = "\n".join(angebote_liste) if angebote_liste else f"Lokale Supermärkte in {plz}"
                prompt = f"""
Du bist ein deutscher Haushalts- & Spar-Kochprofi. Erstelle einen abwechslungsreichen Wochenplan für {tage} Tage und {personen} Personen (Ernährung: {ernaehrung}, Zielbudget: ca. {budget_eur} €).
Nutze vorrangig diese echten lokalen Supermärkte, Adressen und aktuellen Angebote (verwende NUR die hier genannten Märkte und exakten Adressen, erfinde KEINE anderen Filialen!):
{angebote_text}

Vorhandene Vorräte (bitte sinnvoll einplanen): {vorraete or "keine angegeben"}
Ausschlüsse / Allergien: {ausschluss or "keine"}

Halte dich EXAKT an dieses Ausgabeformat:
---WOCHENPLAN_START---
Für jeden Tag:
---TAG_START---
### Tag X: [Gerichtname]
**🛒 Zutaten (für {personen} Pers.):** [Menge + Zutat + Markt & Preis falls im Angebot]
**👨‍🍳 Zubereitung:** [Kurze, klare Schritt-für-Schritt-Anleitung]
---BILANZ_START---
**💶 Geschätzte Gesamtkosten & Ersparnis:** [Kurze Übersicht]
---EINKAUFSLISTE_START---
Gruppiere alle benötigten Einkäufe nach den oben genannten Supermärkten inklusive exakter Adresse in Klammern, z.B.:
**Lidl (Musterstraße 1, 12345 Ort)**
- ☐ 500g Hähnchenbrustfilet – 3,99 €
"""
                plan_output = ""
                for m_name in dict.fromkeys(candidates):
                    try:
                        resp = client.models.generate_content(
                            model=m_name,
                            contents=prompt,
                            config=types.GenerateContentConfig(temperature=0.4),
                        )
                        if resp.text:
                            plan_output = resp.text
                            break
                    except Exception:
                        continue

                if not plan_output:
                    st.error("Die KI konnte gerade keine Antwort generieren. Bitte versuche es erneut.")
                else:
                    st.session_state["last_plan_raw"] = plan_output
                    st.session_state["last_plz"] = plz
            except Exception as e:
                st.error(f"Fehler bei der Generierung: {e}")

if "last_plan_raw" in st.session_state:
    raw = st.session_state["last_plan_raw"]
    if "---EINKAUFSLISTE_START---" in raw:
        plan_part, liste_part = raw.split("---EINKAUFSLISTE_START---", 1)
    else:
        plan_part, liste_part = raw, ""
    plan_part = plan_part.replace("---WOCHENPLAN_START---", "").strip()
    liste_part = liste_part.strip()

    tab1, tab2 = st.tabs(["📅 Wochenplan & Rezepte", "🛒 Einkaufsliste nach Märkten"])
    with tab1:
        render_wochenplan_mit_bildern(plan_part)
    with tab2:
        if liste_part:
            render_einkaufsliste_mit_logos(liste_part)
        else:
            st.info("Keine separate Einkaufsliste im Ergebnis gefunden.")

    st.divider()
    c_pdf, c_share = st.columns([1, 1])
    with c_pdf:
        pdf_bytes = erstelle_pdf(plan_part, liste_part, st.session_state.get("last_plz", plz))
        st.download_button(
            label="📄 Wochenplan & Einkaufsliste als PDF herunterladen",
            data=pdf_bytes,
            file_name=f"SparKueche_Wochenplan_{st.session_state.get('last_plz', plz)}.pdf",
            mime="application/pdf",
            use_container_width=True,
        )
    with c_share:
        render_share_box("bottom")

