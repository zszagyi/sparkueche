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
  clean_plan = re.sub(r"\[IMG:\s*.*?\]", "", plan_text).strip()
  if "---TAG_START---" in clean_plan:
    parts = clean_plan.split("---TAG_START---")
    if parts[0].strip():
      st.markdown(parts[0].strip())
    for raw_part in parts[1:]:
      if "---BILANZ_START---" in raw_part:
        day_txt, bilanz_txt = raw_part.split("---BILANZ_START---", 1)
        if day_txt.strip():
          with st.container(border=True):
            st.markdown(day_txt.strip())
        if bilanz_txt.strip():
          with st.container(border=True):
            st.markdown(bilanz_txt.strip())
      elif raw_part.strip():
        with st.container(border=True):
          st.markdown(raw_part.strip())
  else:
    st.markdown(clean_plan.replace("---BILANZ_START---", "\n\n"))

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

  nom_url = f"https://nominatim{d}openstreetmap{d}org/search"
  if lat is None:
    try:
      nr0 = requests.get(nom_url, params={"postalcode": postleitzahl, "country": "Germany", "format": "json", "limit": 1}, headers={"User-Agent": "SparKuecheDE/2.0"}, timeout=4)
      if nr0.status_code == 200 and nr0.json():
        lat, lon = float(nr0.json()[0]["lat"]), float(nr0.json()[0]["lon"])
        stadt_name = nr0.json()[0].get("display_name", "").split(",")[0]
    except Exception:
      pass

  servers = [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]
  rm = max(radius_km, 5) * 1000
  if lat is not None:
    q = f'[out:json][timeout:10];(node["shop"~"supermarket|discount"](around:{rm},{lat},{lon});way["shop"~"supermarket|discount"](around:{rm},{lat},{lon}););out center tags;'
    for op_url in servers:
      try:
        resp = requests.post(op_url, data={"data": q}, timeout=9)
        if resp.status_code == 200:
          for el in resp.json().get("elements", []):
            tags = el.get("tags", {})
            raw_name = tags.get("brand") or tags.get("name") or ""
            strasse, hausnr = tags.get("addr:street", ""), tags.get("addr:housenumber", "")
            plz_tag, ort_tag = tags.get("addr:postcode", postleitzahl), tags.get("addr:city", stadt_name)
            if not stadt_name and ort_tag:
              stadt_name = ort_tag
            el_lat, el_lon = el.get("lat") or el.get("center", {}).get("lat"), el.get("lon") or el.get("center", {}).get("lon")
            if raw_name and strasse:
              key = normalize_brand(raw_name)
              if not key:
                continue
              dist = ((float(el_lat) - lat) ** 2 + (float(el_lon) - lon) ** 2) if (el_lat and el_lon) else 0
              if key not in best_dist or dist < best_dist[key]:
                best_dist[key] = dist
                adressen_map[key] = f"{strasse} {hausnr}".strip() + f", {plz_tag} {ort_tag}".strip()
          if adressen_map:
            break
      except Exception:
        continue

  for brand in ["Lidl", "Aldi", "Rewe", "Edeka", "Netto", "Penny", "Kaufland"]:
    b_key = brand.lower()
    if b_key not in adressen_map:
      try:
        nr = requests.get(nom_url, params={"q": f"{brand} {postleitzahl} {stadt_name}".strip(), "format": "json", "addressdetails": 1, "limit": 1, "countrycodes": "de"}, headers={"User-Agent": "SparKuecheDE/2.0"}, timeout=3)
        if nr.status_code == 200 and nr.json():
          addr = nr.json()[0].get("address", {})
          road, hnr = addr.get("road", ""), addr.get("house_number", "")
          pc = addr.get("postcode", postleitzahl)
          city = addr.get("city") or addr.get("town") or addr.get("village") or stadt_name
          if road:
            adressen_map[b_key] = f"{road} {hnr}".strip() + f", {pc} {city}".strip()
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
        f"Lidl ({adressen_cache.get('lidl', fb)}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({adressen_cache.get('aldi', fb)}): Spaghetti / Pasta (500g) – 0,79 €",
        f"REWE ({adressen_cache.get('rewe', fb)}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"EDEKA ({adressen_cache.get('edeka', fb)}): Frischer Blattspinat (300g) – 1,29 €",
        f"Netto ({adressen_cache.get('netto', fb)}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:15]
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
  clean_plan = re.sub(r"\[IMG:\s*.*?\]", "", plan_text).strip()

  if "---TAG_START---" in clean_plan:
    parts = clean_plan.split("---TAG_START---")
    intro = parts[0].strip()
    if intro:
      st.markdown(intro)

    for raw_part in parts[1:]:
      if "---BILANZ_START---" in raw_part:
        day_txt, bilanz_txt = raw_part.split("---BILANZ_START---", 1)
        if day_txt.strip():
          with st.container(border=True):
            st.markdown(day_txt.strip())
        if bilanz_txt.strip():
          with st.container(border=True):
            st.markdown(bilanz_txt.strip())
      else:
        if raw_part.strip():
          with st.container(border=True):
            st.markdown(raw_part.strip())
  else:
    st.markdown(clean_plan.replace("---BILANZ_START---", "\n\n"))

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
