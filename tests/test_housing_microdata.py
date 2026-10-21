from src.housing_microdata_model import HousingMicrodataAnalytics


def test_weighted_expansion_and_deficit_rates():
    model = HousingMicrodataAnalytics(random_seed=42)
    df = model.simulate_envi_microdata(1500)
    summary = model.compute_weighted_regional_indicators(df).set_index("region")
    assert summary["viviendas_expandidas_nacional"].sum() == df["factor_expansion"].sum()
    assert summary.loc["SUR_SURESTE", "tasa_rezago_habitacional_pct"] > summary.loc["VALLE_DE_MEXICO", "tasa_rezago_habitacional_pct"]
