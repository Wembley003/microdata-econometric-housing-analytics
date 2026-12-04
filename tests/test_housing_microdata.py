"""Tests de los microdatos (Bronze) y del estimador ponderado (Silver).

Nota honesta sobre el test original: que SUR_SURESTE tenga más rezago que
VALLE_DE_MEXICO es verdadero *por construcción* — las probabilidades están
cableadas en ``REGION_PROFILES``. Se conserva como test de regresión del
generador, no como hallazgo: si un día deja de cumplirse, el generador
cambió, no México.
"""

import numpy as np
import pandas as pd
import pytest

from src.bronze import REGION_PROFILES, simulate_envi_microdata
from src.housing_microdata_model import HousingMicrodataAnalytics
from src.silver import (
    compute_national_indicators,
    compute_weighted_regional_indicators,
    effective_sample_size,
    expanded_total,
    weighted_mean,
    weighted_rate,
)


# --- El test original, conservado -------------------------------------------

def test_weighted_expansion_and_deficit_rates():
    model = HousingMicrodataAnalytics(random_seed=42)
    df = model.simulate_envi_microdata(1500)
    summary = model.compute_weighted_regional_indicators(df).set_index("region")
    assert summary["viviendas_expandidas_nacional"].sum() == df["factor_expansion"].sum()
    assert summary.loc["SUR_SURESTE", "tasa_rezago_habitacional_pct"] > summary.loc["VALLE_DE_MEXICO", "tasa_rezago_habitacional_pct"]


# --- Bronze: el generador ---------------------------------------------------

def test_simulation_shape_and_columns():
    df = simulate_envi_microdata(2500, random_seed=42)
    assert len(df) == 2500
    for col in ("folioviv", "region", "factor_expansion",
                "ingreso_corriente_mensual", "gasto_vivienda_mensual",
                "hacinamiento", "materiales_precarios",
                "rezago_habitacional", "ratio_esfuerzo_vivienda",
                "sobrecarga_financiera_30pct"):
        assert col in df.columns
    assert set(df["region"].unique()) == set(REGION_PROFILES)


def test_simulation_is_reproducible_with_seed_42():
    a = simulate_envi_microdata(500, random_seed=42)
    b = simulate_envi_microdata(500, random_seed=42)
    pd.testing.assert_frame_equal(a, b)


def test_simulation_changes_with_seed():
    a = simulate_envi_microdata(500, random_seed=42)
    b = simulate_envi_microdata(500, random_seed=7)
    assert not a.equals(b)


def test_simulation_flags_are_binary_and_consistent():
    df = simulate_envi_microdata(1000, random_seed=42)
    for col in ("hacinamiento", "materiales_precarios",
                "rezago_habitacional", "sobrecarga_financiera_30pct"):
        assert set(df[col].unique()) <= {0, 1}
    # Rezago = hacinamiento OR materiales precarios, por definición.
    expected = ((df["hacinamiento"] == 1) | (df["materiales_precarios"] == 1)).astype(int)
    pd.testing.assert_series_equal(df["rezago_habitacional"], expected, check_names=False)
    # Sobrecarga = ratio > 0.30, por definición.
    expected_stress = (df["ratio_esfuerzo_vivienda"] > 0.30).astype(int)
    pd.testing.assert_series_equal(df["sobrecarga_financiera_30pct"], expected_stress, check_names=False)
    # El factor de expansión vive en el rango sorteado.
    assert df["factor_expansion"].min() >= 120
    assert df["factor_expansion"].max() <= 949


def test_simulation_rejects_nonpositive_n():
    with pytest.raises(ValueError):
        simulate_envi_microdata(0)


# --- Silver: los estimadores ------------------------------------------------

def test_expanded_total_is_sum_of_weights():
    w = np.array([120.0, 500.0, 949.0])
    assert expanded_total(w) == 1569.0


def test_weighted_mean_of_constant_is_the_constant():
    # Hájek de una constante es la constante, pese lo que pese cada fila.
    y = np.full(5, 100.0)
    w = np.array([120.0, 300.0, 500.0, 700.0, 949.0])
    assert weighted_mean(y, w) == pytest.approx(100.0)


def test_weighted_mean_equals_simple_mean_with_equal_weights():
    y = np.array([10.0, 20.0, 30.0, 40.0])
    w = np.ones(4)
    assert weighted_mean(y, w) == pytest.approx(y.mean())


def test_weighted_mean_differs_from_naive_mean_when_weights_vary():
    # El punto entero del repo: ignorar los pesos cambia el resultado.
    y = np.array([1000.0, 100_000.0])
    w = np.array([900.0, 100.0])  # el hogar pobre pesa 9x más
    assert weighted_mean(y, w) == pytest.approx(10_900.0)
    assert weighted_mean(y, w) != pytest.approx(y.mean())


