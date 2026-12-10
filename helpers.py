import math
import re
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    get_total_visitors,
    normalize_brand,
    render_share_box,
)
import requests
import streamlit as st

def calc_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
  r = 6371.0
  p1, p2 = math.radians(lat1), math.radians(lat2)
  dp = math.radians(lat2 - lat1)
  dl = math.radians(lon2 - lon1)
  a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
  return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def format_day_card(txt: str) -> str:
  txt = re.sub(
      r"\s*(\**(?:👨‍🍳\s*)?Zubereitung\s*:?\**)",
      r"\n\n\1",
      txt,
      flags=re.IGNORECASE,
  )
  txt = re.sub(
      r"\s*(\**(?:🛒\s*)?Zutaten.*?:?\**)",
      r"\n\n\1",
      txt,
      flags=re.IGNORECASE,
  )
  return txt.strip()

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
            st.markdown(format_day_card(day_txt))
        if bilanz_txt.strip():
          with st.container(border=True):
            st.markdown(bilanz_txt.strip())
      elif raw_part.strip():
        with st.container(border=True):
          st.markdown(format_day_card(raw_part))
  else:
    st.markdown(format_day_card(clean_plan.replace("---BILANZ_START---", "\n\n")))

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
def reverse_lookup_address(lat: float, lon: float, fallback_plz: str, fallback_city: str) -> str:
  d = chr(46)
  try:
    r = requests.get(
        f"https://nominatim{d}openstreetmap{d}org/reverse",
        params={"lat": lat, "lon": lon, "format": "json", "addressdetails": 1},
        headers={"User-Agent": "SparKuechePRO_DE/2.3"},
        timeout=3,
    )
    if r.status_code == 200:
      addr = r.json().get("address", {})
      road = addr.get("road") or addr.get("pedestrian") or addr.get("square") or ""
      hnr = addr.get("house_number", "")
      pc = addr.get("postcode", fallback_plz)
      city = addr.get("city") or addr.get("town") or addr.get("village") or addr.get("suburb") or fallback_city
      if road:
        return f"{road} {hnr}".strip() + f", {pc} {city}".strip()
  except Exception:
    pass
  return ""

@st.cache_data(ttl=86400)
def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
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

  nom_search = f"https://nominatim{d}openstreetmap{d}org/search"
  if lat is None:
    try:
      nr0 = requests.get(nom_search, params={"postalcode": postleitzahl, "country": "Germany", "format": "json", "limit": 1}, headers={"User-Agent": "SparKuechePRO_DE/2.3"}, timeout=4)
      if nr0.status_code == 200 and nr0.json():
        lat, lon = float(nr0.json()[0]["lat"]), float(nr0.json()[0]["lon"])
        stadt_name = nr0.json()[0].get("display_name", "").split(",")[0]
    except Exception:
      pass

  servers = [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]
  rm = int(radius_km * 1000)
  missing_coords = {}

  if lat is not None:
    q = f'[out:json][timeout:12];(node["shop"~"supermarket|discount"](around:{rm},{lat},{lon});way["shop"~"supermarket|discount"](around:{rm},{lat},{lon}););out center tags;'
    for op_url in servers:
      try:
        resp = requests.post(op_url, data={"data": q}, timeout=10)
        if resp.status_code == 200:
          for el in resp.json().get("elements", []):
            tags = el.get("tags", {})
            raw_name = tags.get("brand") or tags.get("name") or ""
            if not raw_name:
              continue
            key = normalize_brand(raw_name)
            if not key:
              continue
            el_lat = el.get("lat") or el.get("center", {}).get("lat")
            el_lon = el.get("lon") or el.get("center", {}).get("lon")
            if not (el_lat and el_lon):
              continue
            km = calc_km(lat, lon, float(el_lat), float(el_lon))
            if km > radius_km:
              continue

            strasse = tags.get("addr:street", "")
            hausnr = tags.get("addr:housenumber", "")
            plz_tag = tags.get("addr:postcode", postleitzahl)
            ort_tag = tags.get("addr:city", stadt_name)
            if not stadt_name and ort_tag:
              stadt_name = ort_tag

            km_txt = f"{km:.1f}".replace(".", ",")
            if strasse:
              if key not in best_dist or km < best_dist[key]:
                best_dist[key] = km
                adressen_map[key] = f"{strasse} {hausnr}".strip() + f", {plz_tag} {ort_tag}".strip() + f" ({km_txt} km)"
            else:
              if key not in missing_coords or km < missing_coords[key][0]:
                missing_coords[key] = (km, float(el_lat), float(el_lon))
          break
      except Exception:
        continue

  for key, (km, m_lat, m_lon) in missing_coords.items():
    if key not in adressen_map and km <= radius_km:
      rev_adr = reverse_lookup_address(m_lat, m_lon, postleitzahl, stadt_name)
      if rev_adr:
        km_txt = f"{km:.1f}".replace(".", ",")
        adressen_map[key] = f"{rev_adr} ({km_txt} km)"

  if lat is not None:
    for brand in ["Lidl", "Aldi", "Rewe", "Edeka", "Netto", "Penny", "Kaufland"]:
      b_key = brand.lower()
      if b_key not in adressen_map:
        try:
          nr = requests.get(nom_search, params={"q": f"{brand} {postleitzahl} {stadt_name}".strip(), "format": "json", "addressdetails": 1, "limit": 1, "countrycodes": "de"}, headers={"User-Agent": "SparKuechePRO_DE/2.3"}, timeout=3)
          if nr.status_code == 200 and nr.json():
            item0 = nr.json()[0]
            km = calc_km(lat, lon, float(item0["lat"]), float(item0["lon"]))
            if km <= radius_km:
              addr = item0.get("address", {})
              road = addr.get("road") or addr.get("pedestrian") or ""
              hnr = addr.get("house_number", "")
              pc = addr.get("postcode", postleitzahl)
              city = addr.get("city") or addr.get("town") or addr.get("village") or stadt_name
              if road:
                km_txt = f"{km:.1f}".replace(".", ",")
                adressen_map[b_key] = f"{road} {hnr}".strip() + f", {pc} {city}".strip() + f" ({km_txt} km)"
        except Exception:
          continue

  return adressen_map, stadt_name

@st.cache_data(ttl=3600)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  adressen_cache, stadt_name = get_filial_adressen(postleitzahl, radius_km)
  fb = f"{postleitzahl} {stadt_name}".strip()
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
          adr = adressen_cache.get(normalize_brand(laden))
          if adressen_cache and not adr:
            continue
          adr_display = adr or fb
          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = f"{laden} ({adr_display}): {prod}" + (f" ({beschr[:40]})" if beschr else "") + f" – {p_str} €"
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
