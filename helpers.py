import re
from fpdf import FPDF
import requests
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

@st.cache_data(ttl=86400)
def get_food_image(keyword: str) -> str:
  clean_kw = re.sub(r"[^a-zA-Z\s]", "", keyword).strip() or "dinner food"
  try:
    u1 = "https://www." + "https://themealdb.com"
    r = requests.get(u1, params={"s": clean_kw}, timeout=3)
    if r.status_code == 200 and r.json().get("meals"):
      return r.json()["meals"][0]["strMealThumb"]
  except Exception:
    pass
  try:
    u2 = "https://commons." + "wikimedia.org/w/api.php"
    r = requests.get(
        u2,
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {clean_kw} food dish",
            "gsrnamespace": 6,
            "gsrlimit": 1,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 450,
            "format": "json",
        },
        headers={"User-Agent": "SparKuecheDE/1.0"},
        timeout=4,
    )
    if r.status_code == 200:
      pages = r.json().get("query", {}).get("pages", {})
      for p in pages.values():
        info = p.get("imageinfo", [{}])[0]
        if info.get("thumburl"):
          return info["thumburl"]
  except Exception:
    pass
  return "https://www." + "https://themealdb.com"

def render_wochenplan_mit_bildern(plan_text: str):
  blocks = re.split(r"(?=\*\*Tag \d+:)", plan_text)
  for block in blocks:
    b = block.strip()
    if not b:
      continue
    img_match = re.search(r"\[IMG:\s*(.*?)\]", b)
    if img_match:
      kw = img_match.group(1)
      clean_b = re.sub(r"\[IMG:\s*.*?\]", "", b).strip()
      img_url = get_food_image(kw)
      with st.container(border=True):
        c_img, c_txt = st.columns((1, 2.5))
        with c_img:
          st.image(img_url, use_container_width=True)
        with c_txt:
          st.markdown(clean_b)
    else:
      st.markdown(b)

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
  st.html(html_out + "</div>")
import re

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    u_zip = "https://api." + f"zippopotam.us/de/{postleitzahl}"
    zip_resp = requests.get(u_zip, timeout=4)
    if zip_resp.status_code == 200:
      places = zip_resp.json().get("places", [])
      if places:
        lat, lon = float(places[0]["latitude"]), float(places[0]["longitude"])
        stadt_name = places[0].get("place name", "")
  except Exception:
    pass

  op_path = "/api/interpreter"
  servers = [
      "https://overpass-api.de" + op_path,
      "https://kumi.systems" + op_path,
  ]
  radius_m = max(radius_km, 5) * 1000
  if lat is not None and lon is not None:
    query = (
        f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon});way["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon}););out'
        " center tags;"
    )
  else:
    query = (
        f'[out:json][timeout:10];area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.a;(node["shop"~"supermarket|discount"](area.a);way["shop"~"supermarket|discount"](area.a););out'
        " center tags;"
    )

  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": query}, timeout=9)
      if resp.status_code == 200:
        for el in resp.json().get("elements", []):
          tags = el.get("tags", {})
          raw_name = tags.get("brand") or tags.get("name") or ""
          strasse = tags.get("addr:street", "")
          hausnr = tags.get("addr:housenumber", "")
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
          if raw_name and strasse:
            key = normalize_brand(raw_name)
            if not key:
              continue
            dist = (
                ((float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2)
                if (lat and lon and el_lat and el_lon)
                else 0
            )
            if key not in best_dist or dist < best_dist[key]:
              best_dist[key] = dist
              adressen_map[key] = (
                  f"{strasse} {hausnr}".strip()
                  + (f", {plz_tag}" if plz_tag else "")
              )
        if adressen_map:
          break
    except Exception:
      continue
  return adressen_map, stadt_name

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
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fallback_ort = f"PLZ {postleitzahl} {stadt_name}".strip()
  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = "https://api." + "marktguru.de/api/v1/offers/search"

  for begriff in suchbegriffe:
    try:
      resp = requests.get(
          api_url,
          params={
              "as": "web",
              "limit": 3,
              "offset": 0,
              "q": begriff,
              "zipCode": postleitzahl,
          },
          headers=headers,
          timeout=4,
      )
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          produkt = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          adresse = adressen_cache.get(normalize_brand(laden)) or fallback_ort
          if preis and preis > 0:
            preis_str = f"{preis:.2f}".replace(".", ",")
            zeile = (
                f"{laden} ({adresse}): {produkt}"
                + (f" ({beschr[:40]})" if beschr else "")
                + f" – {preis_str} €"
            )
            if zeile not in gefundene:
              gefundene.append(zeile)
    except Exception:
      continue

  if not gefundene:
    return [
        f"Lidl ({fallback_ort}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fallback_ort}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({fallback_ort}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({fallback_ort}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({fallback_ort}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]

def erstelle_pdf(
    wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str
):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for old, new in [
        ("**", ""),
        ("### ", ""),
        ("## ", ""),
        ("# ", ""),
        ("☐", "[ ]"),
        ("€", "EUR"),
        ("–", "-"),
    ]:
      txt = txt.replace(old, new)
    return (
        re.sub(r"[^\x00-\xff]", "", txt)
        .encode("latin-1", "replace")
        .decode("latin-1")
        .strip()
    )

  sections = [
      (
          f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})",
          wochenplan_text,
          10,
          6,
      ),
      ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7),
  ]
  for title, content, fsize, lheight in sections:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lheight, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())

