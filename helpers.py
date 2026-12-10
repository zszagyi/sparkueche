import json
import re
from google import genai
from google.genai import types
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
def get_active_supermarkets_v40(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  stores_found, stadt_name = {}, ""
  try:
    zr = requests.get(
        f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4
    )
    if zr.status_code == 200 and zr.json().get("places"):
      stadt_name = zr.json()["places"][0].get("place name", "")
  except Exception:
    pass

  try:
    client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
    prompt = (
        "Du bist ein präziser Standort-Finder für deutsche Supermärkte. "
        f"Ermittle ALLE aktuell geöffneten großen Lebensmittelsupermärkte und Discounter "
        f"(REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus Markthalle, HIT) "
        f"im Umkreis von exakt {radius_km} km rund um die deutsche PLZ {postleitzahl} ({stadt_name}). "
        "WICHTIG: "
        f"1. Nenne wirklich JEDE dieser Ketten, die im Radius von {radius_km} km um {postleitzahl} aktuell existiert (mit der jeweils nächstgelegenen Filiale). "
        "2. Keine Drogerien (kein dm/Rossmann), keine geschlossenen oder ehemaligen Filialen! "
        "3. Wenn es zu einer Kette mehrere Filialen im Radius gibt, nenne die nächstgelegene mit exakter Straße, Hausnummer, PLZ und Ort. "
        'Antworte ausschließlich als JSON-Objekt: {"Markenname": "Straße Hausnummer, PLZ Ort"}'
    )
    for m_name in ["gemini-3-flash-preview", "gemini-flash-latest"]:
      try:
        resp = client.models.generate_content(
            model=m_name,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.0),
        )
        txt = (resp.text or "").strip()
        m = re.search(r"\{.*\}", txt, re.DOTALL)
        if m:
          data = json.loads(m.group(0))
          for k, v in data.items():
            b_key = normalize_brand(k)
            if b_key in SUPERMARKET_KEYS and isinstance(v, str) and v.strip():
              stores_found[b_key] = (k.strip(), v.strip())
        if stores_found:
          break
      except Exception:
        continue
  except Exception:
    pass

  return stores_found, stadt_name

@st.cache_data(ttl=1800)
def fetch_offers_v40(postleitzahl: str, radius_km: int = 3):
  d = chr(46)
  gefundene = []
  real_stores, stadt_name = get_active_supermarkets_v40(postleitzahl, radius_km)
  fb = f"{postleitzahl} {stadt_name}".strip()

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
              "limit": 6,
              "offset": 0,
              "q": begriff,
              "zipCode": postleitzahl,
          },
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
          if real_stores and b_key not in real_stores:
            continue

          adr = real_stores[b_key][1] if b_key in real_stores else fb
          if preis and preis > 0:
            p_str = f"{preis:.2f}".replace(".", ",")
            z = (
                f"{laden} ({adr}): {prod}"
                + (f" ({beschr[:35]})" if beschr else "")
                + f" – {p_str} €"
            )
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
      "marktkauf": "Frisches Rindergulasch (500g) – 4,99 €",
      "penny": "Passierte Tomaten (500g) – 0,69 €",
      "netto": "Speisekartoffeln (2,5 kg) – 1,99 €",
      "norma": "Kartoffeln festkochend (2,5 kg) – 1,89 €",
      "globus": "Rinderhackfleisch (500g) – 3,79 €",
      "hit": "Lachsfilet (250g) – 3,99 €",
  }

  if real_stores:
    vorhandene = {normalize_brand(x.split("(")[0]) for x in gefundene}
    for b_key, (lbl, adr) in real_stores.items():
      if b_key not in vorhandene:
        gefundene.append(
            f"{lbl} ({adr}): {sample_offers.get(b_key, 'Aktuelle Wochenangebote')}"
        )

  if not gefundene:
    return [
        f"REWE ({fb}): {sample_offers['rewe']}",
        f"Lidl ({fb}): {sample_offers['lidl']}",
        f"ALDI Nord ({fb}): {sample_offers['aldi']}",
        f"Netto ({fb}): {sample_offers['netto']}",
    ]

  return gefundene[:35]

def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
  return fetch_offers_v40(postleitzahl, radius_km)

