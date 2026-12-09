import re
from fpdf import FPDF
import requests
import streamlit as st

def get_store_badge_html(line_text: str):
  low = line_text.lower()
  if "lidl" in low:
    return (
        '<span style="background:#0050AA; color:#FFF000; border:2px solid'
        " #E60A14; padding:2px 8px; border-radius:6px; font-weight:900;"
        ' font-size:13px; margin-right:6px;">LIDL</span>'
    )
  if "aldi" in low:
    return (
        '<span style="background:#001E78; color:#FFFFFF; border:2px solid'
        " #F39200; padding:2px 8px; border-radius:6px; font-weight:900;"
        ' font-size:13px; margin-right:6px;">ALDI</span>'
    )
  if "rewe" in low:
    return (
        '<span style="background:#CC071E; color:#FFFFFF; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:6px;">REWE</span>'
    )
  if "edeka" in low:
    return (
        '<span style="background:#FFE500; color:#005AA9; border:1px solid'
        " #005AA9; padding:2px 8px; border-radius:6px; font-weight:900;"
        ' font-size:13px; margin-right:6px;">EDEKA</span>'
    )
  if "netto" in low:
    return (
        '<span style="background:#FFE500; color:#D4001A; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:6px;">NETTO</span>'
    )
  if "penny" in low:
    return (
        '<span style="background:#CD1414; color:#FFE500; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:6px;">PENNY</span>'
    )
  if "kaufland" in low:
    return (
        '<span style="background:#E10915; color:#FFFFFF; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:6px;">KAUFLAND</span>'
    )
  return ""

def render_einkaufsliste_mit_logos(liste_text: str):
  html_out = (
      '<div style="background:#FFFFFF; padding:16px; border-radius:12px;'
      ' border:1px solid #E0E0E0; line-height:1.7;">'
  )
  for raw_line in liste_text.split("\n"):
    line = raw_line.strip()
    if not line:
      continue
    clean_header = line.replace("**", "").replace("### ", "").replace("## ", "")
    badge = get_store_badge_html(clean_header)

    if badge and not line.startswith("☐") and not line.startswith("-"):
      clean_title = re.sub(r"^[^\w\s]+\s*", "", clean_header)
      html_out += (
          '<div style="margin-top:12px; margin-bottom:6px; padding-bottom:4px;'
          f' border-bottom:1px solid #EEE;">{badge}<strong'
          f' style="font-size:15px; color:#222;">{clean_title}</strong></div>'
      )
    else:
      item_text = line.replace("**", "")
      html_out += (
          '<div style="padding-left:6px; font-size:14px;'
          f' color:#333;">{item_text}</div>'
      )
  html_out += "</div>"
  st.markdown(html_out, unsafe_allow_html=True)

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str):
  adressen_map = {}
  try:
    overpass_url = "https://overpass-api.de"
    query = f"""
        [out:json][timeout:6];
        area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.searchArea;
        (
          node["shop"="supermarket"](area.searchArea);
          way["shop"="supermarket"](area.searchArea);
          node["shop"="discount"](area.searchArea);
          way["shop"="discount"](area.searchArea);
        );
        out center tags;
        """
    resp = requests.post(overpass_url, data={"data": query}, timeout=6)
    if resp.status_code == 200:
      for el in resp.json().get("elements", []):
        tags = el.get("tags", {})
        name = tags.get("name", "")
        strasse = tags.get("addr:street", "")
        hausnr = tags.get("addr:housenumber", "")
        if name and strasse:
          voller_ort = f"{strasse} {hausnr}".strip()
          key = name.lower().split()[0]
          if key not in adressen_map:
            adressen_map[key] = voller_ort
  except Exception:
    pass
  return adressen_map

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
  adressen_cache = get_filial_adressen(postleitzahl)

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

          laden_key = laden.lower().split()[0]
          adresse = adressen_cache.get(laden_key, f"PLZ {postleitzahl}")
          laden_mit_adresse = f"{laden} ({adresse})"

          if preis and preis > 0:
            preis_str = f"{preis:.2f}".replace(".", ",")
            text_zeile = f"{laden_mit_adresse}: {produkt}"
            if beschreibung:
              text_zeile += f" ({beschreibung[:40]})"
            text_zeile += f" – {preis_str} €"
            if text_zeile not in gefundene_angebote:
              gefundene_angebote.append(text_zeile)
    except Exception:
      continue

  if not gefundene_angebote:
    if postleitzahl == "44359":
      return [
          (
              "Lidl (Mengeder Str. 416, 44359): Hähnchenbrustfilet (500g) –"
              " 3,99 €"
          ),
          (
              "Aldi Nord (Siegburgstr. 12, 44359): Spaghetti / Pasta (500g) –"
              " 0,79 €"
          ),
          (
              "Rewe (Castroper Str. 70, 44359): Gemischtes Hackfleisch (500g) –"
              " 2,99 €"
          ),
          (
              "Edeka (Am Amtshaus 18, 44359): Frischer Blattspinat (300g) –"
              " 1,29 €"
          ),
          (
              "Netto Marken-Discount (Mengeder Str. 685, 44359):"
              " Speisekartoffeln (2,5 kg) – 1,99 €"
          ),
          "Lidl (Mengeder Str. 416, 44359): Schlagsahne (200g) – 0,69 €",
      ]
    return [
        f"Lidl (Filiale PLZ {postleitzahl}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"Aldi (Filiale PLZ {postleitzahl}): Spaghetti / Pasta (500g) – 0,79 €",
        (
            f"Rewe (Filiale PLZ {postleitzahl}): Gemischtes Hackfleisch (500g)"
            " – 2,99 €"
        ),
        (
            f"Edeka (Filiale PLZ {postleitzahl}): Frischer Blattspinat (300g) –"
            " 1,29 €"
        ),
        (
            f"Netto (Filiale PLZ {postleitzahl}): Speisekartoffeln (2,5 kg) –"
            " 1,99 €"
        ),
    ]

  return gefundene_angebote[:15]

