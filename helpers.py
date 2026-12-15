import math
import re
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    get_total_visitors,
    render_share_box,
)
import requests
import streamlit as st

CHAIN_RULES = [
    ("rewe", "REWE", ["rewe"]),
    ("lidl", "Lidl", ["lidl"]),
    ("aldi", "ALDI", ["aldi"]),
    ("kaufland", "Kaufland", ["kaufland"]),
    ("edeka", "EDEKA", ["edeka", "e center", "ecenter"]),
    ("marktkauf", "Marktkauf", ["marktkauf"]),
    ("penny", "PENNY", ["penny"]),
    ("netto", "Netto", ["netto"]),
    ("norma", "NORMA", ["norma"]),
    ("globus", "Globus", ["globus"]),
    ("hit", "HIT", ["hit"]),
]

def detect_chain(raw_name: str):
    low = (raw_name or "").lower().strip()
    if not low:
        return "", ""
    for key, label, tokens in CHAIN_RULES:
        for tok in tokens:
            if tok == "hit":
                if re.search(r"\bhit\b", low):
                    return key, label
            elif tok in low:
                return key, label
    return "", ""

def calc_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin(math.radians(lat2 - lat1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def format_day_card(txt: str) -> str:
    txt = re.sub(r"\s*(\**(?:👨‍🍳\s*)?Zubereitung\s*:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE)
    return re.sub(r"\s*(\**(?:🛒\s*)?Zutaten.*?:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE).strip()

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
        hdr = line.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "").lstrip("-*• ")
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
def get_plz_center_v31(plz: str):
    d = chr(46)
    try:
        r = requests.get(f"https://api{d}zippopotam{d}us/de/{plz}", timeout=4)
        if r.status_code == 200 and r.json().get("places"):
            p = r.json()["places"][0]
            return float(p["latitude"]), float(p["longitude"]), p.get("place name", "").strip()
    except Exception:
        pass
    try:
        rp = requests.get(
            f"https://photon{d}komoot{d}io/api",
            params={"q": f"{plz} Deutschland", "limit": 1, "lang": "de"},
            headers={"User-Agent": "SparKuechePRO/31.0"},
            timeout=4,
        )
        if rp.status_code == 200 and rp.json().get("features"):
            feat = rp.json()["features"][0]
            c = feat["geometry"]["coordinates"]
            p = feat.get("properties", {})
            ct = (p.get("city") or p.get("town") or p.get("village") or p.get("name") or "").strip()
            return float(c[1]), float(c[0]), ct
    except Exception:
        pass
    return None, None, ""

@st.cache_data(ttl=86400, show_spinner=False)
def find_store_photon_v31(brand_label: str, b_key: str, lat: float, lon: float, fallback_city: str) -> str:
    d = chr(46)
    if lat is None:
        return ""
    try:
        r = requests.get(
            f"https://photon{d}komoot{d}io/api",
            params={"q": brand_label, "lat": lat, "lon": lon, "limit": 10, "lang": "de"},
            headers={"User-Agent": "SparKuechePRO/31.0"},
            timeout=4,
        )
        if r.status_code == 200:
            best_km = 5.1
            best_adr = ""
            for f in r.json().get("features", []):
                p = f.get("properties", {})
                if (p.get("osm_value") or "").lower() in ("disused", "abandoned", "was", "demolished"):
                    continue
                nm = f"{p.get('name', '')} {p.get('brand', '')}".strip()
                k_found, _ = detect_chain(nm)
                if k_found != b_key:
                    continue
                c = f.get("geometry", {}).get("coordinates", [])
                if len(c) < 2:
                    continue
                km = calc_km(lat, lon, float(c[1]), float(c[0]))
                pc_n = str(p.get("postcode") or "").strip()
                st_n = (p.get("street") or "").strip()
                hn_n = (p.get("housenumber") or "").strip()
                ct_n = (p.get("city") or p.get("town") or p.get("village") or fallback_city).strip()
                if km <= 5.0 and km < best_km and len(pc_n) == 5 and pc_n.isdigit():
                    best_km = km
                    best_adr = f"{st_n} {hn_n}, {pc_n} {ct_n}".strip(", ") if st_n else f"{pc_n} {ct_n}".strip()
            return best_adr
    except Exception:
        pass
    return ""

@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(plz: str, radius_km: int = 5):
    d = chr(46)
    lat, lon, city = get_plz_center_v31(plz)
    fb = f"{plz} {city}".strip()

    # 1. Photon keresés az összes fő német üzletláncra 5 km-en belül
    stores = {}
    for bk, lbl, _ in CHAIN_RULES:
        adr = find_store_photon_v31(lbl, bk, lat, lon, city)
        if adr:
            stores[bk] = (lbl, adr)

    # 2. Marktguru élő akciók lekérése a környékre
    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    out = []
    for q in ["Hähnchen", "Hackfleisch", "Kartoffeln", "Pasta", "Käse", "Gemüse", "Sahne", "Tomaten", "REWE", "ALDI", "EDEKA", "Kaufland"]:
        try:
            r = requests.get(
                f"https://api{d}marktguru{d}de/api/v1/offers/search",
                params={"as": "web", "limit": 6, "offset": 0, "q": q, "zipCode": plz},
                headers=hdrs,
                timeout=3,
            )
            if r.status_code == 200:
                for it in r.json().get("results", []):
                    laden = it.get("advertisers", [{}])[0].get("name", "").strip()
                    bk, lbl = detect_chain(laden)
                    if not bk:
                        continue
                    if stores and bk not in stores:
                        continue
                    adr = stores[bk][1] if bk in stores else fb
                    if it.get("price", 0) > 0:
                        p_str = f"{it['price']:.2f}".replace(".", ",")
                        z = f"{lbl} ({adr}): {it.get('product', {}).get('name', q)} – {p_str} €"
                        if z not in out:
                            out.append(z)
        except Exception:
            continue

    for bk, (lbl, adr) in stores.items():
        if not any(detect_chain(x.split("(")[0])[0] == bk for x in out):
            out.append(f"{lbl} ({adr}): Aktuelle Wochenangebote vor Ort")

    return out[:35] or [f"Supermärkte in {fb} (Umkreis 5 km)"]

def get_filial_adressen(plz: str, radius_km: int = 5):
    lat, lon, city = get_plz_center_v31(plz)
    res = {}
    for bk, lbl, _ in CHAIN_RULES:
        adr = find_store_photon_v31(lbl, bk, lat, lon, city)
        if adr:
            res[bk] = adr
    return res, city
