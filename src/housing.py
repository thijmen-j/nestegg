"""
housing.py
Domain logic for home value projection and mortgage payments.

Pure functions only; state updates are done by the orchestrator.
"""

from __future__ import annotations

from datetime import date
from typing import Dict

from src.data_models import Mortgage, EconomicParameters


def annuity_payment(principal: float, rate: float, periods: int) -> float:
    """Fixed annuity payment given remaining principal, annual rate, and periods (years).
    Returns 0 if periods <= 0.
    """
    if periods <= 0:
        return principal
    if rate == 0:
        return principal / periods if periods > 0 else 0.0
    return principal * (rate * (1 + rate) ** periods) / ((1 + rate) ** periods - 1)


def project_home_value(woz_waarde: float, hpi: float, years_since_start: int) -> float:
    """Projects home value using a constant yearly HPI growth rate."""
    return float(woz_waarde) * ((1.0 + float(hpi or 0.0)) ** int(years_since_start))


def _years_between_as_age(later: date, earlier: date) -> int:
    """Replicates the age-like year difference used in the legacy code (used for lineair term calc)."""
    return (
        later.year
        - earlier.year
        - ((later.month, later.day) < (earlier.month, earlier.day))
    )


def compute_mortgage_payment(
    mortgage: Mortgage, economic: EconomicParameters, current_date: date
) -> Dict[str, float]:
    """Computes this year's mortgage interest and principal and the new remaining balance.

    Returns dict:
    - interest: float
    - principal: float
    - new_restschuld: float
    - new_rate: float
    """
    rest = float(mortgage.hypotheek_restschuld)
    if current_date.year > mortgage.hypotheek_einddatum.year or rest <= 0:
        return {
            "interest": 0.0,
            "principal": 0.0,
            "new_restschuld": rest,
            "new_rate": mortgage.hypotheek_rente,
        }

    # Rate reset at end of fixed-rate period
    current_rate = (
        economic.toekomstige_hypotheek_rente
        if current_date > mortgage.rentevaste_einddatum
        else mortgage.hypotheek_rente
    )

    interest_paid = rest * current_rate
    principal_paid = 0.0

    if mortgage.hypotheek_type == "aflossingsvrij":
        principal_paid = 0.0
    elif mortgage.hypotheek_type == "lineair":
        # Keep behavior consistent with legacy: approximate original term in years.
        original_term = mortgage.hypotheek_einddatum.year - (
            current_date.year
            - _years_between_as_age(mortgage.hypotheek_einddatum, current_date)
        )
        principal_paid = (
            (mortgage.hypotheek_origineel / original_term) if original_term > 0 else 0.0
        )
    elif mortgage.hypotheek_type == "annuiteit":
        remaining_term = max(0, mortgage.hypotheek_einddatum.year - current_date.year)
        total_payment = annuity_payment(rest, current_rate, remaining_term)
        principal_paid = max(0.0, total_payment - interest_paid)
    else:
        raise ValueError(f"Unknown mortgage type {mortgage.hypotheek_type}")

    principal_paid = min(rest, max(0.0, principal_paid))
    new_rest = rest - principal_paid

    return {
        "interest": float(interest_paid),
        "principal": float(principal_paid),
        "new_restschuld": float(new_rest),
        "new_rate": float(current_rate),
    }


def compute_home_equity(home_value: float, restschuld: float) -> float:
    return max(0.0, float(home_value) - float(restschuld))
