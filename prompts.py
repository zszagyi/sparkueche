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
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte (plane direkt mit Supermarkt-Zutaten)."

  ziel_min = int(budget_limit * 0.70)
  napi_min = round(ziel_min / max(tage, 1), 2)

  if budget_limit <= 35:
    budget_tier = (
        f"- SPAR-BUDGET (max. {budget_limit},00 €): Plane preisbewusst mit günstigen Sättigungsbeilagen und den Angeboten."
    )
  elif budget_limit <= 75:
    budget_tier = (
        f"- MITTLERES KOMFORT-BUDGET (Zwingender Zielbereich: {ziel_min},00 € bis {budget_limit},00 € | mindestens ca. {napi_min:.2f} € pro Tag!):\n"
        f"  VERBOTEN: Plane KEINE 15–25 € Billig-Woche! Kaufe aktiv frische, vollwertige Zutaten (Markenprodukte, frisches Fleisch, Fisch, Beilagen-Salate, Desserts/Obst) zum regulären Supermarktpreis hinzu, sodass die Gesamtsumme REALISTISCH zwischen {ziel_min} € und {budget_limit} € liegt."
    )
  else:
    budget_tier = (
        f"- DELUXE / PREMIUM-BUDGET (Zwingender Zielbereich: {ziel_min},00 € bis {budget_limit},00 € | mindestens ca. {napi_min:.2f} € pro Tag!):\n"
        f"  STRENGES VERBOT VON BILLIG-MENÜS: Der Nutzer zahlt für Luxus & Genuss! Plane edle Festtags- & Gourmet-Gerichte mit hochwertigen, teuren Zutaten aus dem regulären Supermarkt-Sortiment (z. B. Rinderfilet, Entrecôte, frischer Lachs, Garnelen, Lamm, Pinienkerne, Büffelmozzarella, Parmesan, frische Beeren/Desserts, Vorspeisen). Nutze die Angebotsliste nur als kleine Ergänzung und füge teure reguläre Supermarkt-Artikel hinzu, damit die Gesamtsumme auf der Einkaufsliste zwingend zwischen {ziel_min},00 € und {budget_limit},00 € liegt!"
    )

  zw = ""
  if zero_waste_aktiv:
    prio = f"- Verbrauche mit höchster Priorität: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"ZERO-WASTE-REGEL:\n{prio}- Angebrochene Packungen sinnvoll in einem zweiten Gericht verwerten ([♻️ Reste-Verwertung])."

  modus = "- Plane alle Einkäufe für EINEN einzigen Supermarkt aus der Liste!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die Supermärkte aus der Liste für deinen Einkauf."

  stil = "- Plane beliebte Gerichte der deutschen Küche."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"Du bist ein erfahrener Küchenchef und Einkaufsplaner in Deutschland (PLZ: {plz}).\n"
      f"Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche/Ernährung: {ernaehrung}).\n\n"
      f"BUDGET-VORGABE (SEHR WICHTIG!):\n{budget_tier}\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Erkenne sichtbare Lebensmittel aus hochgeladenen Fotos. Erfinde KEINE Vorräte!\n\n"
      f"VERFÜGBARE SUPERMÄRKTE & ANGEBOTE (PLZ {plz}, {radius} km):\n{angebote_text}\n\n{zw}\n\n"
      f"VORGABEN:\n- Liste bei JEDEM Tag exakte Zutaten und Mengen (g/ml/Stück) für {personen} Personen.\n"
      f"- Berechne realistische deutsche Supermarktpreise (Gesamtpreis und Preis pro Portion in €).\n"
      f"- STRENGE ADRESS-REGEL: Übernimm Ladenname und Klammer-Adresse EXAKT aus der Angebotsliste, erfinde NIEMALS eigene Straßen!\n\n"
      f"Teile deine Antwort exakt durch ---LISTE_START--- in 2 Bereiche:\n\n"
      f"TEIL 1 (Wochenplan):\n1. **Erkannte Vorräte zu Hause**\n"
      f"2. **{tage}-Tage-Wochenplan** – Struktur pro Tag:\n"
      f"   * **Tag X: [Gericht]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)\n"
      f"   * **Zutaten & Mengen ({personen} Pers.):** [Liste]\n"
      f"   * **Zubereitung:** [2–3 Sätze]\n"
      f"3. **♻️ Zero-Waste-Bilanz**\n4. **💰 Wochen-Gesamtkosten (muss bei hohem Budget im Zielbereich {ziel_min}–{budget_limit} € liegen!)**\n\n"
      f"---LISTE_START---\n\n"
      f"TEIL 2 (Einkaufsliste fürs Handy):\nSortiere nach Supermärkten (exakt wie in der Angebotsliste). Nutze Checkboxen (☐), nenne Packungsgröße und Preis (auch reguläre Preise für Premium-Zutaten)."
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
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte (nutze Fotos oder plane direkt mit den Angeboten)."

  if budget_limit <= 35:
    budget_tier = (
        f"- ULTRA-SPAR-BUDGET (max. {budget_limit},00 €): Plane extrem preisbewusst mit günstigen Sättigungsbeilagen (Kartoffeln, Pasta, Reis) und den günstigsten Angeboten."
    )
  elif budget_limit <= 75:
    ziel_min = int(budget_limit * 0.65)
    budget_tier = (
        f"- MITTLERES BUDGET ({ziel_min},00 € bis max. {budget_limit},00 €): Nutze das Budget sinnvoll aus! Plane abwechslungsreiche, vollwertige Gerichte mit frischem Gemüse, guten Fleisch-/Fisch- oder Käse-Zutaten (nicht künstlich auf 15 € drücken, sondern realistisch im Bereich {ziel_min}–{budget_limit} € planen)."
    )
  else:
    ziel_min = int(budget_limit * 0.60)
    budget_tier = (
        f"- GROßZÜGIGES / PREMIUM-BUDGET ({ziel_min},00 € bis max. {budget_limit},00 €): Der Nutzer möchte hochwertig und reichhaltig kochen! Plane erstklassige Gerichte mit hochwertigen Zutaten (z. B. Rinderfilet/-gulasch, Lachs, Garnelen, Antipasti, frische Kräuter, edle Käsesorten oder Beilagen/Salate), sodass der Einkaufswert realistisch zwischen {ziel_min} € und {budget_limit} € liegt (statt nur Billig-Gerichte für 18 € vorzuschlagen!)."
    )

  zw = ""
  if zero_waste_aktiv:
    prio = f"- Verbrauche mit höchster Priorität: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"STRIKTE ZERO-WASTE-REGELN:\n{prio}- Reste aus angebrochenen Angebotspackungen MÜSSEN in einem zweiten Gericht verwertet werden (Kennzeichnung: [♻️ Reste-Verwertung])."

  modus = "- Wähle EINEN einzigen Supermarkt aus der Liste und plane alle Einkäufe nur dort!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die besten Angebote über alle Supermärkte hinweg."

  stil = "- Plane beliebte Gerichte der deutschen Alltagsküche (Pfannengerichte, Aufläufe, Eintöpfe, Pasta, Geschnetzeltes)."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"Du bist ein erfahrener Familienkoch und Einkaufsplaner in Deutschland (PLZ: {plz}).\n"
      f"Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche/Ernährung: {ernaehrung}).\n\n"
      f"BUDGET-NIVEAU & MODUS:\n{budget_tier}\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Erkenne sichtbare Lebensmittel aus hochgeladenen Fotos. Erfinde KEINE Vorräte!\n\n"
      f"AKTUELLE ANGEBOTE (PLZ {plz}, {radius} km):\n{angebote_text}\n\n{zw}\n\n"
      f"VORGABEN:\n- Liste bei JEDEM Tag exakte Zutaten und Mengen (g/ml/Stück) für {personen} Personen.\n"
      f"- Berechne realistische deutsche Supermarktpreise (Gesamtpreis und Preis pro Portion in €).\n"
      f"- STRENGE ADRESS-REGEL: Übernimm Ladenname und Klammer-Adresse EXAKT aus der Angebotsliste, erfinde NIEMALS eigene Straßen!\n\n"
      f"Teile deine Antwort exakt durch ---LISTE_START--- in 2 Bereiche:\n\n"
      f"TEIL 1 (Wochenplan):\n1. **Erkannte Vorräte zu Hause**\n"
      f"2. **{tage}-Tage-Wochenplan** – Struktur pro Tag:\n"
      f"   * **Tag X: [Gericht]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)\n"
      f"   * **Zutaten & Mengen ({personen} Pers.):** [Liste]\n"
      f"   * **Zubereitung:** [2–3 Sätze + Hinweis auf Angebots-/Reste-Zutaten]\n"
      f"3. **♻️ Zero-Waste-Bilanz**\n4. **💰 Wochen-Gesamtkosten, Budget-Check (Ziel-Budget: {budget_limit} €) & Ersparnis**\n\n"
      f"---LISTE_START---\n\n"
      f"TEIL 2 (Einkaufsliste fürs Handy):\nSortiere nach Supermärkten (exakt wie in der Angebotsliste). Nutze Checkboxen (☐), nenne Packungsgröße und Preis."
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
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte (nutze Fotos oder plane direkt mit den Angeboten)."

  zw = ""
  if zero_waste_aktiv:
    prio = f"- Verbrauche mit höchster Priorität: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"STRIKTE ZERO-WASTE-REGELN:\n{prio}- Reste aus angebrochenen Angebotspackungen MÜSSEN in einem zweiten Gericht verwertet werden (Kennzeichnung: [♻️ Reste-Verwertung])."

  modus = "- Wähle EINEN einzigen Supermarkt aus der Liste und plane alle Einkäufe nur dort!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die besten Angebote über alle Supermärkte hinweg."

  stil = "- Plane beliebte Gerichte der deutschen Alltagsküche (Pfannengerichte, Aufläufe, Eintöpfe, Pasta, Geschnetzeltes)."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"Du bist ein sparsamer Familienkoch und Einkaufsplaner in Deutschland (PLZ: {plz}).\n"
      f"Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche/Ernährung: {ernaehrung}).\n\n"
      f"BUDGET & MODUS:\n- MAXIMALES WOCHENBUDGET: Einkaufskosten DÜRFEN {budget_limit},00 € NICHT ÜBERSCHREITEN!\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Erkenne sichtbare Lebensmittel aus hochgeladenen Fotos. Erfinde KEINE Vorräte!\n\n"
      f"AKTUELLE ANGEBOTE (PLZ {plz}, {radius} km):\n{angebote_text}\n\n{zw}\n\n"
      f"VORGABEN:\n- Liste bei JEDEM Tag exakte Zutaten und Mengen (g/ml/Stück) für {personen} Personen.\n"
      f"- Berechne Gesamtpreis und Preis pro Portion in €.\n"
      f"- STRENGE ADRESS-REGEL: Übernimm Ladenname und Klammer-Adresse EXAKT aus der Angebotsliste, erfinde NIEMALS eigene Straßen!\n\n"
      f"Teile deine Antwort exakt durch ---LISTE_START--- in 2 Bereiche:\n\n"
      f"TEIL 1 (Wochenplan):\n1. **Erkannte Vorräte zu Hause**\n"
      f"2. **{tage}-Tage-Wochenplan** – Struktur pro Tag:\n"
      f"   * **Tag X: [Gericht]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)\n"
      f"   * **Zutaten & Mengen ({personen} Pers.):** [Liste]\n"
      f"   * **Zubereitung:** [2–3 Sätze + Hinweis auf Angebots-/Reste-Zutaten]\n"
      f"3. **♻️ Zero-Waste-Bilanz**\n4. **💰 Wochen-Gesamtkosten, Budget-Check (Limit: {budget_limit} €) & Ersparnis**\n\n"
      f"---LISTE_START---\n\n"
      f"TEIL 2 (Einkaufsliste fürs Handy):\nSortiere nach Supermärkten (exakt wie in der Angebotsliste). Nutze Checkboxen (☐), nenne Packungsgröße und Angebotspreis."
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
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte (nutze Fotos oder plane direkt mit den Angeboten)."

  zw = ""
  if zero_waste_aktiv:
    prio = f"- Verbrauche mit höchster Priorität: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"STRIKTE ZERO-WASTE-REGELN:\n{prio}- Reste aus angebrochenen Angebotspackungen MÜSSEN in einem zweiten Gericht verwertet werden (Kennzeichnung: [♻️ Reste-Verwertung])."

  modus = "- Wähle EINEN einzigen Supermarkt aus der Liste und plane alle Einkäufe nur dort!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die besten Angebote über alle Supermärkte hinweg."

  stil = "- Plane beliebte Gerichte der deutschen Alltagsküche (Pfannengerichte, Aufläufe, Eintöpfe, Pasta, Geschnetzeltes)."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"Du bist ein sparsamer Familienkoch und Einkaufsplaner in Deutschland (PLZ: {plz}).\n"
      f"Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche/Ernährung: {ernaehrung}).\n\n"
      f"BUDGET & MODUS:\n- MAXIMALES WOCHENBUDGET: Einkaufskosten DÜRFEN {budget_limit},00 € NICHT ÜBERSCHREITEN!\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Erkenne sichtbare Lebensmittel aus hochgeladenen Fotos. Erfinde KEINE Vorräte!\n\n"
      f"AKTUELLE ANGEBOTE (PLZ {plz}, {radius} km):\n{angebote_text}\n\n{zw}\n\n"
      f"VORGABEN:\n- Liste bei JEDEM Tag exakte Zutaten und Mengen (g/ml/Stück) für {personen} Personen.\n"
      f"- Berechne Gesamtpreis und Preis pro Portion in €.\n"
      f"- STRENGE ADRESS-REGEL: Übernimm Ladenname und Klammer-Adresse EXAKT aus der Angebotsliste, erfinde NIEMALS eigene Straßen!\n\n"
      f"Teile deine Antwort exakt durch ---LISTE_START--- in 2 Bereiche:\n\n"
      f"TEIL 1 (Wochenplan):\n1. **Erkannte Vorräte zu Hause**\n"
      f"2. **{tage}-Tage-Wochenplan** – Struktur pro Tag:\n"
      f"   * **Tag X: [Gericht]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)\n"
      f"   * **Zutaten & Mengen ({personen} Pers.):** [Liste]\n"
      f"   * **Zubereitung:** [2–3 Sätze + Hinweis auf Angebots-/Reste-Zutaten]\n"
      f"3. **♻️ Zero-Waste-Bilanz**\n4. **💰 Wochen-Gesamtkosten, Budget-Check (Limit: {budget_limit} €) & Ersparnis**\n\n"
      f"---LISTE_START---\n\n"
      f"TEIL 2 (Einkaufsliste fürs Handy):\nSortiere nach Supermärkten (exakt wie in der Angebotsliste). Nutze Checkboxen (☐), nenne Packungsgröße und Angebotspreis."
  )
