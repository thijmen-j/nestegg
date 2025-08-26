# tax_calculator.py
# Description: Contains all functions for calculating Dutch income (Box 1) and wealth (Box 3) taxes.

from src.data_models import Person, Household, FiscalParameters
from typing import Dict


def calculate_eigenwoningforfait(woz_waarde: float, params: FiscalParameters) -> float:
    """Calculates the notional rental value (eigenwoningforfait)."""
    # TODO: Implement a more detailed bracket system if needed.
    # For now, using the main bracket from the parameters.
    for bracket in params.eigenwoningforfait:
        if woz_waarde >= bracket["van_woz"] and woz_waarde < bracket["tot_woz"]:
            return woz_waarde * bracket["percentage"]
    # Fallback for very high values (can be expanded later)
    return 0.0


def calculate_box1_taxable_income_with_details(
    person: Person, household: Household, params: FiscalParameters
) -> dict:
    """Calculates Box 1 taxable income with detailed components.
    Returns dict with keys: taxable_income, income_total, ewf, mortgage_interest, net_deduction.
    """
    income = person.inkomen_uit_werk + person.inkomen_uit_pensioen

    # Eigenwoningforfait (EWF)
    ewf = calculate_eigenwoningforfait(household.woning.woz_waarde, params)

    # Mortgage interest deduction (split if partners)
    mortgage_interest = household.woning.jaarlijkse_rentebetaling
    if household.fiscale_partner:
        mortgage_interest /= 2
        ewf /= 2

    # TODO: Implement Wet Hillen for cases where interest <= EWF (net addition).
    net_deduction = mortgage_interest - ewf

    # Apply deduction only if positive
    taxable_income = income - max(0.0, net_deduction)
    taxable_income = max(0.0, taxable_income)

    return {
        "taxable_income": taxable_income,
        "income_total": income,
        "ewf": ewf,
        "mortgage_interest": mortgage_interest,
        "net_deduction": max(0.0, net_deduction),
    }


def calculate_box1_taxable_income(
    person: Person, household: Household, params: FiscalParameters
) -> float:
    """Backwards-compatible wrapper returning only the taxable income value."""
    return calculate_box1_taxable_income_with_details(person, household, params)[
        "taxable_income"
    ]


def calculate_gross_box1_tax(
    taxable_income: float, is_aow_age: bool, params: FiscalParameters
) -> float:
    """Calculates the gross Box 1 tax before credits."""
    tax_brackets = params.box1_tarieven_aow if is_aow_age else params.box1_tarieven

    tax = 0.0
    income_left = taxable_income
    previous_limit = 0.0

    for bracket in tax_brackets:
        if "inkomen_tot" in bracket:
            limit = bracket["inkomen_tot"]
            taxable_in_bracket = max(0, min(income_left, limit - previous_limit))
            tax += taxable_in_bracket * bracket["tarief"]
            income_left -= taxable_in_bracket
            previous_limit = limit
        else:  # Top bracket
            tax += income_left * bracket["tarief"]
            break

    return tax


def calculate_tax_credits(
    taxable_income: float,
    work_income: float,
    is_aow_age: bool,
    household: Household,
    params: FiscalParameters,
) -> float:
    """Calculates the total applicable tax credits."""
    total_credits = 0.0
    credits_params = params.heffingskortingen

    # 1. General Tax Credit (Algemene Heffingskorting)
    ahk_params = (
        credits_params["algemene_heffingskorting_aow"]
        if is_aow_age
        else credits_params["algemene_heffingskorting"]
    )
    credit = ahk_params["max"] - max(
        0,
        (taxable_income - ahk_params["afbouw_vanaf"]) * ahk_params["afbouw_percentage"],
    )
    total_credits += max(0, credit)

    # 2. Labor Tax Credit (Arbeidskorting) — 2025 detailed rules
    if work_income > 0:
        total_credits += max(
            0.0, calculate_arbeidskorting_2025(work_income, is_aow_age, credits_params)
        )

    # 3. Income-dependent Combination Credit (Inkomensafhankelijke Combinatiekorting)
    # TODO: Needs logic to determine who is the lowest earner. For now, we skip.
    # if household.kinderen_aantal > 0 and work_income > some_threshold:
    #   ...

    # 4. Elderly Person's Tax Credit (Ouderenkorting)
    if is_aow_age:
        ok_params = credits_params["ouderenkorting"]
        credit = ok_params["max"] - max(
            0,
            (taxable_income - ok_params["afbouw_vanaf"])
            * ok_params["afbouw_percentage"],
        )
        total_credits += max(0, credit)
        # TODO: Add logic for alleenstaande ouderenkorting (single elderly person's credit).

    return total_credits


