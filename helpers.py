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
@st.cache_data(ttl=1800)
def parse_prospekte_v81(postleitzahl: str, radius_km: int = 3):
    d = chr(46)
    gefundene, stores_map, stadt_name, c_lat, c_lon = [], {}, "", None, None
    try:
        zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
        if zr.status_code == 200 and zr.json().get("places"):
            p0 = zr.json()["places"][0]
            c_lat, c_lon = float(p0["latitude"]), float(p0["longitude"])
            stadt_name = p0.get("place name", "")
    except Exception:
        pass

    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
    queries = [
        "Hähnchen", "Hackfleisch", "Schwein", "Fisch",
        "Kartoffeln", "Pasta", "Reis", "Käse",
        "Gemüse", "Sahne", "Tomaten", "Obst",
    ]

    for begriff in queries:
        try:
            resp = requests.get(
                api_url,
                params={"as": "web", "limit": 15, "offset": 0, "q": begriff, "zipCode": postleitzahl},
                headers=hdrs,
                timeout=4,
            )
            if resp.status_code != 200:
                continue
            for item in resp.json().get("results", []):
                laden = item.get("advertisers", [{}])[0].get("name", "").strip()
                bk = normalize_brand(laden)
                if bk not in SUPERMARKET_KEYS:
                    continue

                br = item.get("nearestBranch") or item.get("branch") or item.get("store") or {}
                if not isinstance(br, dict):
                    continue

                st_p = (br.get("street") or br.get("address") or "").strip()
                hn_p = str(br.get("houseNumber") or "").strip()
                pc_p = str(br.get("zipCode") or postleitzahl).strip()
                ct_p = (br.get("city") or stadt_name).strip()
                if not st_p:
                    continue

                # Távolság kiszámítása az online újság fiókadatai alapján
                b_lat = br.get("latitude") or br.get("lat")
                b_lon = br.get("longitude") or br.get("lng") or br.get("lon")
                if c_lat is not None and b_lat is not None and b_lon is not None:
                    km = calc_km(c_lat, c_lon, float(b_lat), float(b_lon))
                    if km > radius_km:
                        continue
                elif br.get("distance") is not None:
                    if (float(br["distance"]) / 1000.0) > radius_km:
                        continue
                elif radius_km <= 3 and pc_p != postleitzahl:
                    continue

                adr = f"{st_p} {hn_p}".strip() + f", {pc_p} {ct_p}".strip()
                stores_map[bk] = adr

                preis = item.get("price", 0.0)
                prod = item.get("product", {}).get("name", begriff)
                beschr = item.get("description", "")
                if preis and preis > 0:
                    p_str = f"{preis:.2f}".replace(".", ",")
                    z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
                    if z not in gefundene:
                        gefundene.append(z)
        except Exception:
            continue

    return gefundene[:35], stores_map, stadt_name

def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
    _, stores_map, stadt_name = parse_prospekte_v81(postleitzahl, radius_km)
    return stores_map, stadt_name

def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
    gefundene, _, _ = parse_prospekte_v81(postleitzahl, radius_km)
    return gefundene
