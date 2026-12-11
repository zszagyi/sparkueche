import json
import math
import re
from google import genai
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
def verify_brand_via_photon(
    brand_label: str,
    brand_key: str,
    center_lat: float,
    center_lon: float,
    stadt_name: str,
    fallback_plz: str,
    radius_km: int,
) -> str:
  d = chr(46)
  headers = {"User-Agent": "SparKuechePRO_Verify/57.0 (zszagyi@gmail.com)"}
  best_km = radius_km + 1.0
  best_adr = ""
  try:
    r = requests.get(
        f"https://photon{d}komoot{d}io/api",
        params={
            "q": f"{brand_label} {stadt_name or fallback_plz}",
            "lat": center_lat,
            "lon": center_lon,
            "limit": 6,
            "lang": "de",
        },
        headers=headers,
        timeout=4,
    )
    if r.status_code == 200:
      for feat in r.json().get("features", []):
        props = feat.get("properties", {})
        osm_val = (props.get("osm_value") or "").lower()
        if osm_val in ("disused", "abandoned", "was", "demolished"):
          continue
        f_name = (props.get("name") or props.get("brand") or "").strip()
        if normalize_brand(f_name) != brand_key:
          continue
        coords = feat.get("geometry", {}).get("coordinates", [])
        if len(coords) < 2:
          continue
        f_lon, f_lat = float(coords[0]), float(coords[1])
        km = calc_km(center_lat, center_lon, f_lat, f_lon)
        if km <= radius_km and km < best_km:
          st_n = (props.get("street") or "").strip()
          hnr = (props.get("housenumber") or "").strip()
          pc = (props.get("postcode") or fallback_plz).strip()
          ct = (props.get("city") or props.get("town") or stadt_name).strip()
          if st_n:
            best_km = km
            best_adr = f"{st_n} {hnr}".strip() + f", {pc} {ct}".strip()
  except Exception:
    pass
  return best_adr
@st.cache_data(ttl=86400)
def get_strict_verified_stores_v57(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  stores_found, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
  headers = {"User-Agent": "SparKuechePRO_Live/57.0 (zszagyi@gmail.com)"}

  try:
    zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
    if zr.status_code == 200 and zr.json().get("places"):
      p0 = zr.json()["places"][0]
      lat, lon = float(p0["latitude"]), float(p0["longitude"])
      stadt_name = p0.get("place name", "")
  except Exception:
    pass

  if lat is not None:
    rm = int(radius_km * 1000)
    q = f'[out:json][timeout:8];(node["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon});way["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon}););out center tags;'
    closed_keys = ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")
    for op_url in [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]:
      try:
        resp = requests.post(op_url, data={"data": q}, headers=headers, timeout=6)
        if resp.status_code == 200:
          for el in resp.json().get("elements", []):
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
            if strasse and (key not in best_dist or km < best_dist[key]):
              best_dist[key] = km
              stores_found[key] = (disp_name, f"{strasse} {hausnr}".strip() + f", {pc} {ort}".strip())
          if stores_found:
            break
      except Exception:
        continue

  if not stores_found and lat is not None:
    try:
      client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
      live_models = []
      for m in client.models.list():
        n = m.name.replace("models/", "")
        if "flash" in n and not any(x in n for x in ["image", "audio", "tts", "embedding", "aqa", "2.0", "1.5"]):
          live_models.append(n)
      candidates = sorted(live_models, reverse=True)[:3] + ["gemini-2.5-flash"]

      prompt = (
          f"Liste alle aktuell geöffneten großen Lebensmittelsupermärkte und Discounter "
          f"(REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus, HIT) "
          f"im Umkreis von {radius_km} km um die deutsche PLZ {postleitzahl} ({stadt_name}) auf. "
          f'Antworte ausschließlich als JSON-Objekt: {{"Markenname": "Straße Hausnummer, PLZ Ort"}}'
      )
      for m_name in dict.fromkeys(candidates):
        try:
          resp = client.models.generate_content(model=m_name, contents=prompt)
          m = re.search(r"\{.*\}", (resp.text or ""), re.DOTALL)
          if m:
            for k, v in json.loads(m.group(0)).items():
              bk = normalize_brand(k)
              if bk in SUPERMARKET_KEYS:
                verified_live_adr = verify_brand_via_photon(k.strip(), bk, lat, lon, stadt_name, postleitzahl, radius_km)
                if verified_live_adr:
                  stores_found[bk] = (k.strip(), verified_live_adr)
          if stores_found:
            break
        except Exception:
          continue
    except Exception:
      pass

  return stores_found, stadt_name

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  real_stores, stadt_name = get_strict_verified_stores_v57(postleitzahl, radius_km)
  fb = f"{postleitzahl} {stadt_name}".strip()

  headers = {"User-Agent": "Mozilla/5.0", "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==", "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2="}
  api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
  for begriff in ["Hähnchen", "Hackfleisch", "Kartoffeln", "Pasta", "Käse", "Gemüse", "Sahne", "Tomaten"]:
    try:
      resp = requests.get(api_url, params={"as": "web", "limit": 8, "offset": 0, "q": begriff, "zipCode": postleitzahl}, headers=headers, timeout=3)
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

  if real_stores:
    vorhandene = {normalize_brand(x.split("(")[0]) for x in gefundene}
    for b_key, (lbl, adr) in real_stores.items():
      if b_key not in vorhandene:
        gefundene.append(f"{lbl} ({adr}): Aktuelle Wochenangebote vor Ort")

  return gefundene[:35] or [f"Supermärkte in {fb} (Umkreis {radius_km} km)"]

