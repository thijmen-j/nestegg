# TODO / Backlog

## Inkomensbelasting (Box 1) — Niet (of nog niet) meegenomen

- [ ] Wet Hillen (correctie bij (nagenoeg) afgeloste eigen woning).
- [x] Maximering hypotheekrenteaftrek op gemaximeerd tarief — Geïmplementeerd in `simulation._calculate_income_tax` met een cap op het belastingvoordeel (niet op de aftrekpost zelf) o.b.v. `hypotheekrenteaftrek_max_tarief`. Bepaalt eerst belasting zonder aftrek, vergelijkt het werkelijke voordeel met het maximum en past zo nodig een plafond toe.
- [ ] Aftrek jaarruimte/reserveringsruimte voor lijfrente/pijler 3 (pijler 3-inleg wordt nu als netto behandeld; geen aftrek toegepast).
- [ ] Inkomensafhankelijke combinatiekorting (IACK): bepalen rechthebbende, opbouw en afbouw.
- [ ] Alleenstaande ouderenkorting voor ouderen (param `alleenstaande_ouderenkorting` aanwezig; logica/voorwaarden nog TODO).
- [ ] Overige aftrekposten/werkelijke kosten buiten bovenstaande (tbd/scope bepalen).

## Notities

- Zie `tax_calculator.py` voor huidige implementatie en TODO-comments.
- Parameters en voorbeeldwaarden staan in `input.json` onder `heffingskortingen` en overige fiscale velden.
- Waar wordt "Originele hypotheek (€)" voor gebruikt?
- Als het inkomen groeit, groeit het verwachte pensioen niet mee
- Dingen als "Woningprijsindex HPI (%)" misschien beste voor nu om in procenten te rekenen in het schuifje (discreet)
- 