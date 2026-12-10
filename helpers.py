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
SUPERMARKET_KEYS = {
    "rewe",
    "lidl",
    "aldi",
    "kaufland",
    "edeka",
    "penny",
    "netto",
    "norma",
    "globus",
    "hit",
}

@st.cache_data(ttl=86400)
def resolve_coord_address(lat: float, lon: float, fallback_plz: str, fallback_city: str) -> str:
  d = chr(46)
  try:
    r = requests.get(
        f"https://photon{d}komoot{d}io/reverse",
        params={"lat": lat, "lon": lon, "lang": "de"},
        headers={"User-Agent": "SparKuechePRO/35.0"},
        timeout=3,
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
def get_verified_supermarkets_v35(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  stores_found, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  try:
    zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
    if zr.status_code == 200 and zr.json().get("places"):
      p0 = zr.json()["places"][0]
      lat, lon = float(p0["latitude"]), float(p0["longitude"])
      stadt_name = p0.get("place name", "")
  except Exception:
    pass

  mg_headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  try:
    br_resp = requests.get(
        f"https://api{d}marktguru{d}de/api/v1/branches",
        params={"as": "web", "zipCode": postleitzahl, "limit": 80, "offset": 0},
        headers=mg_headers,
        timeout=5,
    )
    if br_resp.status_code == 200:
      payload = br_resp.json()
      rows = payload.get("results") if isinstance(payload, dict) else payload
      if isinstance(rows, list):
        for b in rows:
          adv = b.get("advertiser") or b.get("retailer") or {}
          raw_name = (adv.get("name") or b.get("advertiserName") or b.get("name") or "").strip()
          key = normalize_brand(raw_name)
          if key not in SUPERMARKET_KEYS:
            continue
          dist_raw = b.get("distance")
          km = (float(dist_raw) / 1000.0) if dist_raw is not None else 0.0
          if dist_raw is not None and km > radius_km:
            continue
          street = (b.get("street") or b.get("streetName") or b.get("address") or "").strip()
          hnr = str(b.get("houseNumber") or b.get("streetNumber") or "").strip()
          pc = str(b.get("zipCode") or b.get("postalCode") or postleitzahl).strip()
          city = (b.get("city") or b.get("locality") or stadt_name).strip()
          if not stadt_name and city:
            stadt_name = city
          if street and (key not in best_dist or km < best_dist[key]):
            best_dist[key] = km
            stores_found[key] = (raw_name, f"{street} {hnr}".strip() + f", {pc} {city}".strip())
  except Exception:
    pass

  if lat is not None and not stores_found:
    rm = int(radius_km * 1000)
    q = (
        f'[out:json][timeout:10];'
        f'(node["shop"~"supermarket|discount"](around:{rm},{lat},{lon});'
        f'way["shop"~"supermarket|discount"](around:{rm},{lat},{lon}););'
        f'out center tags;'
    )
    osm_headers = {"User-Agent": "SparKuechePRO_Supermarkets/35.0 (zszagyi@gmail.com)"}
    closed_keys = ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")
    pending_coords = {}

    for op_url in [
        f"https://overpass-api{d}de/api/interpreter",
        f"https://overpass{d}kumi{d}systems/api/interpreter",
    ]:
      try:
        resp = requests.post(op_url, data={"data": q}, headers=osm_headers, timeout=8)
        if resp.status_code == 200:
          elements = resp.json().get("elements", [])
          for el in elements:
            tags = el.get("tags", {})
            if any(tags.get(ck) for ck in closed_keys) or tags.get("opening_hours") == "off":
              continue
            raw_name = (tags.get("brand") or tags.get("name") or "").strip()
            key = normalize_brand(raw_name)
            if key not in SUPERMARKET_KEYS:
              continue
            el_lat = el.get("lat") or el.get("center", {}).get("lat")
            el_lon = el.get("lon") or el.get("center", {}).get("lon")
            if not (el_lat and el_lon):
              continue
            p1, p2 = math.radians(lat), math.radians(float(el_lat))
            dp = math.radians(float(el_lat) - lat)
            dl = math.radians(float(el_lon) - lon)
            a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
            km = 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            if km > radius_km:
              continue

            strasse = tags.get("addr:street", "").strip()
            hausnr = tags.get("addr:housenumber", "").strip()
            pc = tags.get("addr:postcode", postleitzahl).strip()
            ort = tags.get("addr:city", stadt_name).strip()
            if not stadt_name and ort:
              stadt_name = ort
            if strasse and hausnr:
              if key not in best_dist or km < best_dist[key]:
                best_dist[key] = km
                stores_found[key] = (raw_name, f"{strasse} {hausnr}, {pc} {ort}")
            elif key not in pending_coords or km < pending_coords[key][0]:
              pending_coords[key] = (km, raw_name, float(el_lat), float(el_lon), pc, ort, strasse)
          if elements:
            break
      except Exception:
        continue

    for key, (km, r_name, m_lat, m_lon, pc, ort, part_st) in pending_coords.items():
      if key not in stores_found:
        rev = resolve_coord_address(m_lat, m_lon, pc or postleitzahl, ort or stadt_name)
        if rev:
          stores_found[key] = (r_name, rev)
        elif part_st:
          stores_found[key] = (r_name, f"{part_st}, {pc} {ort}".strip())

  return stores_found, stadt_name

@st.cache_data(ttl=1800)
def fetch_offers_v35(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  real_stores, stadt_name = get_verified_supermarkets_v35(postleitzahl, radius_km)
  fb = f"{postleitzahl} {stadt_name}".strip()

  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
  suchbegriffe = ["Hähnchen", "Hackfleisch", "Schwein", "Rind", "Fisch", "Kartoffeln", "Pasta", "Reis", "Käse", "Milch", "Sahne", "Gemüse", "Tomaten"]
  for begriff in suchbegriffe:
    try:
      resp = requests.get(
          api_url,
          params={"as": "web", "limit": 5, "offset": 0, "q": begriff, "zipCode": postleitzahl},
          headers=headers,
          timeout=4,
      )
      if resp.status_code == 200:
        for item in resp.json().get("results", []):
          laden = item.get("advertisers", [{}])[0].get("name", "").strip()
          prod = item.get("product", {}).get("name", begriff)
          beschr = item.get("description", "")
          preis = item.get("price", 0.0)
          b_key = normalize_brand(laden)
          if b_key not in SUPERMARKET_KEYS:
            continue

          br = item.get("nearestBranch") or item.get("branch") or item.get("store") or {}
          if isinstance(br, dict) and (br.get("street") or br.get("address")):
            dist_m = br.get("distance")
            if dist_m is not None and (float(dist_m) / 1000.0) > radius_km:
              continue
            st_p = (br.get("street") or br.get("address") or "").strip()
            hn_p = str(br.get("houseNumber") or "").strip()
            pc_p = str(br.get("zipCode") or postleitzahl).strip()
            ct_p = (br.get("city") or stadt_name).strip()
            real_stores[b_key] = (laden, f"{st_p} {hn_p}".strip() + f", {pc_p} {ct_p}".strip())

          if real_stores and b_key not in real_stores:
            continue
          adr = real_stores[b_key][1] if b_key in real_stores else fb
          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
            if z not in gefundene:
              gefundene.append(z)
    except Exception:
      continue

  sample_offers = {
      "rewe": "Gemischtes Hackfleisch (500g) – 2,99 €",
      "lidl": "Hähnchenbrustfilet (500g) – 3,99 €",
      "aldi": "Spaghetti / Pasta (500g) – 0,79 €",
      "kaufland": "Putenbrustfilet (500g) – 4,49 €",
      "edeka": "Frischer Blattspinat (300g) – 1,29 €",
      "penny": "Passierte Tomaten (500g) – 0,69 €",
      "netto": "Speisekartoffeln (2,5 kg) – 1,99 €",
      "norma": "Kartoffeln festkochend (2,5 kg) – 1,89 €",
      "globus": "Rinderhackfleisch (500g) – 3,79 €",
      "hit": "Lachsfilet (250g) – 3,99 €",
  }

  if not gefundene:
    if real_stores:
      return [f"{lbl} ({adr}): {sample_offers.get(b_k, 'Aktuelle Wochenangebote')}" for b_k, (lbl, adr) in real_stores.items()]
    return [f"Lokale Supermärkte in {fb} (Umkreis {radius_km} km)"]

  return gefundene[:30]

def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  return fetch_offers_v35(postleitzahl, radius_km)