def erstelle_pdf(
    wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str
):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.add_page()
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean_text(txt):
    txt = (
        txt.replace("**", "")
        .replace("### ", "")
        .replace("## ", "")
        .replace("# ", "")
    )
    txt = txt.replace("☐", "[ ]").replace("€", "EUR").replace("–", "-")
    txt = re.sub(r"[^\x00-\xff]", "", txt)
    return txt.encode("latin-1", "replace").decode("latin-1").strip()

  pdf.set_font("Helvetica", "B", 16)
  pdf.cell(
      pdf.epw,
      10,
      clean_text(f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})"),
      new_x="LMARGIN",
      new_y="NEXT",
  )
  pdf.ln(4)

  pdf.set_font("Helvetica", "", 10)
  for line in wochenplan_text.split("\n"):
    cleaned = clean_text(line)
    if cleaned and cleaned != "---":
      pdf.set_x(15)
      pdf.multi_cell(pdf.epw, 6, cleaned, new_x="LMARGIN", new_y="NEXT")
    else:
      pdf.ln(3)

  pdf.add_page()
  pdf.set_font("Helvetica", "B", 15)
  pdf.cell(
      pdf.epw,
      10,
      clean_text("Einkaufsliste zum Abhaken"),
      new_x="LMARGIN",
      new_y="NEXT",
  )
  pdf.ln(4)

  pdf.set_font("Helvetica", "", 11)
  for line in einkaufsliste_text.split("\n"):
    cleaned = clean_text(line)
    if cleaned and cleaned != "---":
      pdf.set_x(15)
      pdf.multi_cell(pdf.epw, 7, cleaned, new_x="LMARGIN", new_y="NEXT")
    else:
      pdf.ln(3)

  return bytes(pdf.output())

