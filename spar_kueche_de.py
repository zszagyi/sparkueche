import urllib.parse
from google import genai
from PIL import Image
import streamlit as st

st.set_page_config(
    page_title="SparKüche PRO – Wochenplaner & Angebots-Finder",
    page_icon="🥗",
    layout="wide",
)

# --- CUSTOM CSS FÜR FARBEN & DEKORATIVES DESIGN ---
st.markdown(
    """
<style>
    /* Gesamter Hintergrund leicht warm/cremig */
    .stApp {
        background-color: #F7F9F7;
    }
    
    /* Dekoratives Header-Banner */
    .hero-banner {
        background: linear-gradient(135deg, #1B5E20 0%, #43A047 60%, #81C784 100%);
        padding: 2rem 2.5rem;
        border-radius: 18px;
        color: white;
        box-shadow: 0 8px 20px rgba(46, 125, 50, 0.2);
        margin-bottom: 1.8rem;
    }
    .hero-banner h1 {
        color: white !important;
        margin: 0;
        font-size: 2.3rem;
        font-weight: 800;
    }
    .hero-banner p {
        color: #E8F5E9;
        font-size: 1.15rem;
        margin-top: 0.5rem;
        margin-bottom: 0;
    }

    /* Schöne Karten-Container */
    .styled-card {
        background-color: #FFFFFF;
        padding: 1.5rem;
        border-radius: 15px;
        border-left: 6px solid #43A047;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
        margin-bottom: 1rem;
    }
    .styled-card-orange {
        background-color: #FFFFFF;
        padding: 1.5rem;
        border-radius: 15px;
        border-left: 6px solid #FF8F00;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
        margin-bottom: 1rem;
    }

    /* Haupt-Button Styling */
    div.stButton > button:first-child {
        background: linear-gradient(90deg, #FF6F00 0%, #FF8F00 100%);
        color: white;
        font-size: 1.15rem;
        font-weight: 700;
        padding: 0.75rem 1.5rem;
        border-radius: 12px;
        border: none;
        box-shadow: 0 4px 15px rgba(255, 111, 0, 0.3);
        transition: all 0.3s ease;
    }
    div.stButton > button:first-child:hover {
        transform: translateY(-2px);
        box-shadow: 0 6px 20px rgba(255, 111, 0, 0.45);
        background: linear-gradient(90deg, #E65100 0%, #FF6F00 100%);
    }

    /* Seitenleiste farblich absetzen */
    section[data-testid="stSidebar"] {
        background-color: #EDF5EE;
        border-right: 1px solid #C8E6C9;
    }

    /* Ergebnis-Box */
    .result-box {
        background-color: #FFFFFF;
        padding: 2rem;
        border-radius: 16px;
        border-top: 6px solid #2E7D32;
        box-shadow: 0 6px 18px rgba(0,0,0,0.06);
    }
</style>
""",
    unsafe_allow_html=True,
)

# --- HERO HEADER BANNER ---
st.markdown(
    """
<div class="hero-banner">
    <h1>🥗 SparKüche PRO – Dein smarter Wochenplaner</h1>
    <p>✨ Verwandle deine Kühlschrank-Reste & lokale Supermarkt-Angebote in günstige, leckere Gerichte!</p>
</div>
""",
    unsafe_allow_html=True,
)

# API-Key sicher aus den Streamlit Secrets laden
api_key = st.secrets["GEMINI_API_KEY"]

# --- SEITENLEISTE: EINSTELLUNGEN & PLZ-SUCHE ---
st.sidebar.markdown("## ⚙️ Deine Einstellungen")
plz = st.sidebar.text_input(
    "📍 Deine Postleitzahl (PLZ):", value="44359", max_chars=5
)
radius = st.sidebar.slider("🗺️ Umkreis für Angebote (km):", 1, 15, 3)

st.sidebar.divider()
personen = st.sidebar.number_input(
    "👨‍👩‍👧‍👦 Für wie viele Personen?", min_value=1, max_value=10, value=2
)
tage = st.sidebar.slider("📅 Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox(
    "🍽️ Ernährungsweise / Vorlieben:",
    [
        "Klassisch / Hausmannskost",
        "Vegetarisch",
        "Schnelle Küche (max. 30 Min.)",
        "Laktosefrei",
    ],
)

