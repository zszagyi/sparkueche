import hashlib
import requests
import streamlit as st
import streamlit.components.v1 as components

STRIPE_PAYMENT_LINK = "https://buy.stripe.com/test_3cI6ozarjgvE1dv0Jr24001"
PRO_UNLOCK_CODE = "SPAR2026"
PROMO_CODES = {"FREUNDE2026", "VIPZSOLT"}
TRIAL_NS = "sparkueche_de_lock_2026"

@st.cache_resource
def get_server_store():
    return {"used_ips": set(), "pro_ips": {}}

def get_client_ip_hash() -> str:
    try:
        hdrs = st.context.headers
        ip = (
            hdrs.get("X-Forwarded-For", "")
            or hdrs.get("X-Real-Ip", "")
            or hdrs.get("Cf-Connecting-Ip", "")
            or hdrs.get("True-Client-Ip", "")
        )
        if ip:
            first_ip = ip.split(",")[0].strip()
            if first_ip:
                return hashlib.sha256(first_ip.encode("utf-8")).hexdigest()[:24]
    except Exception:
        pass
    return ""

def check_cloud_trial_used(ip_hash: str) -> bool:
    if not ip_hash:
        return False
    store = get_server_store()
    if ip_hash in store["used_ips"]:
        return True
    try:
        d = chr(46)
        r = requests.get(f"https://api{d}counterapi{d}dev/v1/{TRIAL_NS}/k_{ip_hash}", timeout=3)
        if r.status_code == 200 and int(r.json().get("count", 0)) >= 1:
            store["used_ips"].add(ip_hash)
            return True
    except Exception:
        pass
    return False

def mark_cloud_trial_used(ip_hash: str):
    if not ip_hash:
        return
    store = get_server_store()
    store["used_ips"].add(ip_hash)
    try:
        d = chr(46)
        requests.get(f"https://api{d}counterapi{d}dev/v1/{TRIAL_NS}/k_{ip_hash}/up", timeout=3)
    except Exception:
        pass

def sync_browser_storage():
    store = get_server_store()
    ip_hash = get_client_ip_hash()
    if st.session_state.get("is_pro"):
        if ip_hash:
            store["pro_ips"][ip_hash] = bool(st.session_state.get("is_promo"))
        st.query_params["pro"] = "VIPZSOLT" if st.session_state.get("is_promo") else PRO_UNLOCK_CODE
    if st.session_state.get("free_uses", 0) >= 1:
        mark_cloud_trial_used(ip_hash)
        if not st.session_state.get("is_pro"):
            st.query_params["trial"] = "used"

def init_pro_state():
    store = get_server_store()
    ip_hash = get_client_ip_hash()

    if "is_pro" not in st.session_state:
        st.session_state.is_pro = ip_hash in store["pro_ips"]
    if "is_promo" not in st.session_state:
        st.session_state.is_promo = store["pro_ips"].get(ip_hash, False)

    url_code = st.query_params.get("pro", "").strip().upper()
    if url_code == PRO_UNLOCK_CODE:
        st.session_state.is_pro = True
        st.session_state.is_promo = False
        if ip_hash:
            store["pro_ips"][ip_hash] = False
    elif url_code in PROMO_CODES:
        st.session_state.is_pro = True
        st.session_state.is_promo = True
        if ip_hash:
            store["pro_ips"][ip_hash] = True

    if "free_uses" not in st.session_state:
        url_trial = st.query_params.get("trial", "").strip().lower()
        if url_trial == "used" or check_cloud_trial_used(ip_hash):
            st.session_state.free_uses = 1
        else:
            st.session_state.free_uses = 0

    py_pro = "VIPZSOLT" if st.session_state.get("is_promo") else (PRO_UNLOCK_CODE if st.session_state.get("is_pro") else "")
    py_trial = "1" if st.session_state.get("free_uses", 0) >= 1 else ""

    js_sync = f"""
    <script>
    (function() {{
      try {{
        const pyPro = "{py_pro}";
        const pyTrial = "{py_trial}";
        const url = new URL(window.parent.location.href);

        if (pyPro) {{
          localStorage.setItem('sk_pro_v2', pyPro);
        }}
        if (pyTrial === "1") {{
          localStorage.setItem('sk_trial_v2', '1');
        }}

        const savedPro = localStorage.getItem('sk_pro_v2');
        const savedTrial = localStorage.getItem('sk_trial_v2');

        if (!pyPro && savedPro) {{
          url.searchParams.set('pro', savedPro);
          window.parent.location.replace(url.toString());
          return;
        }}
        if (!pyPro && pyTrial !== "1" && savedTrial === "1") {{
          url.searchParams.set('trial', 'used');
          window.parent.location.replace(url.toString());
        }}
      }} catch (e) {{}}
    }})();
    </script>
    """
    components.html(js_sync, height=0, width=0)
def check_and_unlock(raw_code: str) -> bool:
    code = raw_code.strip().upper()
    store = get_server_store()
    ip_hash = get_client_ip_hash()
    if code == PRO_UNLOCK_CODE:
        st.session_state.is_pro = True
        st.session_state.is_promo = False
        if ip_hash:
            store["pro_ips"][ip_hash] = False
        st.query_params["pro"] = PRO_UNLOCK_CODE
        if "trial" in st.query_params:
            del st.query_params["trial"]
        return True
    if code in PROMO_CODES:
        st.session_state.is_pro = True
        st.session_state.is_promo = True
        if ip_hash:
            store["pro_ips"][ip_hash] = True
        st.query_params["pro"] = code
        if "trial" in st.query_params:
            del st.query_params["trial"]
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
    with st.expander("📲 SparKüche PRO als App auf dem Handy laden (iPhone & Android)", expanded=False):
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
* ✅ **Aktuelle Supermarkt-Angebote** deiner gewählten Märkte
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

