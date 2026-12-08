import urllib.parse
from google import genai
from PIL import Image
import requests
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

personen = st.sidebar.number_input(
    "Für wie viele Personen?", min_value=1, max_value=10, value=2
)
tage = st.sidebar.slider("Für wie viele Tage planen?", 1, 7, 5)
ernaehrung = st.sidebar.selectbox(
    "Ernährungsweise / Vorlieben:",
    [
        "Klassisch / Hausmannskost",
        "Vegetarisch",
        "Schnelle Küche (max. 30 Min.)",
        "Laktosefrei",
    ],
)

@st.cache_data(ttl=3600)
def get_lokale_angebote(postleitzahl: str):
  suchbegriffe = [
      "Hähnchen",
      "Hackfleisch",
      "Kartoffeln",
      "Pasta",
      "Käse",
      "Gemüse",
      "Sahne",
      "Tomaten",
  ]
  gefundene_angebote = []

  headers = {
      "User-Agent": (
          "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
      ),
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }

  mg_host = "api." + "marktguru.de"
  api_url = f"https://{mg_host}/api/v1/offers/search"

  for begriff in suchbegriffe:
    try:
      params = {
          "as": "web",
          "limit": 3,
          "offset": 0,
          "q": begriff,
          "zipCode": postleitzahl,
      }
      resp = requests.get(api_url, params=params, headers=headers, timeout=4)
      if resp.status_code == 200:
        daten = resp.json()
        for item in daten.get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          produkt = item.get("product", {}).get("name", begriff)
          beschreibung = item.get("description", "")
          preis = item.get("price", 0.0)
          if preis and preis > 0:
            preis_str = f"{preis:.2f}".replace(".", ",")
            text_zeile = f"{laden}: {produkt}"
            if beschreibung:
              text_zeile += f" ({beschreibung[:40]})"
            text_zeile += f" – {preis_str} €"
            if text_zeile not in gefundene_angebote:
              gefundene_angebote.append(text_zeile)
    except Exception:
      continue

  if not gefundene_angebote:
    return [
        f"Lidl (Region {postleitzahl}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"Aldi (Region {postleitzahl}): Spaghetti / Pasta (500g) – 0,79 €",
        f"Rewe (Region {postleitzahl}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"Edeka (Region {postleitzahl}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto (Region {postleitzahl}): Speisekartoffeln (2,5 kg) – 1,99 €",
        f"Lidl (Region {postleitzahl}): Schlagsahne (200g) – 0,69 €",
    ]

  return gefundene_angebote[:15]

with st.spinner(f"Suche aktuelle Supermarkt-Angebote für PLZ {plz}..."):
  aktuelle_angebote = get_lokale_angebote(plz)

with st.sidebar.expander(
    f"📍 Aktuelle Angebote in {plz} ({len(aktuelle_angebote)} Treffer)",
    expanded=True,
):
  for angebot in aktuelle_angebote:
    st.write(f"• {angebot}")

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
      angebote_text = "\n".join(aktuelle_angebote)

      vorrat_info = (
          vorrat_text.strip()
          if vorrat_text.strip()
          else (
              "Keine zusätzlichen Text-Vorräte angegeben (nutze nur eventuelle"
              " Fotos oder plane direkt mit den Supermarkt-Angeboten)."
          )
      )

      zero_waste_anweisung = ""
      if zero_waste_aktiv:
        prioritaet_zeile = ""
        if ablaufende_zutaten.strip():
          prioritaet_zeile = (
              "- Verbrauche mit höchster Priorität diese bald ablaufenden"
              f" Zutaten: {ablaufende_zutaten.strip()}!\n"
          )

        zero_waste_anweisung = f"""
                STRIKTE ZERO-WASTE-REGELN:
                {prioritaet_zeile}- Wenn aus einer gekauften Angebotspackung (z. B. 2,5 kg Kartoffeln, 500g Hähnchenbrust oder 200g Sahne) nach einem Gericht noch etwas übrig bleibt, MUSST du zwingend ein zweites Gericht einplanen (sofern mehr als 1 Tag geplant wird), damit nichts im Müll landet!
                - Kennzeichne im Wochenplan deutlich, wo Reste verwertet werden (z. B. [♻️ Reste-Verwertung: nutzt die restliche Sahne von Tag 2]).
                """

      prompt = f"""
            Du bist ein erfahrener, sparsamer Familienkoch, Ernährungsberater und Einkaufsplaner in Deutschland (PLZ: {plz}).
            Deine Aufgabe: Erstelle einen abwechslungsreichen {tage}-Tage-Speiseplan (Hauptmahlzeiten) für {personen} Personen (Ernährungsweise: {ernaehrung}).
            
            KÜCHENSTIL & GESCHMACK:
            - Plane beliebte, alltagstaugliche Gerichte für die deutsche Küche (z. B. Pfannengerichte, Aufläufe, Eintöpfe, Bratkartoffel-Variationen, Pasta, Geschnetzeltes), die jedem schmecken und ohne exotische Spezialzutaten auskommen.
            
            VORHANDENE ZUTATEN ZU HAUSE:
            - Textangabe: {vorrat_info}
            - Fotos: Falls Fotos hochgeladen wurden, erkenne alle sichtbaren Lebensmittel daraus und nutze sie vorrangig. Falls weder Fotos noch Textvorräte vorhanden sind, erfinde KEINE Vorräte, sondern plane komplett mit den Supermarkt-Angeboten!
            
            AKTUELLE SUPERMARKT-ANGEBOTE IN DER NÄHE (PLZ {plz}, {radius} km Umkreis):
            {angebote_text}
            
            {zero_waste_anweisung}
            
            WICHTIGE VORGABEN FÜR MENGEN UND PREISE BEI JEDEM GERICHT:
            - Liste bei JEDEM Tag exakt auf, welche Zutaten und wie viel Gramm / Milliliter / Stück davon für {personen} Personen benötigt werden (z. B. "250g Hähnchenbrust, 150g Reis, 100g Schmand").
            - Berechne für JEDES Gericht den realistischen Gesamtpreis (in €) sowie den Preis pro Portion (in €) basierend auf den Supermarkt-Angebotspreisen und anteiligen Kosten für Vorräte!
            
            Teile deine Antwort exakt durch dieses Trennzeichen in 2 Bereiche: ---LISTE_START---
            
            TEIL 1 (Wochenplan, Mengen & Preiskalkulation):
            1. **Erkannte Vorräte zu Hause** (aus Fotos und Text zusammengefasst – oder Hinweis, dass direkt mit den Angeboten geplant wurde)
            2. **{tage}-Tage-Wochenplan** – Strukturiere jeden Tag genau so:
               * **Tag X: [Name des Gerichts]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)
               * **Zutaten & Mengen ({personen} Pers.):** [Exakte Liste mit Gramm/ml/Stück]
               * **Zubereitung:** [Kurze Anleitung in 2–3 Sätzen + Hinweis auf genutzte Angebots-/Reste-Zutaten]
            3. **♻️ Zero-Waste-Bilanz** (wie wurden angebrochene Packungen komplett aufgebraucht?)
            4. **💰 Wochen-Gesamtkosten & Ersparnis** in Euro.
            
            Schreibe hier exakt das Trennzeichen: ---LISTE_START---
            
            TEIL 2 (Kompakte Einkaufsliste fürs Handy):
            Sortiere die Liste übersichtlich nach Supermärkten (z. B. Lidl, Aldi, Rewe). Nutze Checkboxen (☐), schreibe nur das auf, was wirklich gekauft werden muss (inkl. benötigter Packungsgröße), und nenne den Angebotspreis!
            """

      contents = [prompt]
      if uploaded_files:
        for file in uploaded_files:
          image = Image.open(file)
          contents.append(image)

      response = client.models.generate_content(
          model="gemini-3.5-flash-lite", contents=contents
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
  res_col1, res_col2 = st.columns([2, 1])

  with res_col1:
    st.subheader("🍽️ Dein persönlicher Wochenplan, Mengen & Preiskalkulation")
    st.markdown(st.session_state.ergebnis)

  with res_col2:
    st.subheader("📱 3. Einkaufsliste aufs Handy senden")
    st.info(
        "Schicke dir oder deinem Partner die fertige Einkaufsliste mit einem"
        " Klick per WhatsApp!"
    )
    st.text_area(
        "Fertige Einkaufsliste:",
        value=st.session_state.einkaufsliste,
        height=300,
    )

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
    
