"""Bronze — microdatos REALES de la ENIGH 2024 (INEGI), Nueva Serie.

Esta capa no estima nada: carga el insumo crudo tal como lo publica el
INEGI y lo deja en el esquema canónico del repo. La encuesta ya hizo el
trabajo duro — entrevistar 91,414 hogares — y lo único que hay que
respetar es su diseño: cada hogar trae su ``factor`` de expansión, que
es la inversa de su probabilidad de selección, y cada peso o gasto viene
en pesos trimestrales, no mensuales.

Tres conversiones físicas, ninguna arbitraria:

- **Trimestral → mensual, /3.** La ENIGH registra ingresos y gastos del
  trimestre («todos los ingresos y gastos registrados en esta tabla son
  trimestrales», Descripción de la base de datos, ENIGH 2024 NS). Un
  trimestre son tres meses: dividir entre 3 no es un supuesto, es
  aritmética de calendario.
- **Entidad → región.** El repo publica cuatro macro-regiones; la ENIGH
  trae 32 entidades en ``ubica_geo``. El mapeo está en ``ENTIDAD_REGION``,
  en abierto, y cubre las 32 sin excepción.
- **Vivienda → rezago.** El rezago habitacional es hacinamiento *o*
  materiales precarios, con los códigos de la propia ENIGH y la
  definición de carencia por calidad y espacios de CONEVAL: más de 2.5
  personas por cuarto dormitorio; piso de tierra; techo de lámina de
  cartón o material de desecho; paredes de desecho, lámina de cartón,
  lámina de asbesto o metálica, carrizo/bambú/palma, embarro/bajareque
  o madera. El adobe y la losa de concreto no son precarios: el
  catálogo del INEGI los distingue, y la definición también.

El gasto en vivienda no se inventa: es la variable ``vivienda`` de la
tabla ``concentradohogar`` — alquileres brutos + predial y cuotas +
agua + energía eléctrica y combustibles — tal como la construye el
INEGI. Seis hogares de la muestra reportan ingreso corriente cero;
como el estimador de Hájek exige ingreso finito y positivo, se
excluyen en Bronze y se documenta aquí (6 de 91,414).
"""

import hashlib
import urllib.request
from pathlib import Path

import pandas as pd

ENIGH_YEAR = 2024
ENIGH_SERIES = "Nueva Serie"
ENIGH_DOWNLOAD_DATE = "2026-12-04"
ENIGH_SOURCE_URL = "https://www.inegi.org.mx/programas/enigh/"
ENIGH_BASE_URL = "https://www.inegi.org.mx/contenidos/programas/enigh/nc/2024/microdatos"

# Archivos usados, con su huella. Si el INEGI republica el archivo, el
# SHA-256 cambia y el loader lo dice en voz alta en vez de tragarlo.
ENIGH_FILES = {
    "concentradohogar": {
        "url": f"{ENIGH_BASE_URL}/enigh2024_ns_concentradohogar_csv.zip",
        "filename": "enigh2024_ns_concentradohogar_csv.zip",
        "sha256": "f5a36e6703ff9d0fb62f6205232c5f48253f1f263b38a47503d1fd52625513a0",
        "size_bytes": 13_171_058,
        "rows": 91_414,
    },
    "viviendas": {
        "url": f"{ENIGH_BASE_URL}/enigh2024_ns_viviendas_csv.zip",
        "filename": "enigh2024_ns_viviendas_csv.zip",
        "sha256": "ac1a56ed6e23b9feec952a28cb757fc0baa9a06fa303579996db9156553758cf",
        "size_bytes": 1_848_886,
        "rows": 90_324,
    },
}

# Las 32 entidades (clave INEGI, 2 dígitos) en las 4 macro-regiones del
# repo. VALLE_DE_MEXICO agrupa CDMX y su corona metropolitana; NORTE la
# frontera y el norte; BAJIO el centro-occidente; SUR_SURESTE el sur y
# el sureste. Es una agrupación del repo, no una regionalización oficial.
ENTIDAD_REGION = {}
for _e in ("09", "13", "15", "17", "21", "29"):
    ENTIDAD_REGION[_e] = "VALLE_DE_MEXICO"
for _e in ("02", "03", "05", "08", "10", "19", "25", "26", "28"):
    ENTIDAD_REGION[_e] = "NORTE"
for _e in ("01", "06", "11", "14", "16", "18", "22", "24", "32"):
    ENTIDAD_REGION[_e] = "BAJIO"
