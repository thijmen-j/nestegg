# Nestera — Inputs, Outputs, and Calculations

This document summarizes what data goes into the tool, what comes out, and which calculations are performed (high level, no formulas).

## Inputs

- Configuration file `input.json` (loaded by `config_loader.load_config`):
  - persoon1/persoon2
    - geboortedatum (dd-mm-YYYY)
    - bruto_jaarinkomen
    - inkomensgroei (jaarlijks, fractie)
    - gewenste_pensioenleeftijd
    - pensioen_pijler2_huidig (verwachte bruto maanduitkering pijler 2)
    - pijler3_huidig (huidige pot)
    - pijler3_jaarlijkse_inleg
  - huishouden
    - fiscale_partner (bool)
    - kinderen_aantal (int)
    - huidige_jaarlijkse_uitgaven
    - woning
      - woz_waarde
      - hypotheek_type: "aflossingsvrij" | "lineair" | "annuiteit"
      - hypotheek_origineel, hypotheek_restschuld, hypotheek_rente
      - rentevaste_einddatum (YYYY-mm-dd), hypotheek_einddatum (YYYY-mm-dd)
    - vermogen
      - spaargeld, beleggingen, overig_vermogen, overige_schulden
  - parameters
    - start_jaar_simulatie, eind_jaar_simulatie
    - levensverwachting_vanaf_pensioen, inflatie
    - rendement_beleggingen, rendement_spaargeld
    - toekomstige_hypotheek_rente, allocatie_overschot_sparen
    - pensioen_rekenrente
    - belastingtarieven_box1 (brackets niet-AOW), belastingtarieven_box1_aow (brackets AOW)
    - heffingskortingen (algemene-, arbeids-, ouderen- etc.)
    - hypotheekrenteaftrek_max_tarief
    - eigenwoningforfait (brackets)
    - AOW (AOW_leeftijd_jaren, bruto maandbedragen alleenstaand/samenwonend)
    - box3 (heffingsvrij vermogen, forfaitair rendementen, belastingtarief)
- Adjustment table `pension_data.csv` (loaded into economic params):
  - retirement_age → payout_percentage (factor voor pijler 2 uitkering afhankelijk van pensioenleeftijd)
- Optional interactive inputs via Streamlit UI (`dashboard.py`):
  - Bovenstaande velden kunnen overschreven worden via sliders/inputs; maand-waarden worden omgerekend naar jaarwaarden.

## Outputs

- In-memory simulation results: list of `YearlyState` (per jaar), met o.a.:
  - leeftijd, pensioenstatus per persoon
  - bruto inkomen (werk, pensioen en AOW/pijler2/pijler3 uitsplitsing)
  - belastbaar inkomen Box 1, Box 1 belasting, heffingskortingen, Box 3 belasting
  - netto huishoudinkomen, uitgaven, hypotheekrente/aflossing
  - pijler 3 inleg, kasstroom (surplus/deficit)
  - begin- en eindvermogen, spaargeld, beleggingen, resterende hypotheek
  - pijler 3 pot per persoon
- Excel-bestand `financial_forecast.xlsx` (via `reporter.export_to_excel`):
  - Eén tabblad “Hyper Detailed Forecast” met bovengenoemde velden en valuta-opmaak.
- Streamlit dashboard: grafieken (inkomen per maand, vermogensopbouw, hypotheekschuld) en scenario-checks.

## Calculations (high level)

- Status & leeftijden (`simulation._update_status`)
  - Berekent leeftijd per jaar.
  - Pensioenstatus gebaseerd op gewenste pensioenleeftijd (of AOW-leeftijd indien niet gezet).
- Pensioeninkomen per persoon (`_calculate_pension_income`)
  - AOW: start op AOW-leeftijd. Bedrag hangt af van partnerstatus (alleenstaand vs samenwonend per persoon) en wordt als jaarbedrag genomen (maand × 12).
  - Pijler 2: start bij pensioen; jaaruitkering = opgegeven maandbedrag × 12 × factor uit adjustment table voor gekozen pensioenleeftijd.
  - Pijler 3: bij pensioeningang een vaste jaarlijkse uitkering bepaald met annuïtaire berekening op basis van pijler 3 pot, rekenrente en resterende uitkeringsduur (levensverwachting vanaf pensioen − huidige leeftijd). Deze uitkering wordt eenmaal vastgesteld en hergebruikt.
- Bruto inkomens (`_calculate_gross_incomes`)
  - Werkinkomen tot pensioen; daarna 0.
  - Pensioeninkomens (AOW, pijler 2, pijler 3) zoals hierboven.
