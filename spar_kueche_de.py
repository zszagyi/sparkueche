import time
import urllib.parse
from google import genai
from helpers import (
    erstelle_pdf,
    get_lokale_angebote,
    render_einkaufsliste_mit_logos,
    render_wochenplan_mit_bildern,
)
from PIL import Image
from prompts import DSGVO_TEXT, IMPRESSUM_TEXT, WELCOME_TEXT, baue_prompt
import streamlit as st

st.set_page_config(
    page_title="SparKüche PRO – Wochenplaner & Angebots-Finder",
    page_icon="🛒",
    layout="wide",
)

st.markdown(
    """
<style>
  .hero-banner {
    background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 60%, #4CAF50 100%);
    color: #FFFFFF; padding: 24px 28px; border-radius: 18px;
    margin-bottom: 20px; box-shadow: 0 6px 20px rgba(27, 94, 32, 0.18);
  }
  .hero-banner h1 { color: #FFFFFF !important; font-size: 28px; margin: 0 0 8px 0; }
  .hero-banner p { color: #E8F5E9 !important; font-size: 15px; margin: 0; }
</style>
""",
    unsafe_allow_html=True,
)

@st.dialog("👋 Willkommen bei SparKüche PRO!", width="large")
def show_welcome_dialog():
  st.markdown(WELCOME_TEXT)
  st.info(
      "💡 **Tipp:** Alle Daten und Fotos werden nur für deine aktuelle Planung"
      " genutzt und nicht dauerhaft gespeichert."
  )
  if st.button(
      "🚀 Verstanden – Jetzt Wochenplan erstellen!",
      key="welcome_ok_btn",
      use_container_width=True,
      type="primary",
  ):
    st.session_state.welcome_shown = True
    st.rerun()

if "welcome_shown" not in st.session_state:
  st.session_state.welcome_shown = True
  show_welcome_dialog()

st.markdown(
    """
<div class="hero-banner">
  <h1>🛒 SparKüche PRO – Dein smarter Wochenplaner & Reste-Retter</h1>
  <p>Plane deine Woche mit dem, was du noch im Kühlschrank hast – kombiniert mit den <strong>echten, aktuellen Supermarkt-Angeboten in deiner Nähe</strong>!</p>
</div>
""",
    unsafe_allow_html=True,
)

api_key = st.secrets["GEMINI_API_KEY"]

if st.sidebar.button(
    "ℹ️ So funktioniert's (Anleitung)",
    key="help_sidebar_btn",
    use_container_width=True,
):
  show_welcome_dialog()

st.sidebar.header("⚙️ Einstellungen")
plz = st.sidebar.text_input("Deine Postleitzahl (PLZ):", value="44359", max_chars=5)
radius = st.sidebar.slider("Umkreis für Angebote (km):", 1, 15, 3)

st.sidebar.divider()
personen = st.sidebar.number_input("Für wie viele Personen?", min_value=1, max_value=10, value=2)
tage = st.sidebar.slider("Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox(
    "Küche / Ernährungsweise:",
    [
        "Klassisch / Deutsche Hausmannskost",
        "Ungarische Küche (Magyar konyha)",
        "Polnische Küche (Kuchnia polska)",
        "Türkische Küche (Türk mutfağı)",
        "Vegetarisch",
        "Schnelle Küche (max. 30 Min.)",
        "Laktosefrei",
    ],
)

st.sidebar.divider()
st.sidebar.subheader("💰 Budget & Einkaufs-Modus")
budget_limit = st.sidebar.slider("Maximales Wochenbudget für Einkäufe (€):", min_value=10, max_value=150, value=35, step=5)
einkaufs_modus = st.sidebar.radio(
    "Einkaufs-Strategie:",
    ["Alle Supermärkte (maximale Ersparnis)", "Nur 1 Supermarkt (maximal bequem)"],
)

with st.spinner(f"Suche Supermärkte, Adressen & Angebote für PLZ {plz}..."):
  aktuelle_angebote = get_lokale_angebote(plz, radius)

with st.sidebar.expander(f"📍 Angebote & Adressen in {plz} ({len(aktuelle_angebote)} Treffer)", expanded=True):
  for angebot in aktuelle_angebote:
    st.write(f"• {angebot}")

@st.cache_resource
def get_szamlalo():
  return {"db": 0}

szamlalo = get_szamlalo()
if "besucher_gezaehlt" not in st.session_state:
  st.session_state.besucher_gezaehlt = True
  szamlalo["db"] += 1