from fpdf import FPDF
import requests
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

@st.cache_data(ttl=86400)
def get_food_image(keyword: str) -> str:
  clean_kw = re.sub(r"[^a-zA-Z\s]", "", keyword).strip() or "dinner food"
  try:
    r = requests.get(
        "https://themealdb.com",
        params={"s": clean_kw},
        timeout=3,
    )
    if r.status_code == 200 and r.json().get("meals"):
      return r.json()["meals"][0]["strMealThumb"]
  except Exception:
    pass
  try:
    r = requests.get(
        "https://wikimedia.org",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {clean_kw} food dish",
            "gsrnamespace": 6,
            "gsrlimit": 1,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 450,
            "format": "json",
        },
        headers={"User-Agent": "SparKuecheDE/1.0"},
        timeout=4,
    )
    if r.status_code == 200:
      pages = r.json().get("query", {}).get("pages", {})
      for p in pages.values():
        info = p.get("imageinfo", [{}])[0]
        if info.get("thumburl"):
          return info["thumburl"]
  except Exception:
    pass
  return "https://themealdb.com"

def render_wochenplan_mit_bildern(plan_text: str):
  blocks = re.split(r"(?=\*\*Tag \d+:)", plan_text)
  for block in blocks:
    b = block.strip()
    if not b:
      continue
    img_match = re.search(r"\[IMG:\s*(.*?)\]", b)
    if img_match:
      kw = img_match.group(1)
      clean_b = re.sub(r"\[IMG:\s*.*?\]", "", b).strip()
      img_url = get_food_image(kw)
      with st.container(border=True):
        c_img, c_txt = st.columns((1, 2.5))
        with c_img:
          st.image(img_url, use_container_width=True)
        with c_txt:
          st.markdown(clean_b)
    else:
      st.markdown(b)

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
  st.html(html_out + "</div>")

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    zip_resp = requests.get(
        f"https://zippopotam.us{postleitzahl}", timeout=4
    )
    if zip_resp.status_code == 200:
      places = zip_resp.json().get("places", [])
      if places:
        lat, lon = float(places[0]["latitude"]), float(places[0]["longitude"])
        stadt_name = places[0].get("place name", "")
  except Exception:
    pass

  servers = [
      "https://overpass-api.de",
      "https://kumi.systems",
  ]
  radius_m = max(radius_km, 5) * 1000
  if lat is not None and lon is not None:
    query = (
        f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon});way["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon}););out'
        " center tags;"
    )
  else:
    query = (
        f'[out:json][timeout:10];area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.a;(node["shop"~"supermarket|discount"](area.a);way["shop"~"supermarket|discount"](area.a););out'
        " center tags;"
    )

  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": query}, timeout=9)
      if resp.status_code == 200:
        for el in resp.json().get("elements", []):
          tags = el.get("tags", {})
          raw_name = tags.get("brand") or tags.get("name") or ""
          strasse = tags.get("addr:street", "")
          hausnr = tags.get("addr:housenumber", "")
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
          if raw_name and strasse:
            key = normalize_brand(raw_name)
            if not key:
              continue
            dist = (
                ((float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2)
                if (lat and lon and el_lat and el_lon)
                else 0
            )
            if key not in best_dist or dist < best_dist[key]:
              best_dist[key] = dist
              adressen_map[key] = (
                  f"{strasse} {hausnr}".strip()
                  + (f", {plz_tag}" if plz_tag else "")
              )
        if adressen_map:
          break
    except Exception:
      continue
  return adressen_map, stadt_name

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
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fallback_ort = f"PLZ {postleitzahl} {stadt_name}".strip()
  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = "https://marktguru.de"

  for begriff in suchbegriffe:
    try:
      resp = requests.get(
          api_url,
          params={
              "as": "web",
              "limit": 3,
              "offset": 0,
              "q": begriff,
              "zipCode": postleitzahl,
          },
          headers=headers,
          timeout=4,
      )
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          produkt = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          adresse = adressen_cache.get(normalize_brand(laden)) or fallback_ort
          if preis and preis > 0:
            preis_str = f"{preis:.2f}".replace(".", ",")
            zeile = (
                f"{laden} ({adresse}): {produkt}"
                + (f" ({beschr[:40]})" if beschr else "")
                + f" – {preis_str} €"
            )
            if zeile not in gefundene:
              gefundene.append(zeile)
    except Exception:
      continue

  if not gefundene:
    return [
        f"Lidl ({fallback_ort}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fallback_ort}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({fallback_ort}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({fallback_ort}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({fallback_ort}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]

def erstelle_pdf(
    wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str
):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for old, new in [
        ("**", ""),
        ("### ", ""),
        ("## ", ""),
        ("# ", ""),
        ("☐", "[ ]"),
        ("€", "EUR"),
        ("–", "-"),
    ]:
      txt = txt.replace(old, new)
    return (
        re.sub(r"[^\x00-\xff]", "", txt)
        .encode("latin-1", "replace")
        .decode("latin-1")
        .strip()
    )

  sections = [
      (
          f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})",
          wochenplan_text,
          10,
          6,
      ),
      ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7),
  ]
  for title, content, fsize, lheight in sections:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
