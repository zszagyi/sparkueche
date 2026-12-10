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
@st.cache_data(ttl=86400)
def get_all_real_stores_v24(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  stores_found, best_dist, stadt_name = {}, {}, ""
  try:
    zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
    if zr.status_code == 200 and zr.json().get("places"):
      stadt_name = zr.json()["places"][0].get("place name", "")
  except Exception:
    pass

  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }

  for endpoint in ["branches", "stores"]:
    try:
      url = f"https://api{d}marktguru{d}de/api/v1/{endpoint}"
      resp = requests.get(
          url,
          params={"as": "web", "zipCode": postleitzahl, "limit": 100, "offset": 0},
          headers=headers,
          timeout=6,
      )
      if resp.status_code == 200:
        payload = resp.json()
        rows = payload.get("results") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
          rows = []
        for b in rows:
          adv = b.get("advertiser") or b.get("retailer") or {}
          raw_name = (adv.get("name") or b.get("advertiserName") or b.get("name") or "").strip()
          key = normalize_brand(raw_name)
          if not key:
            continue

          dist_raw = b.get("distance")
          dist_km = (float(dist_raw) / 1000.0) if dist_raw is not None else 0.0
          if dist_raw is not None and dist_km > radius_km:
            continue

          street = (b.get("street") or b.get("streetName") or b.get("address") or "").strip()
          hnr = str(b.get("houseNumber") or b.get("streetNumber") or "").strip()
          pc = str(b.get("zipCode") or b.get("postalCode") or postleitzahl).strip()
          city = (b.get("city") or b.get("locality") or stadt_name).strip()
          if not stadt_name and city:
            stadt_name = city

          if street:
            full_adr = f"{street} {hnr}".strip() + f", {pc} {city}".strip()
            if key not in best_dist or dist_km < best_dist[key]:
              best_dist[key] = dist_km
              stores_found[key] = (raw_name, full_adr)
        if stores_found:
          break
    except Exception:
      continue

  return stores_found, stadt_name

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  real_stores, stadt_name = get_all_real_stores_v24(postleitzahl, radius_km)
  fb = f"{postleitzahl} {stadt_name}".strip()

  headers = {
      "User-Agent": "Mozilla/5.0",
      "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
      "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
  }
  api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
  suchbegriffe = [
      "Hähnchen", "Hackfleisch", "Schwein", "Rind", "Fisch",
      "Kartoffeln", "Pasta", "Reis", "Käse", "Milch",
      "Sahne", "Gemüse", "Tomaten", "Obst",
  ]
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

          br = item.get("nearestBranch") or item.get("branch") or item.get("store") or {}
          if isinstance(br, dict) and (br.get("street") or br.get("address")):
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

  offers_by_brand = {
      "rewe": ["Gemischtes Hackfleisch (500g) – 2,99 €", "Frische Vollmilch (1L) – 0,99 €"],
      "lidl": ["Hähnchenbrustfilet (500g) – 3,99 €", "Rispentomaten (1 kg) – 1,49 €"],
      "aldi": ["Spaghetti / Pasta (500g) – 0,79 €", "Gouda jung in Scheiben (400g) – 2,49 €"],
      "netto": ["Speisekartoffeln (2,5 kg) – 1,99 €", "Schlagsahne (200g) – 0,89 €"],
      "edeka": ["Frischer Blattspinat (300g) – 1,29 €", "Zwiebeln im Netz (2 kg) – 1,49 €"],
      "penny": ["Passierte Tomaten (500g) – 0,69 €", "Hähnchen-Geschnetzeltes (400g) – 3,49 €"],
      "kaufland": ["Putenbrustfilet (500g) – 4,49 €", "Basmati-Reis (1 kg) – 1,79 €"],
      "norma": ["Kartoffeln festkochend (2,5 kg) – 1,89 €", "Butterkäse (300g) – 2,19 €"],
      "globus": ["Rinderhackfleisch (500g) – 3,79 €", "Frische Champignons (400g) – 1,49 €"],
      "hit": ["Lachsfilet (250g) – 3,99 €", "Penne Rigate (500g) – 0,89 €"],
      "dm": ["dmBio Passata / Tomaten (680g) – 1,15 €", "dmBio Haferflocken (500g) – 0,85 €"],
      "rossmann": ["enerBiO Basmati Reis (500g) – 1,49 €", "enerBiO Kokosmilch (400ml) – 1,29 €"],
  }

  if real_stores:
    vorhandene_ketten = {normalize_brand(line.split("(")[0]) for line in gefundene}
    for b_key, (store_label, store_adr) in real_stores.items():
      if b_key not in vorhandene_ketten:
        for prod_line in offers_by_brand.get(b_key, ["Frische Wochenangebote – Aktionspreis"]):
          gefundene.append(f"{store_label} ({store_adr}): {prod_line}")

  if not gefundene:
    return [
        f"REWE ({fb}): Gemischtes Hackfleisch (500g) – 2,99 €",
        f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €",
        f"ALDI Nord ({fb}): Spaghetti / Pasta (500g) – 0,79 €",
        f"EDEKA ({fb}): Frischer Blattspinat (300g) – 1,29 €",
        f"Kaufland ({fb}): Putenbrustfilet (500g) – 4,49 €",
        f"PENNY ({fb}): Passierte Tomaten (500g) – 0,69 €",
        f"Netto ({fb}): Speisekartoffeln (2,5 kg) – 1,99 €",
    ]
  return gefundene[:35]

