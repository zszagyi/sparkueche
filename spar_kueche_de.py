import io
import urllib.parse
from google import genai
from google.genai import types
from helpers import (
    ALLE_SUPERMAERKTE,
    erstelle_pdf,
    get_lokale_angebote,
    render_share_box,
    render_wochenplan_mit_bildern,
)
from helpers_extra import get_store_badge_html
from PIL import Image, ImageOps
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

def render_einkaufsliste_mit_logos(liste_text: str):
  html_out = '<div style="background:#FFFFFF; padding:16px; border-radius:12px; border:1px solid #E0E0E0; font-family:sans-serif; line-height:1.7;">'
  for raw in liste_text.split("\n"):
    line = raw.strip()
    if not line:
      continue
    hdr = line.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "").lstrip("-*• ")
    badge = get_store_badge_html(hdr)
    if badge and "☐" not in line and "[ ]" not in line and "€" not in line:
      html_out += f'<div style="margin-top:14px; margin-bottom:6px; padding-bottom:6px; border-bottom:1px solid #EEE; display:flex; align-items:center; flex-wrap:wrap;">{badge}<strong style="font-size:15px; color:#111;">{hdr}</strong></div>'
    else:
      html_out += f'<div style="padding-left:6px; font-size:14px; color:#333; margin-bottom:3px;">{line.replace("**", "")}</div>'
  st.html(html_out + "</div>")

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
1. **🛒 Supermärkte & Einstellungen wählen (links):** Hake **1 oder mehrere Supermärkte** an, in denen du einkaufen möchtest, wähle Personenzahl, Tage (1–7), dein **Wochenbudget** sowie deine Lieblingsküche:  
   🇩🇪 *Deutsch* • 🇭🇺 *Ungarisch* • 🇵🇱 *Polnisch* • 🇹🇷 *Türkisch* • 🇬🇷 *Griechisch* • 🇮🇹 *Italienisch* • 🇨🇳 *Chinesisch* • 🇧🇦 *Bosnisch* • 🇷🇴 *Rumänisch* • 🥗 *Vegetarisch*
2. **📸 Vorräte & Kühlschrank-Fotos angeben:** Lade ein Foto deines offenen Kühlschranks hoch oder schreibe auf, was dringend verbraucht werden muss.
3. **🏷️ Echte Supermarkt-Angebote kombinieren:** Unsere KI kombiniert deine Vorräte mit den **aktuellen Wochenangeboten deiner gewählten Märkte** – auf Wunsch sogar **nur aus einem einzigen Supermarkt**!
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
  <p>Plane deine Woche mit deinen Vorräten & <strong>aktuellen Supermarkt-Angeboten</strong> – für die <strong>deutsche, ungarische, polnische, türkische, griechische, italienische, chinesische, bosnische & rumänische Küche</strong>!</p>
