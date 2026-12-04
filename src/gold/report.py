"""Gold — orquesta Bronze → Silver y publica la tabla de resultados.

El pipeline completo en una función: genera los microdatos (Bronze),
estima los indicadores ponderados por región y a nivel nacional (Silver)
y deja la tabla en CSV + impresa en consola (Gold). Nada aquí estima de
nuevo: Gold solo presenta lo que Silver ya calculó.
"""

from pathlib import Path

import pandas as pd

from ..bronze import simulate_envi_microdata
from ..silver import compute_national_indicators, compute_weighted_regional_indicators

DEFAULT_N_HOUSEHOLDS = 2500
DEFAULT_SEED = 42


def run_pipeline(
    n_households: int = DEFAULT_N_HOUSEHOLDS,
    random_seed: int = DEFAULT_SEED,
    output_dir: str | Path | None = None,
) -> pd.DataFrame:
    """Corre Bronze → Silver → Gold y devuelve la tabla regional + nacional."""
    # Bronze: microdatos sintéticos con estructura de encuesta.
    df = simulate_envi_microdata(n_households=n_households, random_seed=random_seed)

    # Silver: estimadores ponderados por región y agregado nacional.
    regional = compute_weighted_regional_indicators(df)
    national = pd.DataFrame([compute_national_indicators(df)])
    results = pd.concat([regional, national], ignore_index=True)

    # Gold: artefactos reproducibles.
    if output_dir is not None:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        results.to_csv(out / f"indicadores_regionales_seed{random_seed}.csv", index=False)
        df.to_csv(out / f"microdatos_simulados_seed{random_seed}.csv", index=False)

    return results


def main() -> None:
    results = run_pipeline(output_dir=Path(__file__).resolve().parents[2] / "output")
    print(results.to_string(index=False))


if __name__ == "__main__":
    main()
