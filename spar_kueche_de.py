import urllib.parse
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
from PIL import Image
from pro_gate import (
    PRO_UNLOCK_CODE,
    init_pro_state,
    render_app_install_guide,
    render_paywall_box,
    render_pro_sidebar_status,
    sync_browser_storage,
)
from prompts import DSGVO_TEXT, IMPRESSUM_TEXT, baue_prompt
import streamlit as st

st.set_page_config(page_title="SparKüche PRO – Wochenplaner & Angebots-Finder", page_icon="🛒", layout="wide")
APP_URL = "https://sparkueche-de." + "streamlit.app/"
init_pro_state()

st.markdown("""
<style>
  .hero-banner { background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 60%, #4CAF50 100%); color: #FFFFFF; padding: 24px 28px; border-radius: 18px; margin-bottom: 20px; box-shadow: 0 6px 20px rgba(27, 94, 32, 0.18); }
  .hero-banner h1 { color: #FFFFFF !important; font-size: 28px; margin: 0 0 8px 0; }
  .hero-banner p { color: #E8F5E9 !important; font-size: 15px; margin: 0; }
  @media (max-width: 768px) {
    [data-testid="stExpandSidebarButton"],
    [data-testid="stSidebarCollapsedControl"],
    [data-testid="collapsedControl"] {
      display: inline-flex !important;
      align-items: center !important;
      width: auto !important;
      min-width: max-content !important;
      background-color: #E8F5E9 !important;
      border: 2px solid #2E7D32 !important;
      border-radius: 20px !important;
      padding: 4px 12px 4px 6px !important;
      box-shadow: 0 3px 10px rgba(27, 94, 32, 0.25) !important;
      z-index: 999999 !important;
    }
    [data-testid="stExpandSidebarButton"]::after,
    [data-testid="stSidebarCollapsedControl"]::after,
    [data-testid="collapsedControl"]::after {
      content: "👈 Bitte hier anfangen!";
      font-size: 13px !important;
      font-weight: 800 !important;
      color: #1B5E20 !important;
      margin-left: 6px !important;
      white-space: nowrap !important;
      display: inline-block !important;
    }
  }
</style>
""", unsafe_allow_html=True)

@st.dialog("👋 Willkommen bei SparKüche PRO!", width="large")
def show_welcome_dialog():
  st.markdown("""
### So sparst du jede Woche bares Geld & vermeidest Lebensmittelverschwendung:
1. **📍 Postleitzahl & Einstellungen wählen (links):** Gib deine PLZ ein, wähle Personenzahl, Tage (1–7), dein **Wochenbudget** sowie deine Lieblingsküche: 🇩🇪 *Deutsch* • 🇭🇺 *Ungarisch* • 🇵🇱 *Polnisch* • 🇹🇷 *Türkisch* • 🇬🇷 *Griechisch* • 🇮🇹 *Italienisch* • 🇨🇳 *Chinesisch* • 🇧🇦 *Bosnisch* • 🇷🇴 *Rumänisch* • 🥗 *Vegetarisch*
2. **📸 Vorräte & Kühlschrank-Fotos angeben:** Lade ein Foto deines offenen Kühlschranks hoch oder schreibe auf, was dringend verbraucht werden muss.
3. **🏷️ Echte Supermarkt-Angebote kombinieren:** Unsere KI kombiniert deine Vorräte mit den **aktuellen Angeboten in deiner Nähe** – auf Wunsch sogar **nur aus einem einzigen Supermarkt**!
4. **📲 Einkaufsliste & PDF-Export:** Du erhältst einen Wochenplan mit exakten Gramm-Angaben, Preisen pro Portion, **WhatsApp-Einkaufsliste** und **PDF zum Ausdrucken**.
""")
  st.info("🎁 **1x kostenlos testen!** Danach einmalig nur **5,00 €** für unbegrenzten Zugriff (kein Abo!).")
  if st.button("🚀 Verstanden – Jetzt kostenlos testen!", key="btn_ok_welcome", use_container_width=True, type="primary"):
    st.session_state.welcome_shown = True
    st.rerun()

if "welcome_shown" not in st.session_state:
  st.session_state.welcome_shown = True
  show_welcome_dialog()

st.markdown("""
<div class="hero-banner">
  <h1>🛒 SparKüche PRO – Dein smarter Wochenplaner & Reste-Retter</h1>
  <p>Plane deine Woche mit deinen Vorräten & <strong>echten Supermarkt-Angeboten in deiner Nähe</strong> – für die <strong>deutsche, ungarische, polnische, türkische, griechische, italienische, chinesische, bosnische & rumänische Küche</strong>!</p>
</div>
""", unsafe_allow_html=True)

if st.session_state.is_pro and not st.session_state.get("is_promo"):
  st.success(f"🎉 **SparKüche PRO ist freigeschaltet!** Notiere dir deinen persönlichen Freischalt-Code für alle deine Geräte: **`{PRO_UNLOCK_CODE}`**")

render_app_install_guide()
api_key = st.secrets["GEMINI_API_KEY"]