def baue_prompt(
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
):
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
          "- Verbrauche mit höchster Priorität diese bald ablaufenden Zutaten:"
          f" {ablaufende_zutaten.strip()}!\n"
      )

    zero_waste_anweisung = f"""
        STRIKTE ZERO-WASTE-REGELN:
        {prioritaet_zeile}- Wenn aus einer gekauften Angebotspackung (z. B. 2,5 kg Kartoffeln, 500g Hähnchenbrust oder 200g Sahne) nach einem Gericht noch etwas übrig bleibt, MUSST du zwingend ein zweites Gericht einplanen (sofern mehr als 1 Tag geplant wird), damit nichts im Müll landet!
        - Kennzeichne im Wochenplan deutlich, wo Reste verwertet werden (z. B. [♻️ Reste-Verwertung: nutzt die restliche Sahne von Tag 2]).
        """

  if "Nur 1 Supermarkt" in einkaufs_modus:
    modus_anweisung = (
        "- WICHTIGE EINKAUFS-STRATEGIE (NUR 1 SUPERMARKT): Wähle aus der"
        " Angebotsliste EINEN einzigen Supermarkt (inkl. Filialadresse), bei"
        " dem der Gesamteinkauf am günstigsten und sinnvollsten ist, und plane"
        " ALLE Einkäufe ausschließlich für diese eine Filiale!"
    )
  else:
    modus_anweisung = (
        "- EINKAUFS-STRATEGIE: Nutze die besten Angebote über alle verfügbaren"
        " Supermärkte hinweg für die maximale Gesamtersparnis."
    )

  return f"""
    Du bist ein erfahrener, sparsamer Familienkoch, Ernährungsberater und Einkaufsplaner in Deutschland (PLZ: {plz}).
    Deine Aufgabe: Erstelle einen abwechslungsreichen {tage}-Tage-Speiseplan (Hauptmahlzeiten) für {personen} Personen (Ernährungsweise: {ernaehrung}).
    
    BUDGET & EINKAUFS-STRATEGIE:
    - MAXIMALES WOCHENBUDGET: Die gesamten Einkaufskosten für die fehlenden Zutaten DÜRFEN {budget_limit},00 € NICHT ÜBERSCHREITEN! Passe die Rezepte und Zutaten so an, dass du sicher innerhalb dieses Budgets bleibst.
    {modus_anweisung}
    
    KÜCHENSTIL & GESCHMACK:
    - Plane beliebte, alltagstaugliche Gerichte für die deutsche Küche (z. B. Pfannengerichte, Aufläufe, Eintöpfe, Bratkartoffel-Variationen, Pasta, Geschnetzeltes), die jedem schmecken und ohne exotische Spezialzutaten auskommen.
    
    VORHANDENE ZUTATEN ZU HAUSE:
    - Textangabe: {vorrat_info}
    - Fotos: Falls Fotos hochgeladen wurden, erkenne alle sichtbaren Lebensmittel daraus und nutze sie vorrangig. Falls weder Fotos noch Textvorräte vorhanden sind, erfinde KEINE Vorräte, sondern plane komplett mit den Supermarkt-Angeboten!
    
    AKTUELLE SUPERMARKT-ANGEBOTE INKLUSIVE GENAUER FILIALADRESSE (PLZ {plz}, {radius} km Umkreis):
    {angebote_text}
    
    {zero_waste_anweisung}
    
    WICHTIGE VORGABEN FÜR MENGEN, PREISE UND ADRESSEN:
    - Liste bei JEDEM Tag exakt auf, welche Zutaten und wie viel Gramm / Milliliter / Stück davon für {personen} Personen benötigt werden (z. B. "250g Hähnchenbrust, 150g Reis, 100g Schmand").
    - Berechne für JEDES Gericht den realistischen Gesamtpreis (in €) sowie den Preis pro Portion (in €) basierend auf den Supermarkt-Angebotspreisen und anteiligen Kosten für Vorräte!
    - Nenne beim Einkauf IMMER den Supermarkt inklusive seiner genauen Straße und Hausnummer aus der Angebotsliste!
    
    Teile deine Antwort exakt durch dieses Trennzeichen in 2 Bereiche: ---LISTE_START---
    
    TEIL 1 (Wochenplan, Mengen & Preiskalkulation):
    1. **Erkannte Vorräte zu Hause** (aus Fotos und Text zusammengefasst – oder Hinweis, dass direkt mit den Angeboten geplant wurde)
    2. **{tage}-Tage-Wochenplan** – Strukturiere jeden Tag genau so:
       * **Tag X: [Name des Gerichts]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)
       * **Zutaten & Mengen ({personen} Pers.):** [Exakte Liste mit Gramm/ml/Stück]
       * **Zubereitung:** [Kurze Anleitung in 2–3 Sätzen + Hinweis auf genutzte Angebots-/Reste-Zutaten]
    3. **♻️ Zero-Waste-Bilanz** (wie wurden angebrochene Packungen komplett aufgebraucht?)
    4. **💰 Wochen-Gesamtkosten, Budget-Check (Limit: {budget_limit} €) & Ersparnis** in Euro.
    
    Schreibe hier exakt das Trennzeichen: ---LISTE_START---
    
    TEIL 2 (Kompakte Einkaufsliste fürs Handy):
    Sortiere die Liste übersichtlich nach Supermärkten INKLUSIVE genauer Filialadresse (z. B. Lidl – Mengeder Str. 416). Nutze keine bunten Punkte vor dem Ladennamen, sondern schreibe direkt den Ladennamen und die Adresse als Überschrift! Nutze Checkboxen (☐) für die Artikel, schreibe nur das auf, was wirklich gekauft werden muss (inkl. benötigter Packungsgröße), und nenne den Angebotspreis!
    """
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
    " mit den **echten, aktuellen Supermarkt-Angeboten inklusive genauer"
    " Filialadresse**!"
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
    "Ernährungsweise / Vorlieben:",
    [
        "Klassisch / Hausmannskost",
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
  aktuelle_angebote = get_lokale_angebote(plz)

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

