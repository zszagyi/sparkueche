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


def calc_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = (
        math.sin(math.radians(lat2 - lat1) / 2) ** 2
        + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def format_day_card(txt):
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
        hdr = (
            line.replace("**", "")
            .replace("### ", "")
            .replace("## ", "")
            .replace("# ", "")
            .lstrip("-*• ")
        )
        badge = get_store_badge_html(hdr)
        if badge and "☐" not in line and "[ ]" not in line and "€" not in line:
            html_out += f'<div style="margin-top:14px; margin-bottom:6px; padding-bottom:6px; border-bottom:1px solid #EEE; display:flex; align-items:center; flex-wrap:wrap;">{badge}<strong style="font-size:15px; color:#111;">{hdr}</strong></div>'
        else:
            html_out += f'<div style="padding-left:6px; font-size:14px; color:#333; margin-bottom:3px;">{line.replace("**", "")}</div>'
    st.html(html_out + "</div>")


def rev_coord(lat, lon, plz, city):
    d = chr(46)
    try:
        r = requests.get(
            f"https://photon{d}komoot{d}io/reverse",
            params={"lat": lat, "lon": lon, "lang": "de"},
            headers={"User-Agent": "SparKuechePRO/63"},
            timeout=3,
        )
        if r.status_code == 200 and r.json().get("features"):
            p = r.json()["features"][0].get("properties", {})
            if p.get("street"):
                return (
                    f"{p['street']} {p.get('housenumber', '')}".strip()
                    + f", {p.get('postcode') or plz} {p.get('city') or p.get('town') or city}".strip()
                )
    except Exception:
        pass
    return f"{plz} {city}".strip()
@st.cache_data(ttl=86400)
def step1_get_real_stores_v63(plz: str, radius_km: int = 3):
    d = chr(46)
    stores, best_d, city, lat, lon, pending = {}, {}, "", None, None, {}
    hdrs = {"User-Agent": "SparKuechePRO/63 (zszagyi@gmail.com)"}
    try:
        zr = requests.get(f"https://api{d}zippopotam{d}us/de/{plz}", timeout=4)
        if zr.status_code == 200 and zr.json().get("places"):
            p0 = zr.json()["places"][0]
            lat, lon, city = (
                float(p0["latitude"]),
                float(p0["longitude"]),
                p0.get("place name", ""),
            )
    except Exception:
        pass

    if lat is not None:
        rm = int(radius_km * 1000)
        q = f'[out:json][timeout:10];(node["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon});way["shop"~"supermarket|discount|department_store|hypermarket"](around:{rm},{lat},{lon}););out center tags;'
        closed = (
            "disused:shop",
            "abandoned:shop",
            "was:shop",
            "demolished:shop",
            "end_date",
        )
        for op in [
            f"https://overpass-api{d}de/api/interpreter",
            f"https://overpass{d}kumi{d}systems/api/interpreter",
        ]:
            try:
                resp = requests.post(op, data={"data": q}, headers=hdrs, timeout=8)
                if resp.status_code == 200:
                    for el in resp.json().get("elements", []):
                        t = el.get("tags", {})
                        if any(t.get(k) for k in closed) or t.get("opening_hours") == "off":
                            continue
                        rn = (t.get("brand") or t.get("operator") or t.get("name") or "").strip()
                        k = (
                            normalize_brand(rn)
                            if normalize_brand(rn) in SUPERMARKET_KEYS
                            else normalize_brand(t.get("name", ""))
                        )
                        elat = el.get("lat") or el.get("center", {}).get("lat")
                        elon = el.get("lon") or el.get("center", {}).get("lon")
                        if k in SUPERMARKET_KEYS and elat and elon:
                            km = calc_km(lat, lon, float(elat), float(elon))
                            if km <= radius_km:
                                lbl = (t.get("brand") or t.get("name") or rn).strip()
                                if t.get("addr:street"):
                                    if k not in best_d or km < best_d[k]:
                                        best_d[k] = km
                                        stores[k] = (
                                            lbl,
                                            f"{t['addr:street']} {t.get('addr:housenumber', '')}".strip()
                                            + f", {t.get('addr:postcode', plz)} {t.get('addr:city', city)}".strip(),
                                        )
                                elif k not in pending or km < pending[k][0]:
                                    pending[k] = (
                                        km,
                                        lbl,
                                        float(elat),
                                        float(elon),
                                        t.get("addr:postcode", plz),
                                        t.get("addr:city", city),
                                    )
                    if stores or pending:
                        break
            except Exception:
                continue

    for k, (km, lbl, elat, elon, pc, ct) in pending.items():
        if k not in stores:
            stores[k] = (lbl, rev_coord(elat, elon, pc, ct))

    return stores, city


@st.cache_data(ttl=1800)
def step2_attach_offers_v63(plz: str, radius_km: int = 3):
    d = chr(46)
    real_stores, city = step1_get_real_stores_v63(plz, radius_km)
    fb = f"{plz} {city}".strip()
    offers_by_store = {k: [] for k in real_stores}
    hdrs = {
        "User-Agent": "Mozilla/5.0",
        "x-clientkey": "WU/RH+PMG2xDYzrNJghhzw==",
        "x-apikey": "8Kk+pmbf//P255P2/2+P255P2/2+P255P2/2+P255P2=",
    }
    for q in [
        "Hähnchen",
        "Hackfleisch",
        "Schwein",
        "Fisch",
        "Kartoffeln",
        "Pasta",
        "Reis",
        "Käse",
        "Gemüse",
        "Sahne",
        "Tomaten",
    ]:
        try:
            r = requests.get(
                f"https://api{d}marktguru{d}de/api/v1/offers/search",
                params={"as": "web", "limit": 8, "offset": 0, "q": q, "zipCode": plz},
                headers=hdrs,
                timeout=3,
            )
            if r.status_code == 200:
                for it in r.json().get("results", []):
                    laden = it.get("advertisers", [{}])[0].get("name", "").strip()
                    bk = normalize_brand(laden)
                    if bk not in SUPERMARKET_KEYS:
                        continue
                    if not real_stores:
                        br = it.get("nearestBranch") or it.get("branch") or it.get("store") or {}
                        if isinstance(br, dict) and br.get("street"):
                            dist_m = br.get("distance")
                            if dist_m is not None and (float(dist_m) / 1000.0) > radius_km:
                                continue
                            adr_b = f"{br.get('street', '')} {br.get('houseNumber', '')}".strip() + f", {br.get('zipCode') or plz} {br.get('city') or city}".strip()
                            offers_by_store.setdefault(bk, [])
                            real_stores[bk] = (laden, adr_b)
                    if bk in offers_by_store and it.get("price", 0) > 0:
                        p_str = f"{it['price']:.2f}".replace(".", ",")
                        prod_txt = f"{it.get('product', {}).get('name', q)} – {p_str} €"
                        if prod_txt not in offers_by_store[bk] and len(offers_by_store[bk]) < 4:
                            offers_by_store[bk].append(prod_txt)
        except Exception:
            continue

    result = []
    for bk, (lbl, adr) in real_stores.items():
        if offers_by_store.get(bk):
            for item_txt in offers_by_store[bk]:
                result.append(f"{lbl} ({adr}): {item_txt}")
        else:
            result.append(f"{lbl} ({adr}): Aktuelle Wochenangebote vor Ort")
    return result or [f"Supermärkte in {fb} (Umkreis {radius_km} km)"]


def get_lokale_angebote(postleitzahl: str, radius_km: int = 3):
    return step2_attach_offers_v63(postleitzahl, radius_km)

