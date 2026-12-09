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
import re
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

DISH_STYLES = [
    (("hähnchen", "chicken", "huhn", "pute", "tavuk", "csirke"), ("#FFF3E0", "#E65100", "🍗", "GEFLÜGEL")),
    (("gulasch", "goulash", "rind", "hack", "köfte", "pörkölt", "beef"), ("#FFEBEE", "#B71C1C", "🥘", "HERZHAFT")),
    (("pasta", "spaghetti", "nudel", "auflauf", "börek", "pierogi"), ("#FFFDE7", "#F57F17", "🍝", "PASTA & OFEN")),
    (("kartoffel", "potato", "krumpli", "eintopf", "suppe", "soup"), ("#E8F5E9", "#1B5E20", "🍲", "EINTOPF")),
]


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


def render_dish_svg_card(title_line: str):
  low = title_line.lower()
  bg_col, acc_col, emoji, category = ("#E3F2FD", "#0D47A1", "🍽️", "TAGESMENÜ")
  for keywords, style in DISH_STYLES:
    if any(k in low for k in keywords):
      bg_col, acc_col, emoji, category = style
      break
  tag_match = re.search(r"Tag\s*(\d+)", title_line, re.IGNORECASE)
  tag_label = f"TAG {tag_match.group(1)}" if tag_match else "MENÜ"
  st.html(
      f'<div style="background:{bg_col}; border:2px solid {acc_col};'
      " border-radius:14px; padding:14px; text-align:center;"
      f' font-family:sans-serif;"><div style="background:{acc_col};'
      " color:#FFFFFF; font-weight:800; font-size:12px; padding:4px 8px;"
      f' border-radius:6px; letter-spacing:1px; margin-bottom:10px;">{tag_label}</div>'
      f'<div style="font-size:46px; line-height:1.2; margin:6px 0;">{emoji}</div>'
      f'<div style="color:{acc_col}; font-weight:800; font-size:11px;'
      f' margin-top:8px; letter-spacing:0.5px;">{category}</div></div>'
  )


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

