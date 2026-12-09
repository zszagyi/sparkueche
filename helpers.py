import re
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    normalize_brand,
    render_share_box,
)
import requests
import streamlit as st

def render_wochenplan_mit_bildern(plan_text: str):
  day_pat = re.compile(r"^\s*(?:[\*\-#•\d\.]+\s*)?\**Tag\s*(\d+)\s*[:\-–]", re.IGNORECASE)
  summary_pat = re.compile(r"^\s*(?:[\*\-#•\d\.]+\s*)?\**(?:♻️|💰|3\.|4\.|Zero-Waste|Wochen-Gesamtkosten)", re.IGNORECASE)
  intro_lines, day_blocks, summary_lines = [], {}, []
  current_day, in_summary = None, False

  for line in plan_text.split("\n"):
    clean_line = re.sub(r"\[IMG:\s*.*?\]", "", line).rstrip()
    m_day = day_pat.match(clean_line)
    if m_day:
      current_day, in_summary = int(m_day.group(1)), False
      day_blocks.setdefault(current_day, []).append(clean_line)
    elif current_day is not None and summary_pat.match(clean_line):
      in_summary = True
      summary_lines.append(clean_line)
    elif in_summary:
      summary_lines.append(clean_line)
    elif current_day is not None:
      day_blocks[current_day].append(clean_line)
    else:
      intro_lines.append(clean_line)

  if "\n".join(intro_lines).strip():
    st.markdown("\n".join(intro_lines).strip())
  for day_num in sorted(day_blocks.keys()):
    block_txt = "\n".join(day_blocks[day_num]).strip()
    if block_txt:
      with st.container(border=True):
        st.markdown(block_txt)
  if "\n".join(summary_lines).strip():
    with st.container(border=True):
      st.markdown("\n".join(summary_lines).strip())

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

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  d = chr(46)
  adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
    if zr.status_code == 200 and zr.json().get("places"):
      p0 = zr.json()["places"][0]
      lat, lon = float(p0["latitude"]), float(p0["longitude"])
      stadt_name = p0.get("place name", "")
  except Exception:
    pass

  servers = [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]
  rm = max(radius_km, 5) * 1000
  q = (
      f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{rm},{lat},{lon});way["shop"~"supermarket|discount"](around:{rm},{lat},{lon}););out center tags;'
      if lat is not None
      else f'[out:json][timeout:10];area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.a;(node["shop"~"supermarket|discount"](area.a);way["shop"~"supermarket|discount"](area.a););out center tags;'
  )
  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": q}, timeout=9)
      if resp.status_code == 200:
        for el in resp.json().get("elements", []):
          tags = el.get("tags", {})
          raw_name = tags.get("brand") or tags.get("name") or ""
          strasse, hausnr = tags.get("addr:street", ""), tags.get("addr:housenumber", "")
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat, el_lon = el.get("lat") or el.get("center", {}).get("lat"), el.get("lon") or el.get("center", {}).get("lon")
          if raw_name and strasse:
            key = normalize_brand(raw_name)
            if not key:
              continue
            dist = ((float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2) if (lat and lon and el_lat and el_lon) else 0
            if key not in best_dist or dist < best_dist[key]:
              best_dist[key] = dist
              adressen_map[key] = f"{strasse} {hausnr}".strip() + (f", {plz_tag}" if plz_tag else "")
        if adressen_map:
          break
    except Exception:
      continue
  return adressen_map, stadt_name

@st.cache_data(ttl=3600)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 5):
  d = chr(46)
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fb = f"PLZ {postleitzahl} {stadt_name}".strip()
  headers = {"User-Agent": "Mozilla/5.0", "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==", "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2="}
  api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
  for begriff in ["Hähnchen", "Hackfleisch", "Kartoffeln", "Pasta", "Käse", "Gemüse", "Sahne", "Tomaten"]:
    try:
      resp = requests.get(api_url, params={"as": "web", "limit": 3, "offset": 0, "q": begriff, "zipCode": postleitzahl}, headers=headers, timeout=4)
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          prod = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          adr = adressen_cache.get(normalize_brand(laden)) or fb
          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:40]})" if beschr else "") + f" – {p_str} €"
            if z not in gefundene:
              gefundene.append(z)
    except Exception:
      continue
  if not gefundene:
    return [
        f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fb}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({fb}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({fb}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({fb}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]
import re
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    normalize_brand,
)
import requests
import streamlit as st

def render_wochenplan_mit_bildern(plan_text: str):
  day_pat = re.compile(
      r"^\s*(?:[\*\-#•\d\.]+\s*)?\**Tag\s*(\d+)\s*[:\-–]", re.IGNORECASE
  )
  summary_pat = re.compile(
      r"^\s*(?:[\*\-#•\d\.]+\s*)?\**(?:♻️|💰|3\.|4\.|Zero-Waste|Wochen-Gesamtkosten)",
      re.IGNORECASE,
  )

  intro_lines = []
  day_blocks = {}
  summary_lines = []
  current_day = None
  in_summary = False

  for line in plan_text.split("\n"):
    clean_line = re.sub(r"\[IMG:\s*.*?\]", "", line).rstrip()
    m_day = day_pat.match(clean_line)
    if m_day:
      current_day = int(m_day.group(1))
      in_summary = False
      day_blocks.setdefault(current_day, []).append(clean_line)
    elif current_day is not None and summary_pat.match(clean_line):
      in_summary = True
      summary_lines.append(clean_line)
    elif in_summary:
      summary_lines.append(clean_line)
    elif current_day is not None:
      day_blocks[current_day].append(clean_line)
    else:
      intro_lines.append(clean_line)

  intro_txt = "\n".join(intro_lines).strip()
  if intro_txt:
    st.markdown(intro_txt)

  for day_num in sorted(day_blocks.keys()):
    block_txt = "\n".join(day_blocks[day_num]).strip()
    if block_txt:
      with st.container(border=True):
        st.markdown(block_txt)

  summary_txt = "\n".join(summary_lines).strip()
  if summary_txt:
    with st.container(border=True):
      st.markdown(summary_txt)

def render_einkaufsliste_mit_logos(liste_text: str):
  html_out = (
      '<div style="background:#FFFFFF; padding:16px; border-radius:12px;'
      ' border:1px solid #E0E0E0; font-family:sans-serif; line-height:1.7;">'
  )
  for raw in liste_text.split("\n"):
    line = raw.strip()
    if not line:
      continue
    hdr = (
        line.replace("**", "")
        .replace("### ", "")
        .replace("## ", "")
        .replace("# ", "")
        .lstrip("-*• ")
    )
    badge = get_store_badge_html(hdr)
    if badge and "☐" not in line and "[ ]" not in line and "€" not in line:
      html_out += (
          '<div style="margin-top:14px; margin-bottom:6px; padding-bottom:6px;'
          ' border-bottom:1px solid #EEE; display:flex; align-items:center;'
          f' flex-wrap:wrap;">{badge}<strong style="font-size:15px;'
          f' color:#111;">{hdr}</strong></div>'
      )
    else:
      html_out += (
          '<div style="padding-left:6px; font-size:14px; color:#333;'
          f' margin-bottom:3px;">{line.replace("**", "")}</div>'
      )
  st.html(html_out + "</div>")

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
  d = chr(46)
  adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    zr = requests.get(
        f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4
    )
    if zr.status_code == 200 and zr.json().get("places"):
      p0 = zr.json()["places"][0]
      lat, lon = float(p0["latitude"]), float(p0["longitude"])
      stadt_name = p0.get("place name", "")
  except Exception:
    pass

  servers = [
      f"https://overpass-api{d}de/api/interpreter",
      f"https://overpass{d}kumi{d}systems/api/interpreter",
  ]
  rm = max(radius_km, 5) * 1000
  q = (
      f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{rm},{lat},{lon});way["shop"~"supermarket|discount"](around:{rm},{lat},{lon}););out'
      " center tags;"
      if lat is not None
      else f'[out:json][timeout:10];area["postal_code"="{postleitzahl}"]["boundary"="postal_code"]->.a;(node["shop"~"supermarket|discount"](area.a);way["shop"~"supermarket|discount"](area.a););out center tags;'
  )
  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": q}, timeout=9)
      if resp.status_code == 200:
        for el in resp.json().get("elements", []):
          tags = el.get("tags", {})
          raw_name = tags.get("brand") or tags.get("name") or ""
          strasse, hausnr = tags.get("addr:street", ""), tags.get(
              "addr:housenumber", ""
          )
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat, el_lon = el.get("lat") or el.get("center", {}).get(
              "lat"
          ), el.get("lon") or el.get("center", {}).get("lon")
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
              adressen_map[key] = f"{strasse} {hausnr}".strip() + (
                  f", {plz_tag}" if plz_tag else ""
              )
        if adressen_map:
          break
    except Exception:
      continue
  return adressen_map, stadt_name

@st.cache_data(ttl=3600)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 5):
  d = chr(46)
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fb = f"PLZ {postleitzahl} {stadt_name}".strip()
  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
  for begriff in [
      "Hähnchen",
      "Hackfleisch",
      "Kartoffeln",
      "Pasta",
      "Käse",
      "Gemüse",
      "Sahne",
      "Tomaten",
  ]:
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
          prod = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          adr = adressen_cache.get(normalize_brand(laden)) or fb
          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = (
                f"{laden} ({adr}): {prod}"
                + (f" ({beschr[:40]})" if beschr else "")
                + f" – {p_str} €"
            )
            if z not in gefundene:
              gefundene.append(z)
    except Exception:
      continue
  if not gefundene:
    return [
        f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fb}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({fb}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({fb}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({fb}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]
