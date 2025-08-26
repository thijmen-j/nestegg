# Nestera

This is a tool designed to help with pension calculations and simulations. It provides a dashboard for visualizing financial forecasts and analyzing tax implications.

## Features

- **Financial Forecasting**: Generate detailed financial forecasts using input data.
- **Tax Calculations**: Simulate tax scenarios and their impact on pensions.
- **Interactive Dashboard**: Visualize data and interact with various parameters.

## Requirements

- Python 3.10 or higher
- Dependencies managed via pip

## Installation

1. Clone the repository:
   ```bash
   git clone https://github.com/thijmen-j/nestera.git
   ```
2. Navigate to the project directory:
   ```bash
   cd nestera
   ```
3. Set up a virtual environment:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\Activate
   ```
4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Usage

Run the dashboard:

```bash
streamlit run dashboard.py
```

## License

This project is licensed under the MIT License.

## Documentation

- See INPUTS_OUTPUTS_CALCULATIONS.md for a concise overview of inputs, outputs, and the calculations performed by the tool.
- See TODO.md for the backlog of not-yet-implemented tax features and other items.
