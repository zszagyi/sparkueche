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
def get_verified_branches_v80(postleitzahl: str, radius_km: int = 3):
    d = chr(46)
    stores_map, labels_map, best_dist, stadt_name = {}, {}, {}, ""
    try:
        zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
        if zr.status_code == 200 and zr.json().get("places"):
            stadt_name = zr.json()["places"][0].get("place name", "")
    except Exception:
        pass

    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    try:
        r = requests.get(
            f"https://api{d}marktguru{d}de/api/v1/branches",
            params={"as": "web", "zipCode": postleitzahl, "limit": 120, "offset": 0},
            headers=hdrs,
            timeout=6,
        )
        if r.status_code == 200:
            payload = r.json()
            rows = payload.get("results") if isinstance(payload, dict) else payload
            if isinstance(rows, list):
                for b in rows:
                    adv = b.get("advertiser") or b.get("retailer") or {}
                    raw_name = (adv.get("name") or b.get("advertiserName") or b.get("name") or "").strip()
                    key = normalize_brand(raw_name)
                    if key not in SUPERMARKET_KEYS:
                        continue
                    dist_m = b.get("distance")
                    km = (float(dist_m) / 1000.0) if dist_m is not None else 0.0
                    if dist_m is not None and km > radius_km:
                        continue
                    st_s = (b.get("street") or b.get("streetName") or b.get("address") or "").strip()
                    hn_s = str(b.get("houseNumber") or b.get("streetNumber") or "").strip()
                    pc_s = str(b.get("zipCode") or b.get("postalCode") or postleitzahl).strip()
                    ct_s = (b.get("city") or b.get("locality") or stadt_name).strip()
                    if not stadt_name and ct_s:
                        stadt_name = ct_s
                    if st_s and (key not in best_dist or km < best_dist[key]):
                        best_dist[key] = km
                        stores_map[key] = f"{st_s} {hn_s}".strip() + f", {pc_s} {ct_s}".strip()
                        labels_map[key] = raw_name
    except Exception:
        pass

    return stores_map, labels_map, stadt_name

def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
    adr, _, stadt = get_verified_branches_v80(postleitzahl, radius_km)
    return adr, stadt

@st.cache_data(ttl=1800)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
    d = chr(46)
    gefundene = []
    stores_map, labels_map, stadt_name = get_verified_branches_v80(postleitzahl, radius_km)
    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"
    queries = ["Hähnchen", "Hackfleisch", "Schwein", "Fisch", "Kartoffeln", "Pasta", "Reis", "Käse", "Gemüse", "Sahne", "Tomaten"]
    for begriff in queries:
        try:
            resp = requests.get(
                api_url,
                params={"as": "web", "limit": 10, "offset": 0, "q": begriff, "zipCode": postleitzahl},
                headers=hdrs,
                timeout=4,
            )
            if resp.status_code == 200:
                for item in resp.json().get("results", []):
                    laden = item.get("advertisers", [{}])[0].get("name", "").strip()
                    prod = item.get("product", {}).get("name", begriff)
                    beschr = item.get("description", "")
                    preis = item.get("price", 0.0)
                    b_key = normalize_brand(laden)
                    if b_key not in SUPERMARKET_KEYS:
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
                        if st_p and b_key not in stores_map:
                            stores_map[b_key] = f"{st_p} {hn_p}".strip() + f", {pc_p} {ct_p}".strip()
                            labels_map[b_key] = laden

                    if b_key not in stores_map:
                        continue

                    adr = stores_map[b_key]
                    if preis and preis > 0:
                        p_str = f"{preis:.2f}".replace(".", ",")
                        z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
                        if z not in gefundene:
                            gefundene.append(z)
        except Exception:
            continue

    vorhandene = {normalize_brand(x.split("(")[0]) for x in gefundene}
    for k, adr in stores_map.items():
        if k not in vorhandene:
            gefundene.append(f"{labels_map.get(k, k.upper())} ({adr}): Aktuelle Wochenangebote vor Ort")

    return gefundene[:35]

