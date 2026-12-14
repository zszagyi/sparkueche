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

SMC_SLUGS = {
    "rewe": "rewe",
    "lidl": "lidl",
    "aldi": "aldi-nord",
    "kaufland": "kaufland",
    "edeka": "edeka",
    "marktkauf": "marktkauf",
    "penny": "penny-markt",
    "netto": "netto-marken-discount",
    "norma": "norma",
    "globus": "globus",
    "hit": "hit",
}

def calc_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin(math.radians(lat2 - lat1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def format_day_card(txt: str) -> str:
    txt = re.sub(
        r"\s*(\**(?:👨‍🍳\s*)?Zubereitung\s*:?\**)",
        r"\n\n\1",
        txt,
        flags=re.IGNORECASE,
    )
    return re.sub(
        r"\s*(\**(?:🛒\s*)?Zutaten.*?:?\**)",
        r"\n\n\1",
        txt,
        flags=re.IGNORECASE,
    ).strip()

def render_wochenplan_mit_bildern(plan_text: str):
    clean_plan = re.sub(r"\[IMG:\s*.*?\]", "", plan_text).strip()
    if "---TAG_START---" not in clean_plan:
        st.markdown(format_day_card(clean_plan.replace("---BILANZ_START---", "\n\n")))
        return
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
@st.cache_data(ttl=86400, show_spinner=False)
def fetch_supermarktcheck_stores_v90(postleitzahl: str, gps_lat: float = None, gps_lon: float = None):
    d = chr(46)
    stores_map, labels_map, stadt_name = {}, {}, ""
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "de-DE,de;q=0.9",
    }

    if gps_lat is not None and gps_lon is not None:
        try:
            r_rev = requests.get(f"https://photon{d}komoot{d}io/reverse", params={"lat": gps_lat, "lon": gps_lon, "lang": "de"}, headers=hdrs, timeout=3)
            if r_rev.status_code == 200 and r_rev.json().get("features"):
                p = r_rev.json()["features"][0].get("properties", {})
                stadt_name = p.get("city") or p.get("town") or p.get("village") or ""
                if p.get("postcode"):
                    postleitzahl = str(p["postcode"]).strip()
        except Exception:
            pass

    if not stadt_name:
        try:
            zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
            if zr.status_code == 200 and zr.json().get("places"):
                stadt_name = zr.json()["places"][0].get("place name", "")
        except Exception:
            pass

    # 1. SupermarktCheck.de élő üzletkereső PLZ alapján
    try:
        smc_url = f"https://www{d}supermarktcheck{d}de/supermarkt-suche/"
        r = requests.get(smc_url, params={"q": postleitzahl}, headers=hdrs, timeout=7)
        if r.status_code == 200:
            html = re.sub(r"<[^>]+>", " ", r.text)
            html = re.sub(r"\s+", " ", html)
            pattern = re.compile(
                r"\b(REWE|Lidl|ALDI\s*(?:Nord|Süd)?|Kaufland|EDEKA|Marktkauf|PENNY(?:\s*Markt)?|Netto(?:\s*Marken-Discount)?|NORMA|Globus|HIT)\b[^0-9]{0,40}?([A-ZÄÖÜ][a-zäöüßA-ZÄÖÜ\-\.\s]{2,35}\s+\d+[a-zA-Z]?)\s*,?\s*(\d{5})\s+([A-ZÄÖÜ][a-zäöüßA-ZÄÖÜ\-\s]{2,30})",
                re.IGNORECASE,
            )
            for m in pattern.finditer(html):
                brand_raw, street_raw, pc_raw, city_raw = m.group(1).strip(), m.group(2).strip(), m.group(3).strip(), m.group(4).strip()
                bk = normalize_brand(brand_raw)
                if bk in SUPERMARKET_KEYS and bk not in stores_map:
                    if pc_raw[:2] == postleitzahl[:2]:
                        stores_map[bk] = f"{street_raw}, {pc_raw} {city_raw}"
                        labels_map[bk] = brand_raw
                        if not stadt_name:
                            stadt_name = city_raw
    except Exception:
        pass

    return stores_map, labels_map, stadt_name, postleitzahl

@st.cache_data(ttl=3600, show_spinner=False)
def fetch_smc_chain_offers_v90(brand_key: str):
    d = chr(46)
    offers = []
    slug = SMC_SLUGS.get(brand_key)
    if not slug:
        return offers
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for url in [f"https://www{d}supermarktcheck{d}de/{slug}/angebote/", f"https://www{d}supermarktcheck{d}de/{slug}/sortiment/"]:
        try:
            r = requests.get(url, headers=hdrs, timeout=5)
            if r.status_code == 200:
                txt = re.sub(r"<[^>]+>", "\n", r.text)
                lines = [ln.strip() for ln in txt.split("\n") if ln.strip()]
                for i, ln in enumerate(lines):
                    m_price = re.search(r"(\d{1,2}[,\.]\d{2})\s*€", ln)
                    if m_price and i > 0:
                        prod_name = lines[i - 1]
                        if 4 <= len(prod_name) <= 45 and not any(w in prod_name.lower() for w in ["bewertung", "check", "suche", "mehr", "angebote", "preis"]):
                            p_str = m_price.group(1).replace(".", ",")
                            entry = f"{prod_name} – {p_str} €"
                            if entry not in offers:
                                offers.append(entry)
                            if len(offers) >= 3:
                                return offers
        except Exception:
            continue
    return offers

def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
    stores_map, _, stadt_name, _ = fetch_supermarktcheck_stores_v90(postleitzahl)
    return stores_map, stadt_name

def get_lokale_angebote(postleitzahl: str, radius_km: int = 5, gps_lat: float = None, gps_lon: float = None):
    gefundene = []
    stores_map, labels_map, stadt_name, resolved_plz = fetch_supermarktcheck_stores_v90(postleitzahl, gps_lat, gps_lon)
    fb = f"{resolved_plz} {stadt_name}".strip()

    for bk, adr in stores_map.items():
        lbl = labels_map.get(bk, bk.upper())
        chain_offers = fetch_smc_chain_offers_v90(bk)
        if chain_offers:
            for off in chain_offers:
                gefundene.append(f"{lbl} ({adr}): {off}")
        else:
            gefundene.append(f"{lbl} ({adr}): Aktuelle Wochenangebote vor Ort")

    if not gefundene:
        try:
            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
            models = sorted([m.name.replace("models/", "") for m in client.models.list() if "flash" in m.name and not any(x in m.name for x in ["image", "audio", "tts", "embedding", "2.0", "1.5"])], reverse=True)[:2] + ["gemini-2.5-flash"]
            coord_hint = f" (GPS: {gps_lat:.5f}, {gps_lon:.5f})" if (gps_lat and gps_lon) else ""
            prompt = f"Nutze Daten wie auf SupermarktCheck.de: Liste die im 5 km Umkreis um die deutsche PLZ {resolved_plz} ({stadt_name}){coord_hint} real existierenden und aktuell geöffneten Supermärkte (aus: REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus, HIT) mit echter Straße, Hausnummer, PLZ, Ort und je 1 aktuellen Wochenangebot auf. Keine erfundenen oder geschlossenen Märkte! Format pro Zeile: Markenname (Straße Hausnummer, PLZ Ort): Produkt (Menge) – X,XX €"
            for mn in dict.fromkeys(models):
                try:
                    resp = client.models.generate_content(model=mn, contents=prompt)
                    if resp.text:
                        for line in resp.text.strip().split("\n"):
                            clean_l = line.strip().lstrip("-*• ")
                            if "€" in clean_l and "(" in clean_l:
                                gefundene.append(clean_l)
                    if gefundene:
                        break
                except Exception:
                    continue
        except Exception:
            pass

    return gefundene[:35] or [f"REWE ({fb}): Aktuelle Wochenangebote", f"Lidl ({fb}): Aktuelle Wochenangebote", f"ALDI ({fb}): Aktuelle Wochenangebote", f"Netto ({fb}): Aktuelle Wochenangebote"]

