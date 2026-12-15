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
def get_plz_city_v17(plz: str) -> str:
    d = chr(46)
    try:
        r = requests.get(f"https://api{d}zippopotam{d}us/de/{plz}", timeout=4)
        if r.status_code == 200 and r.json().get("places"):
            return r.json()["places"][0].get("place name", "").strip()
    except Exception:
        pass
    return ""

def get_stores_gemini_v17(plz: str):
    import json
    from google import genai

    stores = {}
    city = get_plz_city_v17(plz)
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        st.sidebar.warning("⚠️ GEMINI_API_KEY fehlt in Secrets.")
        return stores, city

    try:
        client = genai.Client(api_key=api_key)
        live_flash = [
            m.name.replace("models/", "")
            for m in client.models.list()
            if "flash" in m.name
            and not any(x in m.name for x in ["image", "audio", "tts", "embedding", "aqa", "2.5", "2.0", "1.5"])
        ]
        models = sorted(live_flash, reverse=True)[:4] + ["gemini-flash-latest"]

        prompt = (
            f"Liste alle real existierenden, aktuell geöffneten Supermärkte und Discounter "
            f"(aus: REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus, HIT) "
            f"im Umkreis von 5 km um die deutsche Postleitzahl {plz} ({city}) auf. "
            f"WICHTIG: Gib für jede Filiale die echte Straße, Hausnummer, die EIGENE Postleitzahl der Filiale "
            f"(nicht {plz}, falls die Filiale in einem Nachbarbezirk liegt!) und den Ort an. "
            f"Keine erfundenen oder geschlossenen Märkte! "
            f'Antworte ausschließlich als JSON-Objekt: {{"Markenname": "Straße Hausnummer, PLZ Ort"}}'
        )
        last_err = ""
        for mn in dict.fromkeys(models):
            try:
                resp = client.models.generate_content(model=mn, contents=prompt)
                m = re.search(r"\{.*\}", (resp.text or ""), re.DOTALL)
                if m:
                    for k, v in json.loads(m.group(0)).items():
                        bk = normalize_brand(k)
                        if bk in SUPERMARKET_KEYS and isinstance(v, str) and len(v.strip()) > 8:
                            stores[bk] = v.strip()
                if stores:
                    break
            except Exception as err:
                last_err = f"{mn}: {err}"
                continue
        if not stores and last_err:
            st.sidebar.warning(f"Gemini-Info: {last_err[:120]}")
    except Exception as e:
        st.sidebar.warning(f"API-Info: {str(e)[:120]}")

    return stores, city

def get_filial_adressen(plz: str, radius_km: int = 5):
    return get_stores_gemini_v17(plz)

@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(plz: str, radius_km: int = 5):
    d = chr(46)
    out = []
    stores, city = get_stores_gemini_v17(plz)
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

