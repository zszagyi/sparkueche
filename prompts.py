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
    budget_rule = f"MAXIMALES BUDGET: {budget_limit},00 €. Nutze günstige Grundnahrungsmittel und die Sonderangebote."
  elif budget_limit <= 75:
    rolle = "Du bist ein ambitionierter Hobbykoch in Deutschland."
    budget_rule = (
        f"ZIEL-BUDGET: {ziel_min},00 € bis {budget_limit},00 € (ca. {napi_ar:.2f} € pro Tag!). "
        f"Kaufe zusätzlich zu den Angeboten hochwertige frische Zutaten (Markenartikel, frisches Fleisch/Fisch, Käse, Beilagen-Salate, Obst), damit die Gesamtkosten bei ca. {ziel_min}–{budget_limit} € liegen."
    )
  else:
    rolle = "Du bist ein Gourmet- & Feinkost-Küchenchef in Deutschland."
    budget_rule = (
        f"ZWINGENDES GOURMET-BUDGET: {ziel_min},00 € bis {budget_limit},00 € (ca. {napi_ar:.2f} € pro Tag!). "
        f"WICHTIG: Plane KEINE billigen Kartoffel- oder Nudel-Sparmenüs! Jeder Tag MUSS ein mehrgängiges Menü (Vorspeise/Salat + edles Hauptgericht + Dessert) mit teuren Delikatessen aus dem Supermarkt sein: z. B. Rinderfilet, Entrecôte (ca. 18–25 €), frisches Lachsfilet (ca. 12–16 €), Riesengarnelen, Lammkoteletts, Parmigiano Reggiano, Pinienkerne, Trüffelöl, frische Beeren. "
        f"Ignoriere Billig-Angebote und setze realistische Supermarkt-Normalpreise an, sodass die Summe der Einkaufsliste ZWINGEND zwischen {ziel_min},00 € und {budget_limit},00 € liegt!"
    )

  zw = ""
  if zero_waste_aktiv and budget_limit <= 75:
    prio = f"- Verbrauche zuerst: {ablaufende_zutaten.strip()}!\n" if ablaufende_zutaten.strip() else ""
    zw = f"RESTE-VERWERTUNG:\n{prio}- Angebrochene Packungen in einem zweiten Gericht nutzen ([♻️ Reste-Verwertung])."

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
      f"FORMAT-VORGABEN:\n- Pro Tag exakte Zutaten und Mengen (g/ml/Stück) für {personen} Personen auflisten.\n"
      f"- Realistische Supermarkt-Preise pro Tag und Portion berechnen, passend zum Ziel-Budget ({ziel_min}–{budget_limit} €)!\n"
      f"- Übernimm Ladenname und Klammer-Adresse EXAKT aus der Liste, erfinde NIEMALS eigene Straßen!\n\n"
      f"Trenne die Antwort exakt mit ---LISTE_START---:\n\n"
      f"TEIL 1 (Wochenplan):\n1. **Erkannte Vorräte zu Hause**\n"
      f"2. **{tage}-Tage-Wochenplan**:\n"
      f"   * **Tag X: [Gericht]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)\n"
      f"   * **Zutaten & Mengen ({personen} Pers.):** [Liste]\n"
      f"   * **Zubereitung:** [2–3 Sätze]\n"
      f"3. **♻️ Bilanz & Genuss-Tipp**\n4. **💰 Wochen-Gesamtkosten (Zielbereich: {ziel_min},00 € – {budget_limit},00 €)**\n\n"
      f"---LISTE_START---\n\n"
      f"TEIL 2 (Einkaufsliste fürs Handy):\nNach Supermärkten sortiert (exakt wie in der Liste), mit Checkboxen (☐), Packungsgröße und realistischen Preisen, deren Summe im Bereich {ziel_min}–{budget_limit} € liegt."
  )
