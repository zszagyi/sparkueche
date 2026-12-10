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
def get_marktguru_branches(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  adressen_map, best_dist, stadt_name = {}, {}, ""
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
  try:
    br_url = f"https://api{d}marktguru{d}de/api/v1/branches"
    resp = requests.get(
        br_url,
        params={"as": "web", "zipCode": postleitzahl, "limit": 60, "offset": 0},
        headers=headers,
        timeout=5,
    )
    if resp.status_code == 200:
      data = resp.json()
      items = data.get("results") or data if isinstance(data, list) else []
      for b in items:
        adv = b.get("advertiser") or {}
        raw_name = adv.get("name") or b.get("name") or ""
        key = normalize_brand(raw_name)
        if not key:
          continue
        dist_m = b.get("distance")
        dist_km = (float(dist_m) / 1000.0) if dist_m is not None else 0.0
        if dist_m is not None and dist_km > radius_km:
          continue

        street = (b.get("street") or b.get("address") or "").strip()
        hnr = (b.get("houseNumber") or b.get("number") or "").strip()
        pc = str(b.get("zipCode") or b.get("postalCode") or postleitzahl).strip()
        city = (b.get("city") or stadt_name).strip()
        if not stadt_name and city:
          stadt_name = city

        if street:
          full_adr = f"{street} {hnr}".strip() + f", {pc} {city}".strip()
          if key not in best_dist or dist_km < best_dist[key]:
            best_dist[key] = dist_km
            adressen_map[key] = full_adr
  except Exception:
    pass

  return adressen_map, stadt_name

def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
  return get_marktguru_branches(postleitzahl, radius_km)

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  adressen_cache, stadt_name = get_marktguru_branches(postleitzahl, radius_km)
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
          params={"as": "web", "limit": 3, "offset": 0, "q": begriff, "zipCode": postleitzahl},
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
  if not gefundene:
    fallback_items = [
        ("lidl", "Lidl", "Hähnchenbrustfilet (500g) – 3,99 €"),
        ("aldi", "ALDI Nord", "Spaghetti / Pasta (500g) – 0,79 €"),
        ("rewe", "REWE", "Gemischtes Hackfleisch (500g) – 2,99 €"),
        ("netto", "Netto", "Speisekartoffeln (2,5 kg) – 1,99 €"),
        ("penny", "PENNY", "Passierte Tomaten (500g) – 0,69 €"),
    ]
    out = []
    for k, name, prod_txt in fallback_items:
      if not adressen_cache or k in adressen_cache:
        out.append(f"{name} ({adressen_cache.get(k, fb)}): {prod_txt}")
    return out or [f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €"]
  return gefundene[:15]
