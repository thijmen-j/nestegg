# data_models.py
# Description: Defines the data structures for the financial forecasting model.

from dataclasses import dataclass, field
from datetime import date
from typing import List, Dict, Optional


@dataclass
class Person:
    """Represents an individual person's financial data."""

    # Inputs
    geboortedatum: date
    bruto_jaarinkomen: float
    inkomensgroei: float
    gewenste_pensioenleeftijd: int
    pillar2_monthly_gross: float  # Renamed from pensioen_pijler2_huidig
    pillar3_pot: float  # Renamed from pijler3_huidig
    pillar3_annual_contribution: float  # Renamed from pijler3_jaarlijkse_inleg
    aow_factor: float = 1.0  # 1.0 = 100% AOW; allows reduction if lived abroad

    # Simulation State Fields
    huidige_leeftijd: int = 0
    is_gepensioneerd: bool = False
    inkomen_uit_werk: float = 0
    inkomen_uit_pensioen: float = 0
    pillar2_annual_payout: Optional[float] = None
    pillar3_annual_payout: Optional[float] = None


@dataclass
class Mortgage:
    """Represents mortgage data."""

    woz_waarde: float
    hypotheek_type: str  # 'annuïteiten', 'lineair', or 'aflossingsvrij'
    hypotheek_origineel: float
    hypotheek_restschuld: float
    hypotheek_rente: float
    rentevaste_einddatum: date
    hypotheek_einddatum: date
    # Calculated fields
    jaarlijkse_rentebetaling: float = 0
    jaarlijkse_aflossing: float = 0


@dataclass
class Assets:
    """Represents Box 3 assets and debts."""

    spaargeld: float
    beleggingen: float
    overig_vermogen: float
    overige_schulden: float


@dataclass
class Household:
    """Represents the combined household data."""

    fiscale_partner: bool
    kinderen_aantal: int
    huidige_jaarlijkse_uitgaven: float
    woning: Mortgage
    vermogen: Assets


@dataclass
class FiscalParameters:
    """Holds all fiscal parameters for calculations."""

    box1_tarieven: List[Dict]
    box1_tarieven_aow: List[Dict]
    heffingskortingen: Dict
    hypotheekrenteaftrek_max_tarief: float
    eigenwoningforfait: List[Dict]
    aow: Dict
    box3: Dict


@dataclass
class EconomicParameters:
    """Holds general economic assumptions."""

    start_jaar_simulatie: int
    eind_jaar_simulatie: int
    levensverwachting_vanaf_pensioen: (
        int  # verwachte leeftijd bij overlijden voor mensen die pensioen bereiken
    )
    inflatie: float
    rendement_beleggingen: float
    rendement_spaargeld: float
    toekomstige_hypotheek_rente: float
    allocatie_overschot_sparen: float
    pensioen_rekenrente: float
    adjustment_pillar2_payout_actual_retirement_age: dict[int, float]
    woningprijs_index: float  # jaarlijkse HPI-groei (bijv. 0.01 = 1%)


@dataclass
class AppConfig:
    """A single container for all loaded configuration."""

    persoon1: Person
    persoon2: Person
    huishouden: Household
    fiscal_params: FiscalParameters
    economic_params: EconomicParameters


@dataclass
class YearlyState:
    """Snapshot of the household's financial state for a given year (hyper-detailed)."""

    # Overview
    year: int
    p1_age: int
    p2_age: int
    p1_is_retired: bool
    p2_is_retired: bool

    # Gross Income Breakdown
    p1_gross_income: float
    p2_gross_income: float
    p1_income_work: float
    p2_income_work: float
    p1_income_pension: float
    p2_income_pension: float
    p1_pension_aow: float
    p1_pension_pillar2: float
    p1_pension_pillar3: float
    p2_pension_aow: float
    p2_pension_pillar2: float
    p2_pension_pillar3: float

    # Tax Calculation Breakdown
    total_tax: float
    gross_tax_p1: float
    gross_tax_p2: float
    p1_box1_tax: float
    p2_box1_tax: float
    box3_tax: float
    p1_taxable_income_box1: float
    p2_taxable_income_box1: float
    p1_credits: float
    p2_credits: float

    # Net Income & Cash Flow
    household_net_income: float
    household_expenses: float
    mortgage_interest_paid: float
    mortgage_principal_paid: float
    pillar3_contributions: float
    cash_flow_surplus_deficit: float

    # Wealth & Assets
    assets_start_of_year: float
    assets_end_of_year: float
    savings_pot: float
    investments_pot: float
    mortgage_remaining: float
    home_value: float
    home_equity: float
    p1_pillar3_pot: float
    p2_pillar3_pot: float
