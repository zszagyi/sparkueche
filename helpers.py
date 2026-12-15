import re
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    get_total_visitors,
    render_share_box,
)
import requests
import streamlit as st

ALLE_SUPERMAERKTE = [
    "REWE",
    "Lidl",
    "ALDI",
    "Kaufland",
    "EDEKA",
    "Marktkauf",
    "PENNY",
    "Netto",
    "NORMA",
    "Globus",
    "HIT",
]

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
@st.cache_data(ttl=3600, show_spinner=False)
def get_lokale_angebote(gewaehlte_maerkte: tuple = None):
    from concurrent.futures import ThreadPoolExecutor

    d = chr(46)
    selected = list(gewaehlte_maerkte) if gewaehlte_maerkte else list(ALLE_SUPERMAERKTE)
    allowed = {detect_chain(m)[0] for m in selected if detect_chain(m)[0]}
    if not allowed:
        allowed = {detect_chain(m)[0] for m in ALLE_SUPERMAERKTE}

    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    api_url = f"https://api{d}marktguru{d}de/api/v1/offers/search"

    def fetch_q(q: str):
        items = []
        try:
            r = requests.get(
                api_url,
                params={"as": "web", "limit": 20, "offset": 0, "q": q, "zipCode": "44359"},
                headers=hdrs,
                timeout=4,
            )
            if r.status_code == 200:
                for it in r.json().get("results", []):
                    laden = it.get("advertisers", [{}])[0].get("name", "").strip()
                    bk, lbl = detect_chain(laden)
                    if not bk or bk not in allowed:
                        continue
                    preis = it.get("price", 0)
                    if preis and preis > 0:
                        p_str = f"{preis:.2f}".replace(".", ",")
                        prod = it.get("product", {}).get("name", q).strip()
                        beschr = (it.get("description") or "").strip()
                        info = f" ({beschr[:30]})" if beschr else ""
                        items.append(f"{lbl}: {prod}{info} – {p_str} €")
        except Exception:
            pass
        return items

    queries = [
        "Hähnchen", "Hackfleisch", "Schnitzel", "Wurst",
        "Kartoffeln", "Tomaten", "Paprika", "Gemüse",
        "Käse", "Milch", "Sahne", "Butter", "Joghurt",
        "Nudeln", "Reis", "Brot", "Eier", "Öl",
    ] + [m for m in selected if detect_chain(m)[0]]

    out = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        for res in ex.map(fetch_q, list(dict.fromkeys(queries))):
            for line in res:
                if line not in out:
                    out.append(line)

    return out[:60]

def get_filial_adressen(plz: str = "", radius_km: int = 5):
    return {detect_chain(m)[0]: m for m in ALLE_SUPERMAERKTE}, ""