- Hypotheek & woning (`_update_home_and_mortgage`)
  - Rente: jaarlijkse rente = restschuld × rente; na einde rentevaste periode wordt rente aangepast naar toekomstige hypotheekrente uit parameters.
  - Aflossing:
    - aflossingsvrij: 0.
    - lineair: vaste jaarlijkse aflossing op basis van oorspronkelijke looptijd.
    - annuiteit: totale jaarlast via annuïteit; aflossing = totaallast − rente.
  - Restschuld daalt met aflossing; bij einde looptijd of restschuld ≤ 0 stopt betaling.
- Box 1 belastbaar inkomen en belasting (`tax_calculator`)
  - Belastbaar inkomen Box 1 per persoon (`calculate_box1_taxable_income`):
    - Start met inkomen uit werk + pensioen.
    - Tel eigenwoningforfait (EWF) op (op basis van WOZ en EWF-brackets).
    - Trek hypotheekrenteaftrek af; bij fiscale partners worden EWF en rente 50/50 gesplitst.
    - Aannames/vereenvoudigingen: geen “Wet Hillen”-correctie; pijler 3 inleg niet aftrekbaar (jaarruimte niet toegepast).
  - Bruto Box 1 belasting (`calculate_gross_box1_tax`):
    - Toepassen van tarieven per schijf, met aparte tabellen voor AOW-ers en niet-AOW-ers.
  - Heffingskortingen (`calculate_tax_credits`):
    - Algemene heffingskorting (afbouw op basis van belastbaar inkomen, aparte waarden voor AOW-ers).
    - Arbeidskorting (alleen bij werkinkomen en niet-AOW; vereenvoudigde afbouw).
    - Ouderenkorting (voor AOW-ers; vereenvoudigde afbouw).
    - Niet geïmplementeerd: IACK (inkomensafhankelijke combinatiekorting, placeholder), alleenstaande-ouderenkorting (todo).
  - Netto Box 1 per persoon = max(0, bruto belasting − som kortingen). Netto inkomen per persoon = (werk + pensioen) − Box 1 belasting.
- Box 3 vermogensheffing (`calculate_box3_tax`)
  - Berekent netto vermogen = (spaargeld + beleggingen + overig vermogen) − schulden.
  - Heffingsvrij vermogen: per persoon (verdubbeld bij partners).
  - Indien netto vermogen ≤ heffingsvrij: geen Box 3 belasting.
  - Forfaitair rendement per categorie: spaargeld, beleggingen, schulden (parameters). Notioneel totaalrendement = rendementsmix − kosten schulden.
  - Belastbare grondslag = netto vermogen − heffingsvrij; belastbaar rendement = notioneel rendement × (grondslag / netto vermogen).
  - Box 3 belasting = belastbaar rendement × tarief.
  - Toerekening van te betalen Box 3 belasting naar spaargeld vs beleggingen naar rato van hun bijdrage aan notioneel rendement.
- Vermogensontwikkeling & kasstromen (`_update_wealth`)
  - Jaarlijkse groei van spaargeld/beleggingen/pijler 3 potten met respectievelijke rendementen.
  - Huishoud-cashflow = (som netto inkomens personen) − uitgaven − hypotheekaflossing.
  - Pijler 3 inleg per persoon (alleen vóór pensioen) wordt onttrokken aan beschikbare cashflow, begrensd door resterende cashflow.
  - Bij surplus: verdeling naar spaargeld en beleggingen volgens allocatieparameter.
  - Bij tekort: eerst interen op spaargeld, daarna op beleggingen.
  - Box 3 belasting betalen uit corresponderende vermogenscategorieën (sparen/beleggen) volgens toerekeningssleutels.
- Jaar-op-jaar updates (`_prepare_for_next_year`)
  - Bruto jaarinkomen per persoon groeit met inkomensgroeipercentage.

## Notable assumptions and limitations

- Pijler 3 inleg wordt als netto inleg gemodelleerd (geen aftrek jaarruimte/jaar-/reserveringsruimte).
- Heffingskortingen zijn vereenvoudigd (arbeidskorting en ouderen-korting met rechte afbouw; IACK niet toegepast).
- “Wet Hillen” en andere EWF-correcties niet geïmplementeerd.
- Pijler 2 uitkering is een vaste opgegeven maandbedrag (met leeftijdsfactor), geen opbouwberekening.
- Inflatie-parameter is aanwezig maar niet toegepast op bedragen in de huidige logica.

## Data model references

- `data_models.Person`, `Household`, `Mortgage`, `Assets`, `FiscalParameters`, `EconomicParameters`, `YearlyState` beschrijven respectievelijk de inputstructuur en het jaarresultaat.

## Where things live in code

- Orchestratie simulatie: `simulation.run_full_simulation`
- Belastingfuncties: `tax_calculator.py`
- Config laden/parsen: `config_loader.py`
- Rapportage naar Excel: `reporter.export_to_excel`
- Dashboard/UI: `dashboard.py`
