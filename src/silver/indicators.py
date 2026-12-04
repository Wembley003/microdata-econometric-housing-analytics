"""Silver — estimadores ponderados por región (Horvitz-Thompson / Hájek).

Por qué ponderar, en una frase: la muestra no es el universo. Cada hogar
muestreado representa un número distinto de viviendas reales — eso dice su
``factor_expansion`` — y promediar las filas como si valieran lo mismo es
tratar una muestra estratificada como si fuera un censo mal hecho.

- **Horvitz-Thompson** estima totales: el número de viviendas expandidas es
  simplemente la suma de los pesos, Σw. No hay magia: si cada fila vale w
  viviendas, el universo estimado es la suma de lo que vale cada fila.
- **Hájek** estima medias y tasas: Σ(w·y)/Σw. Es el cociente de dos
  Horvitz-Thompson (el total de y entre el total de hogares), y por eso es
  un *ratio estimator*: hereda el sesgo pequeño de todo cociente, pero es el
  estimador que usan INEGI y CONEVAL para publicar un ingreso medio o una
  tasa de rezago. La media sin ponderar, en cambio, tiene un sesgo grande y
  silencioso: sobre-representa a los estratos sobre-muestreados.
- **Tamaño efectivo de Kish**: n_eff = (Σw)²/Σw². Los pesos desiguales
  inflan la varianza como si la muestra fuera más chica de lo que es;
  n_eff dice cuántas observaciones "efectivas" quedan después de pagar ese
  precio. Si todos los pesos fueran iguales, n_eff = n y ponderar no
  costaría nada.
"""

import numpy as np
import pandas as pd

REQUIRED_COLUMNS = (
    "region",
    "factor_expansion",
    "ingreso_corriente_mensual",
    "rezago_habitacional",
    "sobrecarga_financiera_30pct",
)


def validate_microdata(df: pd.DataFrame) -> None:
    """Falla rápido si el insumo no puede sostener un estimador ponderado."""
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Columnas faltantes en microdatos: {missing}")
    if len(df) == 0:
        raise ValueError("El DataFrame de microdatos está vacío")
    w = df["factor_expansion"].to_numpy(dtype=float)
    if not np.all(np.isfinite(w)):
        raise ValueError("factor_expansion contiene valores no finitos")
    if np.any(w <= 0):
        raise ValueError("factor_expansion debe ser > 0 en todas las filas")
    income = df["ingreso_corriente_mensual"].to_numpy(dtype=float)
    if not np.all(np.isfinite(income)) or np.any(income <= 0):
        raise ValueError("ingreso_corriente_mensual debe ser finito y > 0")


def expanded_total(weights: np.ndarray) -> float:
    """Total Horvitz-Thompson: Σw, el tamaño estimado del universo."""
    return float(np.sum(weights))


def weighted_mean(values: np.ndarray, weights: np.ndarray) -> float:
    """Media de Hájek: Σ(w·y)/Σw. Con pesos iguales coincide con la media simple."""
    return float(np.sum(weights * values) / np.sum(weights))


def weighted_rate(flag: np.ndarray, weights: np.ndarray) -> float:
    """Tasa ponderada en %: la media de Hájek de un indicador 0/1, por 100."""
    return weighted_mean(flag.astype(float), weights) * 100.0


def effective_sample_size(weights: np.ndarray) -> float:
    """Tamaño efectivo de Kish: (Σw)²/Σw². Mide cuánto cuesta la dispersión de los pesos."""
    w = np.asarray(weights, dtype=float)
    return float(np.sum(w) ** 2 / np.sum(w ** 2))


def compute_weighted_regional_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Indicadores ponderados por región, ordenados por tasa de rezago desc."""
    validate_microdata(df)

    rows = []
    for region, grp in df.groupby("region"):
        w = grp["factor_expansion"].to_numpy(dtype=float)
        total = expanded_total(w)
        rows.append({
            "region": region,
            "muestra_viviendas": len(grp),
            "viviendas_expandidas_nacional": int(round(total)),
            "ingreso_medio_ponderado_mxn": round(
                weighted_mean(grp["ingreso_corriente_mensual"].to_numpy(dtype=float), w), 2
            ),
            "tasa_rezago_habitacional_pct": round(
                weighted_rate(grp["rezago_habitacional"].to_numpy(dtype=float), w), 2
            ),
            "sobrecarga_gasto_vivienda_30pct": round(
                weighted_rate(grp["sobrecarga_financiera_30pct"].to_numpy(dtype=float), w), 2
            ),
            "peso_medio_expansion": round(float(np.mean(w)), 2),
            "tamano_efectivo_kish": int(round(effective_sample_size(w))),
        })

    return pd.DataFrame(rows).sort_values(
        "tasa_rezago_habitacional_pct", ascending=False
    )


def compute_national_indicators(df: pd.DataFrame) -> dict:
    """Misma aritmética, sin partir por región: el agregado nacional."""
    validate_microdata(df)
    w = df["factor_expansion"].to_numpy(dtype=float)
    total = expanded_total(w)
    return {
        "region": "NACIONAL",
        "muestra_viviendas": len(df),
        "viviendas_expandidas_nacional": int(round(total)),
        "ingreso_medio_ponderado_mxn": round(
            weighted_mean(df["ingreso_corriente_mensual"].to_numpy(dtype=float), w), 2
        ),
        "tasa_rezago_habitacional_pct": round(
            weighted_rate(df["rezago_habitacional"].to_numpy(dtype=float), w), 2
        ),
        "sobrecarga_gasto_vivienda_30pct": round(
            weighted_rate(df["sobrecarga_financiera_30pct"].to_numpy(dtype=float), w), 2
        ),
        "peso_medio_expansion": round(float(np.mean(w)), 2),
        "tamano_efectivo_kish": int(round(effective_sample_size(w))),
    }
