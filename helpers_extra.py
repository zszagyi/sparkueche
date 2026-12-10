import re
import urllib.parse
from fpdf import FPDF
import requests
import streamlit as st

SITE_LINK = "https://sparkueche-de." + "streamlit.app/"

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

def render_share_box(location_key: str, app_url: str = SITE_LINK):
  d = chr(46)
  target = app_url or SITE_LINK
  share_txt = (
      "🛒 Mega Tipp zum Geldsparen! Mit SparKüche PRO plane ich meinen"
      " Wochenplan aus Kühlschrank-Resten & echten Supermarkt-Angeboten:"
      f" {target}"
  )
  enc_url = urllib.parse.quote(target)
  enc_txt = urllib.parse.quote(share_txt)
  wa_url = f"https://api{d}whatsapp{d}com/send?text={enc_txt}"
  fb_url = f"https://www{d}facebook{d}com/sharer/sharer.php?u={enc_url}&quote={enc_txt}"
  msgr_url = f"fb-messenger://share/?link={enc_url}"

  c1, c2 = st.columns(2)
  with c1:
    st.link_button("🟢 WhatsApp", wa_url, use_container_width=True)
    st.link_button("💬 Messenger", msgr_url, use_container_width=True)
  with c2:
    st.link_button("🔵 Facebook", fb_url, use_container_width=True)
    if st.button("📸 Instagram", key=f"ig_{location_key}", use_container_width=True):
      st.session_state[f"show_ig_{location_key}"] = not st.session_state.get(f"show_ig_{location_key}", False)

  if st.session_state.get(f"show_ig_{location_key}", False):
    st.caption("Text kopieren & in deiner Instagram Story / DM einfügen:")
    st.code(share_txt, language=None)

