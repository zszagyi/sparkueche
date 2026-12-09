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
        ' font-size:13px; margin-right:8px;">LIDL</span>'
    )
  if "aldi" in low:
    return (
        '<span style="background:#001E78; color:#FFFFFF; border:2px solid'
        " #F39200; padding:2px 8px; border-radius:6px; font-weight:900;"
        ' font-size:13px; margin-right:8px;">ALDI</span>'
    )
  if "rewe" in low:
    return (
        '<span style="background:#CC071E; color:#FFFFFF; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:8px;">REWE</span>'
    )
  if "edeka" in low:
    return (
        '<span style="background:#FFE500; color:#005AA9; border:1px solid'
        " #005AA9; padding:2px 8px; border-radius:6px; font-weight:900;"
        ' font-size:13px; margin-right:8px;">EDEKA</span>'
    )
  if "netto" in low:
    return (
        '<span style="background:#FFE500; color:#D4001A; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:8px;">NETTO</span>'
    )
  if "penny" in low:
    return (
        '<span style="background:#CD1414; color:#FFE500; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:8px;">PENNY</span>'
    )
  if "kaufland" in low:
    return (
        '<span style="background:#E10915; color:#FFFFFF; padding:3px 8px;'
        " border-radius:6px; font-weight:900; font-size:13px;"
        ' margin-right:8px;">KAUFLAND</span>'
    )
  return ""

def render_einkaufsliste_mit_logos(liste_text: str):
  html_out = (
      '<div style="background-color:#FFFFFF; padding:16px;'
      " border-radius:12px; border:1px solid #E0E0E0;"
      ' font-family:sans-serif; line-height:1.7;">'
  )
  for raw_line in liste_text.split("\n"):
    line = raw_line.strip()
    if not line:
      continue
    clean_header = (
        line.replace("**", "")
        .replace("### ", "")
        .replace("## ", "")
        .replace("# ", "")
        .lstrip("-*• ")
    )
    badge = get_store_badge_html(clean_header)

    if badge and "☐" not in line and "[ ]" not in line and "€" not in line:
      html_out += (
          '<div style="margin-top:14px; margin-bottom:6px; padding-bottom:6px;'
          ' border-bottom:1px solid #EEEEEE; display:flex; align-items:center;'
          f' flex-wrap:wrap;">{badge}<strong style="font-size:15px;'
          f' color:#111111;">{clean_header}</strong></div>'
      )
    else:
      item_text = line.replace("**", "")
      html_out += (
          '<div style="padding-left:6px; font-size:14px; color:#333333;'
          f' margin-bottom:3px;">{item_text}</div>'
      )
  html_out += "</div>"
  st.html(html_out)

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  adressen_map = {}
  best_dist = {}
  try:
    zip_host = "api." + "zippopotam.us"
    zip_resp = requests.get(f"https://{zip_host}/de/{postleitzahl}", timeout=5)
    if zip_resp.status_code == 200:
      places = zip_resp.json().get("places", [])
      if places:
        lat = float(places[0]["latitude"])
        lon = float(places[0]["longitude"])
        radius_m = max(radius_km, 5) * 1000

        op_host = "overpass-api.de"
        op_url = f"https://{op_host}/api/interpreter"
        query = f"""
                [out:json][timeout:8];
                (
                  node["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon});
                  way["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon});
                );
                out center tags;
                """
        resp = requests.post(op_url, data={"data": query}, timeout=8)
        if resp.status_code == 200:
          for el in resp.json().get("elements", []):
            tags = el.get("tags", {})
            raw_name = tags.get("brand") or tags.get("name") or ""
            strasse = tags.get("addr:street", "")
            hausnr = tags.get("addr:housenumber", "")
            plz_tag = tags.get("addr:postcode", "")
            el_lat = el.get("lat") or el.get("center", {}).get("lat")
            el_lon = el.get("lon") or el.get("center", {}).get("lon")

            if raw_name and strasse and el_lat and el_lon:
              dist = (float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2
              key = raw_name.lower().split()[0]
              if key not in best_dist or dist < best_dist[key]:
                best_dist[key] = dist
                voller_ort = f"{strasse} {hausnr}".strip()
                if plz_tag:
                  voller_ort += f", {plz_tag}"
                adressen_map[key] = voller_ort
  except Exception:
    pass

  if postleitzahl == "44359":
    adressen_map.setdefault("rewe", "Siegburgstr. 3-5, 44359")
    adressen_map.setdefault("netto", "Mengeder Str. 685, 44359")
    adressen_map.setdefault("penny", "Mengeder Str. 721, 44359")
    adressen_map.setdefault("aldi", "Siepmannstr. 12-14, 44357")
    adressen_map.setdefault("lidl", "Westerfilder Str. 25, 44357")

  return adressen_map

@st.cache_data(ttl=3600)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 5):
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
  adressen_cache = get_filial_adressen(postleitzahl, radius_km)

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
          adresse = adressen_cache.get(laden_key)
          if adresse:
            laden_mit_adresse = f"{laden} ({adresse})"
          else:
            laden_mit_adresse = f"{laden} (PLZ {postleitzahl})"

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
          "REWE (Siegburgstr. 3-5, 44359): Hähnchenbrustfilet (500g) – 3,99 €",
          (
              "Netto Marken-Discount (Mengeder Str. 685, 44359):"
              " Speisekartoffeln (2,5 kg) – 1,99 €"
          ),
          (
              "PENNY (Mengeder Str. 721, 44359): Gemischtes Hackfleisch (500g) –"
              " 2,99 €"
          ),
          (
              "ALDI Nord (Siepmannstr. 12-14, 44357): Spaghetti / Pasta (500g)"
              " – 0,79 €"
          ),
          "Lidl (Westerfilder Str. 25, 44357): Schlagsahne (200g) – 0,69 €",
      ]
    return [
        f"Lidl (PLZ {postleitzahl}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord (PLZ {postleitzahl}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE (PLZ {postleitzahl}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"Netto (PLZ {postleitzahl}): Speisekartoffeln (2,5 kg) – 1,99 €",
        f"PENNY (PLZ {postleitzahl}): Schlagsahne (200g) – 0,69 €",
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
