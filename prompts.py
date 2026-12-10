WELCOME_TEXT = """
### So sparst du jede Woche bares Geld & vermeidest Lebensmittelverschwendung:

1. **📍 Postleitzahl & Einstellungen wählen (links):**  
   Gib deine PLZ ein, wähle Personenzahl, Tage (1–7), dein **Wochenbudget** sowie deine Lieblingsküche:  
   🇩🇪 *Deutsch* • 🇭🇺 *Ungarisch* • 🇵🇱 *Polnisch* • 🇹🇷 *Türkisch* • 🇬🇷 *Griechisch* • 🇮🇹 *Italienisch* • 🇨🇳 *Chinesisch* • 🇧🇦 *Bosnisch* • 🇷🇴 *Rumänisch* • 🥗 *Vegetarisch*
2. **📸 Vorräte & Kühlschrank-Fotos angeben:**  
   Lade ein Foto deines offenen Kühlschranks hoch oder schreibe auf, was dringend verbraucht werden muss.
3. **🏷️ Echte Supermarkt-Angebote kombinieren:**  
   Unsere KI kombiniert deine Vorräte mit den **aktuellen Angeboten in deiner Nähe** – auf Wunsch sogar **nur aus einem einzigen Supermarkt**!
4. **📲 Einkaufsliste & PDF-Export:**  
   Du erhältst einen Wochenplan mit exakten Gramm-Angaben, Preisen pro Portion, **WhatsApp-Einkaufsliste** und **PDF zum Ausdrucken**.
"""

IMPRESSUM_TEXT = """
**Angaben gemäß § 5 DDG:**  
Zsolt Zagyi, Mengeder Str. 676, 44359 Dortmund, Deutschland  

**Kontakt:** E-Mail: zszagyi@gmail.com | Telefon: +49 152 04425958  

**Umsatzsteuer-Hinweis:** Gemäß § 19 UStG wird keine Umsatzsteuer berechnet (Kleinunternehmerregelung).  

**Verantwortlich nach § 18 Abs. 2 MStV:** Zsolt Zagyi, Mengeder Str. 676, 44359 Dortmund.  

**EU-Streitschlichtung:** Plattform der EU-Kommission zur Online-Streitbeilegung: https://europa.eu. Wir sind nicht bereit oder verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen.
"""

DSGVO_TEXT = """
**1. Datenschutz auf einen Blick:** Personenbezogene Daten werden auf dieser Webseite nur im technisch notwendigen Umfang erhoben.  
**2. KI-Analyse (Fotos & Text):** Hochgeladene Fotos und Texteingaben werden zur Erstellung Ihres Wochenplans an die **Google Gemini API** (Google Ireland Limited, Dublin 4, Irland) übertragen und nicht dauerhaft auf unseren Servern gespeichert.  
**3. Lokale Angebotssuche:** Ihre PLZ wird anonymisiert an Schnittstellen von Marktguru und OpenStreetMap übermittelt.  
**4. Hosting:** Bereitstellung über Streamlit Community Cloud (Snowflake Inc.).  
**5. Ihre Rechte:** Auskunft, Berichtigung oder Löschung Ihrer Daten jederzeit über zszagyi@gmail.com.
"""

