# dashboard.py
# De gebruikersinterface voor de Inkomens- en Vermogensprognose tool.

import streamlit as st
import pandas as pd
import plotly.express as px
import json
import os
import sys
import importlib
from pathlib import Path
from datetime import date, datetime
import copy


# Importeer onze bestaande simulatie logica (robuust)
def _try_import(name: str):
    try:
        return importlib.import_module(name)
    except ModuleNotFoundError:
        return None


# 1) Probeer root-modules
_cfg_mod = _try_import("config_loader")
_sim_mod = _try_import("simulation")

# 2) Zo niet, probeer src-packages
if _cfg_mod is None or _sim_mod is None:
    _cfg_mod = _cfg_mod or _try_import("src.config_loader")
    _sim_mod = _sim_mod or _try_import("src.simulation")

# 3) Als nog niet gelukt, voeg zowel project-root als src toe aan sys.path en probeer opnieuw
if _cfg_mod is None or _sim_mod is None:
    REPO_ROOT = Path(__file__).resolve().parents[2]
    SRC_DIR = REPO_ROOT / "src"
    for p in (REPO_ROOT, SRC_DIR):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    _cfg_mod = (
        _cfg_mod or _try_import("config_loader") or _try_import("src.config_loader")
    )
    _sim_mod = _sim_mod or _try_import("simulation") or _try_import("src.simulation")

if _cfg_mod is None or _sim_mod is None:
    raise ModuleNotFoundError(
        "Kan modules 'config_loader' en/of 'simulation' niet importeren."
    )

load_config_from_dict = _cfg_mod.load_config_from_dict
run_full_simulation = _sim_mod.run_full_simulation

# --- App Configuratie ---
st.set_page_config(page_title="Maak je dromen waar", layout="wide")


# --- Eenvoudige wachtwoordbeveiliging (alleen actief als APP_PASSWORD is gezet) ---
def _require_password_once():
    """If APP_PASSWORD is configured via st.secrets or env, gate the app behind a single password prompt.
    Locally (no secret/env), this does nothing.
    """
    expected = None
    try:
        # Prefer secrets if available (Streamlit Cloud / remote)
        if "APP_PASSWORD" in st.secrets:
            expected = st.secrets["APP_PASSWORD"]
        elif (
            "auth" in st.secrets
            and isinstance(st.secrets["auth"], dict)
            and "password" in st.secrets["auth"]
        ):
            expected = st.secrets["auth"]["password"]
    except Exception:
        # st.secrets may not be available locally; fall back to env
        pass

    # Fallback to environment variable (container/VM deployments)
    if not expected:
        expected = os.environ.get("APP_PASSWORD")

    if not expected:
        return  # No password configured => no gating (useful for local runs)

    if st.session_state.get("__auth_ok__"):
        return

    st.title("🔒 Beveiligde toegang")
    pw = st.text_input("Voer wachtwoord in", type="password", key="__pw_input")
    if pw:
        if pw == str(expected):
            st.session_state["__auth_ok__"] = True
            st.rerun()
        else:
            st.error("Onjuist wachtwoord")
    st.stop()


_require_password_once()

# --- Hoofdlogica van de App ---
st.title("Maak je dromen waar")
st.markdown(
    "Een eenvoudige tool om te kijken of jullie financiële situatie aansluit bij jullie dromen."
)


# --- Hulpfunctie om standaard data te laden ---
@st.cache_data
def get_default_config(_file_mtime: float):
    """Laadt het standaard input.json bestand om het formulier vooraf in te vullen.
    Cache wordt ongeldig gemaakt als de wijzigingsdatum van input.json verandert.
    """
    # Gebruik een absoluut pad naar input.json vanaf de projectroot
    with open(DEFAULT_CONFIG_PATH, "r") as f:
        return json.load(f)


# --- Zijbalk voor Gebruikersinvoer ---
st.sidebar.header("Uw financiële profiel")