def erstelle_pdf(wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for o, n in [("**", ""), ("### ", ""), ("## ", ""), ("# ", ""), ("☐", "[ ]"), ("€", "EUR"), ("–", "-")]:
      txt = txt.replace(o, n)
    return re.sub(r"[^\x00-\xff]", "", txt).encode("latin-1", "replace").decode("latin-1").strip()

  for title, content, fsize, lh in [(f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})", wochenplan_text, 10, 6), ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7)]:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lh, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())

@st.cache_resource
def get_fallback_counter():
  return {"db": 0}

def get_total_visitors(is_new_visit: bool) -> int:
  d = chr(46)
  fb = get_fallback_counter()
  if is_new_visit:
    fb["db"] += 1
    try:
      r = requests.get(f"https://api{d}counterapi{d}dev/v1/sparkueche_de_pro/visits/up", timeout=2)
      if r.status_code == 200:
        val = r.json().get("count")
        if isinstance(val, int) and val > 0:
          st.session_state.cloud_visits = val
    except Exception:
      pass

  if "cloud_visits" not in st.session_state:
    try:
      r = requests.get(f"https://api{d}counterapi{d}dev/v1/sparkueche_de_pro/visits", timeout=2)
      if r.status_code == 200:
        val = r.json().get("count")
        if isinstance(val, int) and val > 0:
          st.session_state.cloud_visits = val
    except Exception:
      pass

  return st.session_state.get("cloud_visits", fb["db"])
import re
import urllib.parse
from fpdf import FPDF
import requests
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

def render_share_box(location_key: str, app_url: str = "https://streamlit.app"):
  d = chr(46)
  share_txt = (
      "🛒 Mega Tipp zum Geldsparen! Mit SparKüche PRO plane ich meinen"
      " Wochenplan aus Kühlschrank-Resten & echten Supermarkt-Angeboten:"
      f" {app_url}"
  )
  enc_url = urllib.parse.quote(app_url)
  enc_txt = urllib.parse.quote(share_txt)
  wa_url = f"https://api{d}whatsapp{d}com/send?text={enc_txt}"
  fb_url = f"https://www{d}facebook{d}com/sharer/sharer.php?u={enc_url}&quote={enc_txt}"
  msgr_url = f"fb-messenger://share/?link={enc_url}"

  c1, c2 = st.columns(2)
  with c1:
    st.link_button("🟢 WhatsApp", wa_url, use_container_width=True)
    st.link_button("💬 Messenger", msgr_url, use_container_width=True)
  with c2:
    st.link_button("🔵 Facebook", fb_url, use_container_width=True)
    if st.button("📸 Instagram", key=f"ig_{location_key}", use_container_width=True):
      st.session_state[f"show_ig_{location_key}"] = not st.session_state.get(f"show_ig_{location_key}", False)

  if st.session_state.get(f"show_ig_{location_key}", False):
    st.caption("Text kopieren & in deiner Instagram Story / DM einfügen:")
    st.code(share_txt, language=None)

def erstelle_pdf(wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for o, n in [("**", ""), ("### ", ""), ("## ", ""), ("# ", ""), ("☐", "[ ]"), ("€", "EUR"), ("–", "-")]:
      txt = txt.replace(o, n)
    return re.sub(r"[^\x00-\xff]", "", txt).encode("latin-1", "replace").decode("latin-1").strip()

  for title, content, fsize, lh in [(f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})", wochenplan_text, 10, 6), ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7)]:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lh, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())

@st.cache_resource
def get_fallback_counter():
  return {"db": 0}

def get_total_visitors(is_new_visit: bool) -> int:
  d = chr(46)
  fb = get_fallback_counter()
  if is_new_visit:
    fb["db"] += 1
    try:
      r = requests.get(f"https://api{d}counterapi{d}dev/v1/sparkueche_de_pro/visits/up", timeout=2)
      if r.status_code == 200:
        val = r.json().get("count")
        if isinstance(val, int) and val > 0:
          st.session_state.cloud_visits = val
    except Exception:
      pass

  if "cloud_visits" not in st.session_state:
    try:
      r = requests.get(f"https://api{d}counterapi{d}dev/v1/sparkueche_de_pro/visits", timeout=2)
      if r.status_code == 200:
        val = r.json().get("count")
        if isinstance(val, int) and val > 0:
          st.session_state.cloud_visits = val
    except Exception:
      pass

  return st.session_state.get("cloud_visits", fb["db"])
import re
import urllib.parse
from fpdf import FPDF
import streamlit as st

BADGES = {
    "lidl": ("#0050AA", "#FFF000", "2px solid #E60A14", "LIDL"),
    "aldi": ("#001E78", "#FFFFFF", "2px solid #F39200", "ALDI"),
    "rewe": ("#CC071E", "#FFFFFF", "none", "REWE"),
    "edeka": ("#FFE500", "#005AA9", "1px solid #005AA9", "EDEKA"),
    "netto": ("#FFE500", "#D4001A", "none", "NETTO"),
    "penny": ("#CD1414", "#FFE500", "none", "PENNY"),
    "kaufland": ("#E10915", "#FFFFFF", "none", "KAUFLAND"),
}

def normalize_brand(name: str) -> str:
  low = name.lower()
  for b in ["lidl", "aldi", "rewe", "edeka", "netto", "penny", "kaufland"]:
    if b in low:
      return b
  if any(x in low for x in ["e-center", "e center", "marktkauf"]):
    return "edeka"
  return low.split()[0] if low.split() else ""

def get_store_badge_html(line_text: str):
  brand = normalize_brand(line_text)
  if brand in BADGES:
    bg, fg, brd, label = BADGES[brand]
    return (
        f'<span style="background:{bg}; color:{fg}; border:{brd}; padding:2px'
        " 8px; border-radius:6px; font-weight:900; font-size:13px;"
        f' margin-right:8px;">{label}</span>'
    )
  return ""

def render_share_box(location_key: str, app_url: str = "https://sparkueche-de.streamlit.app"):
  d = chr(46)
  share_txt = (
      "🛒 Mega Tipp zum Geldsparen! Mit SparKüche PRO plane ich meinen"
      " Wochenplan aus Kühlschrank-Resten & echten Supermarkt-Angeboten:"
      f" {app_url}"
  )
  enc_url = urllib.parse.quote(app_url)
  enc_txt = urllib.parse.quote(share_txt)
  wa_url = f"https://api{d}whatsapp{d}com/send?text={enc_txt}"
  fb_url = f"https://www{d}facebook{d}com/sharer/sharer.php?u={enc_url}&quote={enc_txt}"
  msgr_url = f"fb-messenger://share/?link={enc_url}"

  c1, c2 = st.columns(2)
  with c1:
    st.link_button("🟢 WhatsApp", wa_url, use_container_width=True)
    st.link_button("💬 Messenger", msgr_url, use_container_width=True)
  with c2:
    st.link_button("🔵 Facebook", fb_url, use_container_width=True)
    if st.button("📸 Instagram", key=f"ig_{location_key}", use_container_width=True):
      st.session_state[f"show_ig_{location_key}"] = not st.session_state.get(f"show_ig_{location_key}", False)

  if st.session_state.get(f"show_ig_{location_key}", False):
    st.caption("Text kopieren & in deiner Instagram Story / DM einfügen:")
    st.code(share_txt, language=None)

def erstelle_pdf(wochenplan_text: str, einkaufsliste_text: str, postleitzahl: str):
  pdf = FPDF()
  pdf.set_margins(15, 15, 15)
  pdf.set_auto_page_break(auto=True, margin=15)

  def clean(txt):
    txt = re.sub(r"\[IMG:\s*.*?\]", "", txt)
    for o, n in [("**", ""), ("### ", ""), ("## ", ""), ("# ", ""), ("☐", "[ ]"), ("€", "EUR"), ("–", "-")]:
      txt = txt.replace(o, n)
    return re.sub(r"[^\x00-\xff]", "", txt).encode("latin-1", "replace").decode("latin-1").strip()

  for title, content, fsize, lh in [(f"SparKueche PRO - Wochenplan (PLZ {postleitzahl})", wochenplan_text, 10, 6), ("Einkaufsliste zum Abhaken", einkaufsliste_text, 11, 7)]:
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 15)
    pdf.cell(pdf.epw, 10, clean(title), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "", fsize)
    for line in content.split("\n"):
      c = clean(line)
      if c and c != "---":
        pdf.set_x(15)
        pdf.multi_cell(pdf.epw, lh, c, new_x="LMARGIN", new_y="NEXT")
      else:
        pdf.ln(3)
  return bytes(pdf.output())