# --- LOKALE SUPERMARKT-ANGEBOTE NACH PLZ ---
def get_lokale_angebote(postleitzahl: str):
  angebote_nach_plz = {
      "44359": [
          "Lidl (Mengeder Str.): Hähnchenbrustfilet (500g) – 3,99 € (statt 5,49 €)",
          "Lidl (Mengeder Str.): Frischer Brokkoli (500g) – 0,99 €",
          "Lidl (Mengeder Str.): Schlagsahne (200g) – 0,69 €",
          "Aldi Nord (Siegburgstr.): Barilla Pasta (500g) – 0,89 €",
          "Aldi Nord (Siegburgstr.): Passierte Tomaten (500g) – 0,69 €",
          "Rewe (Castroper Str.): Rinderhackfleisch (400g) – 2,79 €",
          "Rewe (Castroper Str.): Geriebener Gouda (250g) – 1,49 €",
          "Netto Marken-Discount: Speisekartoffeln (2,5 kg Sack) – 1,99 €",
      ]
  }
  return angebote_nach_plz.get(
      postleitzahl,
      [
          f"Lidl (Region {postleitzahl}): Hähnchenbrustfilet (500g) – 3,99 €",
          f"Aldi (Region {postleitzahl}): Spaghetti (500g) – 0,79 €",
          f"Rewe (Region {postleitzahl}): Gemischtes Hackfleisch (500g) – 2,99 €",
          f"Edeka (Region {postleitzahl}): Frischer Blattspinat (300g) – 1,29 €",
          f"Netto (Region {postleitzahl}): Kartoffeln vorwiegend festkochend (2,5 kg) – 1,99 €",
      ],
  )

aktuelle_angebote = get_lokale_angebote(plz)

st.sidebar.divider()
with st.sidebar.expander(
    f"🏷️ Top-Angebote in {plz} ({radius} km)", expanded=True
):
  for angebot in aktuelle_angebote:
    st.markdown(f"🟢 {angebot}")

# --- HAUPTBEREICH: MEHRERE FOTOS & ZERO-WASTE ---
col1, col2 = st.columns(2, gap="large")

with col1:
  st.markdown(
      """
    <div class="styled-card">
        <h3 style="color:#1B5E20; margin-top:0;">📸 1. Was ist noch zu Hause?</h3>
        <p style="color:#555; font-size:0.95rem; margin-bottom:0;">Lade Fotos von Kühlschrank, Vorratsschrank oder Kassenbons hoch – oder tippe deine Vorräte ein.</p>
    </div>
    """,
      unsafe_allow_html=True,
  )

  uploaded_files = st.file_uploader(
      "Fotos auswählen (mehrere möglich):",
      type=["jpg", "jpeg", "png"],
      accept_multiple_files=True,
  )
  if uploaded_files:
    st.success(f"✨ {len(uploaded_files)} Foto(s) bereit zur Analyse!")
    img_cols = st.columns(min(len(uploaded_files), 3))
    for idx, file in enumerate(uploaded_files):
      with img_cols[idx % 3]:
        st.image(file, use_container_width=True)

  vorrat_text = st.text_area(
      "📝 Zusätzliche Vorräte aufschreiben:",
      "3 Eier, ein halber Becher Schmand, 1 Zwiebel, Knoblauch, Reis, etwas Milch",
      height=105,
  )