KUECHEN_MAP = {
    "Ungarische": "Plane authentische ungarische Gerichte (z.B. Gulasch, Csirkepaprikás, Lecsó, Rakott krumpli, Töltött paprika, Pörkölt) aus Zutaten deutscher Supermärkte.",
    "Polnische": "Plane authentische polnische Gerichte (z.B. Bigos, Pierogi-Pfanne, Gołąbki, Placki ziemniaczane, Barszcz, Żurek-Suppe) aus Zutaten deutscher Supermärkte.",
    "Türkische": "Plane authentische türkische Gerichte (z.B. Köfte mit Reis/Bulgur, Karnıyarık, Menemen, Mercimek Çorbası, Tavuk-Sote, Börek) aus Zutaten deutscher Supermärkte (ohne Schweinefleisch!).",
    "Griechische": "Plane authentische griechische Gerichte (z.B. Gyros-Pfanne mit Tzatziki, Bifteki mit Kritharaki, Moussaka, Souvlaki, Stifado, Bauernsalat mit Feta) aus Zutaten deutscher Supermärkte.",
    "Italienische": "Plane authentische italienische Gerichte (z.B. Spaghetti Bolognese/Carbonara, Lasagne, Risotto, Gnocchi-Tomaten-Pfanne, Pollo alla Cacciatora, Minestrone) aus Zutaten deutscher Supermärkte.",
    "Chinesische": "Plane alltagstaugliche chinesische Gerichte (z.B. Chow Mein Bratnudeln, Gebratener Reis mit Ei, Hähnchen Süß-Sauer, Rindfleisch mit Brokkoli, Chop Suey) aus Zutaten deutscher Supermärkte.",
    "Bosnische": "Plane authentische bosnische Gerichte (z.B. Ćevapi mit Ajvar und Fladenbrot, Bosanski Lonac, Burek mit Rinderhack/Käse, Begova Čorba, Punjene Paprike) aus Zutaten deutscher Supermärkte (ohne Schweinefleisch!).",
    "Rumänische": "Plane authentische rumänische Gerichte (z.B. Ciorbă de perișoare / Fleischbällchensuppe, Sarmale / Krautwickel, Mămăligă cu brânză și smântână / Polenta mit Käse und Schmand, Tocăniță de pui / Hähnchenragout, Ardei umpluți / Gefüllte Paprika, Mititei-Pfanne) aus Zutaten deutscher Supermärkte.",
}

