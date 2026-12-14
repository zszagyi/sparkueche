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
def get_stores_within_5km_gps(postleitzahl: str, gps_lat: float = None, gps_lon: float = None):
    d = chr(46)
    stores_map, labels_map, best_dist, stadt_name = {}, {}, {}, ""
    c_lat, c_lon = gps_lat, gps_lon
    hdrs = {"User-Agent": "SparKuechePRO_GPS/86.0 (zszagyi@gmail.com)"}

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

    if c_lat is None or c_lon is None:
        try:
            zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
            if zr.status_code == 200 and zr.json().get("places"):
                p0 = zr.json()["places"][0]
                c_lat, c_lon = float(p0["latitude"]), float(p0["longitude"])
                stadt_name = p0.get("place name", "")
        except Exception:
            pass

    if c_lat is not None:
        q = f'[out:json][timeout:10];nwr["shop"~"supermarket|discount|department_store|hypermarket"](around:5000,{c_lat},{c_lon});out center tags;'
        closed = ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")
        for op_url in [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]:
            try:
                resp = requests.post(op_url, data={"data": q}, headers=hdrs, timeout=7)
                if resp.status_code == 200:
                    for el in resp.json().get("elements", []):
                        t = el.get("tags", {})
                        if any(t.get(ck) for ck in closed) or t.get("opening_hours") == "off":
                            continue
                        rn = (t.get("brand") or t.get("operator") or t.get("name") or "").strip()
                        bk = normalize_brand(rn) if normalize_brand(rn) in SUPERMARKET_KEYS else normalize_brand(t.get("name", ""))
                        if bk not in SUPERMARKET_KEYS:
                            continue
                        elat = el.get("lat") or el.get("center", {}).get("lat")
                        elon = el.get("lon") or el.get("center", {}).get("lon")
                        if not (elat and elon):
                            continue
                        km = calc_km(c_lat, c_lon, float(elat), float(elon))
                        if km <= 5.0 and (bk not in best_dist or km < best_dist[bk]):
                            best_dist[bk] = km
                            st_s = t.get("addr:street", "").strip()
                            hn_s = t.get("addr:housenumber", "").strip()
                            pc_s = t.get("addr:postcode", postleitzahl).strip()
                            or_s = t.get("addr:city", stadt_name).strip()
                            if not stadt_name and or_s:
                                stadt_name = or_s
                            stores_map[bk] = f"{st_s} {hn_s}, {pc_s} {or_s}".strip(", ") if st_s else f"{pc_s} {or_s}".strip()
                            labels_map[bk] = (t.get("brand") or t.get("name") or rn).strip()
                    if stores_map:
                        break
            except Exception:
                continue

    return stores_map, labels_map, stadt_name, postleitzahl

def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
    stores_map, _, stadt_name, _ = get_stores_within_5km_gps(postleitzahl)
    return stores_map, stadt_name

def get_lokale_angebote(postleitzahl: str, radius_km: int = 5, gps_lat: float = None, gps_lon: float = None):
    d = chr(46)
    gefundene = []
    stores_map, labels_map, stadt_name, resolved_plz = get_stores_within_5km_gps(postleitzahl, gps_lat, gps_lon)
    fb = f"{resolved_plz} {stadt_name}".strip()

    hdrs = {"User-Agent": "Mozilla/5.0", "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==", "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2="}
    for q in ["Hähnchen", "Hackfleisch", "Kartoffeln", "Pasta", "Käse", "Gemüse", "Sahne", "Tomaten"]:
        try:
            r = requests.get(f"https://api{d}marktguru{d}de/api/v1/offers/search", params={"as": "web", "limit": 8, "offset": 0, "q": q, "zipCode": resolved_plz}, headers=hdrs, timeout=3)
            if r.status_code == 200:
                for it in r.json().get("results", []):
                    laden = it.get("advertisers", [{}])[0].get("name", "").strip()
                    bk = normalize_brand(laden)
                    if bk not in SUPERMARKET_KEYS:
                        continue
                    if stores_map and bk not in stores_map:
                        continue
                    adr = stores_map.get(bk) or fb
                    if it.get("price", 0) > 0:
                        p_str = f"{it['price']:.2f}".replace(".", ",")
                        z = f"{laden} ({adr}): {it.get('product', {}).get('name', q)} – {p_str} €"
                        if z not in gefundene:
                            gefundene.append(z)
        except Exception:
            continue

    if not gefundene:
        try:
            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
            models = sorted([m.name.replace("models/", "") for m in client.models.list() if "flash" in m.name and not any(x in m.name for x in ["image", "audio", "tts", "embedding", "2.0", "1.5"])], reverse=True)[:2] + ["gemini-2.5-flash"]
            coord_hint = f" (GPS: {gps_lat:.5f}, {gps_lon:.5f})" if (gps_lat and gps_lon) else ""
            if stores_map:
                store_lines = "\n".join([f"- {labels_map.get(k, k.upper())} ({adr})" for k, adr in stores_map.items()])
                prompt = f"Nenne für jeden dieser existierenden Supermärkte jeweils 2 typische deutsche Wochenangebote mit realistischen €-Preisen. Verwende NUR diese exakten Märkte und Adressen:\n{store_lines}\nFormat pro Zeile: Markenname (Adresse): Produkt (Menge) – X,XX €"
            else:
                prompt = f"Liste die im 5 km Umkreis um PLZ {resolved_plz} ({stadt_name}){coord_hint} real existierenden und aktuell geöffneten Supermärkte (aus: REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus, HIT) mit echter Straße, Hausnummer, PLZ, Ort und je 1 typischen Wochenangebot auf. Keine erfundenen oder geschlossenen Märkte! Format pro Zeile: Markenname (Straße Hausnummer, PLZ Ort): Produkt (Menge) – X,XX €"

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

    for k, adr in stores_map.items():
        if not any(normalize_brand(x.split("(")[0]) == k for x in gefundene):
            gefundene.append(f"{labels_map.get(k, k.upper())} ({adr}): Aktuelle Wochenangebote vor Ort")

    return gefundene[:35] or [f"REWE ({fb}): Aktuelle Wochenangebote", f"Lidl ({fb}): Aktuelle Wochenangebote", f"ALDI ({fb}): Aktuelle Wochenangebote", f"Netto ({fb}): Aktuelle Wochenangebote"]

