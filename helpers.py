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
def get_stores_google_places(plz: str):
    d = chr(46)
    stores, city = {}, ""
    try:
        rz = requests.get(f"https://api{d}zippopotam{d}us/de/{plz}", timeout=4)
        if rz.status_code == 200 and rz.json().get("places"):
            city = rz.json()["places"][0].get("place name", "").strip()
    except Exception:
        pass

    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        st.sidebar.warning("⚠️ GEMINI_API_KEY fehlt in Streamlit Secrets.")
        return stores, city

    url = f"https://places{d}googleapis{d}com/v1/places:searchText"
    headers = {
        "Content-Type": "application/json",
        "X-Goog-Api-Key": api_key,
        "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.businessStatus",
    }
    payload = {
        "textQuery": f"Supermarkt Discounter REWE Lidl ALDI EDEKA Kaufland PENNY Netto NORMA Globus in {plz} {city} Deutschland",
        "languageCode": "de",
        "maxResultCount": 20,
    }
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=6)
        if r.status_code == 200:
            for p in r.json().get("places", []):
                if p.get("businessStatus") != "OPERATIONAL":
                    continue
                name = p.get("displayName", {}).get("text", "").strip()
                adr = p.get("formattedAddress", "").replace(", Deutschland", "").strip()
                bk = normalize_brand(name)
                if bk in SUPERMARKET_KEYS and bk not in stores and adr:
                    stores[bk] = adr
        else:
            err_msg = r.json().get("error", {}).get("message", str(r.status_code))
            st.sidebar.warning(f"Places API Hinweis: {err_msg[:120]}")
    except Exception as e:
        st.sidebar.warning(f"Verbindungs-Hinweis: {str(e)[:120]}")

    return stores, city

def get_filial_adressen(plz: str, radius_km: int = 5):
    return get_stores_google_places(plz)

@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(plz: str, radius_km: int = 5):
    d = chr(46)
    out = []
    stores, city = get_stores_google_places(plz)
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
                    if bk not in SUPERMARKET_KEYS or (stores and bk not in stores):
                        continue
                    adr = stores.get(bk) or fb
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