def calculate_arbeidskorting_2025(
    work_income: float, is_aow_age: bool, credits_params: dict
) -> float:
    """Piecewise calculation for 2025 arbeidskorting based on Belastingdienst table.
    Uses different parameters for non-AOW vs full-year AOW. If parameters are missing, returns 0.
    """
    ak_params_all = credits_params.get("arbeidskorting_2025")
    if not ak_params_all:
        return 0.0

    key = "aow_hele_jaar" if is_aow_age else "niet_aow"
    p = ak_params_all.get(key)
    if not p:
        return 0.0

    t1 = float(p["t1_max"])
    t2 = float(p["t2_max"])
    t3 = float(p["t3_max"])
    # piecewise coefficients
    p1 = float(p["p1"])
    b2 = float(p["b2"])
    p2 = float(p["p2"])
    b3 = float(p["b3"])
    p3 = float(p["p3"])
    b4 = float(p["b4"])
    p4 = float(p["p4"])

    wi = float(max(0.0, work_income))
    if wi <= t1:
        return wi * p1
    if wi <= t2:
        return b2 + p2 * (wi - t1)
    if wi <= t3:
        return b3 + p3 * (wi - t2)
    # phase-out above t3
    value = b4 - p4 * (wi - t3)
    return max(0.0, value)


def calculate_box3_tax(household: Household, params: FiscalParameters) -> dict:
    """
    Calculates the total wealth tax for the household and breaks it down by asset class.
    Returns a dictionary with the tax breakdown.
    """
    box3_params = params.box3
    total_assets = (
        household.vermogen.spaargeld
        + household.vermogen.beleggingen
        + household.vermogen.overig_vermogen
    )
    total_debts = household.vermogen.overige_schulden

    allowance = box3_params["heffingsvrij_vermogen_pp"] * (
        2 if household.fiscale_partner else 1
    )
    net_wealth = total_assets - total_debts

    if net_wealth <= allowance:
        return {"total": 0.0, "from_savings": 0.0, "from_investments": 0.0}

    return_on_savings = (
        household.vermogen.spaargeld * box3_params["forfaitair_rendement"]["spaargeld"]
    )
    return_on_investments = (
        household.vermogen.beleggingen + household.vermogen.overig_vermogen
    ) * box3_params["forfaitair_rendement"]["beleggingen"]
    cost_of_debts = total_debts * box3_params["forfaitair_rendement"]["schulden"]

    total_notional_return = return_on_savings + return_on_investments - cost_of_debts
    if total_notional_return <= 0:
        return {"total": 0.0, "from_savings": 0.0, "from_investments": 0.0}

    taxable_base = net_wealth - allowance
    taxable_return = total_notional_return * (taxable_base / net_wealth)

    total_tax = taxable_return * box3_params["belastingtarief"]

    # Allocate tax payment back to the asset classes that generated the return
    share_from_savings = (
        return_on_savings / total_notional_return if total_notional_return > 0 else 0
    )
    share_from_investments = (
        return_on_investments / total_notional_return
        if total_notional_return > 0
        else 0
    )

    tax_from_savings = total_tax * share_from_savings
    tax_from_investments = total_tax * share_from_investments

    return {
        "total": total_tax,
        "from_savings": tax_from_savings,
        "from_investments": tax_from_investments,
    }


def apply_mortgage_deduction_cap(
    income_total: float,
    gross_tax_with_deduction: float,
    net_deduction: float,
    is_aow_age: bool,
    params: FiscalParameters,
) -> float:
    """Apply the maximum rate cap to the benefit of mortgage interest deduction.

    Returns the gross tax after capping the benefit (before credits).
    """
    max_rate = max(0.0, params.hypotheekrenteaftrek_max_tarief)
    deduction_benefit_cap = max(0.0, net_deduction) * max_rate
    # Tax without deduction to measure benefit
    gross_without_ded = calculate_gross_box1_tax(income_total, is_aow_age, params)
    actual_benefit = max(0.0, gross_without_ded - gross_tax_with_deduction)
    capped_benefit = min(actual_benefit, deduction_benefit_cap)
    return max(0.0, gross_without_ded - capped_benefit)