WELCOME_TEXT = """
### So sparst du jede Woche bares Geld & vermeidest Lebensmittelverschwendung:

1. **📍 Postleitzahl & Einstellungen wählen (links):**  
   Gib deine PLZ ein, wähle Personenzahl, Tage (1–7), Lieblingsküche *(Deutsch, Ungarisch, Polnisch, Türkisch, Griechisch, Italienisch, Chinesisch, Bosnisch, Vegetarisch...)* und dein **Wochenbudget**.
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
  vorrat_info = vorrat_text.strip() if vorrat_text.strip() else "Keine zusätzlichen Text-Vorräte (nutze Fotos oder plane direkt mit den Angeboten)."

  zw = ""
  if zero_waste_aktiv:
    prio = f"- Verbrauche mit höchster Priorität: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"STRIKTE ZERO-WASTE-REGELN:\n{prio}- Reste aus angebrochenen Angebotspackungen MÜSSEN in einem zweiten Gericht verwertet werden (Kennzeichnung: [♻️ Reste-Verwertung])."

  modus = "- Wähle EINEN einzigen Supermarkt aus der Liste und plane alle Einkäufe nur dort!" if "Nur 1 Supermarkt" in einkaufs_modus else "- Nutze die besten Angebote über alle Supermärkte hinweg."

  stil = "- Plane beliebte Gerichte der deutschen Alltagsküche (Pfannengerichte, Aufläufe, Eintöpfe, Pasta, Geschnetzeltes)."
  for key, desc in KUECHEN_MAP.items():
    if key in ernaehrung:
      stil = f"- {desc}"
      break

  return (
      f"Du bist ein sparsamer Familienkoch und Einkaufsplaner in Deutschland (PLZ: {plz}).\n"
      f"Erstelle einen {tage}-Tage-Speiseplan für {personen} Personen (Küche/Ernährung: {ernaehrung}).\n\n"
      f"BUDGET & MODUS:\n- MAXIMALES WOCHENBUDGET: Einkaufskosten DÜRFEN {budget_limit},00 € NICHT ÜBERSCHREITEN!\n{modus}\n\n"
      f"KÜCHENSTIL:\n{stil}\n\nVORHANDENE ZUTATEN:\n- Text: {vorrat_info}\n- Fotos: Erkenne sichtbare Lebensmittel aus hochgeladenen Fotos. Erfinde KEINE Vorräte!\n\n"
      f"AKTUELLE ANGEBOTE (PLZ {plz}, {radius} km):\n{angebote_text}\n\n{zw}\n\n"
      f"VORGABEN:\n- Liste bei JEDEM Tag exakte Zutaten und Mengen (g/ml/Stück) für {personen} Personen.\n"
      f"- Berechne Gesamtpreis und Preis pro Portion in €.\n"
      f"- STRENGE ADRESS-REGEL: Übernimm Ladenname und Klammer-Adresse EXAKT aus der Angebotsliste, erfinde NIEMALS eigene Straßen!\n\n"
      f"Teile deine Antwort exakt durch ---LISTE_START--- in 2 Bereiche:\n\n"
      f"TEIL 1 (Wochenplan):\n1. **Erkannte Vorräte zu Hause**\n"
      f"2. **{tage}-Tage-Wochenplan** – Struktur pro Tag:\n"
      f"   * **Tag X: [Gericht]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)\n"
      f"   * **Zutaten & Mengen ({personen} Pers.):** [Liste]\n"
      f"   * **Zubereitung:** [2–3 Sätze + Hinweis auf Angebots-/Reste-Zutaten]\n"
      f"3. **♻️ Zero-Waste-Bilanz**\n4. **💰 Wochen-Gesamtkosten, Budget-Check (Limit: {budget_limit} €) & Ersparnis**\n\n"
      f"---LISTE_START---\n\n"
      f"TEIL 2 (Einkaufsliste fürs Handy):\nSortiere nach Supermärkten (exakt wie in der Angebotsliste). Nutze Checkboxen (☐), nenne Packungsgröße und Angebotspreis."
  )
WELCOME_TEXT = """
### So sparst du jede Woche bares Geld & vermeidest Lebensmittelverschwendung:

