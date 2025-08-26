"""
cashflow.py
Cash flow and Box 3-related asset updates.
"""

from __future__ import annotations

from typing import Dict

from src.data_models import Assets, EconomicParameters, Person


def grow_assets(
    assets: Assets,
    econ: EconomicParameters,
    p1_p3_pot: float,
    p2_p3_pot: float,
) -> Dict[str, float]:
    assets.spaargeld *= 1 + econ.rendement_spaargeld
    assets.beleggingen *= 1 + econ.rendement_beleggingen
    p1_p3_pot *= 1 + econ.rendement_beleggingen
    p2_p3_pot *= 1 + econ.rendement_beleggingen
    return {
        "p1_p3_pot": p1_p3_pot,
        "p2_p3_pot": p2_p3_pot,
    }


def allocate_cash_and_boxes(
    assets: Assets,
    net_income_total: float,
    annual_expenses: float,
    mortgage_interest: float,
    mortgage_principal: float,
    box3_tax_breakdown: Dict[str, float],
    p1: Person,
    p2: Person,
    econ: EconomicParameters,
    p1_p3_pot: float,
    p2_p3_pot: float,
) -> Dict[str, float]:
    # Mortgage payments reduce cash; interest also reduces cash but is only partially offset via taxes.
    cash_flow = (
        net_income_total - annual_expenses - (mortgage_interest + mortgage_principal)
    )

    # Pillar 3 contributions (only if not retired) and limited by available cash
    contrib_p1 = (
        min(p1.pillar3_annual_contribution, max(0.0, cash_flow))
        if not p1.is_gepensioneerd
        else 0.0
    )
    cash_flow -= contrib_p1
    contrib_p2 = (
        min(p2.pillar3_annual_contribution, max(0.0, cash_flow))
        if not p2.is_gepensioneerd
        else 0.0
    )
    cash_flow -= contrib_p2
    p1_p3_pot += contrib_p1
    p2_p3_pot += contrib_p2

    # Allocate surplus or cover deficit
    if cash_flow > 0:
        assets.spaargeld += cash_flow * econ.allocatie_overschot_sparen
        assets.beleggingen += cash_flow * (1 - econ.allocatie_overschot_sparen)
    elif cash_flow < 0:
        deficit = abs(cash_flow)
        from_savings = min(assets.spaargeld, deficit)
        assets.spaargeld -= from_savings
        deficit -= from_savings
        if deficit > 0:
            from_investments = min(assets.beleggingen, deficit)
            assets.beleggingen -= from_investments
            deficit -= from_investments
        # Remaining negative cash_flow is ignored (can't borrow here)

    # Pay Box 3 tax from corresponding buckets
    assets.spaargeld -= min(
        assets.spaargeld, box3_tax_breakdown.get("from_savings", 0.0)
    )
    assets.beleggingen -= min(
        assets.beleggingen, box3_tax_breakdown.get("from_investments", 0.0)
    )

    return {
        "cash_flow": cash_flow,
        "pillar3_contrib_total": contrib_p1 + contrib_p2,
        "p1_p3_pot": p1_p3_pot,
        "p2_p3_pot": p2_p3_pot,
    }