</div>
""", unsafe_allow_html=True)

if st.session_state.is_pro and not st.session_state.get("is_promo"):
  eigener_code = st.session_state.get("personal_pro_code") or PRO_UNLOCK_CODE
  st.success(f"🎉 **SparKüche PRO ist freigeschaltet!** Notiere dir deinen persönlichen, IP-gebundenen Freischalt-Code: **`{eigener_code}`**")

render_app_install_guide()
api_key = st.secrets["GEMINI_API_KEY"]

if st.sidebar.button("ℹ️ So funktioniert's (Anleitung)", key="btn_sidebar_help", use_container_width=True):
  show_welcome_dialog()

with st.sidebar.expander("🤝 App weiterempfehlen", expanded=False):
  render_share_box("sidebar", app_url=APP_URL)

render_pro_sidebar_status()
st.sidebar.header("⚙️ Einstellungen")
personen = st.sidebar.number_input("Für wie viele Personen?", min_value=1, max_value=10, value=2)
tage = st.sidebar.slider("Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox("Küche / Ernährungsweise:", [
    "Klassisch / Deutsche Hausmannskost", "Ungarische Küche (Magyar konyha)", "Polnische Küche (Kuchnia polska)",
    "Türkische Küche (Türk mutfağı)", "Griechische Küche (Ελληνική κουζίνα)", "Italienische Küche (Cucina italiana)",
    "Chinesische Küche (中华料理)", "Bosnische Küche (Bosanska kuhinja)", "Rumänische Küche (Bucătăria românească)",
    "Vegetarisch", "Schnelle Küche (max. 30 Min.)", "Laktosefrei",
])
ausschluss_zutaten = st.sidebar.text_input("🚫 Allergien / Nicht verwenden (optional):", value="", placeholder="z. B. ohne Schwein, keine Pilze, Nüsse")

st.sidebar.divider()
st.sidebar.subheader("💰 Budget & Supermärkte")
budget_limit = st.sidebar.slider("Maximales Wochenbudget für Einkäufe (€):", min_value=10, max_value=150, value=35, step=5)

st.sidebar.markdown("**🛒 Supermärkte auswählen (abhaken):**")
default_checked = {"REWE", "Lidl", "ALDI", "Kaufland", "EDEKA", "PENNY", "Netto"}
for m in ALLE_SUPERMAERKTE:
  if f"chk_markt_{m}" not in st.session_state:
    st.session_state[f"chk_markt_{m}"] = (m in default_checked)

q_col1, q_col2 = st.sidebar.columns(2)
with q_col1:
  if st.button("✅ Alle", key="btn_all_markets", use_container_width=True):
    for m in ALLE_SUPERMAERKTE:
      st.session_state[f"chk_markt_{m}"] = True
    st.rerun()
with q_col2:
  if st.button("❌ Keine", key="btn_no_markets", use_container_width=True):
    for m in ALLE_SUPERMAERKTE:
      st.session_state[f"chk_markt_{m}"] = False
    st.rerun()

gewaehlte_maerkte = []
sb_cols = st.sidebar.columns(2)
for idx, markt in enumerate(ALLE_SUPERMAERKTE):
  with sb_cols[idx % 2]:
    if st.checkbox(markt, key=f"chk_markt_{markt}"):
      gewaehlte_maerkte.append(markt)

if not gewaehlte_maerkte:
  st.sidebar.warning("⚠️ Bitte mindestens 1 Supermarkt anhaken!")
  gewaehlte_maerkte = ["Lidl"]

einkaufs_modus = (
    f"Nur 1 Supermarkt ({gewaehlte_maerkte[0]})"
    if len(gewaehlte_maerkte) == 1
    else f"Nur folgende Märkte kombinieren: {', '.join(gewaehlte_maerkte)}"
)

with st.spinner("Lade tägliche Angebote..."):
  aktuelle_angebote = get_lokale_angebote(tuple(gewaehlte_maerkte))

with st.sidebar.expander(f"🏷️ Aktuelle Angebote ({len(aktuelle_angebote)} Treffer)", expanded=True):
  for angebot in aktuelle_angebote:
    st.write(f"• {angebot}")
  st.caption("ℹ️ *Hinweis: Für die angegebenen Preise übernehmen wir keine Haftung. Je nach Bundesland, Region und Filiale können Abweichungen auftreten.*")

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""
if "foto_cache_key" not in st.session_state:
  st.session_state.foto_cache_key = ""
if "foto_erkannt_text" not in st.session_state:
  st.session_state.foto_erkannt_text = ""

@st.cache_data(ttl=3600)
def get_fast_gemini_models(key: str):
  c = genai.Client(api_key=key)
  lite_list, flash_list = [], []
  for m in c.models.list():
    name = m.name.replace("models/", "")
    methods = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
    if methods and "generateContent" not in methods:
      continue
    if any(x in name for x in ["image", "audio", "tts", "embedding", "aqa", "2.0", "1.5"]):
      continue
    if "lite" in name and "flash" in name:
      lite_list.append(name)
    elif "flash" in name:
      flash_list.append(name)
  return sorted(lite_list, reverse=True) + sorted(flash_list, reverse=True)

col1, col2 = st.columns(2)
with col1:
  with st.container(border=True):
    st.subheader("📸 1. Was ist noch zu Hause?")
    uploaded_files = st.file_uploader("Fotos vom Kühlschrank, Vorratsschrank oder Kassenbon hochladen:", type=["jpg", "jpeg", "png"], accept_multiple_files=True)
    if uploaded_files:
      st.caption(f"✅ {len(uploaded_files)} Foto(s) ausgewählt")
      fixed_images = []
      for f in uploaded_files:
        f.seek(0)
        im = ImageOps.exif_transpose(Image.open(f))
        if im.mode != "RGB":
          im = im.convert("RGB")
        fixed_images.append(im)

      img_cols = st.columns(min(len(fixed_images), 3))
      for idx, im in enumerate(fixed_images):
        with img_cols[idx % 3]:
          st.image(im, use_container_width=True)

      cur_key = "_".join(f"{f.name}_{f.size}" for f in uploaded_files)
      if st.session_state.foto_cache_key != cur_key:
        with st.spinner("🔍 Erkenne Lebensmittel auf dem Foto..."):
          try:
            v_client = genai.Client(api_key=api_key)
            img_parts = []
            for im in fixed_images:
              im_copy = im.copy()
              im_copy.thumbnail((1280, 1280))
              buf = io.BytesIO()
              im_copy.save(buf, format="JPEG", quality=85)
              img_parts.append(types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg"))

            vision_prompt = (
                "Analysiere diese Fotos ganz genau. Welche essbaren Lebensmittel, Zutaten, Getränke oder Verpackungen sind darauf zu sehen? "
                "Antworte auf Deutsch:\n"
                "- Wenn KEINE Lebensmittel auf dem Foto zu sehen sind (z.B. Personen, Tiere, Landschaft, leerer Kühlschrank, Gegenstände), "
                "antworte NUR mit dem exakten Wort: KEINE_LEBENSMITTEL\n"
                "- Wenn Lebensmittel zu sehen sind, liste sie kurz und präzise mit Komma getrennt auf (z.B. 4 Eier, Milch, Gouda-Käse, 3 Tomaten, Schmand)."
            )
            vision_models = [m for m in (get_fast_gemini_models(api_key) or []) if "lite" not in m] + ["gemini-2.5-flash", "gemini-flash-latest"]
            res_txt = ""
            for v_model in dict.fromkeys(vision_models):
              try:
                v_resp = v_client.models.generate_content(
                    model=v_model,
                    contents=img_parts + [vision_prompt],
                    config=types.GenerateContentConfig(temperature=0.1),
                )
                if v_resp.text and v_resp.text.strip():
                  res_txt = v_resp.text.strip()
                  break
              except Exception:
                continue
            st.session_state.foto_cache_key = cur_key
            st.session_state.foto_erkannt_text = res_txt
          except Exception:
            st.session_state.foto_cache_key = cur_key
            st.session_state.foto_erkannt_text = ""

      if not st.session_state.foto_erkannt_text or "KEINE_LEBENSMITTEL" in st.session_state.foto_erkannt_text.upper():
        st.warning("⚠️ **Foto-Check:** Auf dem hochgeladenen Foto konnten keine Lebensmittel erkannt werden.")
      else:
        st.success(f"📸 **Auf dem Foto erkannt:** {st.session_state.foto_erkannt_text}")
    else:
      st.session_state.foto_cache_key = ""
      st.session_state.foto_erkannt_text = ""

    vorrat_text = st.text_area("Zusätzlich aufschreiben, was noch da ist (optional):", value="", placeholder="z. B. 3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis", height=100)

with col2:
  with st.container(border=True):
    st.subheader("♻️ 2. Zero-Waste (Reste-Retter) Modus")
    zero_waste_aktiv = st.checkbox("Strikten Reste-Retter-Modus aktivieren", value=True, help="Plant automatisch ein zweites Gericht für angebrochene Packungen ein!")
    ablaufende_zutaten = st.text_input("Zutaten, die dringend weg müssen (optional):", value="", placeholder="z. B. halber Becher Schmand, 2 Tomaten")
    st.info(f"💰 **Budget-Limit:** max. {budget_limit} € • **Märkte:** {', '.join(gewaehlte_maerkte)}")
def swap_single_day(day_num: int, old_day_text: str):
  try:
    with st.spinner(f"🔄 Erstelle neues Gericht für Tag {day_num}..."):
      client = genai.Client(api_key=api_key)
      swap_prompt = (
          f"Ersetze dieses eine Tagesgericht (Tag {day_num}) durch ein ANDERES passendes Gericht für {personen} Personen "
          f"(Küche: {ernaehrung}, Märkte: {', '.join(gewaehlte_maerkte)}, Ausschluss: {ausschluss_zutaten or 'keine'}).\n"
          f"Bisheriges Gericht:\n{old_day_text}\n\n"
          f"Behalte EXAKT dieses Format bei (ohne ---TAG_START--- am Anfang):\n"
          f"### 🍽️ Tag {day_num}: [Neuer Gerichtname] | 💰 ca. X,XX € (ca. X,XX € / Person)\n"
          f"**🛒 Zutaten ({personen} Personen):**\n- [Zutat mit Menge und Kennzeichnung [Vorrat – 0,00 €] / [Vorrat 📸 – 0,00 €] oder [Einkauf: Supermarkt – ca. X,XX €]]\n\n"
          f"**👨‍🍳 Zubereitung:**\n[Schritt-für-Schritt Anleitung in 3–4 klaren Sätzen]"
      )
      jeloltek = get_fast_gemini_models(api_key) or ["gemini-2.5-flash", "gemini-flash-latest"]
      new_day = ""
      for mn in dict.fromkeys(jeloltek[:3]):
        try:
          r = client.models.generate_content(model=mn, contents=[swap_prompt])
          if r.text and r.text.strip():
            new_day = r.text.strip().replace("---TAG_START---", "").strip()
            break
        except Exception:
          continue
      if new_day and st.session_state.ergebnis:
        parts = st.session_state.ergebnis.split("---TAG_START---")
        if 1 <= day_num < len(parts):
          if "---BILANZ_START---" in parts[day_num]:
            _, bilanz_rest = parts[day_num].split("---BILANZ_START---", 1)
            parts[day_num] = f"\n{new_day}\n\n---BILANZ_START---{bilanz_rest}"
          else:
            parts[day_num] = f"\n{new_day}\n\n"
          st.session_state.ergebnis = "---TAG_START---".join(parts)
          st.rerun()
  except Exception as err:
    st.error(f"Austausch fehlgeschlagen: {err}")

can_generate = st.session_state.is_pro or (st.session_state.free_uses < 1)

if not can_generate:
  render_paywall_box()
else:
  btn_label = "🚀 Wochenplan, Mengen, Preise & Einkaufsliste erstellen" if st.session_state.is_pro else "🎁 Kostenlosen Test-Wochenplan jetzt erstellen (1 von 1)"
  if st.button(btn_label, key="btn_run_plan", type="primary", use_container_width=True):
    try:
      client = genai.Client(api_key=api_key)
      erkannt = st.session_state.get("foto_erkannt_text", "")
      if erkannt and "KEINE_LEBENSMITTEL" not in erkannt.upper():
        kombinált_vorrat = f"Auf Foto erkannt: {erkannt}. {vorrat_text}".strip()
      else:
        kombinált_vorrat = vorrat_text

      prompt = baue_prompt("Deutschland", 5, tage, personen, ernaehrung, budget_limit, einkaufs_modus, kombinált_vorrat, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten, ausschluss_zutaten)
      jeloltek = get_fast_gemini_models(api_key) or ["gemini-2.5-flash", "gemini-flash-latest"]
      fast_cfg = types.GenerateContentConfig(temperature=0.7, thinking_config=types.ThinkingConfig(thinking_budget=0))
      live_box = st.empty()
      volle_antwort, sikerult, utolso_hiba = "", False, ""

      for modell_nev in dict.fromkeys(jeloltek[:4]):
        for cfg in [fast_cfg, None]:
          try:
            volle_antwort = ""
            for chunk in client.models.generate_content_stream(model=modell_nev, contents=[prompt], config=cfg):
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

      if "---LISTE_START---" in volle_antwort:
        resz_elso, resz_masodik = volle_antwort.split("---LISTE_START---", 1)
        st.session_state.ergebnis, st.session_state.einkaufsliste = resz_elso.strip(), resz_masodik.strip()
      else:
        st.session_state.ergebnis = st.session_state.einkaufsliste = volle_antwort

      if not st.session_state.is_pro:
        st.session_state.free_uses += 1
        sync_browser_storage()
        st.rerun()
    except Exception as e:
      st.error(f"Es ist ein Fehler aufgetreten: {e}")

if st.session_state.ergebnis:
  st.divider()
  res_col1, res_col2 = st.columns((2, 1))
  with res_col1:
    st.subheader("🍽️ Dein persönlicher Wochenplan, Mengen & Preiskalkulation")
    render_wochenplan_mit_bildern(st.session_state.ergebnis, on_swap_day=swap_single_day)
  with res_col2:
    st.subheader("📱 3. Einkaufsliste & PDF-Export")
    st.info("Schicke dir die Liste per WhatsApp oder drucke den gesamten Wochenplan für den Kühlschrank aus!")
    render_einkaufsliste_mit_logos(st.session_state.einkaufsliste)
    st.caption("ℹ️ *Hinweis: Für die angegebenen Preise übernehmen wir keine Haftung. Je nach Bundesland, Region und Filiale können Abweichungen auftreten.*")
    st.write("")
    whatsapp_text = urllib.parse.quote(f"🛒 Wochen-Einkaufsliste:\n\n{st.session_state.einkaufsliste}")
    domain = "api." + "whatsapp.com"
    st.link_button("📲 Jetzt per WhatsApp senden", f"https://{domain}/send?text={whatsapp_text}", use_container_width=True)
    pdf_daten = erstelle_pdf(st.session_state.ergebnis, st.session_state.einkaufsliste, "Deutschland")
    st.download_button(label="📥 Wochenplan & Liste als PDF herunterladen", data=pdf_daten, file_name="SparKueche_Wochenplan.pdf", mime="application/pdf", use_container_width=True)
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

