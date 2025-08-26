"""Refactored simulation orchestrator using domain modules."""

from datetime import date
from copy import deepcopy
from typing import List

from src.data_models import AppConfig, YearlyState
from src.housing import (
    project_home_value,
    compute_mortgage_payment,
    compute_home_equity,
)
from src.pension import age_on_date, determine_status, compute_gross_income
from src.cashflow import grow_assets, allocate_cash_and_boxes
from src.tax import (
    calculate_box1_taxable_income_with_details,
    calculate_gross_box1_tax,
    calculate_tax_credits,
    calculate_box3_tax,
    apply_mortgage_deduction_cap,
)


def _prepare_for_next_year(p1, p2):
    p1.bruto_jaarinkomen *= 1 + p1.inkomensgroei
    p2.bruto_jaarinkomen *= 1 + p2.inkomensgroei


def run_full_simulation(config: AppConfig) -> List[YearlyState]:
    p1 = deepcopy(config.persoon1)
    p2 = deepcopy(config.persoon2)
    household = deepcopy(config.huishouden)
    results: List[YearlyState] = []
    p1_p3_pot, p2_p3_pot = p1.pillar3_pot, p2.pillar3_pot

    for year in range(
        config.economic_params.start_jaar_simulatie,
        config.economic_params.eind_jaar_simulatie + 1,
    ):
        current_date = date(year, 1, 1)
        years_since_start = year - config.economic_params.start_jaar_simulatie
        hpi = getattr(config.economic_params, "woningprijs_index", 0.01) or 0.0

        # Basics: status
        p1.huidige_leeftijd = age_on_date(p1.geboortedatum, current_date)
        p2.huidige_leeftijd = age_on_date(p2.geboortedatum, current_date)
        s1 = determine_status(
            p1, config.fiscal_params.aow["AOW_leeftijd_jaren"], current_date
        )
        s2 = determine_status(
            p2, config.fiscal_params.aow["AOW_leeftijd_jaren"], current_date
        )
        p1.is_gepensioneerd = bool(s1["is_retired"])  # persist
        p2.is_gepensioneerd = bool(s2["is_retired"])  # persist
        is_p1_aow = bool(s1["is_aow"])
        is_p2_aow = bool(s2["is_aow"])

        # Housing & mortgage
        home_value = project_home_value(
            household.woning.woz_waarde, hpi, years_since_start
        )
        m = compute_mortgage_payment(
            household.woning, config.economic_params, current_date
        )
        household.woning.jaarlijkse_rentebetaling = m["interest"]
        household.woning.jaarlijkse_aflossing = m["principal"]
        household.woning.hypotheek_rente = m["new_rate"]
        household.woning.hypotheek_restschuld = m["new_restschuld"]
        home_equity = compute_home_equity(
            home_value, household.woning.hypotheek_restschuld
        )

        # Income (work) + Pension
        is_partner = household.fiscale_partner
        g1 = compute_gross_income(
            p1,
            is_p1_aow,
            is_partner,
            p1_p3_pot,
            config.economic_params,
            config.fiscal_params,
        )
        g2 = compute_gross_income(
            p2,
            is_p2_aow,
            is_partner,
            p2_p3_pot,
            config.economic_params,
            config.fiscal_params,
        )
        p1.inkomen_uit_werk = g1["work"] or 0.0
        p2.inkomen_uit_werk = g2["work"] or 0.0
        p1.pillar3_annual_payout = g1.get("pillar3_annual_payout")
        p2.pillar3_annual_payout = g2.get("pillar3_annual_payout")
        p1.inkomen_uit_pensioen = g1["pension_total"] or 0.0
        p2.inkomen_uit_pensioen = g2["pension_total"] or 0.0

        # Taxes (Box 1)
        tax_p1 = {}
        p1_box1 = calculate_box1_taxable_income_with_details(
            p1, household, config.fiscal_params
        )
        tax_p1["taxable_income"] = p1_box1["taxable_income"]
        gross_p1 = calculate_gross_box1_tax(
            tax_p1["taxable_income"], is_p1_aow, config.fiscal_params
        )
        tax_p1["gross_box1_tax"] = gross_p1
        gross_p1_capped = apply_mortgage_deduction_cap(
            p1_box1["income_total"],
            gross_p1,
            p1_box1["net_deduction"],
            is_p1_aow,
            config.fiscal_params,
        )
        credits_p1 = calculate_tax_credits(
            tax_p1["taxable_income"],
            p1.inkomen_uit_werk,
            is_p1_aow,
            household,
            config.fiscal_params,
        )
        tax_p1["credits"] = credits_p1
        tax_p1["box1_tax"] = max(0.0, gross_p1_capped - credits_p1)
        tax_p1["net_income"] = (p1.inkomen_uit_werk + p1.inkomen_uit_pensioen) - tax_p1[
            "box1_tax"
        ]

        tax_p2 = {}
        p2_box1 = calculate_box1_taxable_income_with_details(
            p2, household, config.fiscal_params
        )
        tax_p2["taxable_income"] = p2_box1["taxable_income"]
        gross_p2 = calculate_gross_box1_tax(
            tax_p2["taxable_income"], is_p2_aow, config.fiscal_params
        )
        tax_p2["gross_box1_tax"] = gross_p2
        gross_p2_capped = apply_mortgage_deduction_cap(
            p2_box1["income_total"],
            gross_p2,
            p2_box1["net_deduction"],
            is_p2_aow,
            config.fiscal_params,
        )
        credits_p2 = calculate_tax_credits(
            tax_p2["taxable_income"],
            p2.inkomen_uit_werk,
            is_p2_aow,
            household,
            config.fiscal_params,
        )
        tax_p2["credits"] = credits_p2
        tax_p2["box1_tax"] = max(0.0, gross_p2_capped - credits_p2)
        tax_p2["net_income"] = (p2.inkomen_uit_werk + p2.inkomen_uit_pensioen) - tax_p2[
            "box1_tax"
        ]

        # Box 3
        assets_start = (
            household.vermogen.spaargeld
            + household.vermogen.beleggingen
            + household.vermogen.overig_vermogen
        )
        box3_tax_breakdown = calculate_box3_tax(household, config.fiscal_params)

        # Wealth and cash flow
        grow = grow_assets(
            household.vermogen, config.economic_params, p1_p3_pot, p2_p3_pot
        )
        p1_p3_pot, p2_p3_pot = grow["p1_p3_pot"], grow["p2_p3_pot"]
        alloc = allocate_cash_and_boxes(
            household.vermogen,
            tax_p1["net_income"] + tax_p2["net_income"],
            household.huidige_jaarlijkse_uitgaven,
            m["interest"],
            m["principal"],
            box3_tax_breakdown,
            p1,
            p2,
            config.economic_params,
            p1_p3_pot,
            p2_p3_pot,
        )
        p1_p3_pot, p2_p3_pot = alloc.get("p1_p3_pot", p1_p3_pot), alloc.get(
            "p2_p3_pot", p2_p3_pot
        )

        _prepare_for_next_year(p1, p2)

        yearly_state = YearlyState(
            year=year,
            p1_age=p1.huidige_leeftijd,
            p2_age=p2.huidige_leeftijd,
            p1_is_retired=p1.is_gepensioneerd,
            p2_is_retired=p2.is_gepensioneerd,
            p1_gross_income=(p1.inkomen_uit_werk + p1.inkomen_uit_pensioen),
            p2_gross_income=(p2.inkomen_uit_werk + p2.inkomen_uit_pensioen),
            p1_income_work=p1.inkomen_uit_werk,
            p2_income_work=p2.inkomen_uit_werk,
            p1_income_pension=p1.inkomen_uit_pensioen,
            p2_income_pension=p2.inkomen_uit_pensioen,
            p1_pension_aow=float(g1["aow"] or 0.0),
            p1_pension_pillar2=float(g1["pillar2"] or 0.0),
            p1_pension_pillar3=float(g1["pillar3"] or 0.0),
            p2_pension_aow=float(g2["aow"] or 0.0),
            p2_pension_pillar2=float(g2["pillar2"] or 0.0),
            p2_pension_pillar3=float(g2["pillar3"] or 0.0),
            total_tax=tax_p1["box1_tax"]
            + tax_p2["box1_tax"]
            + box3_tax_breakdown["total"],
            p1_box1_tax=tax_p1["box1_tax"],
            p2_box1_tax=tax_p2["box1_tax"],
            box3_tax=box3_tax_breakdown["total"],
            p1_taxable_income_box1=tax_p1["taxable_income"],
            p2_taxable_income_box1=tax_p2["taxable_income"],
            p1_credits=tax_p1["credits"],
            p2_credits=tax_p2["credits"],
            household_net_income=tax_p1["net_income"] + tax_p2["net_income"],
            household_expenses=household.huidige_jaarlijkse_uitgaven,
            mortgage_interest_paid=m["interest"],
            mortgage_principal_paid=m["principal"],
            pillar3_contributions=alloc["pillar3_contrib_total"],
            cash_flow_surplus_deficit=alloc["cash_flow"],
            assets_start_of_year=assets_start,
            assets_end_of_year=household.vermogen.spaargeld
            + household.vermogen.beleggingen
            + household.vermogen.overig_vermogen,
            savings_pot=household.vermogen.spaargeld,
            investments_pot=household.vermogen.beleggingen,
            mortgage_remaining=household.woning.hypotheek_restschuld,
            home_value=home_value,
            home_equity=home_equity,
            p1_pillar3_pot=p1_p3_pot,
            p2_pillar3_pot=p2_p3_pot,
            gross_tax_p1=tax_p1["gross_box1_tax"],
            gross_tax_p2=tax_p2["gross_box1_tax"],
        )
        results.append(yearly_state)

    return results
