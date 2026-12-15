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
def get_official_plz_city(plz_code: str) -> str:
    d = chr(46)
    if not (len(plz_code) == 5 and plz_code.isdigit()):
        return ""
    try:
        r = requests.get(f"https://api{d}zippopotam{d}us/de/{plz_code}", timeout=3)
        if r.status_code == 200 and r.json().get("places"):
            return r.json()["places"][0].get("place name", "").strip()
    except Exception:
        pass
    return ""

def find_nearest_building_adr(elat: float, elon: float, addr_nodes: list) -> tuple:
    best_km = 0.08
    best_data = ("", "", "", "")
    for alat, alon, st_s, hn_s, pc_s, ct_s in addr_nodes:
        km = calc_km(elat, elon, alat, alon)
        if km < best_km:
            best_km = km
            best_data = (st_s, hn_s, pc_s, ct_s)
    return best_data

@st.cache_data(ttl=86400, show_spinner=False)
def get_stores_osm_v12(plz: str):
    d = chr(46)
    stores, best_d, city, lat, lon = {}, {}, "", None, None
    try:
        r = requests.get(f"https://api{d}zippopotam{d}us/de/{plz}", timeout=4)
        if r.status_code == 200 and r.json().get("places"):
            p = r.json()["places"][0]
            lat = float(p["latitude"])
            lon = float(p["longitude"])
            city = p.get("place name", "").strip()
    except Exception:
        pass
    if lat is None:
        return stores, city

    q = (
        f'[out:json][timeout:15];('
        f'nwr["shop"~"supermarket|discount|department_store|hypermarket"](around:5000,{lat},{lon});'
        f'nwr["addr:street"]["addr:postcode"](around:5000,{lat},{lon});'
        f');out center tags;'
    )
    closed_keys = ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")
    shop_items = []
    addr_nodes = []

    try:
        resp = requests.post(
            f"https://overpass-api{d}de/api/interpreter",
            data={"data": q},
            headers={"User-Agent": "SparKuechePRO_BuildingMatch/12.0 (zszagyi@gmail.com)"},
            timeout=14,
        )
        if resp.status_code == 200:
            for el in resp.json().get("elements", []):
                t = el.get("tags", {})
                elat = el.get("lat") or el.get("center", {}).get("lat")
                elon = el.get("lon") or el.get("center", {}).get("lon")
                if not (elat and elon):
                    continue
                elat, elon = float(elat), float(elon)

                st_s = t.get("addr:street", "").strip()
                hn_s = t.get("addr:housenumber", "").strip()
                pc_s = t.get("addr:postcode", "").strip()
                ct_s = t.get("addr:city", "").strip()

                if st_s and len(pc_s) == 5 and pc_s.isdigit():
                    addr_nodes.append((elat, elon, st_s, hn_s, pc_s, ct_s))

                if t.get("shop") and not any(t.get(k) for k in closed_keys) and t.get("opening_hours") != "off":
                    rn = (t.get("brand") or t.get("operator") or t.get("name") or "").strip()
                    bk = normalize_brand(rn)
                    if bk in SUPERMARKET_KEYS:
                        shop_items.append((bk, elat, elon, st_s, hn_s, pc_s, ct_s))

            for bk, elat, elon, st_s, hn_s, pc_s, ct_s in shop_items:
                km = calc_km(lat, lon, elat, elon)
                if km > 5.0:
                    continue
                if not (st_s and len(pc_s) == 5 and pc_s.isdigit()):
                    st_s, hn_s, pc_s, ct_s = find_nearest_building_adr(elat, elon, addr_nodes)
                if st_s and len(pc_s) == 5 and pc_s.isdigit():
                    if bk not in best_d or km < best_d[bk]:
                        best_d[bk] = km
                        real_city = ct_s or get_official_plz_city(pc_s) or city
                        stores[bk] = f"{st_s} {hn_s}".strip() + f", {pc_s} {real_city}".strip()
    except Exception:
        pass
    return stores, city

def get_filial_adressen(plz: str, radius_km: int = 5):
    return get_stores_osm_v12(plz)

@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(plz: str, radius_km: int = 5):
    d = chr(46)
    out = []
    stores, city = get_stores_osm_v12(plz)
    fb = f"{plz} {city}".strip()
    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    queries = [
        "REWE", "Lidl", "ALDI", "EDEKA", "Kaufland",
        "PENNY", "Netto", "NORMA", "Globus", "Hähnchen", "Hackfleisch",
    ]
    for q in queries:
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
                    bk = normalize_brand(laden)
                    if bk not in SUPERMARKET_KEYS or bk not in stores:
                        continue
                    adr = stores[bk]
                    if it.get("price", 0) > 0:
                        p_str = f"{it['price']:.2f}".replace(".", ",")
                        z = f"{laden} ({adr}): {it.get('product', {}).get('name', q)} – {p_str} €"
                        if z not in out:
                            out.append(z)
        except Exception:
            continue

    for k, adr in stores.items():
        if not any(normalize_brand(x.split("(")[0]) == k for x in out):
            out.append(f"{k.upper()} ({adr}): Aktuelle Wochenangebote vor Ort")

    return out[:35] or [f"Supermärkte in {fb} (Umkreis 5 km)"]

