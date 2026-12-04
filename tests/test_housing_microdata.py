"""Tests del loader ENIGH (Bronze), del estimador ponderado (Silver) y del
pipeline (Gold).

Los microdatos ya no se simulan: Bronze carga la ENIGH 2024 real del
INEGI. Las pruebas de los estimadores usan marcos pequeños construidos
a mano — ahí sí conviene un juguete, porque lo que se prueba es la
aritmética, no a México — y las del loader usan la muestra real de
1,000 hogares incluida en el repo más un fixture ENIGH en miniatura
con valores exactos conocidos.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from src.bronze import (
    CANONICAL_COLUMNS,
    ENTIDAD_REGION,
    REGIONS,
    load_enigh_microdata,
    load_enigh_sample,
)
from src.housing_microdata_model import HousingMicrodataAnalytics
from src.silver import (
    compute_national_indicators,
    compute_weighted_regional_indicators,
    effective_sample_size,
    expanded_total,
    weighted_mean,
    weighted_rate,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_CONCENTRADO = REPO_ROOT / "data" / "raw" / "enigh2024_ns_concentradohogar_csv.zip"
RAW_VIVIENDAS = REPO_ROOT / "data" / "raw" / "enigh2024_ns_viviendas_csv.zip"


# --- Bronze: la muestra real incluida en el repo ---------------------------

def test_sample_loads_with_canonical_columns():
    df = load_enigh_sample()
    assert len(df) == 1000
    assert list(df.columns) == list(CANONICAL_COLUMNS)
    assert set(df["region"].unique()) <= set(REGIONS)
    assert (df["factor_expansion"] > 0).all()
    assert (df["ingreso_corriente_mensual"] > 0).all()


def test_region_map_covers_all_32_entidades():
    assert len(ENTIDAD_REGION) == 32
    assert set(ENTIDAD_REGION) == {f"{i:02d}" for i in range(1, 33)}
    assert set(ENTIDAD_REGION.values()) == set(REGIONS)


def test_sample_flags_are_binary_and_consistent():
    df = load_enigh_sample()
    for col in ("hacinamiento", "materiales_precarios",
                "rezago_habitacional", "sobrecarga_financiera_30pct"):
        assert set(df[col].unique()) <= {0, 1}
    # Rezago = hacinamiento OR materiales precarios, por definición.
    expected = ((df["hacinamiento"] == 1) | (df["materiales_precarios"] == 1)).astype(int)
    pd.testing.assert_series_equal(df["rezago_habitacional"], expected, check_names=False)
    # Sobrecarga = ratio > 0.30, por definición.
    expected_stress = (df["ratio_esfuerzo_vivienda"] > 0.30).astype(int)
    pd.testing.assert_series_equal(df["sobrecarga_financiera_30pct"], expected_stress, check_names=False)


# --- Bronze: el loader sobre un fixture ENIGH en miniatura ------------------

def _write_fixture(tmp_path):
    concentrado = tmp_path / "concentradohogar.csv"
    concentrado.write_text(
        "folioviv,foliohog,ubica_geo,factor,ing_cor,vivienda\n"
        "0100000001,1,01001,100,90000,9000\n"      # BAJIO, sin rezago, ratio 0.10
        "0900000001,1,09001,200,60000,27000\n"    # VALLE_DE_MEXICO, hacinamiento, ratio 0.45
        "3100000001,1,31001,400,30000,3000\n"     # SUR_SURESTE, pared precaria, ratio 0.10
    )
    viviendas = tmp_path / "viviendas.csv"
    viviendas.write_text(
        "folioviv,mat_pared,mat_techos,mat_pisos,cuart_dorm,tot_resid\n"
        "0100000001,8,10,3,2,3\n"   # tabique/losa/cemento, 3 pers / 2 dorm = 1.5
        "0900000001,8,10,2,1,3\n"   # tabique/losa/cemento, 3 pers / 1 dorm = 3.0 > 2.5
        "3100000001,1,10,3,2,2\n"   # pared de desecho, 2 pers / 2 dorm = 1.0
    )
    return concentrado, viviendas


def test_loader_maps_fixture_to_canonical_schema(tmp_path):
    concentrado, viviendas = _write_fixture(tmp_path)
    df = load_enigh_microdata(concentrado, viviendas)
    assert list(df.columns) == list(CANONICAL_COLUMNS)
    df = df.set_index("folioviv")
    # Trimestral → mensual: /3, sin redondeos escondidos.
    assert df.loc["0100000001", "ingreso_corriente_mensual"] == pytest.approx(30_000.0)
    assert df.loc["0900000001", "gasto_vivienda_mensual"] == pytest.approx(9_000.0)
    assert df.loc["0100000001", "region"] == "BAJIO"
    assert df.loc["0900000001", "region"] == "VALLE_DE_MEXICO"
    assert df.loc["3100000001", "region"] == "SUR_SURESTE"
    # Hacinamiento solo donde personas/dormitorio > 2.5.
    assert df["hacinamiento"].to_dict() == {
        "0100000001": 0, "0900000001": 1, "3100000001": 0}
    # Material precario solo donde el código del INEGI es precario.
    assert df["materiales_precarios"].to_dict() == {
        "0100000001": 0, "0900000001": 0, "3100000001": 1}
    # Rezago = OR de ambas carencias; sobrecarga = ratio > 0.30.
    assert df["rezago_habitacional"].to_dict() == {
        "0100000001": 0, "0900000001": 1, "3100000001": 1}
    assert df["sobrecarga_financiera_30pct"].to_dict() == {
        "0100000001": 0, "0900000001": 1, "3100000001": 0}
    assert df.loc["0900000001", "factor_expansion"] == 200


def test_loader_drops_zero_income_households(tmp_path):
    concentrado, viviendas = _write_fixture(tmp_path)
    concentrado.write_text(
        concentrado.read_text()
        + "0200000001,1,02001,50,0,1000\n"  # ingreso corriente cero
    )
    viviendas.write_text(
        viviendas.read_text() + "0200000001,8,10,3,2,3\n"
    )
    df = load_enigh_microdata(concentrado, viviendas)
    assert len(df) == 3
    assert "0200000001" not in set(df["folioviv"])
    assert df.attrs["n_zero_income_excluded"] == 1


def test_loader_rejects_unknown_entidad(tmp_path):
    concentrado, viviendas = _write_fixture(tmp_path)
    concentrado.write_text(
        concentrado.read_text().replace("01001", "99001")
    )
    with pytest.raises(ValueError, match="sin región asignada"):
        load_enigh_microdata(concentrado, viviendas)


def test_loader_rejects_duplicate_folioviv_in_viviendas(tmp_path):
    concentrado, viviendas = _write_fixture(tmp_path)
    viviendas.write_text(
        viviendas.read_text() + "0100000001,8,10,3,2,3\n"
    )
    with pytest.raises(ValueError, match="duplicado"):
        load_enigh_microdata(concentrado, viviendas)


# --- Bronze: la ENIGH completa (solo si los zips están en data/raw) --------

@pytest.mark.skipif(
    not (RAW_CONCENTRADO.exists() and RAW_VIVIENDAS.exists()),
    reason="zips ENIGH no descargados en data/raw/",
)
def test_full_enigh_headline_figures():
    # Cifras verificadas contra los microdatos y contra el boletín del
    # INEGI (ingreso corriente promedio trimestral publicado: $77,864).
    df = load_enigh_microdata(RAW_CONCENTRADO, RAW_VIVIENDAS)
    assert len(df) == 91_408
    assert df.attrs["n_zero_income_excluded"] == 6
    assert int(df["factor_expansion"].sum()) == 38_825_394
    national = compute_national_indicators(df)
    assert national["ingreso_medio_ponderado_mxn"] == pytest.approx(25_957.85, abs=0.01)
    assert national["tasa_rezago_habitacional_pct"] == pytest.approx(18.93, abs=0.01)
    assert national["sobrecarga_gasto_vivienda_30pct"] == pytest.approx(3.11, abs=0.01)
    regional = compute_weighted_regional_indicators(df).set_index("region")
    assert regional.loc["SUR_SURESTE", "tasa_rezago_habitacional_pct"] == pytest.approx(29.87, abs=0.01)
    assert regional.loc["NORTE", "ingreso_medio_ponderado_mxn"] == pytest.approx(31_499.89, abs=0.01)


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
    df = load_enigh_sample()
    regional = compute_weighted_regional_indicators(df)
    national = compute_national_indicators(df)
    assert regional["viviendas_expandidas_nacional"].sum() == national["viviendas_expandidas_nacional"]
    assert regional["muestra_viviendas"].sum() == national["muestra_viviendas"] == 1000
    # La tasa nacional cae entre el mínimo y el máximo regional.
    assert regional["tasa_rezago_habitacional_pct"].min() <= national["tasa_rezago_habitacional_pct"] <= regional["tasa_rezago_habitacional_pct"].max()


def test_regional_indicators_sorted_by_rezago_desc():
    df = load_enigh_sample()
    regional = compute_weighted_regional_indicators(df)
    rates = regional["tasa_rezago_habitacional_pct"].to_numpy()
    assert np.all(rates[:-1] >= rates[1:])


def test_weighting_moves_the_answer_on_real_data():
    # Con la ENIGH real, ponderar sí mueve el ingreso: la muestra
    # sobre-representa estratos que el diseño corrige con el factor.
    df = load_enigh_sample()
    w = df["factor_expansion"].to_numpy(dtype=float)
    y = df["ingreso_corriente_mensual"].to_numpy(dtype=float)
    assert weighted_mean(y, w) != pytest.approx(y.mean())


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
    df = load_enigh_sample().iloc[0:0]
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

def test_pipeline_sample_writes_reproducible_csvs(tmp_path):
    from src.gold import run_pipeline

    results = run_pipeline(sample=True, output_dir=tmp_path)
    assert len(results) == 5  # 4 regiones + NACIONAL
    assert (tmp_path / "indicadores_regionales_enigh2024_muestra.csv").exists()
    assert (tmp_path / "microdatos_enigh2024_muestra.csv").exists()
    reloaded = pd.read_csv(tmp_path / "indicadores_regionales_enigh2024_muestra.csv")
    pd.testing.assert_frame_equal(reloaded, results)


def test_facade_loads_sample_and_runs():
    model = HousingMicrodataAnalytics()
    df = model.load_enigh_sample()
    assert len(df) == 1000
    results = model.run(sample=True)
    assert len(results) == 5
    assert results.iloc[-1]["region"] == "NACIONAL"