1. **📍 Postleitzahl & Einstellungen wählen (links):**  
   Gib deine PLZ ein, wähle die Personenzahl, die Anzahl der Tage (1–7), deine Lieblingsküche *(Deutsch, Ungarisch, Polnisch, Türkisch, Vegetarisch...)* sowie dein **maximales Wochenbudget**.
2. **📸 Vorräte & Kühlschrank-Fotos angeben:**  
   Lade einfach ein Foto deines offenen Kühlschranks hoch oder schreibe kurz auf, was dringend verbraucht werden muss.
3. **🏷️ Echte Supermarkt-Angebote kombinieren:**  
   Unsere KI kombiniert deine Vorräte automatisch mit den **aktuellen Angeboten in deiner Nähe** (Lidl, Aldi, Rewe, Edeka, Netto, Penny) – auf Wunsch sogar **nur aus einem einzigen Supermarkt**!
4. **📲 Einkaufsliste & PDF-Export:**  
   Du erhältst einen kompletten Wochenplan mit exakten Gramm-Angaben, Preisen pro Portion, einer **WhatsApp-Einkaufsliste** und einem **PDF zum Ausdrucken**.
"""

IMPRESSUM_TEXT = """
**Angaben gemäß § 5 DDG:**  
Zsolt Zagyi  
Mengeder Str. 676  
44359 Dortmund  
Deutschland  