import re
pdf.set_font("Helvetica", "", fsize)
for line in content.split("\n"):
c = clean(line)
if c and c != "---":
pdf.set_x(15)
pdf.multi_cell(pdf.epw, lheight, c, new_x="LMARGIN", new_y="NEXT")
else:
pdf.ln(3)
return bytes(pdf.output())
from fpdf import FPDF
import requests
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

@st.cache_data(ttl=86400)
def get_food_image(keyword: str) -> str:
  clean_kw = re.sub(r"[^a-zA-Z\s]", "", keyword).strip() or "dinner food"
  try:
    mdb_host = "www." + "themealdb.com"
    r = requests.get(
        f"https://{mdb_host}/api/json/v1/1/search.php",
        params={"s": clean_kw},
        timeout=3,
    )
    if r.status_code == 200 and r.json().get("meals"):
      return r.json()["meals"][0]["strMealThumb"]
  except Exception:
    pass
  try:
    wm_host = "commons." + "wikimedia.org"
    r = requests.get(
        f"https://{wm_host}/w/api.php",
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {clean_kw} food dish",
            "gsrnamespace": 6,
            "gsrlimit": 1,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 450,
            "format": "json",
        },
        headers={"User-Agent": "SparKuecheDE/1.0"},
        timeout=4,
    )
    if r.status_code == 200:
      pages = r.json().get("query", {}).get("pages", {})
      for p in pages.values():
        info = p.get("imageinfo", [{}])[0]
        if info.get("thumburl"):
          return info["thumburl"]
  except Exception:
    pass
  return "https://themealdb.com"

def render_wochenplan_mit_bildern(plan_text: str):
  blocks = re.split(r"(?=\*\*Tag \d+:)", plan_text)
  for block in blocks:
    b = block.strip()
    if not b:
      continue
    img_match = re.search(r"\[IMG:\s*(.*?)\]", b)
    if img_match:
      kw = img_match.group(1)
      clean_b = re.sub(r"\[IMG:\s*.*?\]", "", b).strip()
      img_url = get_food_image(kw)
      with st.container(border=True):
        c_img, c_txt = st.columns((1, 2.5))
        with c_img:
          st.image(img_url, use_container_width=True)
        with c_txt:
          st.markdown(clean_b)
    else:
      st.markdown(b)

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
  st.html(html_out + "</div>")
