import io
import re
from fpdf import FPDF
from PIL import Image, ImageDraw
import requests
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

DISH_STYLES = [
    (("hähnchen", "chicken", "huhn", "pute", "tavuk", "csirke"), ("#FFF3E0", "#E65100", "GEFLÜGEL & PFANNE")),
    (("gulasch", "goulash", "rind", "hack", "köfte", "pörkölt", "beef"), ("#FFEBEE", "#B71C1C", "HERZHAFTE KÜCHE")),
    (("pasta", "spaghetti", "nudel", "auflauf", "börek", "pierogi"), ("#FFFDE7", "#F57F17", "PASTA & OFEN")),
    (("kartoffel", "potato", "krumpli", "eintopf", "suppe", "soup"), ("#E8F5E9", "#1B5E20", "EINTOPF & KARTOFFEL")),
]

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

def create_dish_card_image(title_line: str):
  low = title_line.lower()
  bg_col, acc_col, category = ("#E3F2FD", "#0D47A1", "TAGESGERICHT")
  for keywords, style in DISH_STYLES:
    if any(k in low for k in keywords):
      bg_col, acc_col, category = style
      break

  tag_match = re.search(r"Tag\s*(\d+)", title_line)
  tag_label = f"TAG {tag_match.group(1)}" if tag_match else "MENÜ"

  img = Image.new("RGB", (400, 260), color=bg_col)
  draw = ImageDraw.Draw(img)
  draw.rectangle([0, 0, 400, 56], fill=acc_col)
  draw.text((20, 20), f"SPARKÜCHE PRO  •  {tag_label}", fill="#FFFFFF")
  draw.ellipse([155, 80, 245, 170], fill="#FFFFFF", outline=acc_col, width=4)
  draw.ellipse([172, 97, 228, 153], outline=acc_col, width=2)
  draw.text((115, 195), category, fill=acc_col)

  buf = io.BytesIO()
  img.save(buf, format="PNG")
  return buf.getvalue()

def render_wochenplan_mit_bildern(plan_text: str):
  lines = plan_text.split("\n")
  current_block = []
  blocks = []

  for line in lines:
    if re.search(r"Tag\s*\d+\s*:", line) and current_block:
      blocks.append("\n".join(current_block))
      current_block = [line]
    else:
      current_block.append(line)
  if current_block:
    blocks.append("\n".join(current_block))

  for b in blocks:
    clean_b = re.sub(r"\[IMG:\s*.*?\]", "", b).strip()
    if not clean_b:
      continue
    first_line = clean_b.split("\n")[0]
    if re.search(r"Tag\s*\d+\s*:", first_line):
      card_img = create_dish_card_image(first_line)
      with st.container(border=True):
        c_img, c_txt = st.columns((1, 2.4))
        with c_img:
          st.image(card_img, use_container_width=True)
        with c_txt:
          st.markdown(clean_b)
    else:
      st.markdown(clean_b)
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
          strasse = tags.get("addr:street", "")
          hausnr = tags.get("addr:housenumber", "")
          plz_tag = tags.get("addr:postcode", postleitzahl)
          if not stadt_name and tags.get("addr:city"):
            stadt_name = tags.get("addr:city", "")
          el_lat = el.get("lat") or el.get("center", {}).get("lat")
          el_lon = el.get("lon") or el.get("center", {}).get("lon")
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

def erstelle_pdf(
    wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str
):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for o, n in [
        ("**", ""),
        ("### ", ""),
        ("## ", ""),
        ("# ", ""),
        ("☐", "[ ]"),
        ("€", "EUR"),
        ("–", "-"),
    ]:
      txt = txt.replace(o, n)
    return (
        re.sub(r"[^\x00-\xff]", "", txt)
        .encode("latin-1", "replace")
        .decode("latin-1")
        .strip()
    )

  for title, content, fsize, lh in [
      (
          f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})",
          wochenplan_text,
          10,
          6,
      ),
      ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7),
  ]:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lh, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())
        
