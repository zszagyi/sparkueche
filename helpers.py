import math
import re
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    get_total_visitors,
    render_share_box,
)
import requests
import streamlit as st

CHAIN_RULES = [
    ("rewe", "REWE", ["rewe"]),
    ("lidl", "Lidl", ["lidl"]),
    ("aldi", "ALDI", ["aldi"]),
    ("kaufland", "Kaufland", ["kaufland"]),
    ("edeka", "EDEKA", ["edeka", "e center", "ecenter"]),
    ("marktkauf", "Marktkauf", ["marktkauf"]),
    ("penny", "PENNY", ["penny"]),
    ("netto", "Netto", ["netto"]),
    ("norma", "NORMA", ["norma"]),
    ("globus", "Globus", ["globus"]),
    ("hit", "HIT", ["hit"]),
]

def detect_chain(raw_name: str):
    low = (raw_name or "").lower().strip()
    if not low:
        return "", ""
    for key, label, tokens in CHAIN_RULES:
        for tok in tokens:
            if tok == "hit":
                if re.search(r"\bhit\b", low):
                    return key, label
            elif tok in low:
                return key, label
    return "", ""

def calc_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin(math.radians(lat2 - lat1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def format_day_card(txt: str) -> str:
    txt = re.sub(r"\s*(\**(?:👨‍🍳\s*)?Zubereitung\s*:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE)
    return re.sub(r"\s*(\**(?:🛒\s*)?Zutaten.*?:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE).strip()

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
        hdr = line.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "").lstrip("-*• ")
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
def get_stores_clean_v34(plz: str):
    import json
    from google import genai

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
        st.sidebar.error("HIBA: Nincs GEMINI_API_KEY a Secrets-ben!")
        return stores, city

    try:
        client = genai.Client(api_key=api_key)
        live_models = [
            m.name.replace("models/", "")
            for m in client.models.list()
            if "flash" in m.name
            and not any(x in m.name for x in ["image", "audio", "tts", "embedding", "aqa", "2.0", "1.5"])
        ]
        models = sorted(live_models, reverse=True)[:4] + ["gemini-3-flash-preview", "gemini-3.1-flash-lite-preview"]

        prompt = (
            f"Nenne alle real existierenden Supermärkte und Discounter "
            f"(REWE, Lidl, ALDI, Kaufland, EDEKA, Marktkauf, PENNY, Netto, NORMA, Globus, HIT) "
            f"im Umkreis von 5 km um die deutsche Postleitzahl {plz} ({city}). "
            f"Gib für jede Filiale Straße, Hausnummer, die EIGENE Postleitzahl der Filiale "
            f"(nicht {plz}, falls die Filiale in einem Nachbarbezirk liegt!) und den Ort an. "
            f'Antworte ausschließlich als JSON: {{"Markenname": "Straße Hausnummer, PLZ Ort"}}'
        )
        last_err = ""
        for mn in dict.fromkeys(models):
            try:
                resp = client.models.generate_content(model=mn, contents=prompt)
                m = re.search(r"\{.*\}", (resp.text or ""), re.DOTALL)
                if m:
                    for k, v in json.loads(m.group(0)).items():
                        bk, _ = detect_chain(k)
                        if bk and isinstance(v, str) and len(v.strip()) > 8:
                            stores[bk] = v.strip()
                if stores:
                    break
            except Exception as err:
                last_err = f"{mn}: {err}"
                continue
        if not stores:
            st.sidebar.error(f"Üres válasz ({models[:2]}): {last_err[:150]}")
    except Exception as e:
        st.sidebar.error(f"Kliens hiba: {str(e)[:150]}")

    return stores, city

def get_filial_adressen(plz: str, radius_km: int = 5):
    return get_stores_clean_v34(plz)

def get_lokale_angebote(plz: str, radius_km: int = 5):
    d = chr(46)
    out = []
    stores, city = get_stores_clean_v34(plz)
    fb = f"{plz} {city}".strip()
    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    for q in ["REWE", "Lidl", "ALDI", "EDEKA", "Kaufland", "PENNY", "Netto", "NORMA", "Globus", "Hähnchen", "Hackfleisch"]:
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
                    bk, lbl = detect_chain(laden)
                    if not bk or (stores and bk not in stores):
                        continue
                    adr = stores.get(bk) or fb
                    if it.get("price", 0) > 0:
                        p_str = f"{it['price']:.2f}".replace(".", ",")
                        z = f"{lbl} ({adr}): {it.get('product', {}).get('name', q)} – {p_str} €"
                        if z not in out:
                            out.append(z)
        except Exception:
            continue

    for bk, adr in stores.items():
        if not any(detect_chain(x.split("(")[0])[0] == bk for x in out):
            out.append(f"{bk.upper()} ({adr}): Aktuelle Wochenangebote vor Ort")

    return out[:35] or [f"Supermärkte in {fb} (Umkreis 5 km)"]

