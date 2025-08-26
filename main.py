# main.py
# Description: The main entry point for running the financial forecaster.

from src.config_loader import load_config
from src.simulation import run_full_simulation
from src.reporter import export_to_excel  # Updated import


def main():
    """
    Main function to load configuration, run the simulation, and report results.
    """
    print("Starting financial forecast...")

    # 1. Load configuration from the JSON file
    try:
        config = load_config("configs/input.json")
    except FileNotFoundError:
        print("ERROR: input.json not found. Please create it.")
        return
    except Exception as e:
        print(f"ERROR: Failed to load or parse input.json: {e}")
        return

    # 2. Run the simulation
    simulation_results = run_full_simulation(config)

    # 3. Export the results to Excel
    export_to_excel(simulation_results)

    # 4. Print key results for the first year
    if simulation_results:
        first = simulation_results[0]
        print("\n--- Key results for first year ---")
        print(f"Gross income:       € {first.p1_gross_income:,.2f}")
        print(f"Gross Box 1 tax:    € {first.gross_tax_p1:,.2f}")
        print(f"Tax credits:        € {first.p1_credits:,.2f}")
        print(f"Income tax (Box 1): € {first.p1_box1_tax:,.2f}")
        print(f"Net income:         € {first.household_net_income:,.2f}")
        print("-------------------------------")

    print("\nForecast complete.")


if __name__ == "__main__":
    main()