st.sidebar.divider()
st.sidebar.caption(f"👁️ Seitenaufrufe gesamt: **{szamlalo['db']}**")

col1, col2 = st.columns(2)

with col1:
  with st.container(border=True):
    st.subheader("📸 1. Was ist noch zu Hause?")
    uploaded_files = st.file_uploader(
        "Fotos vom Kühlschrank, Vorratsschrank oder Kassenbon hochladen (mehrere möglich):",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    if uploaded_files:
      st.caption(f"✅ {len(uploaded_files)} Foto(s) ausgewählt")
      img_cols = st.columns(min(len(uploaded_files), 3))
      for idx, file in enumerate(uploaded_files):
        with img_cols[idx % 3]:
          st.image(file, use_container_width=True)

    vorrat_text = st.text_area(
        "Zusätzlich aufschreiben, was noch da ist (optional):",
        value="",
        placeholder="z. B. 3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis, etwas Milch",
        height=100,
    )

with col2:
  with st.container(border=True):
    st.subheader("♻️ 2. Zero-Waste (Reste-Retter) Modus")
    zero_waste_aktiv = st.checkbox(
        "Strikten Reste-Retter-Modus aktivieren",
        value=True,
        help="Wenn für ein Rezept z.B. nur ein halber Becher Sahne oder ein Teil eines 2,5-kg-Kartoffelsacks gebraucht wird, plant die KI automatisch ein zweites Gericht für die Reste ein!",
    )
    ablaufende_zutaten = st.text_input(
        "Zutaten, die dringend weg müssen (optional):",
        value="",
        placeholder="z. B. halber Becher Schmand, 2 Tomaten",
    )
    st.info(f"💰 **Budget-Limit:** max. {budget_limit} € • **Modus:** {einkaufs_modus}")

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""

if st.button("🚀 Wochenplan, Mengen, Preise & Einkaufsliste erstellen", key="generate_btn", type="primary", use_container_width=True):
  with st.spinner(f"Analysiere alle Fotos, Vorräte & Live-Angebote für PLZ {plz}..."):
    try:
      client = genai.Client(api_key=api_key)
      prompt = baue_prompt(
          plz, radius, tage, personen, ernaehrung, budget_limit,
          einkaufs_modus, vorrat_text, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten,
      )
      contents = [prompt]
      if uploaded_files:
        for file in uploaded_files:
          contents.append(Image.open(file))

      for probalkozas in range(3):
        try:
          response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=contents)
          break
        except Exception:
          if probalkozas < 2:
            time.sleep(2)
          else:
            response = client.models.generate_content(model="gemini-3.6-flash", contents=contents)

      volle_antwort = response.text
      if "---LISTE_START---" in volle_antwort:
        resz_elso, resz_masodik = volle_antwort.split("---LISTE_START---", 1)
        st.session_state.ergebnis = resz_elso.strip()
        st.session_state.einkaufsliste = resz_masodik.strip()
      else:
        st.session_state.ergebnis = volle_antwort
        st.session_state.einkaufsliste = volle_antwort
    except Exception as e:
      st.error(f"Es ist ein Fehler aufgetreten: {e}")

