import json
import math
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
def resolve_coord_v21(elat: float, elon: float, fallback_city: str) -> str:
    d = chr(46)
    try:
        r = requests.get(
            f"https://photon{d}komoot{d}io/reverse",
            params={"lat": elat, "lon": elon, "lang": "de"},
            headers={"User-Agent": "SparKuechePRO/21.0"},
            timeout=3,
        )
        if r.status_code == 200 and r.json().get("features"):
            p = r.json()["features"][0].get("properties", {})
            st_n = (p.get("street") or "").strip()
            hn_n = (p.get("housenumber") or "").strip()
            pc_n = str(p.get("postcode") or "").strip()
            ct_n = (p.get("city") or p.get("town") or p.get("village") or fallback_city).strip()
            if len(pc_n) == 5 and pc_n.isdigit():
                if st_n:
                    return f"{st_n} {hn_n}".strip() + f", {pc_n} {ct_n}".strip()
                return f"{pc_n} {ct_n}".strip()
    except Exception:
        pass
    return ""

@st.cache_data(ttl=86400, show_spinner=False)
def get_stores_hybrid_v21(plz: str):
    d = chr(46)
    stores, best_d, city, lat, lon = {}, {}, "", None, None
    hdrs = {"User-Agent": "SparKuechePRO/21.0 (zszagyi@gmail.com)"}

    # 1. A keresett PLZ középpontja
    try:
        rp = requests.get(
            f"https://photon{d}komoot{d}io/api",
            params={"q": f"{plz} Deutschland", "limit": 1, "lang": "de"},
            headers=hdrs,
            timeout=4,
        )
        if rp.status_code == 200 and rp.json().get("features"):
            feat = rp.json()["features"][0]
            c = feat["geometry"]["coordinates"]
            p = feat.get("properties", {})
            lat, lon = float(c[1]), float(c[0])
            city = (p.get("city") or p.get("town") or p.get("village") or p.get("name") or "").strip()
    except Exception:
        pass

    if lat is None:
        return stores, city

    # 2. Overpass: az ÖSSZES nyitva tartó üzlet 5 km-es körzetben
    q = (
        f'[out:json][timeout:12];'
        f'nw["shop"~"supermarket|discount|department_store|hypermarket"]'
        f'(around:5000,{lat},{lon});out center tags;'
    )
    closed_keys = ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")
    for op_url in [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]:
        try:
            resp = requests.post(op_url, data={"data": q}, headers=hdrs, timeout=10)
            if resp.status_code == 200:
                for el in resp.json().get("elements", []):
                    t = el.get("tags", {})
                    if any(t.get(k) for k in closed_keys) or t.get("opening_hours") == "off":
                        continue
                    rn = (t.get("brand") or t.get("operator") or t.get("name") or "").strip()
                    bk = normalize_brand(rn)
                    elat = el.get("lat") or el.get("center", {}).get("lat")
                    elon = el.get("lon") or el.get("center", {}).get("lon")
                    if bk in SUPERMARKET_KEYS and elat and elon:
                        km = calc_km(lat, lon, float(elat), float(elon))
                        if km <= 5.0 and (bk not in best_d or km < best_d[bk]):
                            st_s = t.get("addr:street", "").strip()
                            hn_s = t.get("addr:housenumber", "").strip()
                            pc_s = t.get("addr:postcode", "").strip()
                            ct_s = t.get("addr:city", city).strip()
                            adr = ""
                            if st_s and len(pc_s) == 5 and pc_s.isdigit():
                                adr = f"{st_s} {hn_s}".strip() + f", {pc_s} {ct_s}".strip()
                            else:
                                adr = resolve_coord_v21(float(elat), float(elon), ct_s)
                            if adr:
                                best_d[bk] = km
                                stores[bk] = adr
                if stores:
                    break
        except Exception:
            continue

    # 3. Photon kiegészítés: ha egy lánc még hiányzik az 5 km-es körből
    for bk, label in [
        ("rewe", "REWE"), ("lidl", "Lidl"), ("aldi", "ALDI"), ("edeka", "EDEKA"),
        ("kaufland", "Kaufland"), ("penny", "PENNY"), ("netto", "Netto"),
        ("norma", "NORMA"), ("globus", "Globus"), ("marktkauf", "Marktkauf"), ("hit", "HIT"),
    ]:
        if bk in stores:
            continue
        try:
            r = requests.get(
                f"https://photon{d}komoot{d}io/api",
                params={"q": label, "lat": lat, "lon": lon, "limit": 6, "lang": "de"},
                headers=hdrs,
                timeout=3,
            )
            if r.status_code == 200:
                best_km = 5.1
                for f in r.json().get("features", []):
                    p = f.get("properties", {})
                    if (p.get("osm_value") or "").lower() in ("disused", "abandoned", "was", "demolished"):
                        continue
                    if normalize_brand(p.get("name") or p.get("brand") or "") != bk:
                        continue
                    c = f.get("geometry", {}).get("coordinates", [])
                    if len(c) < 2:
                        continue
                    km = calc_km(lat, lon, float(c[1]), float(c[0]))
                    pc_n = str(p.get("postcode") or "").strip()
                    st_n = (p.get("street") or "").strip()
                    hn_n = (p.get("housenumber") or "").strip()
                    ct_n = (p.get("city") or p.get("town") or p.get("village") or city).strip()
                    if km <= 5.0 and km < best_km and len(pc_n) == 5 and pc_n.isdigit():
                        best_km = km
                        stores[bk] = (f"{st_n} {hn_n}".strip() + f", {pc_n} {ct_n}".strip()) if st_n else f"{pc_n} {ct_n}".strip()
        except Exception:
            continue

    return stores, city

def get_filial_adressen(plz: str, radius_km: int = 5):
    return get_stores_hybrid_v21(plz)

@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(plz: str, radius_km: int = 5):
    d = chr(46)
    out = []
    stores, city = get_stores_hybrid_v21(plz)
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
