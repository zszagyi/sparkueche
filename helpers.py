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
def coord_to_street_address(lat: float, lon: float, fallback_plz: str, fallback_city: str) -> str:
  d = chr(46)
  headers = {"User-Agent": "SparKuechePRO_Addr/16.0 (zszagyi@gmail.com)"}
  try:
    q_addr = f'[out:json][timeout:6];(node["addr:street"](around:80,{lat},{lon});way["addr:street"](around:80,{lat},{lon}););out tags 1;'
    r0 = requests.post(f"https://overpass-api{d}de/api/interpreter", data={"data": q_addr}, headers=headers, timeout=5)
    if r0.status_code == 200 and r0.json().get("elements"):
      t = r0.json()["elements"][0].get("tags", {})
      st_n = t.get("addr:street", "").strip()
      hnr = t.get("addr:housenumber", "").strip()
      pc = t.get("addr:postcode", fallback_plz).strip()
      ct = t.get("addr:city", fallback_city).strip()
      if st_n:
        return f"{st_n} {hnr}".strip() + f", {pc} {ct}".strip()
  except Exception:
    pass

  try:
    r = requests.get(
        f"https://photon{d}komoot{d}io/reverse",
        params={"lat": lat, "lon": lon, "lang": "de"},
        headers=headers,
        timeout=4,
    )
    if r.status_code == 200 and r.json().get("features"):
      p = r.json()["features"][0].get("properties", {})
      st_name = (p.get("street") or "").strip()
      hnr = (p.get("housenumber") or "").strip()
      pc = (p.get("postcode") or fallback_plz).strip()
      city = (p.get("city") or p.get("town") or p.get("village") or fallback_city).strip()
      if st_name:
        return f"{st_name} {hnr}".strip() + f", {pc} {city}".strip()
  except Exception:
    pass
  return ""

@st.cache_data(ttl=86400)
def get_verified_osm_stores_v16(postleitzahl: str, radius_km: int = 3):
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

  if lat is None:
    return adressen_map, stadt_name

  rm = int(radius_km * 1000)
  q = (
      f'[out:json][timeout:12];'
      f'(node["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon});'
      f'way["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon}););'
      f'out center tags;'
  )
  headers = {"User-Agent": "SparKuechePRO_Verified/16.0 (zszagyi@gmail.com)"}
  servers = [
      f"https://overpass-api{d}de/api/interpreter",
      f"https://overpass{d}kumi{d}systems/api/interpreter",
      f"https://overpass{d}private{d}coffee/api/interpreter",
  ]
  coords_to_resolve = {}

  for op_url in servers:
    try:
      resp = requests.post(op_url, data={"data": q}, headers=headers, timeout=10)
      if resp.status_code == 200:
        elements = resp.json().get("elements", [])
        for el in elements:
          tags = el.get("tags", {})
          if tags.get("disused:shop") or tags.get("abandoned:shop") or tags.get("was:shop"):
            continue
          raw_name = tags.get("brand") or tags.get("operator") or tags.get("name") or ""
          if not raw_name:
            continue
          key = normalize_brand(raw_name)
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
          if not (key and el_lat and el_lon):
            continue
          km = calc_km(lat, lon, float(el_lat), float(el_lon))
          if km > radius_km:
            continue

          strasse = tags.get("addr:street", "").strip()
          hausnr = tags.get("addr:housenumber", "").strip()
          pc = tags.get("addr:postcode", "").strip()
          ort = tags.get("addr:city", stadt_name).strip()

          if radius_km <= 3 and pc and pc != postleitzahl:
            continue

          if not stadt_name and ort:
            stadt_name = ort

          if strasse and hausnr and pc:
            if key not in best_dist or km < best_dist[key]:
              best_dist[key] = km
              adressen_map[key] = f"{strasse} {hausnr}, {pc} {ort}"
          else:
            if key not in coords_to_resolve or km < coords_to_resolve[key][0]:
              coords_to_resolve[key] = (km, float(el_lat), float(el_lon), pc, ort, strasse)
        if elements:
          break
    except Exception:
      continue

  for key, (km, m_lat, m_lon, pc, ort, part_street) in coords_to_resolve.items():
    if key not in adressen_map:
      full_adr = coord_to_street_address(m_lat, m_lon, pc or postleitzahl, ort or stadt_name)
      if full_adr:
        if radius_km <= 3 and f", {postleitzahl} " not in full_adr:
          continue
        adressen_map[key] = full_adr
      elif part_street and (pc == postleitzahl or radius_km > 3):
        adressen_map[key] = f"{part_street}, {pc or postleitzahl} {ort}"

  return adressen_map, stadt_name

def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
  return get_verified_osm_stores_v16(postleitzahl, radius_km)

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  adressen_cache, stadt_name = get_verified_osm_stores_v16(postleitzahl, radius_km)
  fb = f"{postleitzahl} {stadt_name}".strip()
  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
  for begriff in ["Hähnchen", "Hackfleisch", "Kartoffeln", "Pasta", "Käse", "Gemüse", "Sahne", "Tomaten"]:
    try:
      resp = requests.get(
          api_url,
          params={"as": "web", "limit": 5, "offset": 0, "q": begriff, "zipCode": postleitzahl},
          headers=headers,
          timeout=4,
      )
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "Supermarkt")
          prod = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          b_key = normalize_brand(laden)
          if adressen_cache and b_key not in adressen_cache:
            continue
          adr = adressen_cache.get(b_key) or fb
          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
            if z not in gefundene:
              gefundene.append(z)
    except Exception:
      continue

  if adressen_cache:
    vorh = {normalize_brand(x.split("(")[0]) for x in gefundene}
    for k, adr in adressen_cache.items():
      if k not in vorh:
        gefundene.append(f"{k.upper()} ({adr}): Aktuelle Wochenangebote vor Ort")

  return gefundene[:35] or [f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €"]