def baue_prompt(plz, radius, tage, personen, ernaehrung, budget_limit, einkaufs_modus, vorrat_text, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten):
  angebote_text = "\n".join(aktuelle_angebote)
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte."
  ziel_min = int(budget_limit * 0.75)
  napi_ar = round((budget_limit * 0.85) / max(tage, 1), 2)

  if budget_limit <= 35:
    rolle = "Du bist ein sparsamer Familienkoch in Deutschland."
    budget_rule = f"MAXIMALES BUDGET: {budget_limit},00 €. Nutze günstige Grundnahrungsmittel und Angebote."
  elif budget_limit <= 75:
    rolle = "Du bist ein ambitionierter Hobbykoch in Deutschland."
    budget_rule = f"ZIEL-BUDGET: {ziel_min},00 € bis {budget_limit},00 € (ca. {napi_ar:.2f} € pro Tag). Nutze frische, vollwertige Zutaten."
  else:
    rolle = "Du bist ein Gourmet- & Feinkost-Küchenchef in Deutschland."
    budget_rule = f"ZWINGENDES GOURMET-BUDGET: {ziel_min},00 € bis {budget_limit},00 € (ca. {napi_ar:.2f} € pro Tag). Plane hochwertige Delikatessen (Rinderfilet, Lachs, Garnelen, Parmesan, Vorspeise/Dessert) mit realistischen Supermarktpreisen."

  zw = ""
  if zero_waste_aktiv and budget_limit <= 75:
    prio = f"- Verbrauche zuerst: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"RESTE-VERWERTUNG:\n{prio}- Angebrochene Packungen sinnvoll in einem zweiten Gericht nutzen ([♻️ Reste-Verwertung])."

  modus = "- Kaufe alles in EINEM einzigen Supermarkt aus der Liste!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die Supermärkte aus der Liste."
  stil = "- Plane beliebte Gerichte der deutschen Küche."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"{rolle} (PLZ: {plz}). Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche: {ernaehrung}).\n\n"
      f"BUDGET-REGEL:\n{budget_rule}\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Nur sichtbare Lebensmittel aus hochgeladenen Fotos nutzen.\n\n"
      f"SUPERMÄRKTE IN DER NÄHE (PLZ {plz}):\n{angebote_text}\n\n{zw}\n\n"
      f"WICHTIGE FORMAT-REGELN:\n"
      f"- Schreibe VOR JEDEM EINZELNEN TAG exakt das Trennzeichen ---TAG_START---!\n"
      f"- Direkt unter jedem Tag MÜSSEN sofort die dazugehörigen Zutaten (mit exakten Gramm/ml/Stück für {personen} Personen) UND die Zubereitung stehen! Schreibe Zutaten NIEMALS gesammelt ans Ende!\n"
      f"- Schreibe nach dem letzten Tag exakt das Trennzeichen ---BILANZ_START--- für die Gesamtkosten.\n"
      f"- Übernimm Ladenname und Klammer-Adresse EXAKT aus der Liste, erfinde NIEMALS eigene Straßen!\n\n"
      f"STRUKTUR TEIL 1:\n"
      f"**Erkannte Vorräte zu Hause:** [Kurze Info]\n\n"
      f"---TAG_START---\n"
      f"### 🍽️ Tag 1: [Name des Gerichts] | 💰 ca. X,XX € (ca. X,XX € / Person)\n"
      f"**🛒 Zutaten ({personen} Personen):**\n"
      f"- [Zutat 1 mit exakter Menge]\n"
      f"- [Zutat 2 mit exakter Menge]\n"
      f"**👨‍🍳 Zubereitung:**\n"
      f"[Schritt-für-Schritt Anleitung in 3–4 klaren Sätzen]\n\n"
      f"(Wiederhole ---TAG_START--- exakt genauso für Tag 2 bis Tag {tage}!)\n\n"
      f"---BILANZ_START---\n"
      f"**♻️ Zero-Waste-Bilanz & Wochen-Gesamtkosten:** [Summe in € + Budget-Check]\n\n"
      f"---LISTE_START---\n\n"
      f"STRUKTUR TEIL 2 (Einkaufsliste fürs Handy):\nNach Supermärkten sortiert (exakt wie in der Liste), mit Checkboxen (☐), Packungsgröße und Preis."
  )
WELCOME_TEXT = """
### So sparst du jede Woche bares Geld & vermeidest Lebensmittelverschwendung:

1. **📍 Postleitzahl & Einstellungen wählen (links):**  
   Gib deine PLZ ein, wähle Personenzahl, Tage (1–7), dein **Wochenbudget** sowie deine Lieblingsküche:  
   🇩🇪 *Deutsch* • 🇭🇺 *Ungarisch* • 🇵🇱 *Polnisch* • 🇹🇷 *Türkisch* • 🇬🇷 *Griechisch* • 🇮🇹 *Italienisch* • 🇨🇳 *Chinesisch* • 🇧🇦 *Bosnisch* • 🥗 *Vegetarisch*
2. **📸 Vorräte & Kühlschrank-Fotos angeben:**  
   Lade ein Foto deines offenen Kühlschranks hoch oder schreibe auf, was dringend verbraucht werden muss.
3. **🏷️ Echte Supermarkt-Angebote kombinieren:**  
   Unsere KI kombiniert deine Vorräte mit den **aktuellen Angeboten in deiner Nähe** – auf Wunsch sogar **nur aus einem einzigen Supermarkt**!
4. **📲 Einkaufsliste & PDF-Export:**  
   Du erhältst einen Wochenplan mit exakten Gramm-Angaben, Preisen pro Portion, **WhatsApp-Einkaufsliste** und **PDF zum Ausdrucken**.
"""

