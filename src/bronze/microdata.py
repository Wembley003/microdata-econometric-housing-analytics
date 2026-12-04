"""Bronze — generación de microdatos (simulación tipo ENVI).

Esta capa no estima nada: fabrica el insumo crudo, como lo haría el
levantamiento de una encuesta. La única honestidad que se le pide a una
simulación es que declare sus supuestos en voz alta, y eso es lo que hace
``REGION_PROFILES``: las probabilidades de hacinamiento y de materiales
precarios están cableadas por región, así que cualquier diferencia regional
que salga al final es verdadera *por construcción*, no un hallazgo empírico.

El diseño imita la estructura de la ENVI/ENIGH del INEGI: un hogar es una
fila, ``factor_expansion`` dice a cuántas viviendas del universo representa
esa fila, y el ingreso es lognormal porque los ingresos reales lo son —
una cola derecha larga y muchos hogares cerca del piso.
"""

import numpy as np
import pandas as pd

# Probabilidades cableadas por región. SUR_SURESTE concentra el rezago
# (0.22 hacinamiento, 0.18 materiales precarios) frente a 0.09 / 0.06 en el
# resto. Son supuestos de juguete, no estimaciones de la ENVI: sirven para
# que el pipeline tenga algo que medir, no para describir México.
REGION_PROFILES = {
    "VALLE_DE_MEXICO": {"p": 0.30, "hacinamiento": 0.09, "materiales_precarios": 0.06},
    "NORTE": {"p": 0.25, "hacinamiento": 0.09, "materiales_precarios": 0.06},
    "BAJIO": {"p": 0.25, "hacinamiento": 0.09, "materiales_precarios": 0.06},
    "SUR_SURESTE": {"p": 0.20, "hacinamiento": 0.22, "materiales_precarios": 0.18},
}

REGIONS = list(REGION_PROFILES)


def simulate_envi_microdata(n_households: int = 2500, random_seed: int = 42) -> pd.DataFrame:
    """Genera microdatos sintéticos con estructura de encuesta (ENVI/ENIGH).

    Cada hogar trae su factor de expansión: sin él, 2,500 filas serían solo
    2,500 opiniones. Con él, son una muestra que pretende hablar por cientos
    de miles de viviendas. La diferencia entre contar filas y sumar pesos es
    todo el tema de este repo.
    """
    if n_households < 1:
        raise ValueError("n_households debe ser >= 1")

    rng = np.random.default_rng(random_seed)

    region_names = np.array(REGIONS)
    region_p = np.array([REGION_PROFILES[r]["p"] for r in REGIONS])
    regions = rng.choice(region_names, size=n_households, p=region_p)

    # Factor de expansión: cuántas viviendas reales representa cada hogar
    # muestreado. En una encuesta real viene del diseño muestral (probabilidad
    # de selección invertida); aquí se sortea entre 120 y 950 para que el
    # ejercicio tenga pesos con dispersión real.
    expansion_weights = rng.integers(120, 950, size=n_households)

    # Ingreso lognormal: media log 9.7, sigma 0.65. La lognormal no es un
    # capricho: los ingresos no pueden ser negativos y su distribución es
    # asimétrica a la derecha, así que una normal simétrica mentiría por
    # construcción.
    income_mxn = rng.lognormal(mean=9.7, sigma=0.65, size=n_households)

    p_over = np.array([REGION_PROFILES[r]["hacinamiento"] for r in regions])
    p_prec = np.array([REGION_PROFILES[r]["materiales_precarios"] for r in regions])
    overcrowding = (rng.random(n_households) < p_over).astype(int)
    precarious_materials = (rng.random(n_households) < p_prec).astype(int)

    # El gasto en vivienda se modela como fracción del ingreso (15–42 %):
    # así la sobrecarga (>30 %) surge de la propia distribución, no de un
    # interruptor independiente.
    housing_cost_mxn = income_mxn * rng.uniform(0.15, 0.42, size=n_households)

    df = pd.DataFrame({
        "folioviv": np.arange(1, n_households + 1),
        "region": regions,
        "factor_expansion": expansion_weights,
        "ingreso_corriente_mensual": np.round(income_mxn, 2),
        "gasto_vivienda_mensual": np.round(housing_cost_mxn, 2),
        "hacinamiento": overcrowding,
        "materiales_precarios": precarious_materials,
    })

    # Rezago habitacional (CONEVAL/SEDATU): basta una de las dos carencias.
    df["rezago_habitacional"] = (
        (df["hacinamiento"] == 1) | (df["materiales_precarios"] == 1)
    ).astype(int)
    df["ratio_esfuerzo_vivienda"] = (
        df["gasto_vivienda_mensual"] / df["ingreso_corriente_mensual"]
    )
    df["sobrecarga_financiera_30pct"] = (df["ratio_esfuerzo_vivienda"] > 0.30).astype(int)

    return df
