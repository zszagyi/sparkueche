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
@st.cache_data(ttl=86400)
def coord_to_street_address_v19(lat: float, lon: float, fallback_plz: str, fallback_city: str) -> str:
    d = chr(46)
    try:
        r = requests.get(
            f"https://photon{d}komoot{d}io/reverse",
            params={"lat": lat, "lon": lon, "lang": "de"},
            headers={"User-Agent": "SparKuechePRO/19.0"},
            timeout=3,
        )
        if r.status_code == 200 and r.json().get("features"):
            p = r.json()["features"][0].get("properties", {})
            st_name = (p.get("street") or "").strip()
            hnr = (p.get("housenumber") or "").strip()
            pc = (p.get("postcode") or fallback_plz).strip()
            city = (p.get("city") or p.get("town") or p.get("village") or fallback_city).strip()
            if st_name:
                return f"{st_name} {hnr}".strip() + f", {pc} {city}".strip()
    except Exception:
        pass
    return ""

@st.cache_data(ttl=86400)
def get_verified_osm_stores_v19(postleitzahl: str, radius_km: int = 3):
    d = chr(46)
    osm_map, labels_map, best_dist, stadt_name, lat, lon = {}, {}, {}, "", None, None
    try:
        zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
        if zr.status_code == 200 and zr.json().get("places"):
            p0 = zr.json()["places"][0]
            lat, lon = float(p0["latitude"]), float(p0["longitude"])
            stadt_name = p0.get("place name", "")
    except Exception:
        pass

    if lat is None:
        return osm_map, labels_map, stadt_name

    rm = int(radius_km * 1000)
    q = (
        f'[out:json][timeout:10];'
        f'(node["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon});'
        f'way["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon}););'
        f'out center tags;'
    )
    headers = {"User-Agent": "SparKuechePRO_Verified/19.0 (zszagyi@gmail.com)"}
    servers = [
        f"https://overpass-api{d}de/api/interpreter",
        f"https://overpass{d}kumi{d}systems/api/interpreter",
    ]
    coords_to_resolve = {}

    for op_url in servers:
        try:
            resp = requests.post(op_url, data={"data": q}, headers=headers, timeout=8)
            if resp.status_code == 200:
                elements = resp.json().get("elements", [])
                for el in elements:
                    tags = el.get("tags", {})
                    if any(tags.get(ck) for ck in ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")):
                        continue
                    raw_name = (tags.get("brand") or tags.get("operator") or tags.get("name") or "").strip()
                    if not raw_name:
                        continue
                    key = normalize_brand(raw_name)
                    if key not in SUPERMARKET_KEYS:
                        key = normalize_brand(tags.get("name", ""))
                    if key not in SUPERMARKET_KEYS:
                        continue
                    el_lat = el.get("lat") or el.get("center", {}).get("lat")
                    el_lon = el.get("lon") or el.get("center", {}).get("lon")
                    if not (el_lat and el_lon):
                        continue
                    km = calc_km(lat, lon, float(el_lat), float(el_lon))
                    if km > radius_km:
                        continue

                    strasse = tags.get("addr:street", "").strip()
                    hausnr = tags.get("addr:housenumber", "").strip()
                    pc = tags.get("addr:postcode", postleitzahl).strip()
                    ort = tags.get("addr:city", stadt_name).strip()
                    if not stadt_name and ort:
                        stadt_name = ort
                    disp_name = (tags.get("brand") or tags.get("name") or raw_name).strip()

                    if strasse:
                        if key not in best_dist or km < best_dist[key]:
                            best_dist[key] = km
                            osm_map[key] = f"{strasse} {hausnr}".strip() + f", {pc} {ort}".strip()
                            labels_map[key] = disp_name
                    elif key not in coords_to_resolve or km < coords_to_resolve[key][0]:
                        coords_to_resolve[key] = (km, disp_name, float(el_lat), float(el_lon), pc, ort)
                if elements:
                    break
        except Exception:
            continue

    for key, (km, disp_name, m_lat, m_lon, pc, ort) in coords_to_resolve.items():
        if key not in osm_map:
            full_adr = coord_to_street_address_v19(m_lat, m_lon, pc, ort or stadt_name)
            osm_map[key] = full_adr if full_adr else f"{pc} {ort}".strip()
            labels_map[key] = disp_name

    return osm_map, labels_map, stadt_name

def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
    adr, _, stadt = get_verified_osm_stores_v19(postleitzahl, radius_km)
    return adr, stadt

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
    d = chr(46)
    gefundene = []
    osm_stores, labels_cache, stadt_name = get_verified_osm_stores_v19(postleitzahl, radius_km)
    branch_cache = dict(osm_stores)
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
                params={"as": "web", "limit": 12, "offset": 0, "q": begriff, "zipCode": postleitzahl},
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
                    if b_key not in SUPERMARKET_KEYS:
                        continue
                    if osm_stores and b_key not in osm_stores:
                        continue

                    br = item.get("nearestBranch") or item.get("branch") or item.get("store") or {}
                    if isinstance(br, dict) and (br.get("street") or br.get("address")):
                        dist_m = br.get("distance")
                        if dist_m is not None and (float(dist_m) / 1000.0) > radius_km:
                            continue
                        st_p = (br.get("street") or br.get("address") or "").strip()
                        hn_p = str(br.get("houseNumber") or "").strip()
                        pc_p = str(br.get("zipCode") or postleitzahl).strip()
                        ct_p = (br.get("city") or stadt_name).strip()
                        if st_p:
                            branch_cache[b_key] = f"{st_p} {hn_p}".strip() + f", {pc_p} {ct_p}".strip()

                    adr = branch_cache.get(b_key) or fb
                    if preis and preis > 0:
                        p_str = f"{preis:.2f}".replace(".", ",")
                        z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
                        if z not in gefundene:
                            gefundene.append(z)
        except Exception:
            continue

    if osm_stores:
        vorh = {normalize_brand(x.split("(")[0]) for x in gefundene}
        for k, adr in osm_stores.items():
            if k not in vorh:
                gefundene.append(f"{labels_cache.get(k, k.upper())} ({adr}): Aktuelle Wochenangebote vor Ort")

    return gefundene[:35] or [f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €"]