if st.sidebar.button("ℹ️ So funktioniert's (Anleitung)", key="btn_sidebar_help", use_container_width=True):
  show_welcome_dialog()

with st.sidebar:
    st.header("📍 Standort (5 km Umkreis)")

    # Telefon GPS helymeghatározó gomb (URL-paraméterbe írja a koordinátát)
    st.components.v1.html(
        """
        <button onclick="getGPS()" style="width:100%; padding:10px; background:#0F766E; color:white; border:none; border-radius:8px; font-weight:700; cursor:pointer; font-size:14px;">
            📡 Mein Handy-Standort (GPS) nutzen
        </button>
        <p id="gps_status" style="font-size:12px; color:#555; margin:4px 0 0 0;"></p>
        <script>
        function getGPS() {
            const st = document.getElementById('gps_status');
            if (!navigator.geolocation) { st.innerText = 'GPS wird nicht unterstützt.'; return; }
            st.innerText = 'Standort wird ermittelt...';
            navigator.geolocation.getCurrentPosition(
                (pos) => {
                    const url = new URL(window.parent.location.href);
                    url.searchParams.set('lat', pos.coords.latitude.toFixed(6));
                    url.searchParams.set('lon', pos.coords.longitude.toFixed(6));
                    window.parent.location.href = url.toString();
                },
                (err) => { st.innerText = 'Bitte Standortfreigabe im Browser erlauben.'; },
                { enableHighAccuracy: true, timeout: 8000 }
            );
        }
        </script>
        """,
        height=68,
    )

    qp = st.query_params
    gps_lat = float(qp["lat"]) if "lat" in qp else None
    gps_lon = float(qp["lon"]) if "lon" in qp else None

    if gps_lat and gps_lon:
        st.success(f"📡 GPS aktiv ({gps_lat:.4f}, {gps_lon:.4f})")
        if st.button("❌ GPS zurücksetzen", use_container_width=True):
            st.query_params.clear()
            st.rerun()

    plz = st.text_input("Oder PLZ manuell eingeben", value="44359", max_chars=5).strip()

    angebote_liste = []
    if (gps_lat and gps_lon) or (len(plz) == 5 and plz.isdigit()):
        with st.spinner("Suche Märkte im 5 km Umkreis..."):
            angebote_liste = get_lokale_angebote(plz, 5, gps_lat, gps_lon)
        st.success(f"✅ {len(angebote_liste)} Treffer im 5 km Umkreis")
        with st.expander("🏪 Gefundene Märkte & Angebote", expanded=True):
            for zeile in angebote_liste:
                st.caption(f"• {zeile}")
st.sidebar.divider()
personen = st.sidebar.number_input("Für wie viele Personen?", min_value=1, max_value=10, value=2)
tage = st.sidebar.slider("Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox("Küche / Ernährungsweise:", [
    "Klassisch / Deutsche Hausmannskost", "Ungarische Küche (Magyar konyha)", "Polnische Küche (Kuchnia polska)",
    "Türkische Küche (Türk mutfağı)", "Griechische Küche (Ελληνική κουζίνα)", "Italienische Küche (Cucina italiana)",
    "Chinesische Küche (中华料理)", "Bosnische Küche (Bosanska kuhinja)", "Rumänische Küche (Bucătăria românească)",
    "Vegetarisch", "Schnelle Küche (max. 30 Min.)", "Laktosefrei",
])
st.sidebar.divider()
st.sidebar.subheader("💰 Budget & Einkaufs-Modus")
budget_limit = st.sidebar.slider("Maximales Wochenbudget für Einkäufe (€):", min_value=10, max_value=150, value=35, step=5)
einkaufs_modus = st.sidebar.radio("Einkaufs-Strategie:", ["Alle Supermärkte (maximale Ersparnis)", "Nur 1 Supermarkt (maximal bequem)"])

with st.spinner(f"Suche Supermärkte, Adressen & Angebote für PLZ {plz}..."):
  aktuelle_angebote = get_lokale_angebote(plz, radius)

with st.sidebar.expander(f"📍 Angebote & Adressen in {plz} ({len(aktuelle_angebote)} Treffer)", expanded=True):
  for angebot in aktuelle_angebote:
    st.write(f"• {angebot}")

if "besucher_gezaehlt" not in st.session_state:
  st.session_state.besucher_gezaehlt = True
  is_new_visit = True
else:
  is_new_visit = False

gesamt_besucher = get_total_visitors(is_new_visit)
st.sidebar.divider()
st.sidebar.caption(f"👁️ Seitenaufrufe gesamt: **{gesamt_besucher}**")

col1, col2 = st.columns(2)
with col1:
  with st.container(border=True):
    st.subheader("📸 1. Was ist noch zu Hause?")
    uploaded_files = st.file_uploader("Fotos vom Kühlschrank, Vorratsschrank oder Kassenbon hochladen:", type=["jpg", "jpeg", "png"], accept_multiple_files=True)
    if uploaded_files:
      st.caption(f"✅ {len(uploaded_files)} Foto(s) ausgewählt")
      img_cols = st.columns(min(len(uploaded_files), 3))
      for idx, file in enumerate(uploaded_files):
        with img_cols[idx % 3]:
          st.image(file, use_container_width=True)
    vorrat_text = st.text_area("Zusätzlich aufschreiben, was noch da ist (optional):", value="", placeholder="z. B. 3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis", height=100)