IMPRESSUM_TEXT = """
**Angaben gemäß § 5 DDG:**  
Zsolt Zagyi, Mengeder Str. 676, 44359 Dortmund, Deutschland  

**Kontakt:** E-Mail: zszagyi@gmail.com | Telefon: +49 152 04425958  

**Umsatzsteuer-Hinweis:** Gemäß § 19 UStG wird keine Umsatzsteuer berechnet (Kleinunternehmerregelung).  

**Verantwortlich nach § 18 Abs. 2 MStV:** Zsolt Zagyi, Mengeder Str. 676, 44359 Dortmund.  

**EU-Streitschlichtung:** Plattform der EU-Kommission zur Online-Streitbeilegung: https://europa.eu. Wir sind nicht bereit oder verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen.
"""

DSGVO_TEXT = """
**1. Datenschutz auf einen Blick:** Personenbezogene Daten werden auf dieser Webseite nur im technisch notwendigen Umfang erhoben.  
**2. KI-Analyse (Fotos & Text):** Hochgeladene Fotos und Texteingaben werden zur Erstellung Ihres Wochenplans an die **Google Gemini API** (Google Ireland Limited, Dublin 4, Irland) übertragen und nicht dauerhaft auf unseren Servern gespeichert.  
**3. Lokale Angebotssuche:** Ihre PLZ wird anonymisiert an Schnittstellen von Marktguru und OpenStreetMap übermittelt.  
**4. Hosting:** Bereitstellung über Streamlit Community Cloud (Snowflake Inc.).  
**5. Ihre Rechte:** Auskunft, Berichtigung oder Löschung Ihrer Daten jederzeit über zszagyi@gmail.com.
"""

KUECHEN_MAP = {
    "Ungarische": "Plane authentische ungarische Gerichte (z.B. Gulasch, Csirkepaprikás, Lecsó, Rakott krumpli, Töltött paprika, Pörkölt) aus Zutaten deutscher Supermärkte.",
    "Polnische": "Plane authentische polnische Gerichte (z.B. Bigos, Pierogi-Pfanne, Gołąbki, Placki ziemniaczane, Barszcz, Żurek-Suppe) aus Zutaten deutscher Supermärkte.",
    "Türkische": "Plane authentische türkische Gerichte (z.B. Köfte mit Reis/Bulgur, Karnıyarık, Menemen, Mercimek Çorbası, Tavuk-Sote, Börek) aus Zutaten deutscher Supermärkte (ohne Schweinefleisch!).",
    "Griechische": "Plane authentische griechische Gerichte (z.B. Gyros-Pfanne mit Tzatziki, Bifteki mit Kritharaki, Moussaka, Souvlaki, Stifado, Bauernsalat mit Feta) aus Zutaten deutscher Supermärkte.",
    "Italienische": "Plane authentische italienische Gerichte (z.B. Spaghetti Bolognese/Carbonara, Lasagne, Risotto, Gnocchi-Tomaten-Pfanne, Pollo alla Cacciatora, Minestrone) aus Zutaten deutscher Supermärkte.",
    "Chinesische": "Plane alltagstaugliche chinesische Gerichte (z.B. Chow Mein Bratnudeln, Gebratener Reis mit Ei, Hähnchen Süß-Sauer, Rindfleisch mit Brokkoli, Chop Suey) aus Zutaten deutscher Supermärkte.",
    "Bosnische": "Plane authentische bosnische Gerichte (z.B. Ćevapi mit Ajvar und Fladenbrot, Bosanski Lonac, Burek mit Rinderhack/Käse, Begova Čorba, Punjene Paprike) aus Zutaten deutscher Supermärkte (ohne Schweinefleisch!).",
}

