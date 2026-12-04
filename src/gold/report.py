"""Gold — orquesta Bronze → Silver y publica la tabla de resultados.

El pipeline completo en una función: carga los microdatos reales de la
ENIGH 2024 (Bronze), estima los indicadores ponderados por región y a
nivel nacional (Silver) y deja la tabla en CSV + impresa en consola
(Gold). Nada aquí estima de nuevo: Gold solo presenta lo que Silver ya
calculó.

Por defecto corre sobre la ENIGH completa (91,408 hogares): busca los
zips en ``data/raw/`` y, si no están, los descarga del INEGI. Con
``sample=True`` corre sobre la muestra de 1,000 hogares incluida en el
repo, para probar sin descargar nada.
"""

from pathlib import Path

import pandas as pd

from ..bronze import load_enigh_microdata, load_enigh_sample, resolve_enigh_paths

OUTPUT_STEM = "enigh2024"


def run_pipeline(
    sample: bool = False,
    concentrado_csv: str | Path | None = None,
    viviendas_csv: str | Path | None = None,
    output_dir: str | Path | None = None,
) -> pd.DataFrame:
    """Corre Bronze → Silver → Gold y devuelve la tabla regional + nacional."""
    from ..silver import compute_national_indicators, compute_weighted_regional_indicators

    # Bronze: microdatos reales ENIGH 2024, Nueva Serie.
    if sample:
        df = load_enigh_sample()
        suffix = "_muestra"
    else:
        if concentrado_csv is None or viviendas_csv is None:
            concentrado_csv, viviendas_csv = resolve_enigh_paths()
        df = load_enigh_microdata(concentrado_csv, viviendas_csv)
        suffix = ""

    # Silver: estimadores ponderados por región y agregado nacional.
    regional = compute_weighted_regional_indicators(df)
    national = pd.DataFrame([compute_national_indicators(df)])
    results = pd.concat([regional, national], ignore_index=True)

    # Gold: artefactos reproducibles.
    if output_dir is not None:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        results.to_csv(out / f"indicadores_regionales_{OUTPUT_STEM}{suffix}.csv", index=False)
        df.to_csv(out / f"microdatos_{OUTPUT_STEM}{suffix}.csv", index=False)

    return results


def main() -> None:
    results = run_pipeline(output_dir=Path(__file__).resolve().parents[2] / "output")
    print(results.to_string(index=False))


if __name__ == "__main__":
    main()
