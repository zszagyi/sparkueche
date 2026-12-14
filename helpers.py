import json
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
def get_gemini_stores_v2(postleitzahl: str, radius_km: int = 3):
    import json
    from google import genai

    d = chr(46)
    adressen_map, stadt_name = {}, ""
    try:
        zr = requests.get(f"https://api{d}zippopotam{d}us/de/{postleitzahl}", timeout=4)
        if zr.status_code == 200 and zr.json().get("places"):
            stadt_name = zr.json()["places"][0].get("place name", "")
    except Exception:
        pass

    try:
        client = genai.Client(api_key=st.secrets["GEMINI_API_KEY"])
        models = sorted(
            [
                m.name.replace("models/", "")
                for m in client.models.list()
                if "flash" in m.name and not any(x in m.name for x in ["image", "audio", "tts", "embedding", "aqa"])
            ],
            reverse=True,
        )[:3] + ["gemini-2.5-flash"]

        prompt = (
            f"Liste alle aktuell geöffneten Supermärkte und Discounter "
            f"(REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus, HIT) "
            f"im Umkreis von {radius_km} km um die deutsche PLZ {postleitzahl} ({stadt_name}) auf. "
            f"Nur real existierende Filialen mit echter Straße, Hausnummer, PLZ und Ort! Keine geschlossenen Märkte! "
            f'Antworte ausschließlich als JSON-Objekt: {{"Markenname": "Straße Hausnummer, PLZ Ort"}}'
        )
        for mn in dict.fromkeys(models):
            try:
                resp = client.models.generate_content(model=mn, contents=prompt)
                m = re.search(r"\{.*\}", (resp.text or ""), re.DOTALL)
                if m:
                    for k, v in json.loads(m.group(0)).items():
                        bk = normalize_brand(k)
                        if bk and isinstance(v, str) and v.strip():
                            adressen_map[bk] = v.strip()
                if adressen_map:
                    break
            except Exception:
                continue
    except Exception:
        pass

    return adressen_map, stadt_name


def get_filial_adressen(postleitzahl: str, radius_km: int = 3):
    return get_gemini_stores_v2(postleitzahl, radius_km)


@st.cache_data(ttl=1800, show_spinner=False)
def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
    d = chr(46)
    gefundene = []
    adressen_cache, stadt_name = get_gemini_stores_v2(postleitzahl, radius_km)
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
                params={"as": "web", "limit": 8, "offset": 0, "q": begriff, "zipCode": postleitzahl},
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
                    if adressen_cache and b_key not in adressen_cache:
                        continue
                    adr = adressen_cache.get(b_key) or fb
                    if preis and preis > 0:
                        p_str = f"{preis:.2f}".replace(".", ",")
                        z = f"{laden} ({adr}): {prod}" + (f" ({beschr[:35]})" if beschr else "") + f" – {p_str} €"
                        if z not in gefundene:
                            gefundene.append(z)
        except Exception:
            continue

    if adressen_cache:
        vorh = {normalize_brand(x.split("(")[0]) for x in gefundene}
        for k, adr in adressen_cache.items():
            if k not in vorh:
                gefundene.append(f"{k.upper()} ({adr}): Aktuelle Wochenangebote vor Ort")

    return gefundene[:35] or [f"Lidl ({fb}): Hähnchenbrustfilet (500g) – 3,99 €"]