with col2:
  with st.container(border=True):
    st.subheader("♻️ 2. Zero-Waste (Reste-Retter) Modus")
    zero_waste_aktiv = st.checkbox("Strikten Reste-Retter-Modus aktivieren", value=True, help="Plant automatisch ein zweites Gericht für angebrochene Packungen ein!")
    ablaufende_zutaten = st.text_input("Zutaten, die dringend weg müssen (optional):", value="", placeholder="z. B. halber Becher Schmand, 2 Tomaten")
    st.info(f"💰 **Budget-Limit:** max. {budget_limit} € • **Modus:** {einkaufs_modus}")

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""

@st.cache_data(ttl=3600)
def get_fast_gemini_models(key: str):
  c = genai.Client(api_key=key)
  lite_list, flash_list = [], []
  for m in c.models.list():
    name = m.name.replace("models/", "")
    methods = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
    if methods and "generateContent" not in methods:
      continue
    if any(x in name for x in ["image", "audio", "tts", "embedding", "aqa", "2.5", "2.0", "1.5"]):
      continue
    if "lite" in name and "flash" in name:
      lite_list.append(name)
    elif "flash" in name:
      flash_list.append(name)
  return sorted(lite_list, reverse=True) + sorted(flash_list, reverse=True)

can_generate = st.session_state.is_pro or (st.session_state.free_uses < 1)

if not can_generate:
  render_paywall_box()
else:
  btn_label = "🚀 Wochenplan, Mengen, Preise & Einkaufsliste erstellen" if st.session_state.is_pro else "🎁 Kostenlosen Test-Wochenplan jetzt erstellen (1 von 1)"
  if st.button(btn_label, key="btn_run_plan", type="primary", use_container_width=True):
    try:
      client = genai.Client(api_key=api_key)
      prompt = baue_prompt(plz, radius, tage, personen, ernaehrung, budget_limit, einkaufs_modus, vorrat_text, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten)
      contents = [prompt]
      if uploaded_files:
        for f in uploaded_files:
          img = Image.open(f)
          img.thumbnail((640, 640))
          contents.append(img)

      jeloltek = get_fast_gemini_models(api_key) or ["gemini-flash-latest"]
      fast_cfg = types.GenerateContentConfig(temperature=0.7, thinking_config=types.ThinkingConfig(thinking_budget=0))
      live_box = st.empty()
      volle_antwort, sikerult, utolso_hiba = "", False, ""

      for modell_nev in jeloltek[:3]:
        for cfg in [fast_cfg, None]:
          try:
            volle_antwort = ""
            for chunk in client.models.generate_content_stream(model=modell_nev, contents=contents, config=cfg):
              if chunk.text:
                volle_antwort += chunk.text
                preview = volle_antwort.split("---LISTE_START---")[0].replace("---TAG_START---", "\n\n---\n").replace("---BILANZ_START---", "\n\n---\n")
                live_box.markdown(preview + " ▌")
            if volle_antwort.strip():
              sikerult = True
              break
          except Exception as err:
            utolso_hiba = f"{modell_nev}: {err}"
        if sikerult:
          break

      live_box.empty()
      if not sikerult:
        raise RuntimeError(f"Fehler: {utolso_hiba}")

      if not st.session_state.is_pro:
        st.session_state.free_uses += 1
        sync_browser_storage()

      if "---LISTE_START---" in volle_antwort:
        resz_elso, resz_masodik = volle_antwort.split("---LISTE_START---", 1)
        st.session_state.ergebnis, st.session_state.einkaufsliste = resz_elso.strip(), resz_masodik.strip()
      else:
        st.session_state.ergebnis = st.session_state.einkaufsliste = volle_antwort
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
    st.link_button("📲 Jetzt per WhatsApp senden", f"https://{domain}/send?text={whatsapp_text}", use_container_width=True)
    pdf_daten = erstelle_pdf(st.session_state.ergebnis, st.session_state.einkaufsliste, plz)
    st.download_button(label="📥 Wochenplan & Liste als PDF herunterladen", data=pdf_daten, file_name=f"SparKueche_Wochenplan_{plz}.pdf", mime="application/pdf", use_container_width=True)
    st.divider()
    st.markdown("**🤝 Hat dir der Plan gefallen? Empfiehl uns weiter:**")
    render_share_box("bottom", app_url=APP_URL)

st.divider()
st.caption("© 2026 SparKüche PRO – Alle Rechte vorbehalten.")
col_imp, col_dsgvo = st.columns(2)
with col_imp:
  with st.expander("⚖️ Impressum (Angaben gemäß § 5 DDG)"):
    st.markdown(IMPRESSUM_TEXT)
with col_dsgvo:
  with st.expander("🔒 Datenschutzerklärung (DSGVO)"):
    st.markdown(DSGVO_TEXT)