with col2:
  st.markdown(
      """
    <div class="styled-card-orange">
        <h3 style="color:#E65100; margin-top:0;">♻️ 2. Zero-Waste (Reste-Retter) Modus</h3>
        <p style="color:#555; font-size:0.95rem; margin-bottom:0;">Wir sorgen dafür, dass angebrochene Packungen komplett verbraucht werden und nichts im Müll landet.</p>
    </div>
    """,
      unsafe_allow_html=True,
  )

  zero_waste_aktiv = st.checkbox(
      "✅ Strikten Reste-Retter-Modus aktivieren",
      value=True,
      help=(
          "Wenn für ein Rezept z.B. nur ein halber Becher Sahne oder ein Teil"
          " eines 2,5-kg-Kartoffelsacks gebraucht wird, plant die KI automatisch"
          " ein zweites Gericht für die Reste ein!"
      ),
  )
  ablaufende_zutaten = st.text_input(
      "⏰ Zutaten, die dringend weg müssen (höchste Priorität!):",
      "halber Becher Schmand, 2 Tomaten",
  )

  st.info(
      f"💡 **Dein aktueller Plan:** {tage} Tag(e) für {personen} Person(en) •"
      f" Stil: *{ernaehrung}*"
  )

if "ergebnis" not in st.session_state:
  st.session_state.ergebnis = None
if "einkaufsliste" not in st.session_state:
  st.session_state.einkaufsliste = ""

st.markdown("<br>", unsafe_allow_html=True)
if st.button(
    "🚀 Wochenplan, Mengen, Preise & Einkaufsliste jetzt zaubern!",
    use_container_width=True,
):
  with st.spinner(
      f"🍳 Der digitale Küchenchef plant deine {tage} Tage für PLZ {plz}..."
  ):
    try:
      client = genai.Client(api_key=api_key)
      angebote_text = "\n".join(aktuelle_angebote)

      zero_waste_anweisung = ""
      if zero_waste_aktiv:
        zero_waste_anweisung = f"""
                STRIKTE ZERO-WASTE-REGELN:
                - Verbrauche mit höchster Priorität die bald ablaufenden Zutaten: {ablaufende_zutaten}!
                - Wenn aus einer gekauften Angebotspackung (z. B. 2,5 kg Kartoffeln, 500g Hähnchenbrust oder 200g Sahne) nach einem Gericht noch etwas übrig bleibt, MUSST du zwingend ein zweites Gericht einplanen (sofern mehr als 1 Tag geplant wird), damit nichts im Müll landet!
                - Kennzeichne im Wochenplan deutlich, wo Reste verwertet werden (z. B. [♻️ Reste-Verwertung: nutzt die restliche Sahne von Tag 2]).
                """

      prompt = f"""
            Du bist ein erfahrener, sparsamer Familienkoch, Ernährungsberater und Einkaufsplaner in Deutschland (PLZ: {plz}).
            Deine Aufgabe: Erstelle einen abwechslungsreichen {tage}-Tage-Speiseplan (Hauptmahlzeiten) für {personen} Personen (Ernährungsweise: {ernaehrung}).
            
            KÜCHENSTIL & GESCHMACK:
            - Plane beliebte, alltagstaugliche Gerichte für die deutsche Küche (z. B. Pfannengerichte, Aufläufe, Eintöpfe, Bratkartoffel-Variationen, Pasta, Geschnetzeltes), die jedem schmecken und ohne exotische Spezialzutaten auskommen.
            
            VORHANDENE ZUTATEN ZU HAUSE (aus allen hochgeladenen Fotos und dem Text):
            {vorrat_text}
            
            AKTUELLE SUPERMARKT-ANGEBOTE IN DER NÄHE (PLZ {plz}, {radius} km Umkreis):
            {angebote_text}
            
            {zero_waste_anweisung}
            
            WICHTIGE VORGABEN FÜR MENGEN UND PREISE BEI JEDEM GERICHT:
            - Liste bei JEDEM Tag exakt auf, welche Zutaten und wie viel Gramm / Milliliter / Stück davon für {personen} Personen benötigt werden (z. B. "250g Hähnchenbrust, 150g Reis, 100g Schmand").
            - Berechne für JEDES Gericht den realistischen Gesamtpreis (in €) sowie den Preis pro Portion (in €) basierend auf den Supermarkt-Angebotspreisen und anteiligen Kosten für Vorräte!
            
            Teile deine Antwort exakt durch dieses Trennzeichen in 2 Bereiche: `---LISTE_START---`
            
            TEIL 1 (Wochenplan, Mengen & Preiskalkulation):
            1. ### 🧊 Erkannte Vorräte zu Hause
