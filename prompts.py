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
