import time
import urllib.parse
from google import genai
from helpers import (
    erstelle_pdf,
    get_lokale_angebote,
    render_einkaufsliste_mit_logos,
)
from PIL import Image
from prompts import baue_prompt
import streamlit as st

st.set_page_config(
    page_title="SparKüche PRO – Wochenplaner & Angebots-Finder",
    page_icon="🛒",
    layout="wide",
)

st.title("🛒 SparKüche PRO – Dein smarter Wochenplaner & Reste-Retter")
st.markdown(
    "Plane deine Woche mit dem, was du noch im Kühlschrank hast – kombiniert"
    " mit den **echten, aktuellen Supermarkt-Angeboten in deiner Nähe**!"
)

api_key = st.secrets["GEMINI_API_KEY"]

st.sidebar.header("⚙️ Einstellungen")
plz = st.sidebar.text_input("Deine Postleitzahl (PLZ):", value="44359", max_chars=5)
radius = st.sidebar.slider("Umkreis für Angebote (km):", 1, 15, 3)

st.sidebar.divider()
personen = st.sidebar.number_input(
    "Für wie viele Personen?", min_value=1, max_value=10, value=2
)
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
budget_limit = st.sidebar.slider(
    "Maximales Wochenbudget für Einkäufe (€):",
    min_value=10,
    max_value=150,
    value=35,
    step=5,
)
einkaufs_modus = st.sidebar.radio(
    "Einkaufs-Strategie:",
    [
        "Alle Supermärkte (maximale Ersparnis)",
        "Nur 1 Supermarkt (maximal bequem)",
    ],
)

with st.spinner(
    f"Suche Supermärkte, Adressen & Angebote für PLZ {plz}..."
):
  aktuelle_angebote = get_lokale_angebote(plz, radius)

with st.sidebar.expander(
    f"📍 Angebote & Adressen in {plz} ({len(aktuelle_angebote)} Treffer)",
    expanded=True,
):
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
  st.subheader("📸 1. Was ist noch zu Hause?")
  uploaded_files = st.file_uploader(
      "Fotos vom Kühlschrank, Vorratsschrank oder Kassenbon hochladen (mehrere"
      " möglich):",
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
      placeholder=(
          "z. B. 3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis,"
          " etwas Milch"
      ),
      height=100,
  )

with col2:
  st.subheader("♻️ 2. Zero-Waste (Reste-Retter) Modus")
  zero_waste_aktiv = st.checkbox(
      "Strikten Reste-Retter-Modus aktivieren",
      value=True,
      help=(
          "Wenn für ein Rezept z.B. nur ein halber Becher Sahne oder ein Teil"
          " eines 2,5-kg-Kartoffelsacks gebraucht wird, plant die KI automatisch"
          " ein zweites Gericht für die Reste ein!"
      ),
  )
  ablaufende_zutaten = st.text_input(
      "Zutaten, die dringend weg müssen (optional):",
      value="",
      placeholder="z. B. halber Becher Schmand, 2 Tomaten",
  )
  st.info(
      f"💰 **Budget-Limit:** max. {budget_limit} € • **Modus:**"
      f" {einkaufs_modus}"
  )

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""

