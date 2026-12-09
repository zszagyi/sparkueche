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
    prioritaet_zeile = ""
    if ablaufende_zutaten.strip():
      prioritaet_zeile = (
          "- Verbrauche mit höchster Priorität diese bald ablaufenden Zutaten:"
          f" {ablaufende_zutaten.strip()}!\n"
      )

    zero_waste_anweisung = f"""
        STRIKTE ZERO-WASTE-REGELN:
        {prioritaet_zeile}- Wenn aus einer gekauften Angebotspackung (z. B. 2,5 kg Kartoffeln, 500g Hähnchenbrust oder 200g Sahne) nach einem Gericht noch etwas übrig bleibt, MUSST du zwingend ein zweites Gericht einplanen (sofern mehr als 1 Tag geplant wird), damit nichts im Müll landet!
        - Kennzeichne im Wochenplan deutlich, wo Reste verwertet werden (z. B. [♻️ Reste-Verwertung: nutzt die restliche Sahne von Tag 2]).
        """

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
        " paprika, Bohnensuppe / Jókai bableves, Pörkölt mit Nockerln oder"
        " Kartoffeln). Alle Zutaten müssen in normalen deutschen"
        " Supermärkten (Lidl, Aldi, Rewe) erhältlich sein."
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
        " Yufka/Blätterteig oder Kuru Fasulye / Bohneneintopf). Alle Zutaten"
        " müssen in normalen deutschen Supermärkten erhältlich sein (bei"
        " Fleischgerichten bevorzugt Geflügel oder Rind statt Schwein!)."
    )
  else:
    kuechen_stil = (
        "- Plane beliebte, alltagstaugliche Gerichte für die deutsche Küche"
        " (z. B. Pfannengerichte, Aufläufe, Eintöpfe,"
        " Bratkartoffel-Variationen, Pasta, Geschnetzeltes), die jedem"
        " schmecken und ohne exotische Spezialzutaten auskommen."
    )

  return f"""
    Du bist ein erfahrener, sparsamer Familienkoch, Ernährungsberater und Einkaufsplaner in Deutschland (PLZ: {plz}).
    Deine Aufgabe: Erstelle einen abwechslungsreichen {tage}-Tage-Speiseplan (Hauptmahlzeiten) für {personen} Personen (Gewählte Küche / Ernährungsweise: {ernaehrung}).
    
    BUDGET & EINKAUFS-STRATEGIE:
    - MAXIMALES WOCHENBUDGET: Die gesamten Einkaufskosten für die fehlenden Zutaten DÜRFEN {budget_limit},00 € NICHT ÜBERSCHREITEN! Passe die Rezepte und Zutaten so an, dass du sicher innerhalb dieses Budgets bleibst.
    {modus_anweisung}
    
    KÜCHENSTIL & GESCHMACK:
    {kuechen_stil}
    
    VORHANDENE ZUTATEN ZU HAUSE:
    - Textangabe: {vorrat_info}
    - Fotos: Falls Fotos hochgeladen wurden, erkenne alle sichtbaren Lebensmittel daraus und nutze sie vorrangig. Falls weder Fotos noch Textvorräte vorhanden sind, erfinde KEINE Vorräte, sondern plane komplett mit den Supermarkt-Angeboten!
    
    AKTUELLE SUPERMARKT-ANGEBOTE (PLZ {plz}, {radius} km Umkreis):
    {angebote_text}
    
    {zero_waste_anweisung}
    
    WICHTIGE VORGABEN FÜR MENGEN, PREISE UND ADRESSEN:
    - Liste bei JEDEM Tag exakt auf, welche Zutaten und wie viel Gramm / Milliliter / Stück davon für {personen} Personen benötigt werden (z. B. "250g Hähnchenbrust, 150g Reis, 100g Schmand").
    - Berechne für JEDES Gericht den realistischen Gesamtpreis (in €) sowie den Preis pro Portion (in €) basierend auf den Supermarkt-Angebotspreisen und anteiligen Kosten für Vorräte!
    - STRENGE ADRESS-REGEL: Übernimm den Supermarktnamen und die Ortsangabe EXAKT so, wie sie oben in der Angebotsliste stehen! Erfinde NIEMALS eigene Straßennamen oder Hausnummern dazu!
    
    Teile deine Antwort exakt durch dieses Trennzeichen in 2 Bereiche: ---LISTE_START---
    
    TEIL 1 (Wochenplan, Mengen & Preiskalkulation):
    1. **Erkannte Vorräte zu Hause** (aus Fotos und Text zusammengefasst – oder Hinweis, dass direkt mit den Angeboten geplant wurde)
    2. **{tage}-Tage-Wochenplan** – Strukturiere jeden Tag genau so:
       * **Tag X: [Name des Gerichts]** | 💰 **Gesamtpreis: ca. X,XX €** (ca. X,XX € pro Person)
       * **Zutaten & Mengen ({personen} Pers.):** [Exakte Liste mit Gramm/ml/Stück]
       * **Zubereitung:** [Kurze Anleitung in 2–3 Sätzen + Hinweis auf genutzte Angebots-/Reste-Zutaten]
    3. **♻️ Zero-Waste-Bilanz** (wie wurden angebrochene Packungen komplett aufgebraucht?)
    4. **💰 Wochen-Gesamtkosten, Budget-Check (Limit: {budget_limit} €) & Ersparnis** in Euro.
    
    Schreibe hier exakt das Trennzeichen: ---LISTE_START---
    
    TEIL 2 (Kompakte Einkaufsliste fürs Handy):
    Sortiere die Liste übersichtlich nach Supermärkten. Übernimm den Ladennamen und die Klammer-Angabe exakt aus der Angebotsliste, ohne eigene Straßen zu erfinden. Nutze Checkboxen (☐) für die Artikel, schreibe nur das auf, was wirklich gekauft werden muss (inkl. benötigter Packungsgröße), und nenne den Angebotspreis!
    """
