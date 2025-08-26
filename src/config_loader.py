# config_loader.py
# Description: Loads and parses the input JSON into the defined data models.

import json
from datetime import datetime, date
from typing import Dict, Any
import csv

from src.data_models import (
    Person,
    Mortgage,
    Assets,
    Household,
    FiscalParameters,
    EconomicParameters,
    AppConfig,
)


def _parse_date(date_str: str, fmt: str) -> date:
    """Helper function to parse date strings with a given format."""
    return datetime.strptime(date_str, fmt).date()


def load_adjustment_table() -> Dict[int, float]:
    """
    Loads the pillar 2 adjustment table from a CSV file.

    Returns:
        A dictionary with retirement age as key and payout percentage as value.
    """
    adjustment_table = {}
    with open("src/resources/pension_data.csv", mode="r", encoding="utf-8") as infile:
        reader = csv.DictReader(infile)
        for row in reader:
            # Assuming your CSV has columns 'retirement_age' and 'payout_percentage'
            age = int(row["retirement_age"])
            payout = float(row["payout_percentage"])
            adjustment_table[age] = payout
    return adjustment_table


def load_config_from_dict(data: Dict[str, Any]) -> AppConfig:
    """Parses a dictionary (from JSON) and populates the AppConfig dataclass."""

    p1_data = data["persoon1"]
    persoon1 = Person(
        geboortedatum=_parse_date(p1_data["geboortedatum"], "%d-%m-%Y"),
        bruto_jaarinkomen=p1_data["bruto_jaarinkomen"],
        inkomensgroei=p1_data["inkomensgroei"],
        gewenste_pensioenleeftijd=p1_data["gewenste_pensioenleeftijd"],
        pillar2_monthly_gross=p1_data["pensioen_pijler2_huidig"],
        pillar3_pot=p1_data["pijler3_huidig"],
        pillar3_annual_contribution=p1_data["pijler3_jaarlijkse_inleg"],
        aow_factor=p1_data.get("aow_factor", 1.0),
    )

    p2_data = data["persoon2"]
    persoon2 = Person(
        geboortedatum=_parse_date(p2_data["geboortedatum"], "%d-%m-%Y"),
        bruto_jaarinkomen=p2_data["bruto_jaarinkomen"],
        inkomensgroei=p2_data["inkomensgroei"],
        gewenste_pensioenleeftijd=p2_data["gewenste_pensioenleeftijd"],
        pillar2_monthly_gross=p2_data["pensioen_pijler2_huidig"],  # Updated name
        pillar3_pot=p2_data["pijler3_huidig"],  # Updated name
        pillar3_annual_contribution=p2_data["pijler3_jaarlijkse_inleg"],  # Updated name
        aow_factor=p2_data.get("aow_factor", 1.0),
    )

    huis_data = data["huishouden"]
    woning_data = huis_data["woning"]
    vermogen_data = huis_data["vermogen"]

    mortgage = Mortgage(
        woz_waarde=woning_data["woz_waarde"],
        hypotheek_type=woning_data["hypotheek_type"],
        hypotheek_origineel=woning_data["hypotheek_origineel"],
        hypotheek_restschuld=woning_data["hypotheek_restschuld"],
        hypotheek_rente=woning_data["hypotheek_rente"],
        rentevaste_einddatum=_parse_date(
            woning_data["rentevaste_einddatum"], "%Y-%m-%d"
        ),
        hypotheek_einddatum=_parse_date(woning_data["hypotheek_einddatum"], "%Y-%m-%d"),
    )

    assets = Assets(
        spaargeld=vermogen_data["spaargeld"],
        beleggingen=vermogen_data["beleggingen"],
        overig_vermogen=vermogen_data["overig_vermogen"],
        overige_schulden=vermogen_data["overige_schulden"],
    )

    household = Household(
        fiscale_partner=huis_data["fiscale_partner"],
        kinderen_aantal=huis_data["kinderen_aantal"],
        huidige_jaarlijkse_uitgaven=huis_data["huidige_jaarlijkse_uitgaven"],
        woning=mortgage,
        vermogen=assets,
    )

    params = data["parameters"]
    fiscal_params = FiscalParameters(
        box1_tarieven=params["belastingtarieven_box1"],
        box1_tarieven_aow=params["belastingtarieven_box1_aow"],
        heffingskortingen=params["heffingskortingen"],
        hypotheekrenteaftrek_max_tarief=params["hypotheekrenteaftrek_max_tarief"],
        eigenwoningforfait=params["eigenwoningforfait"],
        aow=params["AOW"],
        box3=params["box3"],
    )

    economic_params = EconomicParameters(
        start_jaar_simulatie=params["start_jaar_simulatie"],
        eind_jaar_simulatie=params["eind_jaar_simulatie"],
        levensverwachting_vanaf_pensioen=params["levensverwachting_vanaf_pensioen"],
        inflatie=params["inflatie"],
        rendement_beleggingen=params["rendement_beleggingen"],
        rendement_spaargeld=params["rendement_spaargeld"],
        toekomstige_hypotheek_rente=params["toekomstige_hypotheek_rente"],
        allocatie_overschot_sparen=params["allocatie_overschot_sparen"],
        pensioen_rekenrente=params["pensioen_rekenrente"],
        adjustment_pillar2_payout_actual_retirement_age=load_adjustment_table(),
        woningprijs_index=params.get("woningprijs_index", 0.01),
    )

    return AppConfig(persoon1, persoon2, household, fiscal_params, economic_params)


def load_config(file_path: str) -> AppConfig:
    """Loads a JSON configuration file and returns an AppConfig object."""
    with open(file_path, "r") as f:
        data = json.load(f)
    return load_config_from_dict(data)