for _e in ("04", "07", "12", "20", "23", "27", "30", "31"):
    ENTIDAD_REGION[_e] = "SUR_SURESTE"

REGIONS = ["VALLE_DE_MEXICO", "NORTE", "BAJIO", "SUR_SURESTE"]

# Códigos de material precario (CONEVAL, carencia por calidad y espacios).
# mat_pared 1-8: 1 desecho, 2 lámina de cartón, 3 lámina de asbesto o
# metálica, 4 carrizo/bambú/palma, 5 embarro/bajareque, 6 madera,
# 7 adobe, 8 tabique/ladrillo/block/piedra/cantera/cemento/concreto.
PARED_PRECARIA = {1, 2, 3, 4, 5, 6}
# mat_techos 01-10: 01 desecho, 02 lámina de cartón, 03 lámina metálica,
# 04 lámina de asbesto, 05 fibrocemento, 06 palma/paja, 07 madera o
# tejamanil, 08 terrado con viguería, 09 teja, 10 losa de concreto.
TECHO_PRECARIO = {1, 2}
# mat_pisos 1-3: 1 tierra, 2 cemento o firme, 3 madera/mosaico/otro.
PISO_PRECARIO = {1}
# Hacinamiento CONEVAL: más de 2.5 residentes por cuarto dormitorio.
HACINAMIENTO_UMBRAL = 2.5
# Sobrecarga financiera: gasto en vivienda > 30 % del ingreso corriente.
SOBRECARGA_UMBRAL = 0.30

CONCENTRADO_COLUMNS = ("folioviv", "foliohog", "ubica_geo", "factor", "ing_cor", "vivienda")
VIVIENDAS_COLUMNS = ("folioviv", "mat_pared", "mat_techos", "mat_pisos", "cuart_dorm", "tot_resid")

CANONICAL_COLUMNS = (
    "folioviv",
    "foliohog",
    "entidad",
    "region",
    "factor_expansion",
    "ingreso_corriente_mensual",
    "gasto_vivienda_mensual",
    "hacinamiento",
    "materiales_precarios",
    "rezago_habitacional",
    "ratio_esfuerzo_vivienda",
    "sobrecarga_financiera_30pct",
)


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def download_enigh_file(table: str, target_dir: str | Path) -> Path:
    """Descarga un zip de microdatos ENIGH del INEGI (sin cuenta, sin token).

    Verifica el SHA-256 publicado por el INEGI vía la propia descarga:
    si el archivo cambió desde que se documentó, falla en vez de
    seguir con datos distintos a los citados.
    """
    spec = ENIGH_FILES[table]
    target_dir = Path(target_dir)
    target_dir.mkdir(parents=True, exist_ok=True)
    dest = target_dir / spec["filename"]
    if dest.exists() and _sha256(dest) == spec["sha256"]:
        return dest
    urllib.request.urlretrieve(spec["url"], dest)
    digest = _sha256(dest)
    if digest != spec["sha256"]:
        raise ValueError(
            f"SHA-256 de {spec['filename']} no coincide: esperado {spec['sha256']}, "
            f"obtenido {digest}. El INEGI pudo haber republicado el archivo."
        )
    return dest


def download_enigh(target_dir: str | Path) -> dict[str, Path]:
    """Descarga las dos tablas ENIGH que usa el pipeline."""
    return {t: download_enigh_file(t, target_dir) for t in ENIGH_FILES}


def _read_table(path: str | Path, columns: tuple[str, ...]) -> pd.DataFrame:
    """Lee un CSV de la ENIGH, suelto o dentro de su zip."""
    # Los códigos de material se leen como texto: mat_pisos trae un '&'
    # ("no especificado") que rompería la inferencia de tipos.
    return pd.read_csv(
        path,
        usecols=list(columns),
        dtype={"folioviv": str, "ubica_geo": str, "mat_pared": str, "mat_techos": str, "mat_pisos": str},
    )