import re
@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    zip_host = "api." + "zippopotam.us"
    zip_resp = requests.get(f"https://{zip_host}/de/{postleitzahl}", timeout=4)
    if zip_resp.status_code == 200:
      places = zip_resp.json().get("places", [])
      if places:
        lat, lon = float(places[0]["latitude"]), float(places[0]["longitude"])
        stadt_name = places[0].get("place name", "")
  except Exception:
    pass

  op_path = "/api/interpreter"
  servers = [
      "https://overpass-api.de" + op_path,
      "https://kumi.systems" + op_path,
  ]
  radius_m = max(radius_km, 5) * 1000
  if lat is not None and lon is not None:
    query = (
        f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon});way["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon}););out'
        " center tags;"
    )
  else:
    query = (
        f'[out:json][timeout:10];area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.a;(node["shop"~"supermarket|discount"](area.a);way["shop"~"supermarket|discount"](area.a););out'
        " center tags;"
    )

  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": query}, timeout=9)
      if resp.status_code == 200:
        for el in resp.json().get("elements", []):
          tags = el.get("tags", {})
          raw_name = tags.get("brand") or tags.get("name") or ""
          strasse = tags.get("addr:street", "")
          hausnr = tags.get("addr:housenumber", "")
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
          if raw_name and strasse:
            key = normalize_brand(raw_name)
            if not key:
              continue
            dist = (
                ((float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2)
                if (lat and lon and el_lat and el_lon)
                else 0
            )
            if key not in best_dist or dist < best_dist[key]:
              best_dist[key] = dist
              adressen_map[key] = (
                  f"{strasse} {hausnr}".strip()
                  + (f", {plz_tag}" if plz_tag else "")
              )
        if adressen_map:
          break
    except Exception:
      continue
  return adressen_map, stadt_name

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
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fallback_ort = f"PLZ {postleitzahl} {stadt_name}".strip()
  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = "https://api." + "marktguru.de/api/v1/offers/search"

  for begriff in suchbegriffe:
    try:
      resp = requests.get(
          api_url,
          params={
              "as": "web",
              "limit": 3,
              "offset": 0,
              "q": begriff,
              "zipCode": postleitzahl,
          },
          headers=headers,
          timeout=4,
      )
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          produkt = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          adresse = adressen_cache.get(normalize_brand(laden)) or fallback_ort
          if preis and preis > 0:
            preis_str = f"{preis:.2f}".replace(".", ",")
            zeile = (
                f"{laden} ({adresse}): {produkt}"
                + (f" ({beschr[:40]})" if beschr else "")
                + f" – {preis_str} €"
            )
            if zeile not in gefundene:
              gefundene.append(zeile)
    except Exception:
      continue

  if not gefundene:
    return [
        f"Lidl ({fallback_ort}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fallback_ort}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({fallback_ort}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({fallback_ort}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({fallback_ort}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]

def erstelle_pdf(
    wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str
):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for old, new in [
        ("**", ""),
        ("### ", ""),
        ("## ", ""),
        ("# ", ""),
        ("☐", "[ ]"),
        ("€", "EUR"),
        ("–", "-"),
    ]:
      txt = txt.replace(old, new)
    return (
        re.sub(r"[^\x00-\xff]", "", txt)
        .encode("latin-1", "replace")
        .decode("latin-1")
        .strip()
    )

  sections = [
      (
          f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})",
          wochenplan_text,
          10,
          6,
      ),
      ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7),
  ]
  for title, content, fsize, lheight in sections:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lheight, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())

from fpdf import FPDF
import requests
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

@st.cache_data(ttl=86400)
def get_food_image(keyword: str) -> str:
  clean_kw = re.sub(r"[^a-zA-Z\s]", "", keyword).strip() or "dinner food"
  try:
    mdb_url = "https://www." + "https://themealdb.com"
    r = requests.get(mdb_url, params={"s": clean_kw}, timeout=3)
    if r.status_code == 200 and r.json().get("meals"):
      return r.json()["meals"][0]["strMealThumb"]
  except Exception:
    pass
  try:
    wm_url = "https://commons." + "wikimedia.org/w/api.php"
    r = requests.get(
        wm_url,
        params={
            "action": "query",
            "generator": "search",
            "gsrsearch": f"filetype:bitmap {clean_kw} food dish",
            "gsrnamespace": 6,
            "gsrlimit": 1,
            "prop": "imageinfo",
            "iiprop": "url",
            "iiurlwidth": 450,
            "format": "json",
        },
        headers={"User-Agent": "SparKuecheDE/1.0"},
        timeout=4,
    )
    if r.status_code == 200:
      pages = r.json().get("query", {}).get("pages", {})
      for p in pages.values():
        info = p.get("imageinfo", [{}])[0]
        if info.get("thumburl"):
          return info["thumburl"]
  except Exception:
    pass
  return (
      "https://www."
      + "https://themealdb.com"
  )