def baue_prompt(plz, radius, tage, personen, ernaehrung, budget_limit, einkaufs_modus, vorrat_text, aktuelle_angebote, zero_waste_aktiv, ablaufende_zutaten):
  angebote_text = "\n".join(aktuelle_angebote)
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte."
  ziel_min = int(budget_limit * 0.75)
  napi_ar = round((budget_limit * 0.85) / max(tage, 1), 2)

  if budget_limit <= 35:
    rolle = "Du bist ein sparsamer Familienkoch in Deutschland."
    budget_rule = f"MAXIMALES BUDGET: {budget_limit},00 €. Nutze günstige Grundnahrungsmittel und Angebote."
  elif budget_limit <= 75:
    rolle = "Du bist ein ambitionierter Hobbykoch in Deutschland."
    budget_rule = f"ZIEL-BUDGET: {ziel_min},00 € bis {budget_limit},00 € (ca. {napi_ar:.2f} € pro Tag). Nutze frische, vollwertige Zutaten."
  else:
    rolle = "Du bist ein Gourmet- & Feinkost-Küchenchef in Deutschland."
    budget_rule = f"ZWINGENDES GOURMET-BUDGET: {ziel_min},00 € bis {budget_limit},00 € (ca. {napi_ar:.2f} € pro Tag). Plane hochwertige Delikatessen (Rinderfilet, Lachs, Garnelen, Parmesan, Vorspeise/Dessert) mit realistischen Supermarktpreisen."

  zw = ""
  if zero_waste_aktiv and budget_limit <= 75:
    prio = f"- Verbrauche zuerst: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"RESTE-VERWERTUNG:\n{prio}- Angebrochene Packungen sinnvoll in einem zweiten Gericht nutzen ([♻️ Reste-Verwertung])."

  modus = "- Kaufe alles in EINEM einzigen Supermarkt aus der Liste!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die Supermärkte aus der Liste."
  stil = "- Plane beliebte Gerichte der deutschen Küche."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"{rolle} (PLZ: {plz}). Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche: {ernaehrung}).\n\n"
      f"BUDGET-REGEL:\n{budget_rule}\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Nur sichtbare Lebensmittel aus hochgeladenen Fotos nutzen.\n\n"
      f"SUPERMÄRKTE IN DER NÄHE (PLZ {plz}):\n{angebote_text}\n\n{zw}\n\n"
      f"WICHTIGE FORMAT-REGELN:\n"
      f"- Schreibe VOR JEDEM EINZELNEN TAG exakt das Trennzeichen ---TAG_START---!\n"
      f"- Direkt unter jedem Tag MÜSSEN sofort die dazugehörigen Zutaten (mit exakten Gramm/ml/Stück für {personen} Personen) UND die Zubereitung stehen! Schreibe Zutaten NIEMALS gesammelt ans Ende!\n"
      f"- Schreibe nach dem letzten Tag exakt das Trennzeichen ---BILANZ_START--- für die Gesamtkosten.\n"
      f"- Übernimm Ladenname und Klammer-Adresse EXAKT aus der Liste, erfinde NIEMALS eigene Straßen!\n\n"
      f"STRUKTUR TEIL 1:\n"
      f"**Erkannte Vorräte zu Hause:** [Kurze Info]\n\n"
      f"---TAG_START---\n"
      f"### 🍽️ Tag 1: [Name des Gerichts] | 💰 ca. X,XX € (ca. X,XX € / Person)\n"
      f"**🛒 Zutaten ({personen} Personen):**\n"
      f"- [Zutat 1 mit exakter Menge]\n"
      f"- [Zutat 2 mit exakter Menge]\n"
      f"**👨‍🍳 Zubereitung:**\n"
      f"[Schritt-für-Schritt Anleitung in 3–4 klaren Sätzen]\n\n"
      f"(Wiederhole ---TAG_START--- exakt genauso für Tag 2 bis Tag {tage}!)\n\n"
      f"---BILANZ_START---\n"
      f"**♻️ Zero-Waste-Bilanz & Wochen-Gesamtkosten:** [Summe in € + Budget-Check]\n\n"
      f"---LISTE_START---\n\n"
      f"STRUKTUR TEIL 2 (Einkaufsliste fürs Handy):\nNach Supermärkten sortiert (exakt wie in der Liste), mit Checkboxen (☐), Packungsgröße und Preis."
  )