if st.session_state.ergebnis:
  st.divider()
  res_col1, res_col2 = st.columns((2, 1))
  with res_col1:
    st.subheader("🍽️ Dein persönlicher Wochenplan, Mengen & Preiskalkulation")
    render_wochenplan_mit_bildern(st.session_state.ergebnis)
  with res_col2:
    st.subheader("📱 3. Einkaufsliste & PDF-Export")
    st.info("Schicke dir die Liste per WhatsApp oder drucke den gesamten Wochenplan für den Kühlschrank aus!")
    render_einkaufsliste_mit_logos(st.session_state.einkaufsliste)
    st.write("")
    whatsapp_text = urllib.parse.quote(f"🛒 Wochen-Einkaufsliste (PLZ {plz}):\n\n{st.session_state.einkaufsliste}")
    domain = "api." + "whatsapp.com"
    utvonal = "/send?text="
    st.link_button("📲 Jetzt per WhatsApp senden", f"https://{domain}{utvonal}{whatsapp_text}", use_container_width=True)
    pdf_daten = erstelle_pdf(st.session_state.ergebnis, st.session_state.einkaufsliste, plz)
    st.download_button(
        label="📥 Wochenplan & Liste als PDF herunterladen",
        data=pdf_daten,
        file_name=f"SparKueche_Wochenplan_{plz}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

st.divider()
st.caption("© 2026 SparKüche PRO – Alle Rechte vorbehalten.")
col_imp, col_dsgvo = st.columns(2)
with col_imp:
  with st.expander("⚖️ Impressum (Angaben gemäß § 5 DDG)"):
    st.markdown(IMPRESSUM_TEXT)
with col_dsgvo:
  with st.expander("🔒 Datenschutzerklärung (DSGVO)"):
    st.markdown(DSGVO_TEXT)
import time
import urllib.parse
from google import genai
from helpers import (
    erstelle_pdf,
    get_lokale_angebote,
    render_einkaufsliste_mit_logos,
    render_wochenplan_mit_bildern,
)
from PIL import Image
from prompts import DSGVO_TEXT, IMPRESSUM_TEXT, WELCOME_TEXT, baue_prompt
import streamlit as st

st.set_page_config(
    page_title="SparKüche PRO – Wochenplaner & Angebots-Finder",
    page_icon="🛒",
    layout="wide",
)

st.markdown(
    """
<style>
  .stApp, .stApp p, .stApp label, .stApp span, .stApp li, .stApp div,
  .stApp h1, .stApp h2, .stApp h3, .stApp h4,
  [data-testid="stSidebar"] p, [data-testid="stSidebar"] label,
  [data-testid="stSidebar"] span, [data-testid="stSidebar"] div,
  [data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3 {
    color: #1A1E1A !important;
  }
  .stApp { background-color: #FAF8F5 !important; }
  [data-testid="stSidebar"] { background-color: #F2EFE9 !important; border-right: 1px solid #E5E0D8; }
  input, textarea, select {
    background-color: #FFFFFF !important;
    color: #1A1E1A !important;
  }
  div.stButton > button[kind="primary"], div.stButton > button,
  div.stButton > button p, div.stButton > button span,
  div.stDownloadButton > button, div.stDownloadButton > button p,
  a[data-testid="stBaseButton-secondary"], a[data-testid="stBaseButton-secondary"] p {
    background: linear-gradient(135deg, #2E7D32 0%, #43A047 100%) !important;
    color: #FFFFFF !important; border: none !important; border-radius: 12px;
    padding: 0.65rem 1.2rem; font-weight: 700;
    box-shadow: 0 4px 12px rgba(46, 125, 50, 0.25); transition: all 0.2s ease;
  }
  div.stButton > button:hover, div.stDownloadButton > button:hover {
    transform: translateY(-1px); box-shadow: 0 6px 16px rgba(46, 125, 50, 0.35);
  }
  [data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF !important; border-radius: 16px !important;
    border: 1px solid #EAE5DC !important; box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04); padding: 8px;
  }
  .hero-banner {
    background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 60%, #4CAF50 100%) !important;
    color: #FFFFFF !important; padding: 24px 28px; border-radius: 18px;
    margin-bottom: 20px; box-shadow: 0 6px 20px rgba(27, 94, 32, 0.18);
  }
  .hero-banner h1, .hero-banner p, .hero-banner strong { color: #FFFFFF !important; }
  .hero-banner h1 { font-size: 28px; margin: 0 0 8px 0; }
  .hero-banner p { font-size: 15px; margin: 0; }
</style>
""",
    unsafe_allow_html=True,
)

@st.dialog("👋 Willkommen bei SparKüche PRO!", width="large")
def show_welcome_dialog():
  st.markdown(WELCOME_TEXT)
  st.info(
      "💡 **Tipp:** Alle Daten und Fotos werden nur für deine aktuelle Planung"
      " genutzt und nicht dauerhaft gespeichert."
  )
  if st.button(
      "🚀 Verstanden – Jetzt Wochenplan erstellen!",
      key="welcome_ok_btn",
      use_container_width=True,
      type="primary",
  ):
    st.session_state.welcome_shown = True
    st.rerun()

if "welcome_shown" not in st.session_state:
  st.session_state.welcome_shown = True
  show_welcome_dialog()

st.markdown(
    """
<div class="hero-banner">
  <h1>🛒 SparKüche PRO – Dein smarter Wochenplaner & Reste-Retter</h1>
  <p>Plane deine Woche mit dem, was du noch im Kühlschrank hast – kombiniert mit den <strong>echten, aktuellen Supermarkt-Angeboten in deiner Nähe</strong>!</p>
</div>
""",
    unsafe_allow_html=True,
)

api_key = st.secrets["GEMINI_API_KEY"]

if st.sidebar.button(
    "ℹ️ So funktioniert's (Anleitung)",
    key="help_sidebar_btn",
    use_container_width=True,
):
  show_welcome_dialog()

st.sidebar.header("⚙️ Einstellungen")
plz = st.sidebar.text_input("Deine Postleitzahl (PLZ):", value="44359", max_chars=5)
radius = st.sidebar.slider("Umkreis für Angebote (km):", 1, 15, 3)

st.sidebar.divider()
personen = st.sidebar.number_input("Für wie viele Personen?", min_value=1, max_value=10, value=2)
tage = st.sidebar.slider("Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox(
    "Küche / Ernährungsweise:",
    [
        "Klassisch / Deutsche Hausmannskost",
        "Ungarische Küche (Magyar konyha)",
        "Polnische Küche (Kuchnia polska)",
        "Türkische Küche (Türk mutfağı)",
        "Vegetarisch",
        "Schnelle Küche (max. 30 Min.)",
        "Laktosefrei",
    ],
)

st.sidebar.divider()
st.sidebar.subheader("💰 Budget & Einkaufs-Modus")
budget_limit = st.sidebar.slider("Maximales Wochenbudget für Einkäufe (€):", min_value=10, max_value=150, value=35, step=5)
einkaufs_modus = st.sidebar.radio(
    "Einkaufs-Strategie:",
    ["Alle Supermärkte (maximale Ersparnis)", "Nur 1 Supermarkt (maximal bequem)"],
)

with st.spinner(f"Suche Supermärkte, Adressen & Angebote für PLZ {plz}..."):
  aktuelle_angebote = get_lokale_angebote(plz, radius)

with st.sidebar.expander(f"📍 Angebote & Adressen in {plz} ({len(aktuelle_angebote)} Treffer)", expanded=True):
  for angebot in aktuelle_angebote:
    st.write(f"• {angebot}")

@st.cache_resource
def get_szamlalo():
  return {"db": 0}

szamlalo = get_szamlalo()
if "besucher_gezaehlt" not in st.session_state:
  st.session_state.besucher_gezaehlt = True
  szamlalo["db"] += 1

st.sidebar.divider()
st.sidebar.caption(f"👁️ Seitenaufrufe gesamt: **{szamlalo['db']}**")

col1, col2 = st.columns(2)

with col1:
  with st.container(border=True):
    st.subheader("📸 1. Was ist noch zu Hause?")
    uploaded_files = st.file_uploader(
        "Fotos vom Kühlschrank, Vorratsschrank oder Kassenbon hochladen (mehrere möglich):",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    if uploaded_files:
      st.caption(f"✅ {len(uploaded_files)} Foto(s) ausgewählt")
      img_cols = st.columns(min(len(uploaded_files), 3))
      for idx, file in enumerate(uploaded_files):
        with img_cols[idx % 3]:
          st.image(file, use_container_width=True)

    vorrat_text = st.text_area(
        "Zusätzlich aufschreiben, was noch da ist (optional):",
        value="",
        placeholder="z. B. 3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis, etwas Milch",
        height=100,
    )

with col2:
  with st.container(border=True):
    st.subheader("♻️ 2. Zero-Waste (Reste-Retter) Modus")
    zero_waste_aktiv = st.checkbox(
        "Strikten Reste-Retter-Modus aktivieren",
        value=True,
        help="Wenn für ein Rezept z.B. nur ein halber Becher Sahne oder ein Teil eines 2,5-kg-Kartoffelsacks gebraucht wird, plant die KI automatisch ein zweites Gericht für die Reste ein!",
    )
    ablaufende_zutaten = st.text_input(
        "Zutaten, die dringend weg müssen (optional):",
        value="",
        placeholder="z. B. halber Becher Schmand, 2 Tomaten",
    )
    st.info(f"💰 **Budget-Limit:** max. {budget_limit} € • **Modus:** {einkaufs_modus}")

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""

if st.button("🚀 Wochenplan, Mengen, Preise & Einkaufsliste erstellen", key="generate_btn", use_container_width=True):
  with st.spinner(f"Analysiere alle Fotos, Vorräte & Live-Angebote für PLZ {plz}..."):
    try:
      client = genai.Client(api_key=api_key)
      prompt = baue_prompt(
          plz, radius, tage, personen, ernaehrung, budget_limit,
          einkaufs_modus, vorrat_text, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten,
      )
      contents = [prompt]
      if uploaded_files:
        for file in uploaded_files:
          contents.append(Image.open(file))

      for probalkozas in range(3):
        try:
          response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=contents)
          break
        except Exception:
          if probalkozas < 2:
            time.sleep(2)
          else:
            response = client.models.generate_content(model="gemini-3.6-flash", contents=contents)

      volle_antwort = response.text
      if "---LISTE_START---" in volle_antwort:
        resz_elso, resz_masodik = volle_antwort.split("---LISTE_START---", 1)
        st.session_state.ergebnis = resz_elso.strip()
        st.session_state.einkaufsliste = resz_masodik.strip()
      else:
        st.session_state.ergebnis = volle_antwort
        st.session_state.einkaufsliste = volle_antwort
    except Exception as e:
      st.error(f"Es ist ein Fehler aufgetreten: {e}")

if st.session_state.ergebnis:
  st.divider()
  res_col1, res_col2 = st.columns((2, 1))
  with res_col1:
    st.subheader("🍽️ Dein persönlicher Wochenplan, Mengen & Preiskalkulation")
    render_wochenplan_mit_bildern(st.session_state.ergebnis)
  with res_col2:
    st.subheader("📱 3. Einkaufsliste & PDF-Export")
    st.info("Schicke dir die Liste per WhatsApp oder drucke den gesamten Wochenplan für den Kühlschrank aus!")
    render_einkaufsliste_mit_logos(st.session_state.einkaufsliste)
    st.write("")
    whatsapp_text = urllib.parse.quote(f"🛒 Wochen-Einkaufsliste (PLZ {plz}):\n\n{st.session_state.einkaufsliste}")
    domain = "api." + "whatsapp.com"
    utvonal = "/send?text="
    st.link_button("📲 Jetzt per WhatsApp senden", f"https://{domain}{utvonal}{whatsapp_text}", use_container_width=True)
    pdf_daten = erstelle_pdf(st.session_state.ergebnis, st.session_state.einkaufsliste, plz)
    st.download_button(
        label="📥 Wochenplan & Liste als PDF herunterladen",
        data=pdf_daten,
        file_name=f"SparKueche_Wochenplan_{plz}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

st.divider()
st.caption("© 2026 SparKüche PRO – Alle Rechte vorbehalten.")
col_imp, col_dsgvo = st.columns(2)
with col_imp:
  with st.expander("⚖️ Impressum (Angaben gemäß § 5 DDG)"):
    st.markdown(IMPRESSUM_TEXT)
with col_dsgvo:
  with st.expander("🔒 Datenschutzerklärung (DSGVO)"):
    st.markdown(DSGVO_TEXT)
import time
import urllib.parse
from google import genai
from helpers import (
    erstelle_pdf,
    get_lokale_angebote,
    render_einkaufsliste_mit_logos,
    render_wochenplan_mit_bildern,
)
from PIL import Image
from prompts import DSGVO_TEXT, IMPRESSUM_TEXT, WELCOME_TEXT, baue_prompt
import streamlit as st

st.set_page_config(
    page_title="SparKüche PRO – Wochenplaner & Angebots-Finder",
    page_icon="🛒",
    layout="wide",
)

st.markdown(
    """
<style>
  .stApp { background-color: #FAF8F5; }
  [data-testid="stSidebar"] { background-color: #F2EFE9; border-right: 1px solid #E5E0D8; }
  div.stButton > button[kind="primary"], div.stButton > button {
    background: linear-gradient(135deg, #2E7D32 0%, #43A047 100%);
    color: #FFFFFF; border: none; border-radius: 12px; padding: 0.65rem 1.2rem;
    font-weight: 700; box-shadow: 0 4px 12px rgba(46, 125, 50, 0.25); transition: all 0.2s ease;
  }
  div.stButton > button:hover {
    transform: translateY(-1px); box-shadow: 0 6px 16px rgba(46, 125, 50, 0.35); color: #FFFFFF;
  }
  [data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF; border-radius: 16px !important;
    border: 1px solid #EAE5DC !important; box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04); padding: 8px;
  }
  .hero-banner {
    background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 60%, #4CAF50 100%);
    color: #FFFFFF; padding: 24px 28px; border-radius: 18px;
    margin-bottom: 20px; box-shadow: 0 6px 20px rgba(27, 94, 32, 0.18);
  }
  .hero-banner h1 { color: #FFFFFF !important; font-size: 28px; margin: 0 0 8px 0; }
  .hero-banner p { color: #E8F5E9; font-size: 15px; margin: 0; }
</style>
""",
    unsafe_allow_html=True,
)


@st.dialog("👋 Willkommen bei SparKüche PRO!", width="large")
def show_welcome_dialog():
  st.markdown(WELCOME_TEXT)
  st.info(
      "💡 **Tipp:** Alle Daten und Fotos werden nur für deine aktuelle Planung"
      " genutzt und nicht dauerhaft gespeichert."
  )
  if st.button(
      "🚀 Verstanden – Jetzt Wochenplan erstellen!",
      key="welcome_ok_btn",
      use_container_width=True,
      type="primary",
  ):
    st.session_state.welcome_shown = True
    st.rerun()


if "welcome_shown" not in st.session_state:
  st.session_state.welcome_shown = True
  show_welcome_dialog()

st.markdown(
    """
<div class="hero-banner">
  <h1>🛒 SparKüche PRO – Dein smarter Wochenplaner & Reste-Retter</h1>
  <p>Plane deine Woche mit dem, was du noch im Kühlschrank hast – kombiniert mit den <strong>echten, aktuellen Supermarkt-Angeboten in deiner Nähe</strong>!</p>
</div>
""",
    unsafe_allow_html=True,
)

api_key = st.secrets["GEMINI_API_KEY"]

if st.sidebar.button(
    "ℹ️ So funktioniert's (Anleitung)",
    key="help_sidebar_btn",
    use_container_width=True,
):
  show_welcome_dialog()

st.sidebar.header("⚙️ Einstellungen")
plz = st.sidebar.text_input("Deine Postleitzahl (PLZ):", value="44359", max_chars=5)
radius = st.sidebar.slider("Umkreis für Angebote (km):", 1, 15, 3)

st.sidebar.divider()
personen = st.sidebar.number_input("Für wie viele Personen?", min_value=1, max_value=10, value=2)
tage = st.sidebar.slider("Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox(
    "Küche / Ernährungsweise:",
    [
        "Klassisch / Deutsche Hausmannskost",
        "Ungarische Küche (Magyar konyha)",
        "Polnische Küche (Kuchnia polska)",
        "Türkische Küche (Türk mutfağı)",
        "Vegetarisch",
        "Schnelle Küche (max. 30 Min.)",
        "Laktosefrei",
    ],
)

st.sidebar.divider()
st.sidebar.subheader("💰 Budget & Einkaufs-Modus")
budget_limit = st.sidebar.slider("Maximales Wochenbudget für Einkäufe (€):", min_value=10, max_value=150, value=35, step=5)
einkaufs_modus = st.sidebar.radio(
    "Einkaufs-Strategie:",
    ["Alle Supermärkte (maximale Ersparnis)", "Nur 1 Supermarkt (maximal bequem)"],
)

with st.spinner(f"Suche Supermärkte, Adressen & Angebote für PLZ {plz}..."):
  aktuelle_angebote = get_lokale_angebote(plz, radius)

with st.sidebar.expander(f"📍 Angebote & Adressen in {plz} ({len(aktuelle_angebote)} Treffer)", expanded=True):
  for angebot in aktuelle_angebote:
    st.write(f"• {angebot}")


@st.cache_resource
def get_szamlalo():
  return {"db": 0}


szamlalo = get_szamlalo()
if "besucher_gezaehlt" not in st.session_state:
  st.session_state.besucher_gezaehlt = True
  szamlalo["db"] += 1

st.sidebar.divider()
st.sidebar.caption(f"👁️ Seitenaufrufe gesamt: **{szamlalo['db']}**")

col1, col2 = st.columns(2)

with col1:
  with st.container(border=True):
    st.subheader("📸 1. Was ist noch zu Hause?")
    uploaded_files = st.file_uploader(
        "Fotos vom Kühlschrank, Vorratsschrank oder Kassenbon hochladen (mehrere möglich):",
        type=["jpg", "jpeg", "png"],
        accept_multiple_files=True,
    )
    if uploaded_files:
      st.caption(f"✅ {len(uploaded_files)} Foto(s) ausgewählt")
      img_cols = st.columns(min(len(uploaded_files), 3))
      for idx, file in enumerate(uploaded_files):
        with img_cols[idx % 3]:
          st.image(file, use_container_width=True)

    vorrat_text = st.text_area(
        "Zusätzlich aufschreiben, was noch da ist (optional):",
        value="",
        placeholder="z. B. 3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis, etwas Milch",
        height=100,
    )

with col2:
  with st.container(border=True):
    st.subheader("♻️ 2. Zero-Waste (Reste-Retter) Modus")
    zero_waste_aktiv = st.checkbox(
        "Strikten Reste-Retter-Modus aktivieren",
        value=True,
        help="Wenn für ein Rezept z.B. nur ein halber Becher Sahne oder ein Teil eines 2,5-kg-Kartoffelsacks gebraucht wird, plant die KI automatisch ein zweites Gericht für die Reste ein!",
    )
    ablaufende_zutaten = st.text_input(
        "Zutaten, die dringend weg müssen (optional):",
        value="",
        placeholder="z. B. halber Becher Schmand, 2 Tomaten",
    )
    st.info(f"💰 **Budget-Limit:** max. {budget_limit} € • **Modus:** {einkaufs_modus}")

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""

if st.button("🚀 Wochenplan, Mengen, Preise & Einkaufsliste erstellen", key="generate_btn", use_container_width=True):
  with st.spinner(f"Analysiere alle Fotos, Vorräte & Live-Angebote für PLZ {plz}..."):
    try:
      client = genai.Client(api_key=api_key)
      prompt = baue_prompt(
          plz, radius, tage, personen, ernaehrung, budget_limit,
          einkaufs_modus, vorrat_text, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten,
      )
      contents = [prompt]
      if uploaded_files:
        for file in uploaded_files:
          contents.append(Image.open(file))

      for probalkozas in range(3):
        try:
          response = client.models.generate_content(model="gemini-3.5-flash-lite", contents=contents)
          break
        except Exception:
          if probalkozas < 2:
            time.sleep(2)
          else:
            response = client.models.generate_content(model="gemini-3.6-flash", contents=contents)

      volle_antwort = response.text
      if "---LISTE_START---" in volle_antwort:
        resz_elso, resz_masodik = volle_antwort.split("---LISTE_START---", 1)
        st.session_state.ergebnis = resz_elso.strip()
        st.session_state.einkaufsliste = resz_masodik.strip()
      else:
        st.session_state.ergebnis = volle_antwort
        st.session_state.einkaufsliste = volle_antwort
    except Exception as e:
      st.error(f"Es ist ein Fehler aufgetreten: {e}")

if st.session_state.ergebnis:
  st.divider()
  res_col1, res_col2 = st.columns((2, 1))
  with res_col1:
    st.subheader("🍽️ Dein persönlicher Wochenplan, Mengen & Preiskalkulation")
    render_wochenplan_mit_bildern(st.session_state.ergebnis)
  with res_col2:
    st.subheader("📱 3. Einkaufsliste & PDF-Export")
    st.info("Schicke dir die Liste per WhatsApp oder drucke den gesamten Wochenplan für den Kühlschrank aus!")
    render_einkaufsliste_mit_logos(st.session_state.einkaufsliste)
    st.write("")
    whatsapp_text = urllib.parse.quote(f"🛒 Wochen-Einkaufsliste (PLZ {plz}):\n\n{st.session_state.einkaufsliste}")
    domain = "api." + "whatsapp.com"
    utvonal = "/send?text="
    st.link_button("📲 Jetzt per WhatsApp senden", f"https://{domain}{utvonal}{whatsapp_text}", use_container_width=True)
    pdf_daten = erstelle_pdf(st.session_state.ergebnis, st.session_state.einkaufsliste, plz)
    st.download_button(
        label="📥 Wochenplan & Liste als PDF herunterladen",
        data=pdf_daten,
        file_name=f"SparKueche_Wochenplan_{plz}.pdf",
        mime="application/pdf",
        use_container_width=True,
    )

st.divider()
st.caption("© 2026 SparKüche PRO – Alle Rechte vorbehalten.")
col_imp, col_dsgvo = st.columns(2)
with col_imp:
  with st.expander("⚖️ Impressum (Angaben gemäß § 5 DDG)"):
    st.markdown(IMPRESSUM_TEXT)
with col_dsgvo:
  with st.expander("🔒 Datenschutzerklärung (DSGVO)"):
    st.markdown(DSGVO_TEXT)