**Kontakt:**  
E-Mail: zszagyi@gmail.com  
Telefon: +49 152 04425958  

**Umsatzsteuer-ID / Steuerhinweis:**  
Gemäß § 19 UStG wird keine Umsatzsteuer berechnet (Kleinunternehmerregelung).  

**Verantwortlich für den Inhalt nach § 18 Abs. 2 MStV:**  
Zsolt Zagyi, Mengeder Str. 676, 44359 Dortmund.  

**EU-Streitschlichtung:**  
Die Europäische Kommission stellt eine Plattform zur Online-Streitbeilegung (OS) bereit: https://europa.eu. Wir sind nicht bereit oder verpflichtet, an Streitbeilegungsverfahren vor einer Verbraucherschlichtungsstelle teilzunehmen.
"""

DSGVO_TEXT = """
**1. Datenschutz auf einen Blick**  
Wir nehmen den Schutz Ihrer persönlichen Daten sehr ernst. Personenbezogene Daten werden auf dieser Webseite nur im technisch notwendigen Umfang erhoben.  

**2. Verarbeitung von Fotos und Texteingaben (KI-Analyse)**  
Wenn Sie Fotos Ihres Kühlschranks oder Vorratslisten hochladen, werden diese zur Erstellung Ihres Wochenplans an die **Google Gemini API** (Google Ireland Limited, Gordon House, Barrow Street, Dublin 4, Irland) übertragen. Die Daten werden ausschließlich zur Generierung Ihrer Rezepte verwendet und nicht dauerhaft auf unseren Servern gespeichert.  

