# test_tax_calculator.py
# Description: Unit tests for the tax calculation functions.

import unittest
import os
from src.config_loader import load_config
from src.tax import (
    calculate_eigenwoningforfait,
    calculate_box1_taxable_income,
    calculate_gross_box1_tax,
    calculate_tax_credits,
    calculate_box3_tax,
)

INPUT_FP = os.path.join(os.path.dirname(__file__), "input_test.json")


class TestTaxCalculator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Load configuration once for all tests."""
        cls.config = load_config(INPUT_FP)
        cls.person1 = cls.config.persoon1
        cls.household = cls.config.huishouden
        cls.fiscal_params = cls.config.fiscal_params
        # Set some initial values for testing (single person setup)
        cls.person1.inkomen_uit_werk = 80000
        cls.household.woning.jaarlijkse_rentebetaling = (
            cls.household.woning.hypotheek_restschuld
            * cls.household.woning.hypotheek_rente
        )

    def test_calculate_eigenwoningforfait(self):
        """Test calculation of eigenwoningforfait."""
        woz = self.household.woning.woz_waarde  # 500,000
        ewf = calculate_eigenwoningforfait(woz, self.fiscal_params)
        # Expected: 500,000 * 0.35% = 1750
        self.assertAlmostEqual(ewf, 1750.0)

    def test_calculate_box1_taxable_income(self):
        """Test the calculation of taxable income in Box 1."""
        # Single person (no partner split)
        # Gross income: 80,000
        # Mortgage interest: 300,000 * 2.5% = 7,500
        # EWF: 500,000 * 0.35% = 1,750
        # Net deduction: 7,500 - 1,750 = 5,750
        # Taxable income: 80,000 - 5,750 = 74,250
        taxable_income = calculate_box1_taxable_income(
            self.person1, self.household, self.fiscal_params
        )
        self.assertAlmostEqual(taxable_income, 74250.0)

    def test_calculate_gross_box1_tax(self):
        """Test the gross tax calculation based on brackets."""
        # 2025 brackets (non-AOW):
        # up to 38,441 at 35.82% => 13,769.57
        # 38,441 - 74,250 (35,809) at 37.48% => 13,421.21
        # Total ≈ 27,190.78
        taxable_income = 74250.0
        gross_tax = calculate_gross_box1_tax(
            taxable_income, is_aow_age=False, params=self.fiscal_params
        )
        self.assertAlmostEqual(gross_tax, 27190.78, places=2)

    def test_calculate_tax_credits(self):
        """Test the calculation of tax credits."""
        # 2025 general credit (approx) + arbeidskorting 2025 (phase-out range)
        # Arbeidskorting ≈ 3,194.92; Algemene HK ≈ 119.97 -> total ≈ 3,314.89
        credits = calculate_tax_credits(
            74250.0, 80000, False, self.household, self.fiscal_params
        )
        self.assertAlmostEqual(credits, 3314.89, places=2)

    def test_calculate_box3_tax(self):
        """Test the wealth tax calculation."""

        # Wealth: 30k savings + 50k investments = 80k, debts 5k => net 75k
        # Allowance (single): 57k; taxable base 18k
        # Box 3 tax total ≈ 276.18
        box3 = calculate_box3_tax(self.household, self.fiscal_params)
        self.assertAlmostEqual(box3["total"], 276.18, places=2)

        # Test with higher wealth
        self.household.vermogen.beleggingen = 200000  # Total wealth = 230k, net = 225k
        # Notional return: (30k * 1%) + (200k * 6.04%) - (5k * 2.47%) = 300 + 12080 - 123.5 = 12256.5
        # Taxable base: 225k - 57k = 168k
        # Taxable return: 12256.5 * (168000 / 225000) = 9151.52
        # Tax: 9151.52 * 36% ≈ 3294.55
        box3 = calculate_box3_tax(self.household, self.fiscal_params)
        # Single allowance => higher tax than partner case; ≈ 3,294.55
        self.assertAlmostEqual(box3["total"], 3294.55, places=2)
        # Restore for other tests
        self.household.vermogen.beleggingen = 50000


if __name__ == "__main__":
    unittest.main()