def test_weighted_rate_is_bounded():
    flag = np.array([0, 1, 1, 0, 1])
    w = np.array([120.0, 300.0, 500.0, 700.0, 949.0])
    rate = weighted_rate(flag, w)
    assert 0.0 <= rate <= 100.0
    assert rate == pytest.approx(weighted_mean(flag.astype(float), w) * 100.0)


def test_kish_effective_size_equals_n_with_equal_weights():
    w = np.ones(100)
    assert effective_sample_size(w) == pytest.approx(100.0)


def test_kish_effective_size_shrinks_with_unequal_weights():
    # Un peso dominante se come la muestra efectiva: 1 fila de 10,000
    # y 99 de 1 valen casi como 1 observación.
    w = np.array([10_000.0] + [1.0] * 99)
    n_eff = effective_sample_size(w)
    assert n_eff < 10.0
    assert n_eff < len(w)


def test_regional_indicators_add_up_to_national():
    df = simulate_envi_microdata(2500, random_seed=42)
    regional = compute_weighted_regional_indicators(df)
    national = compute_national_indicators(df)
    assert regional["viviendas_expandidas_nacional"].sum() == national["viviendas_expandidas_nacional"]
    assert regional["muestra_viviendas"].sum() == national["muestra_viviendas"] == 2500
    # La tasa nacional cae entre el mínimo y el máximo regional.
    assert regional["tasa_rezago_habitacional_pct"].min() <= national["tasa_rezago_habitacional_pct"] <= regional["tasa_rezago_habitacional_pct"].max()


def test_regional_indicators_sorted_by_rezago_desc():
    df = simulate_envi_microdata(2500, random_seed=42)
    regional = compute_weighted_regional_indicators(df)
    rates = regional["tasa_rezago_habitacional_pct"].to_numpy()
    assert np.all(rates[:-1] >= rates[1:])
    assert regional.iloc[0]["region"] == "SUR_SURESTE"


# --- Silver: casos borde ----------------------------------------------------

def _one_household_df(weight=500, income=20_000.0, rezago=1, sobrecarga=0):
    return pd.DataFrame({
        "region": ["NORTE"],
        "factor_expansion": [weight],
        "ingreso_corriente_mensual": [income],
        "rezago_habitacional": [rezago],
        "sobrecarga_financiera_30pct": [sobrecarga],
    })


def test_single_household():
    df = _one_household_df()
    out = compute_weighted_regional_indicators(df)
    assert len(out) == 1
    assert out.iloc[0]["viviendas_expandidas_nacional"] == 500
    assert out.iloc[0]["ingreso_medio_ponderado_mxn"] == 20_000.0
    assert out.iloc[0]["tasa_rezago_habitacional_pct"] == 100.0
    assert out.iloc[0]["sobrecarga_gasto_vivienda_30pct"] == 0.0
    assert out.iloc[0]["tamano_efectivo_kish"] == 1


def test_empty_dataframe_raises():
    df = simulate_envi_microdata(10, random_seed=42).iloc[0:0]
    with pytest.raises(ValueError, match="vacío"):
        compute_weighted_regional_indicators(df)


def test_zero_weight_raises():
    df = _one_household_df(weight=0)
    with pytest.raises(ValueError, match="> 0"):
        compute_weighted_regional_indicators(df)


def test_negative_weight_raises():
    df = _one_household_df(weight=-50)
    with pytest.raises(ValueError, match="> 0"):
        compute_weighted_regional_indicators(df)


def test_missing_column_raises():
    df = _one_household_df().drop(columns=["factor_expansion"])
    with pytest.raises(ValueError, match="faltantes"):
        compute_weighted_regional_indicators(df)


def test_nonpositive_income_raises():
    df = _one_household_df(income=0.0)
    with pytest.raises(ValueError, match="ingreso"):
        compute_weighted_regional_indicators(df)


# --- Gold: el pipeline completo ---------------------------------------------

def test_pipeline_writes_reproducible_csvs(tmp_path):
    from src.gold import run_pipeline

    results = run_pipeline(n_households=500, random_seed=42, output_dir=tmp_path)
    assert len(results) == 5  # 4 regiones + NACIONAL
    assert (tmp_path / "indicadores_regionales_seed42.csv").exists()
    assert (tmp_path / "microdatos_simulados_seed42.csv").exists()
    reloaded = pd.read_csv(tmp_path / "indicadores_regionales_seed42.csv")
    pd.testing.assert_frame_equal(reloaded, results)