def render_wochenplan_mit_bildern(plan_text: str):
  blocks = re.split(r"(?=\*\*Tag \d+:)", plan_text)
  for block in blocks:
    b = block.strip()
    if not b:
      continue
    img_match = re.search(r"\[IMG:\s*(.*?)\]", b)
    if img_match:
      kw = img_match.group(1)
      clean_b = re.sub(r"\[IMG:\s*.*?\]", "", b).strip()
      img_url = get_food_image(kw)
      with st.container(border=True):
        c_img, c_txt = st.columns((1, 2.5))
        with c_img:
          st.image(img_url, use_container_width=True)
        with c_txt:
          st.markdown(clean_b)
    else:
      st.markdown(b)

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
  st.html(html_out + "</div>")
    @st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    zip_url = "https://api." + f"zippopotam.us/de/{postleitzahl}"
    zip_resp = requests.get(zip_url, timeout=4)
    if zip_resp.status_code == 200:
      places = zip_resp.json().get("places", [])
      if places:
        lat, lon = float(places[0]["latitude"]), float(places[0]["longitude"])
        stadt_name = places[0].get("place name", "")
  except Exception:
    pass

  op_path = "/api/interpreter"
  servers = [
      "https://overpass-api.de" + op_path,
      "https://kumi.systems" + op_path,
  ]
  radius_m = max(radius_km, 5) * 1000
  if lat is not None and lon is not None:
    query = (
        f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon});way["shop"~"supermarket|discount"](around:{radius_m},{lat},{lon}););out'
        " center tags;"
    )
  else:
    query = (
        f'[out:json][timeout:10];area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.a;(node["shop"~"supermarket|discount"](area.a);way["shop"~"supermarket|discount"](area.a););out'
        " center tags;"
    )

  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": query}, timeout=9)
      if resp.status_code == 200:
        for el in resp.json().get("elements", []):
          tags = el.get("tags", {})
          raw_name = tags.get("brand") or tags.get("name") or ""
          strasse = tags.get("addr:street", "")
          hausnr = tags.get("addr:housenumber", "")
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
          if raw_name and strasse:
            key = normalize_brand(raw_name)
            if not key:
              continue
            dist = (
                ((float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2)
                if (lat and lon and el_lat and el_lon)
                else 0
            )
            if key not in best_dist or dist < best_dist[key]:
              best_dist[key] = dist
              adressen_map[key] = (
                  f"{strasse} {hausnr}".strip()
                  + (f", {plz_tag}" if plz_tag else "")
              )
        if adressen_map:
          break
    except Exception:
      continue
  return adressen_map, stadt_name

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
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fallback_ort = f"PLZ {postleitzahl} {stadt_name}".strip()
  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = "https://api." + "marktguru.de/api/v1/offers/search"

  for begriff in suchbegriffe:
    try:
      resp = requests.get(
          api_url,
          params={
              "as": "web",
              "limit": 3,
              "offset": 0,
              "q": begriff,
              "zipCode": postleitzahl,
          },
          headers=headers,
          timeout=4,
      )
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          produkt = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          adresse = adressen_cache.get(normalize_brand(laden)) or fallback_ort
          if preis and preis > 0:
            preis_str = f"{preis:.2f}".replace(".", ",")
            zeile = (
                f"{laden} ({adresse}): {produkt}"
                + (f" ({beschr[:40]})" if beschr else "")
                + f" – {preis_str} €"
            )
            if zeile not in gefundene:
              gefundene.append(zeile)
    except Exception:
      continue

  if not gefundene:
    return [
        f"Lidl ({fallback_ort}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fallback_ort}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({fallback_ort}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({fallback_ort}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({fallback_ort}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]

def erstelle_pdf(
    wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str
):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for old, new in [
        ("**", ""),
        ("### ", ""),
        ("## ", ""),
        ("# ", ""),
        ("☐", "[ ]"),
        ("€", "EUR"),
        ("–", "-"),
    ]:
      txt = txt.replace(old, new)
    return (
        re.sub(r"[^\x00-\xff]", "", txt)
        .encode("latin-1", "replace")
        .decode("latin-1")
        .strip()
    )

  sections = [
      (
          f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})",
          wochenplan_text,
          10,
          6,
      ),
      ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7),
  ]
  for title, content, fsize, lheight in sections:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lheight, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())

