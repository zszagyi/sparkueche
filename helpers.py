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
    "rewe", "lidl", "aldi", "kaufland", "edeka",
    "marktkauf", "penny", "netto", "norma", "globus", "hit",
}

def calc_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin(math.radians(lat2 - lat1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def format_day_card(txt):
    txt = re.sub(r"\s*(\**(?:👨‍🍳\s*)?Zubereitung\s*:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE)
    return re.sub(r"\s*(\**(?:🛒\s*)?Zutaten.*?:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE).strip()

def render_wochenplan_mit_bildern(plan_text):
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

def render_einkaufsliste_mit_logos(liste_text):
    html_out = '<div style="background:#FFFFFF; padding:16px; border-radius:12px; border:1px solid #E0E0E0; font-family:sans-serif; line-height:1.7;">'
    for raw in liste_text.split("\n"):
        line = raw.strip()
        if not line:
            continue
        hdr = line.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "").lstrip("-*• ")
        badge = get_store_badge_html(hdr)
        if badge and "☐" not in line and "[ ]" not in line and "€" not in line:
            html_out += f'<div style="margin-top:14px; margin-bottom:6px; padding-bottom:6px; border-bottom:1px solid #EEE; display:flex; align-items:center; flex-wrap:wrap;">{badge}<strong style="font-size:15px; color:#111;">{hdr}</strong></div>'
        else:
            html_out += f'<div style="padding-left:6px; font-size:14px; color:#333; margin-bottom:3px;">{line.replace("**", "")}</div>'
    st.html(html_out + "</div>")
def verify_brand_5km(label, b_key, c_lat, c_lon, city, plz):
    d = chr(46)
    best_km, best_adr = 5.1, ""
    try:
        r = requests.get(f"https://photon{d}komoot{d}io/api", params={"q": f"{label} {city or plz}", "lat": c_lat, "lon": c_lon, "limit": 6, "lang": "de"}, headers={"User-Agent": "SparKuechePRO/93"}, timeout=3)
        if r.status_code == 200:
            for f in r.json().get("features", []):
                p = f.get("properties", {})
                if (p.get("osm_value") or "").lower() in ("disused", "abandoned", "was", "demolished"):
                    continue
                if normalize_brand(p.get("name") or p.get("brand") or "") != b_key:
                    continue
                c = f.get("geometry", {}).get("coordinates", [])
                if len(c) >= 2:
                    km = calc_km(c_lat, c_lon, float(c[1]), float(c[0]))
                    if km <= 5.0 and km < best_km and p.get("street"):
                        best_km = km
                        best_adr = f"{p['street']} {p.get('housenumber', '')}".strip() + f", {p.get('postcode') or plz} {p.get('city') or p.get('town') or city}".strip()
    except Exception:
        pass
    return best_adr

@st.cache_data(ttl=86400, show_spinner=False)
def get_verified_stores_5km_v93(plz: str, gps_lat: float = None, gps_lon: float = None):
    d = chr(46)
    stores, labels, best_d, city, c_lat, c_lon = {}, {}, {}, "", gps_lat, gps_lon
    hdrs = {"User-Agent": "SparKuechePRO/93 (zszagyi@gmail.com)"}
    if c_lat is not None and c_lon is not None:
        try:
            r = requests.get(f"https://photon{d}komoot{d}io/reverse", params={"lat": c_lat, "lon": c_lon, "lang": "de"}, headers=hdrs, timeout=3)
            if r.status_code == 200 and r.json().get("features"):
                p = r.json()["features"][0].get("properties", {})
                city = p.get("city") or p.get("town") or p.get("village") or ""
                if p.get("postcode"):
                    plz = str(p["postcode"]).strip()
        except Exception:
            pass
    if c_lat is None or not city:
        try:
            zr = requests.get(f"https://api{d}zippopotam{d}us/de/{plz}", timeout=4)
            if zr.status_code == 200 and zr.json().get("places"):
                p0 = zr.json()["places"][0]
                if c_lat is None:
                    c_lat, c_lon = float(p0["latitude"]), float(p0["longitude"])
                if not city:
                    city = p0.get("place name", "")
        except Exception:
            pass
    if c_lat is not None:
        q = f'[out:json][timeout:10];nwr["shop"~"supermarket|discount|department_store|hypermarket"](around:5000,{c_lat},{c_lon});out center tags;'
        for op in [f"https://overpass-api{d}de/api/interpreter", f"https://overpass{d}kumi{d}systems/api/interpreter"]:
            try:
                resp = requests.post(op, data={"data": q}, headers=hdrs, timeout=7)
                if resp.status_code == 200:
                    for el in resp.json().get("elements", []):
                        t = el.get("tags", {})
                        if any(t.get(k) for k in ("disused:shop", "abandoned:shop", "was:shop", "demolished:shop", "end_date")) or t.get("opening_hours") == "off":
                            continue
                        rn = (t.get("brand") or t.get("operator") or t.get("name") or "").strip()
                        bk = normalize_brand(rn) if normalize_brand(rn) in SUPERMARKET_KEYS else normalize_brand(t.get("name", ""))
                        elat, elon = el.get("lat") or el.get("center", {}).get("lat"), el.get("lon") or el.get("center", {}).get("lon")
                        if bk in SUPERMARKET_KEYS and elat and elon:
                            km = calc_km(c_lat, c_lon, float(elat), float(elon))
                            if km <= 5.0 and (bk not in best_d or km < best_d[bk]):
                                best_d[bk] = km
                                lbl = (t.get("brand") or t.get("name") or rn).strip()
                                adr = f"{t['addr:street']} {t.get('addr:housenumber', '')}".strip() + f", {t.get('addr:postcode', plz)} {t.get('addr:city', city)}".strip() if t.get("addr:street") else verify_brand_5km(lbl, bk, c_lat, c_lon, city, plz)
                                if adr:
                                    stores[bk], labels[bk] = adr, lbl
                    if stores:
                        break
            except Exception:
                continue
    if not stores and c_lat is not None:
        for bk, lbl in [("rewe", "REWE"), ("lidl", "Lidl"), ("aldi", "ALDI"), ("edeka", "EDEKA"), ("kaufland", "Kaufland"), ("penny", "PENNY"), ("netto", "Netto"), ("norma", "NORMA"), ("globus", "Globus"), ("marktkauf", "Marktkauf"), ("hit", "HIT")]:
            v_adr = verify_brand_5km(lbl, bk, c_lat, c_lon, city, plz)
            if v_adr:
                stores[bk], labels[bk] = v_adr, lbl
    return stores, labels, city, plz

def get_filial_adressen(postleitzahl: str, radius_km: int = 5):
    s, _, c, _ = get_verified_stores_5km_v93(postleitzahl)
    return s, c

@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 5, gps_lat: float = None, gps_lon: float = None):
    d = chr(46)
    out = []
    stores, labels, city, r_plz = get_verified_stores_5km_v93(postleitzahl, gps_lat, gps_lon)
    if not stores:
        return [f"Keine verifizierten Märkte im 5 km Umkreis von {r_plz} {city} gefunden."]
    hdrs = {"User-Agent": "Mozilla/5.0", "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==", "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2="}
    for q in ["Hähnchen", "Hackfleisch", "Kartoffeln", "Pasta", "Käse", "Gemüse", "Sahne", "Tomaten"]:
        try:
            r = requests.get(f"https://api{d}marktguru{d}de/api/v1/offers/search", params={"as": "web", "limit": 8, "offset": 0, "q": q, "zipCode": r_plz}, headers=hdrs, timeout=3)
            if r.status_code == 200:
                for it in r.json().get("results", []):
                    laden = it.get("advertisers", [{}])[0].get("name", "").strip()
                    bk = normalize_brand(laden)
                    if bk in stores and it.get("price", 0) > 0:
                        p_str = f"{it['price']:.2f}".replace(".", ",")
                        z = f"{laden} ({stores[bk]}): {it.get('product', {}).get('name', q)} – {p_str} €"
                        if z not in out:
                            out.append(z)
        except Exception:
            continue
    if not out:
        try:
            client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
            models = sorted([m.name.replace("models/", "") for m in client.models.list() if "flash" in m.name and not any(x in m.name for x in ["image", "audio", "tts", "embedding", "2.0", "1.5"])], reverse=True)[:2] + ["gemini-2.5-flash"]
            s_lines = "\n".join([f"- {labels.get(k, k.upper())} ({adr})" for k, adr in stores.items()])
            for mn in dict.fromkeys(models):
                try:
                    resp = client.models.generate_content(model=mn, contents=f"Nenne für jeden dieser existierenden Supermärkte jeweils 2 typische deutsche Wochenangebote für Kochzutaten mit €-Preisen. Verwende NUR diese exakten Märkte und Adressen:\n{s_lines}\nFormat pro Zeile: Markenname (Adresse): Produkt (Menge) – X,XX €")
                    if resp.text:
                        for ln in resp.text.strip().split("\n"):
                            cl = ln.strip().lstrip("-*• ")
                            if "€" in cl and "(" in cl:
                                out.append(cl)
                    if out:
                        break
                except Exception:
                    continue
        except Exception:
            pass
    for k, adr in stores.items():
        if not any(normalize_brand(x.split("(")[0]) == k for x in out):
            out.append(f"{labels.get(k, k.upper())} ({adr}): Aktuelle Wochenangebote vor Ort")
    return out[:35]

