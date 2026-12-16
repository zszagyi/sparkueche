import datetime
import json
import re
from google import genai
from helpers_extra import (
    erstelle_pdf,
    get_store_badge_html,
    render_share_box,
)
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

def format_day_card(txt: str) -> str:
    txt = re.sub(r"\s*(\**(?:👨‍🍳\s*)?Zubereitung\s*:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE)
    return re.sub(r"\s*(\**(?:🛒\s*)?Zutaten.*?:?\**)", r"\n\n\1", txt, flags=re.IGNORECASE).strip()

def render_wochenplan_mit_bildern(plan_text: str, on_swap_day=None):
    clean_plan = re.sub(r"\[IMG:\s*.*?\]", "", plan_text).strip()
    if "---TAG_START---" not in clean_plan:
        st.markdown(format_day_card(clean_plan.replace("---BILANZ_START---", "\n\n")))
        return
    parts = clean_plan.split("---TAG_START---")
    if parts[0].strip():
        st.markdown(parts[0].strip())
    for day_idx, raw_part in enumerate(parts[1:], start=1):
        if "---BILANZ_START---" in raw_part:
            day_txt, bilanz_txt = raw_part.split("---BILANZ_START---", 1)
            if day_txt.strip():
                with st.container(border=True):
                    st.markdown(format_day_card(day_txt))
                    if on_swap_day and st.button(f"🔄 Tag {day_idx} austauschen", key=f"btn_swap_day_{day_idx}"):
                        on_swap_day(day_idx, day_txt.strip())
            if bilanz_txt.strip():
                with st.container(border=True):
                    st.markdown(bilanz_txt.strip())
        elif raw_part.strip():
            with st.container(border=True):
                st.markdown(format_day_card(raw_part))
                if on_swap_day and st.button(f"🔄 Tag {day_idx} austauschen", key=f"btn_swap_day_{day_idx}"):
                    on_swap_day(day_idx, raw_part.strip())

def render_einkaufsliste_mit_logos(liste_text: str):
    tab_view, tab_check = st.tabs(["🏪 Übersicht mit Logos", "☑️ Interaktiv abhaken"])
    with tab_view:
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

    with tab_check:
        item_idx = 0
        for raw in liste_text.split("\n"):
            line = raw.strip()
            if not line:
                continue
            hdr = line.replace("**", "").replace("### ", "").replace("## ", "").replace("# ", "").lstrip("-*• ")
            badge = get_store_badge_html(hdr)
            if badge and "☐" not in line and "[ ]" not in line and "€" not in line:
                st.markdown(f"**{hdr}**")
            else:
                clean_item = line.replace("**", "").lstrip("-*•☐[] ").strip()
                if clean_item:
                    item_idx += 1
                    st.checkbox(clean_item, key=f"shop_chk_{item_idx}_{hash(clean_item) % 100000}")

@st.cache_data(ttl=86400, show_spinner=False)
def fetch_daily_offers_v44(datum_str: str) -> dict:
    api_key = st.secrets.get("GEMINI_API_KEY", "")
    if not api_key:
        return {}
    try:
        client = genai.Client(api_key=api_key)
        lite_list, flash_list = [], []
        for m in client.models.list():
            name = m.name.replace("models/", "")
            methods = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
            if methods and "generateContent" not in methods:
                continue
            if any(x in name for x in ["image", "audio", "tts", "embedding", "aqa", "2.5", "2.0", "1.5"]):
                continue
            if "lite" in name and "flash" in name:
                lite_list.append(name)
            elif "flash" in name:
                flash_list.append(name)
        models = sorted(lite_list, reverse=True) + sorted(flash_list, reverse=True) + ["gemini-flash-latest"]

        prompt = (
            f"Heute ist {datum_str}. Erstelle für jeden dieser deutschen Supermärkte "
            f"({', '.join(ALLE_SUPERMAERKTE)}) jeweils 4 realistische, aktuelle Wochenangebote "
            f"für Grundnahrungsmittel (Fleisch, Gemüse, Milchprodukte, Nudeln/Reis, Konserven) "
            f"mit exakter Packungsgröße und realistischem deutschen Angebotspreis in Euro. "
            f'Antworte ausschließlich als JSON-Objekt: {{"REWE": ["Hähnchenbrustfilet (500 g) – 4,49 €", ...]}}'
        )
        for mn in dict.fromkeys(models[:4]):
            try:
                resp = client.models.generate_content(model=mn, contents=prompt)
                m = re.search(r"\{.*\}", (resp.text or ""), re.DOTALL)
                if m:
                    data = json.loads(m.group(0))
                    if isinstance(data, dict) and len(data) >= 3:
                        return data
            except Exception:
                continue
    except Exception:
        pass
    return {}

def get_lokale_angebote(gewaehlte_maerkte: tuple = None):
    heute = datetime.date.today().isoformat()
    offers_map = fetch_daily_offers_v44(heute)
    selected = list(gewaehlte_maerkte) if gewaehlte_maerkte else list(ALLE_SUPERMAERKTE)
    out = []
    for markt in selected:
        items = offers_map.get(markt, [])
        if items:
            for it in items:
                out.append(f"{markt}: {it}")
        else:
            out.append(f"{markt}: Hähnchenbrustfilet (500 g) – 3,99 €")
            out.append(f"{markt}: Gemischtes Hackfleisch (500 g) – 2,99 €")
            out.append(f"{markt}: Speisekartoffeln (2,5 kg) – 1,99 €")
            out.append(f"{markt}: Spaghetti / Pasta (500 g) – 0,79 €")
    return out

def get_filial_adressen(plz: str = "", radius_km: int = 5):
    return {m.lower(): m for m in ALLE_SUPERMAERKTE}, ""
