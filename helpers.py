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

SMC_SLUGS = {
    "rewe": ["rewe"],
    "lidl": ["lidl"],
    "aldi": ["aldi-nord", "aldi-sued"],
    "kaufland": ["kaufland"],
    "edeka": ["edeka"],
    "marktkauf": ["marktkauf"],
    "penny": ["penny-markt"],
    "netto": ["netto-marken-discount"],
    "norma": ["norma"],
    "globus": ["globus"],
    "hit": ["hit"],
}

def calc_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin(math.radians(lat2 - lat1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def slugify_city(city: str) -> str:
    s = city.lower().strip()
    for a, b in [("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss"), (" ", "-")]:
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9\-]", "", s)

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
def get_smc_verified_stores_v91(postleitzahl: str, gps_lat: float = None, gps_lon: float = None):
    d = chr(46)
    stores_map, labels_map, best_dist, stadt_name = {}, {}, {}, ""
    c_lat, c_lon = gps_lat, gps_lon
    hdrs = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
        "Accept-Language": "de-DE,de;q=0.9",
    }

    if c_lat is not None and c_lon is not None:
        try:
            r_rev = requests.get(f"https://photon{d}komoot{d}io/reverse", params={"lat": c_lat, "lon": c_lon, "lang": "de"}, headers=hdrs, timeout=3)
            if r_rev.status_code == 200 and r_rev.json().get("features"):
                p = r_rev.json()["features"][0].get("properties", {})
                stadt_name = p.get("city") or p.get("town") or p.get("village") or ""
                if p.get("postcode"):
                    postleitzahl = str(p["postcode"]).strip()
        except Exception:
            pass

    if c_lat is None or not stadt_name:
        try:
            zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
            if zr.status_code == 200 and zr.json().get("places"):
                p0 = zr.json()["places"][0]
                if c_lat is None:
                    c_lat, c_lon = float(p0["latitude"]), float(p0["longitude"])
                if not stadt_name:
                    stadt_name = p0.get("place name", "")
        except Exception:
            pass

    city_slug = slugify_city(stadt_name)
    if not city_slug:
        return stores_map, labels_map, stadt_name, postleitzahl

    urls_to_check = [f"https://www{d}supermarktcheck{d}de/supermaerkte/{city_slug}/"]
    for slugs in SMC_SLUGS.values():
        urls_to_check.append(f"https://www{d}supermarktcheck{d}de/{slugs[0]}/{city_slug}/")

    adr_rx = re.compile(
        r"\b(REWE|Lidl|ALDI\s*(?:Nord|Süd)?|Kaufland|EDEKA|Marktkauf|PENNY(?:\s*Markt)?|Netto(?:\s*Marken-Discount)?|NORMA|Globus|HIT)\b[^0-9]{0,50}?([A-ZÄÖÜ][a-zäöüßA-ZÄÖÜ\-\.\s]{2,35}\s+\d+[a-zA-Z]?)\s*,?\s*(\d{5})\s+([A-ZÄÖÜ][a-zäöüßA-ZÄÖÜ\-\s]{2,30})",
        re.IGNORECASE,
    )

    for page_url in urls_to_check:
        try:
            resp = requests.get(page_url, headers=hdrs, timeout=5)
            if resp.status_code != 200:
                continue
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", resp.text))
            for m in adr_rx.finditer(txt):
                brand_raw, st_raw, pc_raw, ct_raw = m.group(1).strip(), m.group(2).strip(), m.group(3).strip(), m.group(4).strip()
                bk = normalize_brand(brand_raw)
                if bk not in SUPERMARKET_KEYS:
                    continue
                full_adr = f"{st_raw}, {pc_raw} {ct_raw}"
                if pc_raw == postleitzahl:
                    if bk not in best_dist or 0.0 < best_dist[bk]:
                        best_dist[bk] = 0.0
                        stores_map[bk] = full_adr
                        labels_map[bk] = brand_raw
                elif c_lat is not None and c_lon is not None and pc_raw[:2] == postleitzahl[:2]:
                    try:
                        gp = requests.get(f"https://photon{d}komoot{d}io/api", params={"q": full_adr, "limit": 1}, headers=hdrs, timeout=2)
                        if gp.status_code == 200 and gp.json().get("features"):
                            coords = gp.json()["features"][0]["geometry"]["coordinates"]
                            km = calc_km(c_lat, c_lon, float(coords[1]), float(coords[0]))
                            if km <= 5.0 and (bk not in best_dist or km < best_dist[bk]):
                                best_dist[bk] = km
                                stores_map[bk] = full_adr
                                labels_map[bk] = brand_raw
                    except Exception:
                        pass
        except Exception:
            continue

    return stores_map, labels_map, stadt_name, postleitzahl

@st.cache_data(ttl=3600, show_spinner=False)
def get_smc_offers_v91(brand_key: str):
    d = chr(46)
    offers = []
    hdrs = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    for slug in SMC_SLUGS.get(brand_key, []):
        try:
            r = requests.get(f"https://www{d}supermarktcheck{d}de/{slug}/angebote/", headers=hdrs, timeout=5)
            if r.status_code == 200:
                lines = [ln.strip() for ln in re.sub(r"<[^>]+>", "\n", r.text).split("\n") if ln.strip()]
                for i, ln in enumerate(lines):
                    mp = re.search(r"(\d{1,2}[,\.]\d{2})\s*€", ln)
                    if mp and i > 0:
                        pname = lines[i - 1]
                        if 4 <= len(pname) <= 45 and not any(w in pname.lower() for w in ["bewertung", "check", "suche", "mehr", "angebote", "preis", "sortiment"]):
                            item = f"{pname} – {mp.group(1).replace('.', ',')} €"
                            if item not in offers:
                                offers.append(item)
                            if len(offers) >= 3:
                                return offers
        except Exception:
            continue
    return offers

def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
    stores_map, _, stadt_name, _ = get_smc_verified_stores_v91(postleitzahl)
    return stores_map, stadt_name

def get_lokale_angebote(postleitzahl: str, radius_km: int = 5, gps_lat: float = None, gps_lon: float = None):
    gefundene = []
    stores_map, labels_map, stadt_name, resolved_plz = get_smc_verified_stores_v91(postleitzahl, gps_lat, gps_lon)

    for bk, adr in stores_map.items():
        lbl = labels_map.get(bk, bk.upper())
        chain_offers = get_smc_offers_v91(bk)
        if chain_offers:
            for off in chain_offers:
                gefundene.append(f"{lbl} ({adr}): {off}")
        else:
            gefundene.append(f"{lbl} ({adr}): Aktuelle Wochenangebote vor Ort")

    return gefundene[:35]

