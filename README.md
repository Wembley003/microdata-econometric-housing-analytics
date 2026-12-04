# Microdata Econometric Housing Analytics (ENIGH 2024 — weighted survey estimators)

> **Verified result** — real microdata, ENIGH 2024, Nueva Serie (INEGI):
>
> - **38,825,394 expanded households** (Horvitz-Thompson total: Σ factor_expansion; 91,408 sampled households)
> - **National housing deficit (rezago habitacional): 18.93%** (Hájek weighted rate); **SUR_SURESTE 29.87%** vs **BAJIO 14.51%**
> - **Weighted mean income $25,957.85 MXN/month** (naive sample mean: $24,092.78 — the weights move the answer, that is the point)
> - **Housing-cost burden >30% of income: 3.11%** of expanded households — but **17.56% among renters**
> - **26 pytest tests passing** (ENIGH loader, weighted estimators, edge cases)

**Author:** Wembley Emmanuel Ibarra Tepato ([github.com/Wembley003](https://github.com/Wembley003))

**Focus:** Complex survey microdata — expansion factors (`factor_expansion`), Horvitz-Thompson / Hájek estimators, housing-deficit indicators (CONEVAL definition) and affordability stress. This is the housing / public-policy project of the portfolio: the protagonist is survey econometrics, not credit risk.

## Source — real data

**ENIGH 2024, Nueva Serie**, Instituto Nacional de Estadística y Geografía (INEGI).
Fieldwork 21 Aug – 28 Nov 2024; results published 30 Jul 2025. Downloaded **4 Dec 2026**
from the INEGI Descarga Masiva API (no account, no login), direct URLs:

| Table | Direct URL | SHA-256 | Size | Rows |
|---|---|---|---|---|
| `concentradohogar` | https://www.inegi.org.mx/contenidos/programas/enigh/nc/2024/microdatos/enigh2024_ns_concentradohogar_csv.zip | `f5a36e67…25513a0` | 13,171,058 B | 91,414 |
| `viviendas` | https://www.inegi.org.mx/contenidos/programas/enigh/nc/2024/microdatos/enigh2024_ns_viviendas_csv.zip | `ac1a56ed…3758cf` | 1,848,886 B | 90,324 |

Program page: https://www.inegi.org.mx/programas/enigh/ — methodology in
*ENIGH 2024, Nueva Serie: Descripción de la base de datos* (INEGI, 2025).
The loader verifies the SHA-256 of each file and fails loudly if INEGI
republishes them.

**Validation against the official release.** INEGI published an average
current income of **$77,864 per household per quarter** and **38.8 million
households** in 2024. Recomputed from these same microdata files:
**$77,863.84** quarterly and **38,830,230** expanded households. The
pipeline reproduces the official headline to the peso — the weights are
being read correctly, not assumed.

**Analysis frame.** The 91,414 sampled households collapse to **91,408**
in the analysis: 6 report zero current income (`ing_cor = 0`), their
housing-burden ratio is undefined and the Hájek estimator requires finite
positive income, so Bronze excludes them and counts them
(`n_zero_income_excluded = 6`). That exclusion moves the quarterly mean
from $77,863.84 to $77,873.54 — ten pesos, documented here rather than
hidden. The 90,324 dwellings hold 91,414 households (1,090 dwellings
have two households); dwelling-level conditions (materials, rooms) are
shared by both households, as they should be — the roof is the same
for both.

## The problem it solves

A housing survey does not interview every household in Mexico: it interviews a sample, and each sampled household stands for a different number of real homes. That number is the **expansion factor**. Ignore it and you are counting questionnaires, not houses — a region that was over-sampled looks bigger than it is, and an income average over-weights whoever happened to be easier to reach.

The question a housing-policy team (INEGI, INFONAVIT, SHF, SEDATU) asks is not "what did the 91,408 sampled households say" but "what does that imply for the ~38.8 million homes they represent, by region". This pipeline answers it: it loads the ENIGH microdata, expands it with design weights, and publishes the regional indicators a policy table would actually read.

## Results (ENIGH 2024, Nueva Serie — real microdata)

### Regional indicators — weighted (Horvitz-Thompson / Hájek)

| Region | Sample homes | Expanded homes | Weighted mean income (MXN/mo) | Housing deficit (%) | Cost burden >30% (%) | Mean expansion weight | Kish n_eff |
|---|---:|---:|---:|---:|---:|---:|---:|
| **SUR_SURESTE** | 20,090 | 8,626,119 | 18,793.55 | **29.87** | 2.15 | 429.37 | 13,062 |
| **NORTE** | 30,677 | 9,110,554 | 31,499.89 | 16.39 | 3.22 | 296.98 | 18,566 |
| **VALLE_DE_MEXICO** | 15,450 | 12,029,504 | 26,521.54 | 16.35 | 3.68 | 778.61 | 7,395 |
| **BAJIO** | 25,191 | 9,059,217 | 26,457.68 | 14.51 | 3.15 | 359.62 | 11,172 |
| **NACIONAL** | **91,408** | **38,825,394** | **25,957.85** | **18.93** | **3.11** | **424.75** | **40,652** |

Reading: of every 100 expanded homes in SUR_SURESTE, ~30 are in housing deficit (overcrowding or precarious materials); in BAJIO, ~15. The deficit rate is a *weighted* rate — each home counts as many times as its expansion factor says. The gap is now discovered, not built in: no regional probability was wired anywhere; the survey found it.

Decomposition of the national deficit: **overcrowding 15.13%** (more than 2.5 residents per bedroom) and **precarious materials 5.90%** of expanded households. The weighted median monthly income is **$19,745.06** — well below the $25,957.85 mean, the long right tail doing what income tails always do.

### Why weighting matters — and how much it moved here

| Indicator | Naive (unweighted) | Weighted (Hájek) |
|---|---:|---:|
| Mean income (MXN/mo) | 24,092.78 | **25,957.85** |
| Housing deficit (%) | 21.26 | **18.93** |
| Cost burden >30% (%) | 2.27 | **3.11** |

With real ENIGH data the correction is large and it runs in both directions: the naive mean income understates the national figure by ~$1,865/month, while the naive deficit rate overstates it by 2.3 points — the design over-samples the strata where deficit concentrates, and the weights are exactly the instrument that corrects for it. A pipeline that cannot show the two numbers side by side cannot prove it is weighting at all.

Two honest caveats about the table above: the weighted mean income is lowest in SUR_SURESTE ($18,794) and its deficit rate is the worst — income and deficit move together here, but this table still supports **no causal claim**: it is a cross-section, not an experiment. And Kish's effective sample size (40,652 vs 91,408 sampled) prices the variance cost of unequal weights: the weights buy unbiasedness with a smaller effective sample. VALLE_DE_MEXICO pays the most — mean weight 779 against 297 in NORTE — because the capital's strata are sampled thinly and each interview carries more homes.

### The burden rate needs a second look

The 3.11% national burden rate looks surprisingly low next to the 30% rule — and it is, for a mechanical reason worth stating: the ENIGH `vivienda` expenditure (rent + property tax/fees + water + energy) averages **$1,448.22/month** against $25,957.85 of income, and 83.7% of expanded households own their home and pay no rent at all (owners' burden rate: **0.29%**). The income side also carries `estim_alqu`, the imputed rent of owner-occupied homes — income that no one receives in cash. Among the **16.33% of expanded households that do pay rent** (mean rent **$3,626.95/month**), the burden rate is **17.56%**. The headline 3.11% is correct for the whole population; the 17.56% is the number that describes the affordability pressure where it actually bites.

## What the pipeline does

Bronze → Silver → Gold, one responsibility per layer:

- **Bronze (`src/bronze/microdata.py`)** — loads the real ENIGH: `concentradohogar` (income, `vivienda` expenditure, `factor`) joined to `viviendas` (wall/roof/floor materials, bedrooms, residents) on `folioviv`. Converts trimestral pesos to monthly (/3), maps the 32 entities to the 4 macro-regions (`ENTIDAD_REGION`, in the open), and builds the deficit flags from the INEGI codes with the CONEVAL definition. Downloads the zips from the INEGI (SHA-256 verified) when `data/raw/` is empty. A 1,000-household real sample (`data/enigh2024_ns_sample.csv`) ships in the repo so the pipeline and the tests run without downloading anything.
- **Silver (`src/silver/indicators.py`)** — the estimators. Horvitz-Thompson totals (Σw), Hájek means and rates (Σ(w·y)/Σw), Kish effective sample size ((Σw)²/Σw²), plus validation that fails fast on empty data, missing columns, or non-positive weights.
- **Gold (`src/gold/report.py`)** — runs Bronze → Silver and publishes the table: `output/indicadores_regionales_enigh2024.csv` and the underlying `output/microdatos_enigh2024.csv` (full frame, local only — 7.7 MB, gitignored).

`src/housing_microdata_model.py` keeps the original `HousingMicrodataAnalytics` class API as a thin facade over the three layers, so existing imports keep working.

```bash
pip install -r requirements.txt

python -m src.housing_microdata_model   # ENIGH 2024 full run; downloads the zips on first run
pytest -v                                # 26 tests, all passing
```

Sample mode (1,000 real households, no download) lives in the API:

```python
from src.gold import run_pipeline
run_pipeline(sample=True, output_dir="output")
```

To reproduce with the files by hand:

```bash
mkdir -p data/raw
curl -L -o data/raw/enigh2024_ns_concentradohogar_csv.zip \
  https://www.inegi.org.mx/contenidos/programas/enigh/nc/2024/microdatos/enigh2024_ns_concentradohogar_csv.zip
curl -L -o data/raw/enigh2024_ns_viviendas_csv.zip \
  https://www.inegi.org.mx/contenidos/programas/enigh/nc/2024/microdatos/enigh2024_ns_viviendas_csv.zip
python -m src.housing_microdata_model
```

## Method notes

- **Horvitz-Thompson** for totals: the expanded household count is Σ factor_expansion. If each sampled row stands for *w* homes, the estimated universe is the sum of what each row stands for — no model, just arithmetic on the design.
- **Hájek** for means and rates: Σ(w·y)/Σw, the ratio of two Horvitz-Thompson totals. It is the estimator INEGI/CONEVAL publish for a mean income or a deficit rate. The unweighted mean is biased whenever the sampling probabilities correlate with the outcome — the silent bias this repo exists to avoid.
- **Kish n_eff**: unequal weights inflate variance as if the sample were smaller. Reporting n_eff next to n is the honest way to show what the weighting cost.
- **Housing deficit (rezago habitacional)**: a household is in deficit if it has overcrowding (more than 2.5 residents per bedroom) *or* precarious construction materials, per the CONEVAL definition of *carencia por calidad y espacios de la vivienda*: dirt floor; roof of cardboard sheet or waste material; walls of waste material, cardboard sheet, asbestos or metal sheet, reed/bamboo/palm, mud/wattle, or wood. Adobe and concrete slab are not precarious. **Cost burden**: housing expenditure (`vivienda` = rent + property tax/fees + water + energy, as built by INEGI in `concentradohogar`) above 30% of current income. All income and expenditure figures in the ENIGH are **trimestral**; monthly figures divide by 3.
- **Regions** (repo grouping, not an official INEGI regionalization): VALLE_DE_MEXICO = CDMX, Hidalgo, México, Morelos, Puebla, Tlaxcala; NORTE = Baja California, Baja California Sur, Coahuila, Chihuahua, Durango, Nuevo León, Sinaloa, Sonora, Tamaulipas; BAJIO = Aguascalientes, Colima, Guanajuato, Jalisco, Michoacán, Nayarit, Querétaro, San Luis Potosí, Zacatecas; SUR_SURESTE = Campeche, Chiapas, Guerrero, Oaxaca, Quintana Roo, Tabasco, Veracruz, Yucatán.

## Limitations

- The deficit rate is the repo's operationalization of the CONEVAL definition at household level (each household counts once, weighted by its factor). CONEVAL's official *carencia* rate is published over population (persons), so the two numbers are not directly comparable.
- The burden rate mixes cash expenditure with an income concept that includes imputed rent (`estim_alqu`); see the section above for the renter/owner split.
- No standard errors or confidence intervals yet: the point estimates are published; Taylor-linearized variances for the Hájek ratios are the natural next step.
- The previous simulated version (seed 42) is superseded: its outputs remain in `output/` as `*_seed42.csv` for provenance and will be removed; nothing in the Results section above comes from it.

## Author

Wembley Emmanuel Ibarra Tepato — December 2026. Balance Risk Specialist, Bancomext.

## License

MIT. See [LICENSE](LICENSE).

---

## Contact

Do you work at INEGI, INFONAVIT, SHF or a housing-policy team and need survey-weighted indicators from microdata — expansion factors, deficit rates, affordability stress by region? I offer econometric microdata analysis and reproducible pipelines for public policy: <wembleibarra@gmail.com> · [LinkedIn](https://www.linkedin.com/in/wembley-ibarra) · [github.com/Wembley003](https://github.com/Wembley003)
