import streamlit as st
import streamlit.components.v1 as components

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
  with st.expander("📲 SparKüche PRO als App auf das Handy laden (iPhone & Android)", expanded=False):
    components.html(
        """
        <div style="font-family:sans-serif; text-align:center; padding:6px;">
          <button id="installAppBtn" style="
            background: linear-gradient(135deg, #1B5E20 0%, #2E7D32 100%);
            color: white; border: none; padding: 12px 22px; border-radius: 12px;
            font-size: 15px; font-weight: 700; cursor: pointer;
            box-shadow: 0 4px 12px rgba(27,94,32,0.25); width: 100%; max-width: 420px;">
            📲 Jetzt direkt als App installieren (Android / PC)
          </button>
          <p id="installHint" style="font-size:13px; color:#2E7D32; font-weight:600; margin-top:8px; margin-bottom:0;"></p>
        </div>
        <script>
          let deferredPrompt = null;
          const btn = document.getElementById('installAppBtn');
          const hint = document.getElementById('installHint');

          window.parent.addEventListener('beforeinstallprompt', (e) => {
            e.preventDefault();
            deferredPrompt = e;
          });

          btn.addEventListener('click', async () => {
            if (deferredPrompt) {
              deferredPrompt.prompt();
              await deferredPrompt.userChoice;
              deferredPrompt = null;
            } else {
              const isIOS = /iPad|iPhone|iPod/.test(navigator.userAgent);
              if (isIOS) {
                hint.innerHTML = '🍎 Nutze auf dem iPhone die Anleitung unten links (Teilen ⬆️ → Zum Home-Bildschirm).';
              } else {
                hint.innerHTML = '🤖 Nutze auf Android die Anleitung unten rechts (Menü ⋮ → App installieren).';
              }
            }
          });
        </script>
        """,
        height=85,
    )

    c_ios, c_and = st.columns(2)
    with c_ios:
      with st.container(border=True):
        st.markdown("""
**🍎 iPhone / iPad (iOS – Safari):**
1. Öffne diese Seite im **Safari-Browser**.
2. Tippe unten in der Mitte auf das **Teilen-Symbol (⬆️)**.
3. Scrolle etwas nach unten und tippe auf **„Zum Home-Bildschirm“**.
4. Tippe oben rechts auf **„Hinzufügen“** – das App-Icon erscheint sofort auf deinem iPhone!
""")
    with c_and:
      with st.container(border=True):
        st.markdown("""
**🤖 Android (Samsung, Xiaomi, Pixel – Chrome):**
1. Öffne diese Seite im **Chrome-Browser**.
2. Tippe oben rechts auf die **drei Punkte (⋮)** (oder nutze den grünen Button oben).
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
* ✅ **Lebenslanger Zugriff** auf iPhone, Android, Tablet & PC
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
