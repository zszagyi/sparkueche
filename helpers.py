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

def calc_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return r * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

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
def get_official_city_de(plz_code: str) -> str:
    d = chr(46)
    if not (len(plz_code) == 5 and plz_code.isdigit()):
        return ""
    try:
        r = requests.get(f"https://api{d}zippopotam{d}us/de/{plz_code}", timeout=4)
        if r.status_code == 200 and r.json().get("places"):
            return r.json()["places"][0].get("place name", "").strip()
    except Exception:
        pass
    return ""

@st.cache_data(ttl=86400)
def resolve_exact_store_adr(lat: float, lon: float, fallback_city: str = "") -> str:
    d = chr(46)
    try:
        r = requests.get(
            f"https://photon{d}komoot{d}io/reverse",
            params={"lat": lat, "lon": lon, "lang": "de"},
            headers={"User-Agent": "SparKuechePRO/26.0"},
            timeout=4,
        )
        if r.status_code == 200 and r.json().get("features"):
            p = r.json()["features"][0].get("properties", {})
            st_name = (p.get("street") or "").strip()
            hnr = (p.get("housenumber") or "").strip()
            pc = str(p.get("postcode") or "").strip()
            city = (p.get("city") or p.get("town") or p.get("village") or fallback_city).strip()
            if len(pc) == 5 and pc.isdigit():
                real_city = city or get_official_city_de(pc)
                if st_name and real_city:
                    return f"{st_name} {hnr}".strip() + f", {pc} {real_city}"
                if real_city:
                    return f"{pc} {real_city}"
    except Exception:
        pass
    return ""

@st.cache_data(ttl=86400)
def get_verified_osm_stores_v26(postleitzahl: str, radius_km: int = 5):
    d = chr(46)
    adressen_map, best_dist, stadt_name, lat, lon = {}, {}, "", None, None
    try:
        zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=5)
        if zr.status_code == 200 and zr.json().get("places"):
            p0 = zr.json()["places"][0]
            lat, lon = float(p0["latitude"]), float(p0["longitude"])
            stadt_name = p0.get("place name", "").strip()
    except Exception:
        pass

    if lat is None:
        return adressen_map, stadt_name

    rm = int(radius_km * 1000)
    q = f'[out:json][timeout:18];nwr["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon});out center tags;'
    headers = {"User-Agent": "SparKuechePRO_Verified/26.0 (zszagyi@gmail.com)"}
    coords_to_resolve = {}

    for op_url in [
        f"https://overpass-api{d}de/api/interpreter",
        f"https://overpass{d}kumi{d}systems/api/interpreter",
        f"https://overpass{d}private{d}coffee/api/interpreter",
    ]:
        try:
            resp = requests.post(op_url, data={"data": q}, headers=headers, timeout=16)
            if resp.status_code == 200:
                elements = resp.json().get("elements", [])
                for el in elements:
                    tags = el.get("tags", {})
                    if any(tags.get(k) for k in ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")):
                        continue
                    raw_name = tags.get("brand") or tags.get("name") or ""
                    if not raw_name:
                        continue
                    key = normalize_brand(raw_name)
                    el_lat = el.get("lat") or el.get("center", {}).get("lat")
                    el_lon = el.get("lon") or el.get("center", {}).get("lon")
                    if not (key and el_lat and el_lon):
                        continue
                    km = calc_km(lat, lon, float(el_lat), float(el_lon))
                    if km > radius_km:
                        continue
                    strasse = tags.get("addr:street", "").strip()
                    hausnr = tags.get("addr:housenumber", "").strip()
                    pc = tags.get("addr:postcode", "").strip()
                    ort = tags.get("addr:city", "").strip()

                    if strasse and len(pc) == 5 and pc.isdigit():
                        real_ort = ort or get_official_city_de(pc) or stadt_name
                        if real_ort and (key not in best_dist or km < best_dist[key]):
                            best_dist[key] = km
                            adressen_map[key] = f"{strasse} {hausnr}".strip() + f", {pc} {real_ort}"
                    elif key not in coords_to_resolve or km < coords_to_resolve[key][0]:
                        coords_to_resolve[key] = (km, float(el_lat), float(el_lon), ort or stadt_name)
                if elements:
                    break
        except Exception:
            continue

    for key, (km, m_lat, m_lon, fallback_ort) in coords_to_resolve.items():
        if key not in adressen_map:
            full_adr = resolve_exact_store_adr(m_lat, m_lon, fallback_ort)
            if full_adr:
                adressen_map[key] = full_adr

    return adressen_map, stadt_name

def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
    return get_verified_osm_stores_v26(postleitzahl, radius_km)

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 5):
    d = chr(46)
    gefundene = []
    adressen_cache, stadt_name = get_verified_osm_stores_v26(postleitzahl, radius_km)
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
                params={"as": "web", "limit": 6, "offset": 0, "q": begriff, "zipCode": postleitzahl},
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
                    if b_key not in adressen_cache:
                        continue
                    adr = adressen_cache[b_key]
                    if preis and preis > 0:
                        p_str = f"{preis:.2f}".replace(".", ",")
                        z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
                        if z not in gefundene:
                            gefundene.append(z)
        except Exception:
            continue

    for k, adr in adressen_cache.items():
        if not any(normalize_brand(x.split("(")[0]) == k for x in gefundene):
            gefundene.append(f"{k.upper()} ({adr}): Aktuelle Wochenangebote vor Ort")

    return gefundene[:35] or [f"Supermärkte in {fb} (Umkreis {radius_km} km)"]