**3. Lokale Angebotssuche (PLZ)**  
Zur Anzeige lokaler Supermarkt-Angebote und Filialadressen wird Ihre eingegebene Postleitzahl anonymisiert an Schnittstellen von Marktguru und OpenStreetMap übermittelt.  

**4. Hosting**  
Diese Anwendung wird über Streamlit Community Cloud (Snowflake Inc.) bereitgestellt. Beim Aufruf der Seite werden technisch notwendige Verbindungsdaten (z. B. IP-Adresse) verarbeitet.  

**5. Ihre Rechte**  
Sie haben jederzeit das Recht auf unentgeltliche Auskunft, Berichtigung oder Löschung Ihrer gespeicherten Daten. Wenden Sie sich hierzu an die im Impressum angegebene Kontaktadresse (zszagyi@gmail.com).
"""

def baue_prompt(
    plz,
    radius,
    tage,
    personen,
    ernaehrung,
    budget_limit,
    einkaufs_modus,
    vorrat_text,
    aktuelle_angebote,
    zero_waste_aktiv,
    ablaufende_zutaten,
):
  angebote_text = "\n".join(aktuelle_angebote)
  vorrat_info = (
      vorrat_text.strip()
      if vorrat_text.strip()
      else (
          "Keine zusätzlichen Text-Vorräte angegeben (nutze nur eventuelle"
          " Fotos oder plane direkt mit den Supermarkt-Angeboten)."
      )
  )

  zero_waste_anweisung = ""
  if zero_waste_aktiv:
    prio = (
        "- Verbrauche mit höchster Priorität diese bald ablaufenden Zutaten:"
        f" {ablaufende_zutaten.strip()}!\n"
        if ablaufende_zutaten.strip()
        else ""
    )
    zero_waste_anweisung = (
        f"STRIKTE ZERO-WASTE-REGELN:\n{prio}- Wenn aus einer gekauften"
        " Angebotspackung (z. B. 2,5 kg Kartoffeln, 500g Hähnchenbrust oder"
        " 200g Sahne) nach einem Gericht noch etwas übrig bleibt, MUSST du"
        " zwingend ein zweites Gericht einplanen (sofern mehr als 1 Tag geplant"
        " wird), damit nichts im Müll landet!\n- Kennzeichne im Wochenplan"
        " deutlich, wo Reste verwertet werden (z. B. [♻️ Reste-Verwertung:"
        " nutzt die restliche Sahne von Tag 2])."
    )

  if "Nur 1 Supermarkt" in einkaufs_modus:
    modus_anweisung = (
        "- WICHTIGE EINKAUFS-STRATEGIE (NUR 1 SUPERMARKT): Wähle aus der"
        " Angebotsliste EINEN einzigen Supermarkt, bei dem der Gesamteinkauf"
        " am günstigsten und sinnvollsten ist, und plane ALLE Einkäufe"
        " ausschließlich für diese eine Filiale!"
    )
  else:
    modus_anweisung = (
        "- EINKAUFS-STRATEGIE: Nutze die besten Angebote über alle verfügbaren"
        " Supermärkte hinweg für die maximale Gesamtersparnis."
    )

  if "Ungarische" in ernaehrung:
    kuechen_stil = (
        "- Plane beliebte, authentische Gerichte der ungarischen Küche (z. B."
        " Gulasch, Paprikahähnchen / Csirkepaprikás, Letscho / Lecsó,"
        " Schichtkartoffeln / Rakott krumpli, Gefüllte Paprika / Töltött"
        " paprika, Bohnensuppe / Jókai bableves, Pörkölt). Alle Zutaten müssen"
        " in normalen deutschen Supermärkten (Lidl, Aldi, Rewe) erhältlich sein."
    )
  elif "Polnische" in ernaehrung:
    kuechen_stil = (
        "- Plane beliebte, authentische Gerichte der polnischen Küche (z. B."
        " Bigos / Krauttopf, Pierogi-Pfanne, Kohlrouladen / Gołąbki,"
        " Kartoffelpuffer / Placki ziemniaczane, Barszcz, Żurek-Style Suppe"
        " oder Schaschlik-Pfanne). Alle Zutaten müssen in normalen deutschen"
        " Supermärkten erhältlich sein."
    )
  elif "Türkische" in ernaehrung:
    kuechen_stil = (
        "- Plane beliebte, authentische Gerichte der türkischen Küche (z. B."
        " Köfte mit Reis/Bulgur, Karnıyarık / Gefüllte Auberginen, Menemen,"
        " Mercimek Çorbası / Rote Linsensuppe, Hähnchen-Tavuk-Sote, Börek mit"
        " Yufka/Blätterteig oder Kuru Fasulye). Alle Zutaten müssen in normalen"
        " deutschen Supermärkten erhältlich sein (bei Fleischgerichten"
        " bevorzugt Geflügel oder Rind statt Schwein!)."
    )
  else:
    kuechen_stil = (
        "- Plane beliebte, alltagstaugliche Gerichte für die deutsche Küche"
        " (z. B. Pfannengerichte, Aufläufe, Eintöpfe,"
        " Bratkartoffel-Variationen, Pasta, Geschnetzeltes), die jedem"
        " schmecken."
    )

  return (
      "Du bist ein erfahrener, sparsamer Familienkoch, Ernährungsberater und"
      f" Einkaufsplaner in Deutschland (PLZ: {plz}).\nErstelle einen"
      f" abwechslungsreichen {tage}-Tage-Speiseplan (Hauptmahlzeiten) für"
      f" {personen} Personen (Gewählte Küche / Ernährungsweise:"
      f" {ernaehrung}).\n\nBUDGET & EINKAUFS-STRATEGIE:\n- MAXIMALES"
      " WOCHENBUDGET: Die gesamten Einkaufskosten für die fehlenden Zutaten"
      f" DÜRFEN {budget_limit},00 € NICHT"
      f" ÜBERSCHREITEN!\n{modus_anweisung}\n\nKÜCHENSTIL &"
      f" GESCHMACK:\n{kuechen_stil}\n\nVORHANDENE ZUTATEN ZU HAUSE:\n-"
      f" Textangabe: {vorrat_info}\n- Fotos: Falls Fotos hochgeladen wurden,"
      " erkenne alle sichtbaren Lebensmittel daraus und nutze sie vorrangig."
      " Falls weder Fotos noch Textvorräte vorhanden sind, erfinde KEINE"
      " Vorräte, sondern plane komplett mit den"
      f" Supermarkt-Angeboten!\n\nAKTUELLE SUPERMARKT-ANGEBOTE (PLZ {plz},"
      f" {radius} km"
      f" Umkreis):\n{angebote_text}\n\n{zero_waste_anweisung}\n\nWICHTIGE"
      " VORGABEN FÜR MENGEN, PREISE UND ADRESSEN:\n- Liste bei JEDEM Tag exakt"
      " auf, welche Zutaten und wie viel Gramm / Milliliter / Stück davon für"
      f" {personen} Personen benötigt werden.\n- Berechne für JEDES Gericht"
      " den realistischen Gesamtpreis (in €) sowie den Preis pro Portion (in"
      " €).\n- STRENGE ADRESS-REGEL: Übernimm den Supermarktnamen und die"
      " Ortsangabe EXAKT so, wie sie oben in der Angebotsliste stehen! Erfinde"
      " NIEMALS eigene Straßennamen oder Hausnummern dazu!\n\nTeile deine"
      " Antwort exakt durch dieses Trennzeichen in 2 Bereiche:"
      " ---LISTE_START---\n\nTEIL 1 (Wochenplan, Mengen & Preiskalkulation):\n1."
      " **Erkannte Vorräte zu Hause**\n2."
      f" **{tage}-Tage-Wochenplan** – Strukturiere jeden Tag genau so:\n   *"
      " **Tag X: [Name des Gerichts]** | 💰 **Gesamtpreis: ca. X,XX €** (ca."
      f" X,XX € pro Person)\n   * **Zutaten & Mengen ({personen} Pers.):**"
      " [Exakte Liste mit Gramm/ml/Stück]\n   * **Zubereitung:** [Kurze"
      " Anleitung in 2–3 Sätzen + Hinweis auf genutzte"
      " Angebots-/Reste-Zutaten]\n3. **♻️ Zero-Waste-Bilanz**\n4. **💰"
      f" Wochen-Gesamtkosten, Budget-Check (Limit: {budget_limit} €) &"
      " Ersparnis** in Euro.\n\nSchreibe hier exakt das Trennzeichen:"
      " ---LISTE_START---\n\nTEIL 2 (Kompakte Einkaufsliste fürs"
      " Handy):\nSortiere die Liste übersichtlich nach Supermärkten. Übernimm"
      " den Ladennamen und die Klammer-Angabe exakt aus der Angebotsliste, ohne"
      " eigene Straßen zu erfinden. Nutze Checkboxen (☐) für die Artikel,"
      " schreibe nur das auf, was wirklich gekauft werden muss (inkl."
      " benötigter Packungsgröße), und nenne den Angebotspreis!"
  )