def load_enigh_microdata(
    concentrado_csv: str | Path, viviendas_csv: str | Path
) -> pd.DataFrame:
    """Une concentradohogar + viviendas y devuelve el esquema canónico.

    La unidad de análisis es el hogar: ``concentradohogar`` trae un
    renglón por hogar (91,414) y ``viviendas`` uno por vivienda (90,324);
    las 1,090 viviendas con dos hogares comparten las condiciones
    físicas de la vivienda, como corresponde — el techo es el mismo
    para los dos hogares que viven bajo él.
    """
    ch = _read_table(concentrado_csv, CONCENTRADO_COLUMNS)
    viv = _read_table(viviendas_csv, VIVIENDAS_COLUMNS)
    if viv["folioviv"].duplicated().any():
        raise ValueError("viviendas trae folioviv duplicado: no es una tabla por vivienda")
    df = ch.merge(viv, on="folioviv", how="left", validate="many_to_one")
    if df["mat_pared"].isna().any():
        raise ValueError("hogares sin contraparte en viviendas: el join dejó huecos")

    df["entidad"] = df["ubica_geo"].str[:2]
    df["region"] = df["entidad"].map(ENTIDAD_REGION)
    if df["region"].isna().any():
        raise ValueError(f"entidades sin región asignada: {sorted(df.loc[df['region'].isna(), 'entidad'].unique())}")

    # Pesos trimestrales → mensuales. El trimestre tiene tres meses.
    df["ingreso_corriente_mensual"] = df["ing_cor"] / 3.0
    df["gasto_vivienda_mensual"] = df["vivienda"] / 3.0

    # Hacinamiento: personas por cuarto dormitorio, contra 2.5. Los
    # cuartos dormitorio nunca son cero en la ENIGH (mínimo 1), así
    # que la división no tiene singularidad que esconder.
    df["hacinamiento"] = ((df["tot_resid"] / df["cuart_dorm"]) > HACINAMIENTO_UMBRAL).astype(int)

    # Materiales precarios: el '&' de mat_pisos es "no especificado"
    # (1 vivienda): al convertirlo a NaN no es precario, no es nada.
    mat_pared = pd.to_numeric(df["mat_pared"], errors="coerce")
    mat_techos = pd.to_numeric(df["mat_techos"], errors="coerce")
    mat_pisos = pd.to_numeric(df["mat_pisos"], errors="coerce")
    df["materiales_precarios"] = (
        mat_pared.isin(PARED_PRECARIA) | mat_techos.isin(TECHO_PRECARIO) | mat_pisos.isin(PISO_PRECARIO)
    ).astype(int)

    # Rezago habitacional: basta una de las dos carencias.
    df["rezago_habitacional"] = (
        (df["hacinamiento"] == 1) | (df["materiales_precarios"] == 1)
    ).astype(int)

    df["factor_expansion"] = df["factor"].astype(int)
    df["ratio_esfuerzo_vivienda"] = df["vivienda"] / df["ing_cor"]
    df["sobrecarga_financiera_30pct"] = (df["ratio_esfuerzo_vivienda"] > SOBRECARGA_UMBRAL).astype(int)

    # Seis hogares reportan ingreso corriente cero: su ratio de
    # esfuerzo es indefinido y el estimador de Hájek exige ingreso
    # finito y positivo, así que salen aquí, en Bronze, y se cuentan.
    n_zero_income = int((df["ing_cor"] <= 0).sum())
    df = df[df["ing_cor"] > 0].copy()
    df.attrs["n_zero_income_excluded"] = n_zero_income

    return df[list(CANONICAL_COLUMNS)].reset_index(drop=True)


def load_enigh_sample(sample_csv: str | Path | None = None) -> pd.DataFrame:
    """Muestra real de 1,000 hogares ENIGH 2024 NS, incluida en el repo.

    Es un muestreo aleatorio simple (semilla 42) sobre los 91,408
    hogares del análisis completo: sirve para correr el pipeline y
    las pruebas sin descargar los zips. No es la muestra de la ENIGH
    — es una submuestra de ella — y sus cifras ponderadas no son las
    cifras nacionales del README.
    """
    path = Path(sample_csv) if sample_csv is not None else Path(__file__).resolve().parents[2] / "data" / "enigh2024_ns_sample.csv"
    df = pd.read_csv(path, dtype={"folioviv": str, "entidad": str})
    return df[list(CANONICAL_COLUMNS)].reset_index(drop=True)


def resolve_enigh_paths(repo_root: str | Path | None = None) -> tuple[Path, Path]:
    """Localiza (o descarga) los zips ENIGH en ``data/raw/`` del repo."""
    root = Path(repo_root) if repo_root is not None else Path(__file__).resolve().parents[2]
    raw = root / "data" / "raw"
    paths = {}
    for table, spec in ENIGH_FILES.items():
        dest = raw / spec["filename"]
        paths[table] = dest if dest.exists() else download_enigh_file(table, raw)
    return paths["concentradohogar"], paths["viviendas"]
