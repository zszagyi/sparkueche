import streamlit as st

STRIPE_PAYMENT_LINK = "https://stripe.com"
PRO_UNLOCK_CODE = "SPAR2026"

def init_pro_state():
  if "is_pro" not in st.session_state:
    st.session_state.is_pro = False
  if "free_uses" not in st.session_state:
    st.session_state.free_uses = 0

  if st.query_params.get("pro") == PRO_UNLOCK_CODE:
    st.session_state.is_pro = True

def render_pro_sidebar_status():
  init_pro_state()
  st.sidebar.divider()
  if st.session_state.is_pro:
    st.sidebar.success("👑 **SparKüche PRO aktiv** (Unbegrenzt)")
  else:
    rem = max(0, 1 - st.session_state.free_uses)
    st.sidebar.info(f"🎁 Kostenlose Test-Planung: **{rem} von 1** verfügbar")
    with st.sidebar.expander("🔑 PRO-Code eingeben"):
      code_in = st.text_input(
          "Dein Freischalt-Code:", type="password", key="sb_pro_code"
      )
      if st.button("Freischalten", key="sb_unlock_btn", use_container_width=True):
        if code_in.strip().upper() == PRO_UNLOCK_CODE:
          st.session_state.is_pro = True
          st.rerun()
        else:
          st.error("Ungültiger Code.")

def render_app_install_guide():
  with st.expander("📲 SparKüche PRO als App auf dem Handy installieren (Kostenlos)", expanded=False):
    c_ios, c_and = st.columns(2)
    with c_ios:
      st.markdown("""
**🍎 iPhone / iPad (Safari):**
1. Öffne diese Seite im **Safari-Browser**.
2. Tippe unten in der Mitte auf das **Teilen-Symbol** (Quadrat mit Pfeil nach oben).
3. Scrolle nach unten und wähle **„Zum Home-Bildschirm“**.
4. Tippe oben rechts auf **„Hinzufügen“** – fertig!
""")
    with c_and:
      st.markdown("""
**🤖 Android (Chrome):**
1. Öffne diese Seite im **Chrome-Browser**.
2. Tippe oben rechts auf die **drei Punkte (⋮)**.
3. Wähle **„App installieren“** oder **„Zum Startbildschirm zufügen“**.
4. Bestätige mit **„Installieren“** – fertig!
""")

def render_paywall_box():
  with st.container(border=True):
    st.subheader("🔒 Deine kostenlose Test-Planung wurde bereits genutzt")
    st.markdown("""
Schalte **SparKüche PRO** jetzt dauerhaft frei – **einmalig nur 5,00 € (kein Abo, keine versteckten Kosten!)**:

* ✅ **Unbegrenzte Wochenpläne** mit KI-Kühlschrank-Erkennung
* ✅ **Alle 9 Länderküchen** (Deutsch, Ungarisch, Polnisch, Türkisch, Griechisch, Italienisch, Chinesisch, Bosnisch, Rumänisch)
* ✅ **Echte Supermarkt-Angebote & Filial-Adressen** in deiner PLZ
* ✅ **WhatsApp-Einkaufsliste & PDF-Export** zum Ausdrucken
* ✅ **Lebenslanger Zugriff** auf Handy, Tablet & PC
""")
    c_pay, c_code = st.columns((1.4, 1))
    with c_pay:
      st.link_button(
          "💳 Jetzt einmalig für 5,00 € freischalten (Kein Abo)",
          STRIPE_PAYMENT_LINK,
          type="primary",
          use_container_width=True,
      )
      st.caption("Sichere Zahlung via Stripe (PayPal, Apple Pay, Google Pay, Klarna, Karte). Nach der Zahlung wirst du automatisch freigeschaltet!")
    with c_code:
      st.markdown("**Bereits bezahlt?**")
      user_code = st.text_input("PRO-Code eingeben:", placeholder="z.B. SPAR2026", key="pw_code_in")
      if st.button("🔓 Sofort aktivieren", key="pw_unlock_btn", use_container_width=True):
        if user_code.strip().upper() == PRO_UNLOCK_CODE:
          st.session_state.is_pro = True
          st.success("PRO-Version aktiviert!")
          st.rerun()
        else:
          st.error("Falscher Code. Bitte prüfe deine Zahlungsbestätigung.")

