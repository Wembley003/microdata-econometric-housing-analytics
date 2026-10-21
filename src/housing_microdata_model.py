"""
Weighted Survey Microdata & Housing Deficit Analytics (ENVI / ENIGH / CONEVAL Methodology).
Implements complex survey expansion factor estimation (Horvitz-Thompson / Hajek) and affordability modeling.
Author: Wembley Emmanuel Ibarra Tepato
"""
import numpy as np
import pandas as pd
from typing import Dict


class HousingMicrodataAnalytics:
    def __init__(self, random_seed: int = 42):
        self.rng = np.random.default_rng(random_seed)

    def simulate_envi_microdata(self, n_households: int = 2500) -> pd.DataFrame:
        regions = self.rng.choice(["VALLE_DE_MEXICO", "NORTE", "BAJIO", "SUR_SURESTE"], size=n_households, p=[0.30, 0.25, 0.25, 0.20])
        expansion_weights = self.rng.integers(120, 950, size=n_households)
        income_mxn = self.rng.lognormal(mean=9.7, sigma=0.65, size=n_households)
        overcrowding = (self.rng.random(n_households) < np.where(regions == "SUR_SURESTE", 0.22, 0.09)).astype(int)
        precarious_materials = (self.rng.random(n_households) < np.where(regions == "SUR_SURESTE", 0.18, 0.06)).astype(int)
        housing_cost_mxn = income_mxn * self.rng.uniform(0.15, 0.42, size=n_households)

        df = pd.DataFrame({
            "folioviv": np.arange(1, n_households + 1),
            "region": regions,
            "factor_expansion": expansion_weights,
            "ingreso_corriente_mensual": np.round(income_mxn, 2),
            "gasto_vivienda_mensual": np.round(housing_cost_mxn, 2),
            "hacinamiento": overcrowding,
            "materiales_precarios": precarious_materials,
        })
        df["rezago_habitacional"] = ((df["hacinamiento"] == 1) | (df["materiales_precarios"] == 1)).astype(int)
        df["ratio_esfuerzo_vivienda"] = df["gasto_vivienda_mensual"] / df["ingreso_corriente_mensual"]
        df["sobrecarga_financiera_30pct"] = (df["ratio_esfuerzo_vivienda"] > 0.30).astype(int)
        return df

    @staticmethod
    def compute_weighted_regional_indicators(df: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for region, grp in df.groupby("region"):
            w = grp["factor_expansion"].to_numpy(dtype=float)
            total_expanded_households = float(np.sum(w))
            weighted_income = float(np.sum(w * grp["ingreso_corriente_mensual"]) / total_expanded_households)
            rezago_rate = float(np.sum(w * grp["rezago_habitacional"]) / total_expanded_households) * 100.0
            affordability_stress = float(np.sum(w * grp["sobrecarga_financiera_30pct"]) / total_expanded_households) * 100.0

            rows.append({
                "region": region,
                "muestra_viviendas": len(grp),
                "viviendas_expandidas_nacional": int(round(total_expanded_households)),
                "ingreso_medio_ponderado_mxn": round(weighted_income, 2),
                "tasa_rezago_habitacional_pct": round(rezago_rate, 2),
                "sobrecarga_gasto_vivienda_30pct": round(affordability_stress, 2),
            })
        return pd.DataFrame(rows).sort_values("tasa_rezago_habitacional_pct", ascending=False)


if __name__ == "__main__":
    model = HousingMicrodataAnalytics(random_seed=42)
    df = model.simulate_envi_microdata(2500)
    print(model.compute_weighted_regional_indicators(df).to_string(index=False))
