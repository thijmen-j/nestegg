"""
pension.py
Domain logic for ages/status and AOW/Pillar2/Pillar3 income calculations.
"""

from __future__ import annotations

from datetime import date
from typing import Dict, Optional

from src.data_models import Person, EconomicParameters, FiscalParameters
from src.housing import annuity_payment


def age_on_date(birthdate: date, current_date: date) -> int:
    return (
        current_date.year
        - birthdate.year
        - ((current_date.month, current_date.day) < (birthdate.month, birthdate.day))
    )


def determine_status(
    person: Person, aow_age: int, current_date: date
) -> Dict[str, object]:
    age = age_on_date(person.geboortedatum, current_date)
    desired = person.gewenste_pensioenleeftijd or aow_age
    is_retired = age >= desired
    is_aow = age >= aow_age
    return {"age": age, "is_retired": is_retired, "is_aow": is_aow}


def calculate_pension_breakdown(
    person: Person,
    is_aow: bool,
    is_partner: bool,
    pillar3_pot: float,
    econ: EconomicParameters,
    fiscal: FiscalParameters,
    existing_pillar3_annual_payout: Optional[float],
) -> Dict[str, float | None]:
    # AOW
    aow_monthly = (
        fiscal.aow["bruto_maand_samenwonend_pp"]
        if is_partner
        else fiscal.aow["bruto_maand_alleenstaand"]
    )
    aow_income = (aow_monthly * 12 if is_aow else 0.0) * float(
        getattr(person, "aow_factor", 1.0)
    )

    pillar2_income = 0.0
    pillar3_income = 0.0
    p3_annual_payout = existing_pillar3_annual_payout

    if person and getattr(person, "is_gepensioneerd", False):
        # Pillar 2
        adj = econ.adjustment_pillar2_payout_actual_retirement_age.get(
            person.gewenste_pensioenleeftijd, 1.0
        )
        pillar2_income = person.pillar2_monthly_gross * 12 * adj

        # Pillar 3 (compute once)
        if p3_annual_payout is None:
            payout_term = econ.levensverwachting_vanaf_pensioen - (
                getattr(person, "huidige_leeftijd", 0) or 0
            )
            p3_annual_payout = annuity_payment(
                pillar3_pot, econ.pensioen_rekenrente, payout_term
            )
        pillar3_income = p3_annual_payout or 0.0

    total = aow_income + pillar2_income + pillar3_income
    return {
        "aow": aow_income,
        "pillar2": pillar2_income,
        "pillar3": pillar3_income,
        "total": total,
        "pillar3_annual_payout": p3_annual_payout,
    }


def compute_gross_income(
    person: Person,
    is_aow: bool,
    is_partner: bool,
    pillar3_pot: float,
    econ: EconomicParameters,
    fiscal: FiscalParameters,
) -> Dict[str, float | None]:
    work = (
        person.bruto_jaarinkomen
        if not getattr(person, "is_gepensioneerd", False)
        else 0.0
    )
    breakdown = calculate_pension_breakdown(
        person,
        is_aow,
        is_partner,
        pillar3_pot,
        econ,
        fiscal,
        person.pillar3_annual_payout,
    )
    pension_total = float(breakdown["total"] or 0.0)
    total = float(work) + pension_total
    return {
        "work": work,
        "pension_total": pension_total,
        "aow": breakdown["aow"],
        "pillar2": breakdown["pillar2"],
        "pillar3": breakdown["pillar3"],
        "total": total,
        "pillar3_annual_payout": breakdown["pillar3_annual_payout"],
    }
