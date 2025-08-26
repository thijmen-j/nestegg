# reporter.py

import pandas as pd
from typing import List
from openpyxl.utils import get_column_letter
from src.data_models import YearlyState


def export_to_excel(
    results: List[YearlyState], filename: str = "financial_forecast.xlsx"
):
    """Exports the simulation results to a hyper-detailed, formatted Excel file."""
    if not results:
        print("No simulation results to export.")
        return

    data_for_df = [result.__dict__ for result in results]
    df = pd.DataFrame(data_for_df)

    column_order = [
        # Overview
        "year",
        "p1_age",
        "p2_age",
        "p1_is_retired",
        "p2_is_retired",
        # --- Income ---
        "p1_gross_income",
        "p2_gross_income",
        "household_net_income",
        "p1_income_work",
        "p2_income_work",
        "p1_income_pension",
        "p2_income_pension",
        "p1_pension_aow",
        "p1_pension_pillar2",
        "p1_pension_pillar3",
        "p2_pension_aow",
        "p2_pension_pillar2",
        "p2_pension_pillar3",
        # --- Cash Flow ---
        "household_expenses",
        "mortgage_interest_paid",
        "mortgage_principal_paid",
        "pillar3_contributions",
        "total_tax",
        "cash_flow_surplus_deficit",
        # --- Wealth & Assets ---
        "assets_start_of_year",
        "assets_end_of_year",
        "savings_pot",
        "investments_pot",
        "p1_pillar3_pot",
        "p2_pillar3_pot",
        "mortgage_remaining",
        # --- Tax Deep Dive ---
        "p1_box1_tax",
        "p2_box1_tax",
        "box3_tax",
        "p1_taxable_income_box1",
        "p2_taxable_income_box1",
        "p1_credits",
        "p2_credits",
        "gross_tax_p1",
        "gross_tax_p2",
    ]
    df = df[column_order]

    with pd.ExcelWriter(filename, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name="Hyper Detailed Forecast")
        worksheet = writer.sheets["Hyper Detailed Forecast"]

        # Auto-fit column widths
        for col_idx, column in enumerate(
            worksheet.columns, 1
        ):  # Start index at 1 for column letters
            column_letter = get_column_letter(col_idx)
            header_length = len(str(worksheet[f"{column_letter}1"].value))
            # Safely get max length, handle potential empty columns
            values = [cell.value for cell in column if cell.value is not None]
            max_val_length = (
                len(str(max(values, key=lambda x: len(str(x))))) if values else 0
            )

            adjusted_width = max(header_length, max_val_length) + 2
            worksheet.column_dimensions[column_letter].width = adjusted_width

        # Apply currency formatting
        for col_idx, col_name in enumerate(
            df.columns, 1
        ):  # Start index at 1 for column letters
            if (
                df[col_name].dtype in ["float64", "int64"]
                and "age" not in col_name
                and col_name != "year"
            ):
                # --- THIS IS THE CORRECTED LOGIC ---
                col_letter = get_column_letter(col_idx)
                for cell in worksheet[col_letter]:
                    if cell.row > 1:
                        cell.number_format = "€ #,##0"

    print(f"\nSuccessfully exported hyper-detailed forecast to '{filename}'")
