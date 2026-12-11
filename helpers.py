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

SUPERMARKET_KEYS = {
    "rewe",
    "lidl",
    "aldi",
    "kaufland",
    "edeka",
    "marktkauf",
    "penny",
    "netto",
    "norma",
    "globus",
    "hit",
}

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
    st.markdown(
        format_day_card(clean_plan.replace("---BILANZ_START---", "\n\n"))
    )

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
def get_strict_verified_stores_v51(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  stores_found, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  headers = {"User-Agent": "SparKuechePRO_Live/51.0 (zszagyi@gmail.com)"}

  try:
    zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
    if zr.status_code == 200 and zr.json().get("places"):
      p0 = zr.json()["places"][0]
      lat, lon = float(p0["latitude"]), float(p0["longitude"])
      stadt_name = p0.get("place name", "")
  except Exception:
    pass

  if lat is None:
    try:
      pr0 = requests.get(
          f"https://photon{d}komoot{d}io/api",
          params={"q": f"{postleitzahl} Deutschland", "limit": 1, "lang": "de"},
          headers=headers,
          timeout=4,
      )
      if pr0.status_code == 200 and pr0.json().get("features"):
        f0 = pr0.json()["features"][0]
        lon, lat = float(f0["geometry"]["coordinates"][0]), float(f0["geometry"]["coordinates"][1])
        stadt_name = f0.get("properties", {}).get("city", "")
    except Exception:
      pass

  if lat is None:
    return stores_found, stadt_name

  rm = int(radius_km * 1000)
  q = (
      f'[out:json][timeout:12];'
      f'(node["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon});'
      f'way["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon}););'
      f'out center tags;'
  )
  closed_keys = ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")
  need_reverse = {}

  for op_url in [
      f"https://overpass-api{d}de/api/interpreter",
      f"https://overpass{d}kumi{d}systems/api/interpreter",
      f"https://overpass{d}private{d}coffee/api/interpreter",
  ]:
    try:
      resp = requests.post(op_url, data={"data": q}, headers=headers, timeout=9)
      if resp.status_code == 200:
        elements = resp.json().get("elements", [])
        for el in elements:
          tags = el.get("tags", {})
          if any(tags.get(ck) for ck in closed_keys) or tags.get("opening_hours") == "off":
            continue
          raw_name = (tags.get("brand") or tags.get("operator") or tags.get("name") or "").strip()
          key = normalize_brand(raw_name)
          if key not in SUPERMARKET_KEYS:
            key = normalize_brand(tags.get("name", ""))
          if key not in SUPERMARKET_KEYS:
            continue
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
          if not (el_lat and el_lon):
            continue
          km = calc_km(lat, lon, float(el_lat), float(el_lon))
          if km > radius_km:
            continue

          strasse = tags.get("addr:street", "").strip()
          hausnr = tags.get("addr:housenumber", "").strip()
          pc = tags.get("addr:postcode", postleitzahl).strip()
          ort = tags.get("addr:city", stadt_name).strip()
          if not stadt_name and ort:
            stadt_name = ort

          disp_name = (tags.get("brand") or tags.get("name") or raw_name).strip()
          if strasse and hausnr:
            if key not in best_dist or km < best_dist[key]:
              best_dist[key] = km
              stores_found[key] = (disp_name, f"{strasse} {hausnr}, {pc} {ort}")
          elif key not in need_reverse or km < need_reverse[key][0]:
            need_reverse[key] = (km, disp_name, float(el_lat), float(el_lon), pc, ort, strasse)
        if elements:
          break
    except Exception:
      continue

  for key, (km, r_name, m_lat, m_lon, pc, ort, part_st) in need_reverse.items():
    if key not in stores_found:
      try:
        r = requests.get(
            f"https://photon{d}komoot{d}io/reverse",
            params={"lat": m_lat, "lon": m_lon, "lang": "de"},
            headers=headers,
            timeout=3,
        )
        if r.status_code == 200 and r.json().get("features"):
          p = r.json()["features"][0].get("properties", {})
          st_n = (p.get("street") or part_st).strip()
          hnr = (p.get("housenumber") or "").strip()
          p_c = (p.get("postcode") or pc).strip()
          c_t = (p.get("city") or p.get("town") or ort).strip()
          if st_n:
            stores_found[key] = (r_name, f"{st_n} {hnr}".strip() + f", {p_c} {c_t}".strip())
            continue
      except Exception:
        pass
      if part_st:
        stores_found[key] = (r_name, f"{part_st}, {pc} {ort}".strip())
      else:
        stores_found[key] = (r_name, f"{pc} {ort}".strip())

  return stores_found, stadt_name

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  real_stores, stadt_name = get_strict_verified_stores_v51(postleitzahl, radius_km)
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
          params={"as": "web", "limit": 8, "offset": 0, "q": begriff, "zipCode": postleitzahl},
          headers=headers,
          timeout=3,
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
          if real_stores and b_key not in real_stores:
            continue

          verified_adr = real_stores[b_key][1] if b_key in real_stores else fb

          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = f"{laden} ({verified_adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
            if z not in gefundene:
              gefundene.append(z)
    except Exception:
      continue

  if not gefundene and real_stores:
    for b_key, (lbl, adr) in real_stores.items():
      gefundene.append(f"{lbl} ({adr}): Aktuelle Wochenangebote vor Ort")

  return gefundene[:35]