if st.button(
    "🚀 Wochenplan, Mengen, Preise & Einkaufsliste erstellen",
    use_container_width=True,
):
  with st.spinner(
      f"Analysiere alle Fotos, Vorräte & Live-Angebote für PLZ {plz}..."
  ):
    try:
      client = genai.Client(api_key=api_key)
      prompt = baue_prompt(
          plz,
          radius,
          tage,
          personen,
          ernaehrung,
          budget_limit,
          einkaufs_modus,
          vorrat_text,
          aktuelle_angebote,
          zero_waste_aktiv,
          ablaufende_zutaten,
      )

      contents = [prompt]
      if uploaded_files:
        for file in uploaded_files:
          image = Image.open(file)
          contents.append(image)

      for probalkozas in range(3):
        try:
          response = client.models.generate_content(
              model="gemini-3.5-flash-lite", contents=contents
          )
          break
        except Exception:
          if probalkozas < 2:
            time.sleep(2)
          else:
            response = client.models.generate_content(
                model="gemini-3.6-flash", contents=contents
            )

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
    st.markdown(st.session_state.ergebnis)

  with res_col2:
    st.subheader("📱 3. Einkaufsliste & PDF-Export")
    st.info(
        "Schicke dir die Liste per WhatsApp oder drucke den gesamten"
        " Wochenplan für den Kühlschrank aus!"
    )

    render_einkaufsliste_mit_logos(st.session_state.einkaufsliste)
    st.write("")

    whatsapp_text = urllib.parse.quote(
        f"🛒 Wochen-Einkaufsliste (PLZ {plz}):\n\n{st.session_state.einkaufsliste}"
    )
    domain = "api." + "whatsapp.com"
    utvonal = "/send?text="
    teljes_link = f"https://{domain}{utvonal}{whatsapp_text}"
    st.link_button(
        "📲 Jetzt per WhatsApp senden",
        teljes_link,
        use_container_width=True,
    )

    pdf_daten = erstelle_pdf(
        st.session_state.ergebnis, st.session_state.einkaufsliste, plz
    )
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
    st.markdown("""
        **Angaben gemäß § 5 DDG:**  
        Zsolt Zagyi  
        Mengeder Str. 676  
        44359 Dortmund  
        Deutschland  

        **Kontakt:**  
        E-Mail: zszagyi@gmail.com  
        Telefon: +49 152 04425958  

        **Umsatzsteuer-ID / Steuerhinweis:**  
        Gemäß § 19 UStG wird keine Umsatzsteuer berechnet (Kleinunternehmerregelung).  

        **Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV:**  
        Zsolt Zagyi, Mengeder Str. 676, 44359 Dortmund.  

        **EU-Streitschlichtung:**  
        Die Europäische Kommission stellt eine Plattform zur Online-Streitbeilegung (OS) bereit: https://europa.eu. Wir sind nicht bereit oder verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen.
        """)

with col_dsgvo:
  with st.expander("🔒 Datenschutzerklärung (DSGVO)"):
    st.markdown("""
        **1. Datenschutz auf einen Blick**  
        Wir nehmen den Schutz Ihrer persönlichen Daten sehr ernst. Personenbezogene Daten werden auf dieser Webseite nur im technisch notwendigen Umfang erhoben.  

        **2. Verarbeitung von Fotos und Texteingaben (KI-Analyse)**  
        Wenn Sie Fotos Ihres Kühlschranks oder Vorratslisten hochladen, werden diese zur Erstellung Ihres Wochenplans an die **Google Gemini API** (Google Ireland Limited, Gordon House, Barrow Street, Dublin 4, Irland) übertragen. Die Daten werden ausschließlich zur Generierung Ihrer Rezepte verwendet und nicht dauerhaft auf unseren Servern gespeichert.  

        **3. Lokale Angebotssuche (PLZ)**  
        Zur Anzeige lokaler Supermarkt-Angebote und Filialadressen wird Ihre eingegebene Postleitzahl anonymisiert an Schnittstellen von Marktguru und OpenStreetMap übermittelt.  

        **4. Hosting**  
        Diese Anwendung wird über Streamlit Community Cloud (Snowflake Inc.) bereitgestellt. Beim Aufruf der Seite werden technisch notwendige Verbindungsdaten (z. B. IP-Adresse) verarbeitet.  

        **5. Ihre Rechte**  
        Sie haben jederzeit das Recht auf unentgeltliche Auskunft, Berichtigung oder Löschung Ihrer gespeicherten Daten. Wenden Sie sich hierzu an die im Impressum angegebene Kontaktadresse (zszagyi@gmail.com).
        """)
