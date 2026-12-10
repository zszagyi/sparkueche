import streamlit as st
import streamlit.components.v1 as components

STRIPE_PAYMENT_LINK = "https://stripe.com"
PRO_UNLOCK_CODE = "SPAR2026"
PROMO_CODES = {"FREUNDE2026", "VIPZSOLT"}

def sync_browser_storage():
  if st.query_params.get("used") == "1":
    st.session_state.free_uses = 1

  is_pro_val = "1" if st.session_state.get("is_pro") else "0"
  is_promo_val = "1" if st.session_state.get("is_promo") else "0"
  used_val = "1" if st.session_state.get("free_uses", 0) >= 1 else "0"

  components.html(
      f"""
      <script>
        try {{
          const ls = window.parent.localStorage;
          if ("{is_pro_val}" === "1") {{
            ls.setItem("sk_pro", "1");
            if ("{is_promo_val}" === "1") ls.setItem("sk_promo", "1");
          }}
          if ("{used_val}" === "1") {{
            ls.setItem("sk_used", "1");
          }}

          const savedPro = ls.getItem("sk_pro");
          const savedPromo = ls.getItem("sk_promo");
          const savedUsed = ls.getItem("sk_used");
          const url = new URL(window.parent.location.href);

          if (savedPro === "1" && "{is_pro_val}" !== "1") {{
            url.searchParams.set("pro", savedPromo === "1" ? "VIPZSOLT" : "{PRO_UNLOCK_CODE}");
            window.parent.location.replace(url.toString());
          }} else if (savedUsed === "1" && "{used_val}" !== "1" && "{is_pro_val}" !== "1") {{
            url.searchParams.set("used", "1");
            window.parent.location.replace(url.toString());
          }}
        }} catch (e) {{}}
      </script>
      """,
      height=0,
  )

def init_pro_state():
  if "is_pro" not in st.session_state:
    st.session_state.is_pro = False
  if "is_promo" not in st.session_state:
    st.session_state.is_promo = False
  if "free_uses" not in st.session_state:
    st.session_state.free_uses = 0

  if st.query_params.get("used") == "1":
    st.session_state.free_uses = 1

  url_code = st.query_params.get("pro", "").strip().upper()
  if url_code == PRO_UNLOCK_CODE:
    st.session_state.is_pro = True
  elif url_code in PROMO_CODES:
    st.session_state.is_pro = True
    st.session_state.is_promo = True

  sync_browser_storage()

def check_and_unlock(raw_code: str) -> bool:
  code = raw_code.strip().upper()
  if code == PRO_UNLOCK_CODE:
    st.session_state.is_pro = True
    st.session_state.is_promo = False
    return True
  if code in PROMO_CODES:
    st.session_state.is_pro = True
    st.session_state.is_promo = True
    return True
  return False

def render_pro_sidebar_status():
  st.sidebar.divider()
  if st.session_state.is_pro:
    if st.session_state.is_promo:
      st.sidebar.success("🎁 **VIP / Freunde-Zugang aktiv**")
    else:
      st.sidebar.success("👑 **SparKüche PRO aktiv** (Unbegrenzt)")
  else:
    rem = max(0, 1 - st.session_state.free_uses)
    st.sidebar.info(f"🎁 Kostenlose Test-Planung: **{rem} von 1** verfügbar")
    with st.sidebar.expander("🔑 PRO- oder Promo-Code eingeben"):
      code_in = st.text_input(
          "Code eingeben:",
          type="password",
          placeholder="Code hier eingeben...",
          key="sb_pro_code",
      )
      if st.button("Freischalten", key="sb_unlock_btn", use_container_width=True):
        if check_and_unlock(code_in):
          st.rerun()
        else:
          st.error("Ungültiger Code.")

def render_app_install_guide():
  with st.expander(
      "📲 SparKüche PRO als App auf dem Handy laden (iPhone & Android)",
      expanded=False,
  ):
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
      st.caption(
          "Sichere Zahlung via Stripe (PayPal, Apple Pay, Google Pay, Klarna,"
          " Karte). Nach der Zahlung wirst du automatisch freigeschaltet!"
      )
    with c_code:
      st.markdown("**PRO- oder Promo-Code vorhanden?**")
      user_code = st.text_input(
          "Code eingeben:",
          type="password",
          placeholder="Code hier eingeben...",
          key="pw_code_in",
      )
      if st.button("🔓 Sofort aktivieren", key="pw_unlock_btn", use_container_width=True):
        if check_and_unlock(user_code):
          st.success("Zugang erfolgreich aktiviert!")
          st.rerun()
        else:
          st.error("Falscher Code. Bitte prüfe deine Eingabe.")