# Laad de standaardwaarden uit ons JSON-bestand
DEFAULT_CONFIG_PATH = Path(__file__).resolve().parents[2] / "configs/input.json"
_config_mtime = os.path.getmtime(DEFAULT_CONFIG_PATH)
defaults = get_default_config(_config_mtime)

# Als input.json is gewijzigd sinds de laatste run, reset relevante widget-state
if st.session_state.get("config_mtime") != _config_mtime:
    st.session_state["config_mtime"] = _config_mtime
    # Verwijder keys zodat Streamlit de nieuwe defaults gebruikt
    for _k in [
        "p1_pension_age",
        "p2_pension_age",
        "p1_current_age",
        "p2_current_age",
    ]:
        if _k in st.session_state:
            del st.session_state[_k]
p1_defaults = defaults.get("persoon1", {})
p2_defaults = defaults.get("persoon2", {})
econ_defaults = defaults.get("parameters", {})
house_defaults = defaults.get("huishouden", {})
woning_defaults = house_defaults.get("woning", {})
vermogen_defaults = house_defaults.get("vermogen", {})
# Load chart palettes from Streamlit theme config
chart_cat_colors = st.get_option("theme.chartCategoricalColors")
chart_seq_colors = st.get_option("theme.chartSequentialColors")

with st.sidebar:
    # Kies of je met 1 of 2 personen invult
    num_people = st.radio(
        "Aantal personen",
        options=["1 persoon", "2 personen"],
        index=1 if house_defaults.get("fiscale_partner", True) else 0,
        horizontal=True,
        key="num_people",
    )
    show_p2 = num_people == "2 personen"
    # Move button to top
    with st.expander("Basisgegevens", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            st.write("**Julia**")
            # Afgeleid van geboortedatum dd-mm-YYYY
            try:
                dob_str = p1_defaults.get("geboortedatum", "01-01-1985")
                dob = datetime.strptime(dob_str, "%d-%m-%Y").date()
                today = date.today()
                p1_birth_year = dob.year
                p1_age_default = (
                    today.year
                    - dob.year
                    - ((today.month, today.day) < (dob.month, dob.day))
                )
            except Exception:
                p1_birth_year = 1985
                p1_age_default = max(0, date.today().year - p1_birth_year)
            p1_current_age = st.number_input(
                "Huidige leeftijd",
                value=int(p1_age_default),
                step=1,
                key="p1_current_age",
            )
            p1_income_monthly = st.number_input(
                "Bruto maandinkomen",
                value=int(p1_defaults.get("bruto_jaarinkomen", 0)) // 12,
                step=100,
                key="p1_income_monthly",
            )
        # Person 2 inputs (conditionally rendered)
        if show_p2:
            with col2:
                st.write("**Shaniqua**")
                try:
                    dob_str = p2_defaults.get("geboortedatum", "01-01-1987")
                    dob = datetime.strptime(dob_str, "%d-%m-%Y").date()
                    today = date.today()
                    p2_birth_year = dob.year
                    p2_age_default = (
                        today.year
                        - dob.year
                        - ((today.month, today.day) < (dob.month, dob.day))
                    )
                except Exception:
                    p2_birth_year = 1987
                    p2_age_default = max(0, date.today().year - p2_birth_year)
                p2_current_age = st.number_input(
                    "Huidige leeftijd",
                    value=int(p2_age_default),
                    step=1,
                    key="p2_current_age",
                )
                p2_income_monthly = st.number_input(
                    "Bruto maandinkomen",
                    value=int(p2_defaults.get("bruto_jaarinkomen", 0)) // 12,
                    step=100,
                    key="p2_income_monthly",
                )
        else:
            p2_current_age = None
            p2_income_monthly = 0
        monthly_expenses = st.number_input(
            "Maandelijkse uitgaven (€)",
            value=int(house_defaults.get("huidige_jaarlijkse_uitgaven", 0)) // 12,
            step=100,
            key="monthly_expenses",
        )
        fiscal_partner = st.selectbox(
            "Fiscale partner?",
            options=["Ja", "Nee"],
            index=0 if house_defaults.get("fiscale_partner", True) else 1,
            key="fiscal_partner",
        )
        # Als 1 persoon wordt ingevuld, is er geen fiscale partner
        if not show_p2:
            fiscal_partner = "Nee"

    with st.expander("Pensioen", expanded=True):
        if show_p2:
            col1, col2 = st.columns(2)
        else:
            col1 = st.columns(1)[0]
        with col1:
            st.write("**Julia**")
            p1_pension_age = st.slider(
                "Gewenste pensioenleeftijd",
                int(55),
                int(75),
                int(p1_defaults["gewenste_pensioenleeftijd"]),
                key="p1_pension_age",
            )
            p1_pillar3 = st.number_input(
                "Pijler 3 pensioen (€)",
                value=float(p1_defaults.get("pijler3_huidig", 0)),
                step=1000.0,
                key="p1_pillar3",
            )
            p1_pillar2 = st.number_input(
                "Verwachte pijler 2 pensioen per maand (€)",
                value=float(p1_defaults.get("pensioen_pijler2_huidig", 0)),
                step=100.0,
                key="p1_pillar2",
                help="Je kunt je verwachte pijler 2 pensioen vinden op mijnpensioenoverzicht.nl.",
            )
            p1_pillar3_contrib = st.number_input(
                "Pijler 3 jaarlijkse inleg (€)",
                value=float(p1_defaults.get("pijler3_jaarlijkse_inleg", 0)),
                step=100.0,
                key="p1_pillar3_contrib",
            )
            p1_aow_factor = (
                st.slider(
                    "AOW factor (%)",
                    min_value=0,
                    max_value=100,
                    value=int(round(100 * float(p1_defaults.get("aow_factor", 1.0)))),
                    step=1,
                    key="p1_aow_factor",
                    help="Kies welk percentage AOW je verwacht te ontvangen (100% na 50 jaar wonen/werken in NL)",
                )
                / 100.0
            )
        # Person 2 pension inputs (conditionally rendered)
        if show_p2:
            with col2:
                st.write("**Shaniqua**")
                p2_pension_age = st.slider(
                    "Gewenste pensioenleeftijd",
                    int(55),
                    int(75),
                    int(p2_defaults["gewenste_pensioenleeftijd"]),
                    key="p2_pension_age",
                )
                p2_pillar3 = st.number_input(
                    "Pijler 3 pensioen (€)",
                    value=float(p2_defaults.get("pijler3_huidig", 0)),
                    step=1000.0,
                    key="p2_pillar3",
                )
                p2_pillar2 = st.number_input(
                    "Verwachte pijler 2 pensioen per maand (€)",
                    value=float(p2_defaults.get("pensioen_pijler2_huidig", 0)),
                    step=100.0,
                    key="p2_pillar2",
                    help="Je kunt je verwachte pijler 2 pensioen vinden op mijnpensioenoverzicht.nl.",
                )
                p2_pillar3_contrib = st.number_input(
                    "Pijler 3 jaarlijkse inleg (€)",
                    value=float(p2_defaults.get("pijler3_jaarlijkse_inleg", 0)),
                    step=100.0,
                    key="p2_pillar3_contrib",
                )
                p2_aow_factor = (
                    st.slider(
                        "AOW factor (%)",
                        min_value=0,
                        max_value=100,
                        value=int(
                            round(100 * float(p2_defaults.get("aow_factor", 1.0)))
                        ),
                        step=1,
                        key="p2_aow_factor",
                        help="Kies welk percentage AOW je verwacht te ontvangen (100% na 50 jaar wonen/werken in NL)",
                    )
                    / 100.0
                )
        else:
            p2_pension_age = int(p2_defaults.get("gewenste_pensioenleeftijd", 67) or 67)
            p2_pillar3 = 0.0
            p2_pillar2 = 0.0
            p2_pillar3_contrib = 0.0
            p2_aow_factor = 1.0

    with st.expander("Vermogen & woning", expanded=False):
        woz_waarde = st.number_input(
            "Huidige woningwaarde (WOZ) (€)",
            value=float(woning_defaults.get("woz_waarde", 0)),
            step=1000.0,
            key="woz_waarde",
        )
        spaargeld = st.number_input(
            "Huidig spaargeld (€)",
            value=float(vermogen_defaults.get("spaargeld", 0)),
            step=1000.0,
            key="current_savings",
        )
        beleggingen = st.number_input(
            "Huidige beleggingen (€)",
            value=float(vermogen_defaults.get("beleggingen", 0)),
            step=1000.0,
            key="current_investments",
        )
        hypotheek_type = st.selectbox(
            "Hypotheektype",
            options=["aflossingsvrij", "lineair", "annuiteit"],
            index=["aflossingsvrij", "lineair", "annuiteit"].index(
                woning_defaults.get("hypotheek_type", "aflossingsvrij")
            ),
            key="hypotheek_type",
        )
        hypotheek_origineel = st.number_input(
            "Originele hypotheek (€)",
            value=float(woning_defaults.get("hypotheek_origineel", 0)),
            step=1000.0,
            key="hypotheek_origineel",
        )
        hypotheek_restschuld = st.number_input(
            "Huidige hypotheekschuld (€)",
            value=float(woning_defaults.get("hypotheek_restschuld", 0)),
            step=1000.0,
            key="hypotheek_restschuld",
        )
        hypotheek_rente = st.number_input(
            "Hypotheekrente (%)",
            value=float(woning_defaults.get("hypotheek_rente", 0.02)),
            step=0.01,
            key="hypotheek_rente",
            help="Bij variabele rente kun je hier kiezen voor de huidige rente of je verwachte gemiddelde rente voorwaarts. Na einde rentevaste periode wordt de toekomstige rente gebruikt (zie Geavanceerd).",
        )
        hypotheek_eindjaar = st.number_input(
            "Hypotheek eindjaar",
            value=int(
                str(woning_defaults.get("hypotheek_einddatum", "2050-01-01"))[:4]
            ),
            step=1,
            key="hypotheek_eindjaar",
        )
        rentevaste_eindjaar = st.number_input(
            "Rentevaste periode eindjaar",
            value=int(
                str(woning_defaults.get("rentevaste_einddatum", "2030-01-01"))[:4]
            ),
            step=1,
            key="rentevaste_eindjaar",
        )

    with st.expander("Geavanceerd", expanded=False):
        p1_income_growth = (
            st.slider(
                "Jaarlijkse inkomensgroei (%)",
                min_value=0.0,
                max_value=10.0,
                value=float(p1_defaults.get("inkomensgroei", 0.0)) * 100,
                step=0.1,
                key="p1_income_growth",
            )
            / 100.0
        )
        if show_p2:
            p2_income_growth = (
                st.slider(
                    "Jaarlijkse inkomensgroei (Shaniqua) (%)",
                    min_value=0.0,
                    max_value=10.0,
                    value=float(p2_defaults.get("inkomensgroei", 0.0)) * 100,
                    step=0.1,
                    key="p2_income_growth",
                )
                / 100.0
            )
        else:
            p2_income_growth = 0.0

        toekomstige_rente = st.number_input(
            "Toekomstige hypotheekrente na einde rentevaste periode (%)",
            value=float(econ_defaults.get("toekomstige_hypotheek_rente", 0.03)),
            step=0.01,
            key="future_mortgage_rate",
            help="Rente die toegepast wordt ná afloop van de rentevaste periode.",
        )

        investment_return = (
            st.slider(
                "Jaarlijks rendement beleggingen (%)",
                min_value=0.0,
                max_value=15.0,
                value=float(econ_defaults.get("rendement_beleggingen", 0.05)) * 100,
                step=0.5,
                key="investment_return",
            )
            / 100.0
        )

        savings_return = (
            st.slider(
                "Rendement spaargeld (%)",
                min_value=0.0,
                max_value=5.0,
                value=float(econ_defaults.get("rendement_spaargeld", 0.01)) * 100,
                step=0.1,
                key="savings_return",
            )
            / 100.0
        )

        hpi_index = (
            st.slider(
                "Woningprijsindex HPI (%)",
                min_value=-10.0,
                max_value=15.0,
                value=float(econ_defaults.get("woningprijs_index", 0.01)) * 100,
                step=0.1,
                key="hpi_index",
            )
            / 100.0
        )

# --- Auto-run simulatie bij wijzigingen ---
# 1. Werk het configuratie-woordenboek bij met de invoer van de gebruiker
user_config = copy.deepcopy(defaults)
# Convert monthly income to yearly for calculations
# Personen
user_config["persoon1"]["bruto_jaarinkomen"] = float(p1_income_monthly) * 12
user_config["persoon1"]["gewenste_pensioenleeftijd"] = int(p1_pension_age)
user_config["persoon1"]["inkomensgroei"] = float(p1_income_growth)
user_config["persoon1"]["pijler3_huidig"] = float(p1_pillar3)
user_config["persoon1"]["pensioen_pijler2_huidig"] = float(p1_pillar2)
user_config["persoon1"]["pijler3_jaarlijkse_inleg"] = float(p1_pillar3_contrib)
user_config["persoon1"]["aow_factor"] = float(p1_aow_factor)
# Afleiden geboortedatum uit leeftijd (01-01-YYYY)
user_config["persoon1"][
    "geboortedatum"
] = f"01-01-{date.today().year - int(p1_current_age)}"
if show_p2:
    user_config["persoon2"]["bruto_jaarinkomen"] = float(p2_income_monthly) * 12
    user_config["persoon2"]["gewenste_pensioenleeftijd"] = int(p2_pension_age)
    user_config["persoon2"]["inkomensgroei"] = float(p2_income_growth)
    user_config["persoon2"]["pijler3_huidig"] = float(p2_pillar3)
    user_config["persoon2"]["pensioen_pijler2_huidig"] = float(p2_pillar2)
    user_config["persoon2"]["pijler3_jaarlijkse_inleg"] = float(p2_pillar3_contrib)
    user_config["persoon2"]["aow_factor"] = float(p2_aow_factor)
    # p2_current_age kan None lijken voor type-checkers; val dan terug op 30
    _p2_age_int = (
        int(p2_current_age) if isinstance(p2_current_age, (int, float)) else 30
    )
    user_config["persoon2"][
        "geboortedatum"
    ] = f"01-01-{date.today().year - _p2_age_int}"
else:
    user_config["persoon2"]["bruto_jaarinkomen"] = 0.0
    user_config["persoon2"]["gewenste_pensioenleeftijd"] = int(
        p2_defaults.get("gewenste_pensioenleeftijd", 67) or 67
    )
    user_config["persoon2"]["inkomensgroei"] = 0.0
    user_config["persoon2"]["pijler3_huidig"] = 0.0
    user_config["persoon2"]["pensioen_pijler2_huidig"] = 0.0
    user_config["persoon2"]["pijler3_jaarlijkse_inleg"] = 0.0
    user_config["persoon2"]["aow_factor"] = 1.0
    user_config["persoon2"]["geboortedatum"] = p2_defaults.get(
        "geboortedatum", "01-01-2000"
    )

# Huishouden
user_config["huishouden"]["fiscale_partner"] = (fiscal_partner == "Ja") and show_p2
user_config["huishouden"]["huidige_jaarlijkse_uitgaven"] = float(monthly_expenses) * 12
# Vermogen
user_config["huishouden"]["vermogen"]["spaargeld"] = float(spaargeld)
user_config["huishouden"]["vermogen"]["beleggingen"] = float(beleggingen)
# Woning/hypotheek
user_config["huishouden"]["woning"]["woz_waarde"] = float(woz_waarde)
user_config["huishouden"]["woning"]["hypotheek_type"] = str(hypotheek_type)
user_config["huishouden"]["woning"]["hypotheek_origineel"] = float(hypotheek_origineel)
user_config["huishouden"]["woning"]["hypotheek_restschuld"] = float(
    hypotheek_restschuld
)
user_config["huishouden"]["woning"]["hypotheek_rente"] = float(hypotheek_rente)
user_config["huishouden"]["woning"][
    "hypotheek_einddatum"
] = f"{int(hypotheek_eindjaar)}-01-01"
user_config["huishouden"]["woning"][
    "rentevaste_einddatum"
] = f"{int(rentevaste_eindjaar)}-01-01"

# Economische parameters
user_config["parameters"]["rendement_beleggingen"] = float(investment_return)
user_config["parameters"]["rendement_spaargeld"] = float(savings_return)
user_config["parameters"]["woningprijs_index"] = float(hpi_index)
user_config["parameters"]["toekomstige_hypotheek_rente"] = float(toekomstige_rente)

# 2. Voer de volledige simulatie uit met de bijgewerkte configuratie
with st.spinner("Uw financiële toekomst wordt berekend... een ogenblik geduld."):
    config_obj = load_config_from_dict(user_config)
    results_list = run_full_simulation(config_obj)
    # Converteer dataclasses naar dicts voor DataFrame
    results_df = pd.DataFrame([vars(r) for r in results_list])

# 3. Sla de resultaten op in de 'session state' om ze beschikbaar te houden
st.session_state["results_df"] = results_df
st.session_state["config"] = config_obj

# --- Toon de resultaten als ze bestaan ---
if "results_df" in st.session_state:
    # st.success("✅ Simulatie voltooid!")
    results_df = st.session_state["results_df"]
    config = st.session_state["config"]

    # --- Scenario check & nudges ---
    st.header("Scenario check")
    wealth_series = results_df["savings_pot"] + results_df["investments_pot"]
    if (wealth_series > 0).all():
        st.success(
            "Dit scenario is haalbaar: uw vrij belegbare vermogen (spaargeld + beleggingen) blijft gedurende de simulatie positief."
        )
    else:
        first_depletion_year = int(results_df.loc[wealth_series <= 0, "year"].iloc[0])
        st.error(
            f"Dit scenario is niet haalbaar: in {first_depletion_year} raakt uw vrij belegbare vermogen op."
        )

    end_wealth = float(wealth_series.iloc[-1])
    if end_wealth > 50_000:
        st.info(
            "Aan het einde van de simulatie heeft u > €50.000 vrij vermogen. U zou eerder kunnen stoppen met werken of een eenmalige uitgave overwegen."
        )

    no_p3_julia = (config.persoon1.pillar3_annual_contribution or 0) == 0
    no_p3_shaniqua = (config.persoon2.pillar3_annual_contribution or 0) == 0
    if no_p3_julia or no_p3_shaniqua:
        missing = []
        if no_p3_julia:
            missing.append("Julia")
        if no_p3_shaniqua and show_p2:
            missing.append("Shaniqua")
        names = " en ".join(missing)
        st.warning(
            f"{names} legt nu niets in in pijler 3. Overweeg fiscaal voordelig pensioenbeleggen (aftrekbaar inleg; uitkering later belast)."
        )

    # --- Pensioen deep-dive ---
    st.header("Pensioen deep-dive")

    aow_age = int(config.fiscal_params.aow.get("AOW_leeftijd_jaren", 67))

    # Helper to safely get first row by condition
    def first_row(df, cond_col: str, cond_val: int):
        sub = df[df[cond_col] >= cond_val]
        return sub.iloc[0] if not sub.empty else None

    # Compute per-person details
    p1_ret_age = int(config.persoon1.gewenste_pensioenleeftijd)
    p2_ret_age = int(config.persoon2.gewenste_pensioenleeftijd)

    p1_row_ret = first_row(results_df, "p1_age", p1_ret_age)
    p2_row_ret = first_row(results_df, "p2_age", p2_ret_age)
    p1_row_aow = first_row(results_df, "p1_age", aow_age)
    p2_row_aow = first_row(results_df, "p2_age", aow_age)

    def euro(v):
        return f"€ {v:,.0f}" if v is not None else "n.v.t."

    if show_p2:
        col1, col2 = st.columns(2)
    else:
        col1 = st.columns(1)[0]
    with col1:
        st.subheader("Julia")
        st.metric("Gewenste pensioenleeftijd", f"{p1_ret_age} jaar")
        st.metric("AOW-leeftijd", f"{aow_age} jaar")
        p1_p3_at_ret = p1_row_ret["p1_pillar3_pot"] if p1_row_ret is not None else None
        st.metric(
            "Pijler 3 pot bij pensioen",
            euro(p1_p3_at_ret) if p1_p3_at_ret is not None else "n.v.t.",
        )
        p1_aow_amt = p1_row_aow["p1_pension_aow"] if p1_row_aow is not None else None
        p1_p2_amt = p1_row_ret["p1_pension_pillar2"] if p1_row_ret is not None else None
        p1_p3_amt = p1_row_ret["p1_pension_pillar3"] if p1_row_ret is not None else None
        st.metric(
            "AOW per jaar (vanaf AOW-leeftijd)",
            euro(p1_aow_amt) if p1_aow_amt is not None else "n.v.t.",
        )
        st.metric(
            "Pijler 2 per jaar (op pensioenleeftijd)",
            euro(p1_p2_amt) if p1_p2_amt is not None else "n.v.t.",
        )
        st.metric(
            "Pijler 3 per jaar (op pensioenleeftijd)",
            euro(p1_p3_amt) if p1_p3_amt is not None else "n.v.t.",
        )

    if show_p2:
        with col2:
            st.subheader("Shaniqua")
            st.metric("Gewenste pensioenleeftijd", f"{p2_ret_age} jaar")
            st.metric("AOW-leeftijd", f"{aow_age} jaar")
            p2_p3_at_ret = (
                p2_row_ret["p2_pillar3_pot"] if p2_row_ret is not None else None
            )
            st.metric(
                "Pijler 3 pot bij pensioen",
                euro(p2_p3_at_ret) if p2_p3_at_ret is not None else "n.v.t.",
            )
            p2_aow_amt = (
                p2_row_aow["p2_pension_aow"] if p2_row_aow is not None else None
            )
            p2_p2_amt = (
                p2_row_ret["p2_pension_pillar2"] if p2_row_ret is not None else None
            )
            p2_p3_amt = (
                p2_row_ret["p2_pension_pillar3"] if p2_row_ret is not None else None
            )
            st.metric(
                "AOW per jaar (vanaf AOW-leeftijd)",
                euro(p2_aow_amt) if p2_aow_amt is not None else "n.v.t.",
            )
            st.metric(
                "Pijler 2 per jaar (op pensioenleeftijd)",
                euro(p2_p2_amt) if p2_p2_amt is not None else "n.v.t.",
            )
            st.metric(
                "Pijler 3 per jaar (op pensioenleeftijd)",
                euro(p2_p3_amt) if p2_p3_amt is not None else "n.v.t.",
            )

    # --- Grafieken ---
    st.header("Inkomen per maand")
    # --- FIX FOR INCOME CHART ---
    # Bouw de inkomsten dataset; verberg p2-series indien 1 persoon
    income_cols = [
        "p1_income_work",
        "p1_income_pension",
    ]
    if show_p2:
        income_cols += ["p2_income_work", "p2_income_pension"]

    income_df_long = results_df.melt(
        id_vars=["year"],
        value_vars=income_cols,
        var_name="Inkomstenbron",
        value_name="Inkomen",
    )
    income_df_long["Inkomstenbron"] = income_df_long["Inkomstenbron"].map(
        {
            "p1_income_work": "Inkomen werk (Julia)",
            "p1_income_pension": "Pensioeninkomen (Julia)",
            "p2_income_work": "Inkomen werk (Shaniqua)",
            "p2_income_pension": "Pensioeninkomen (Shaniqua)",
        }
    )
    # Show income chart as monthly values
    income_df_long["Inkomen"] = income_df_long["Inkomen"] / 12
    # Build income chart using config.toml colors
    fig_income = px.bar(
        income_df_long,
        x="year",
        y="Inkomen",
        color="Inkomstenbron",
        color_discrete_sequence=chart_cat_colors,
        title="<b>Samenstelling bruto huishoudinkomen (per maand)</b>",
        labels={"Inkomen": "Inkomen (€ per maand)", "year": "Jaar"},
        template="streamlit",
        barmode="stack",
    )
    st.plotly_chart(fig_income, use_container_width=True, theme="streamlit")

    # --- Grafieken ---
    # Voorbereiding van vermogensdata voor de grafiek
    wealth_df_long = results_df.melt(
        id_vars=["year"],
        value_vars=[
            "savings_pot",
            "investments_pot",
        ],
        var_name="Vermogenssoort",
        value_name="Waarde",
    )
    wealth_df_long["Vermogenssoort"] = wealth_df_long["Vermogenssoort"].map(
        {
            "savings_pot": "Spaargeld",
            "investments_pot": "Beleggingen",
        }
    )
    st.header("Vermogensopbouw")
    fig_wealth = px.area(
        wealth_df_long,
        x="year",
        y="Waarde",
        color="Vermogenssoort",
        color_discrete_sequence=chart_cat_colors,
        title="<b>Vermogensopbouw over tijd</b>",
        labels={"Waarde": "Vermogen (€)", "year": "Jaar"},
        template="streamlit",
    )
    st.plotly_chart(fig_wealth, use_container_width=True, theme="streamlit")

    # Grafiek 3: Woning & hypotheek (stapelbalk: Hypotheek + Overwaarde = Woningwaarde)
    has_home_series = (
        "home_value" in results_df.columns and "home_equity" in results_df.columns
    )
    if has_home_series and (
        results_df["home_value"].max() > 0 or results_df["mortgage_remaining"].max() > 0
    ):
        st.header("Woning & hypotheek")

        hypotheek_portion = results_df["mortgage_remaining"].clip(lower=0)
        overwaarde = results_df["home_equity"].clip(lower=0)

        hv_df = pd.DataFrame(
            {
                "year": results_df["year"],
                "Hypotheek": hypotheek_portion,
                "Overwaarde": overwaarde,
            }
        )
        hv_long = hv_df.melt(
            id_vars=["year"],
            value_vars=["Hypotheek", "Overwaarde"],
            var_name="Component",
            value_name="Waarde",
        )

        fig_hv = px.bar(
            hv_long,
            x="year",
            y="Waarde",
            color="Component",
            color_discrete_sequence=chart_cat_colors,
            title="<b>Woning & hypotheek</b>",
            labels={"Waarde": "€", "year": "Jaar"},
            template="streamlit",
            barmode="stack",
        )
        st.plotly_chart(fig_hv, use_container_width=True, theme="streamlit")

        # Nudge als er (tijdelijk) onderwaarde is
    if (results_df["mortgage_remaining"] > results_df["home_value"]).any():
        st.warning(
            "Let op: in (een deel van) de simulatie is de hypotheek hoger dan de woningwaarde (onderwaarde)."
        )

    # --- Data Explorer ---
    with st.expander("Bekijk de gedetailleerde gegevens"):
        st.dataframe(results_df)

    # --- Afsluitende afbeelding ---
    st.image("assets/stel_een_vraag.png", use_container_width=True)

    # Auto-run, no manual button needed
