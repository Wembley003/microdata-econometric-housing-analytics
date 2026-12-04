# Microdata Econometric Housing Analytics (ENVI / ENIGH — weighted survey estimators)

> **Verified result** — simulated ENVI-style microdata, 2,500 households, seed 42:
>
> - **1,321,533 expanded households** (Horvitz-Thompson total: Σ factor_expansion)
> - **National housing deficit (rezago habitacional): 18.54%** (Hájek weighted rate); **SUR_SURESTE 37.52%** vs **BAJIO 12.74%**
> - **Weighted mean income $20,262.49 MXN/month** (naive sample mean: $20,210.41 — the weights move the answer, that is the point)
> - **Housing-cost burden >30% of income: 43.08%** of expanded households
> - **22 pytest tests passing** (weighted estimators, expansion factors, edge cases)

**Author:** Wembley Emmanuel Ibarra Tepato ([github.com/Wembley003](https://github.com/Wembley003))

**Focus:** Complex survey microdata — expansion factors (`factor_expansion`), Horvitz-Thompson / Hájek estimators, housing-deficit indicators (CONEVAL / SEDATU) and affordability stress. This is the housing / public-policy project of the portfolio: the protagonist is survey econometrics, not credit risk.

## The problem it solves

A housing survey does not interview every household in Mexico: it interviews a sample, and each sampled household stands for a different number of real homes. That number is the **expansion factor**. Ignore it and you are counting questionnaires, not houses — a region that was over-sampled looks bigger than it is, and an income average over-weights whoever happened to be easier to reach.

The question a housing-policy team (INEGI, INFONAVIT, SHF, SEDATU) asks is not "what did the 2,500 sampled households say" but "what does that imply for the ~1.3 million homes they represent, by region". This pipeline answers it: it generates ENVI-style microdata, expands it with design weights, and publishes the regional indicators a policy table would actually read.

## Results (seed 42, simulation)

> **These numbers come from simulated microdata, not from the real ENVI.** The probabilities that generate overcrowding and precarious materials are hard-wired per region (see `src/bronze/microdata.py`), so the regional gap is true *by construction*. What is real here is the method and the arithmetic: the same code runs unchanged on real ENVI microdata.

### Regional indicators — weighted (Horvitz-Thompson / Hájek)

| Region | Sample homes | Expanded homes | Weighted mean income (MXN/mo) | Housing deficit (%) | Cost burden >30% (%) | Mean expansion weight | Kish n_eff |
|---|---:|---:|---:|---:|---:|---:|---:|
| **SUR_SURESTE** | 507 | 261,782 | 21,034.09 | **37.52** | 39.64 | 516.34 | 413 |
| **VALLE_DE_MEXICO** | 757 | 406,786 | 19,829.78 | 15.53 | 41.71 | 537.37 | 638 |
| **NORTE** | 629 | 330,538 | 20,572.36 | 12.86 | 46.22 | 525.50 | 523 |
| **BAJIO** | 607 | 322,427 | 19,864.29 | 12.74 | 44.40 | 531.18 | 505 |
| **NACIONAL** | **2,500** | **1,321,533** | **20,262.49** | **18.54** | **43.08** | 528.61 | 2,079 |

Reading: of every 100 expanded homes in SUR_SURESTE, ~38 are in housing deficit (overcrowding or precarious materials); in BAJIO, ~13. The deficit rate is a *weighted* rate — each home counts as many times as its expansion factor says.

### Why weighting matters — and how much it moved here

| Indicator | Naive (unweighted) | Weighted (Hájek) |
|---|---:|---:|
| Mean income (MXN/mo) | 20,210.41 | **20,262.49** |
| Housing deficit (%) | 18.28 | **18.54** |
| Cost burden >30% (%) | 42.84 | **43.08** |

The correction is small in *this* simulation, and the reason is instructive: here the expansion factors are drawn independently of income and deficit, so the weights barely correlate with the outcomes. With real ENVI data — where the sampling design deliberately over-samples small strata — the gap is exactly what the weights exist to fix. A pipeline that cannot show the two numbers side by side cannot prove it is weighting at all.

Two honest caveats about the table above: the weighted mean income is highest in SUR_SURESTE ($21,034) despite its worst deficit rate — income and deficit are generated independently in this simulation, so **no causal reading** is valid. And Kish's effective sample size (2,079 vs 2,500 sampled) prices the variance cost of unequal weights: the weights buy unbiasedness with a smaller effective sample.

## What the pipeline does

Bronze → Silver → Gold, one responsibility per layer:

- **Bronze (`src/bronze/microdata.py`)** — generates the raw microdata: 2,500 households, regions, expansion factors (120–949), lognormal income, overcrowding and precarious materials with region-specific probabilities, housing cost as a share of income (15–42%). All assumptions are declared in `REGION_PROFILES`, in the open.
- **Silver (`src/silver/indicators.py`)** — the estimators. Horvitz-Thompson totals (Σw), Hájek means and rates (Σ(w·y)/Σw), Kish effective sample size ((Σw)²/Σw²), plus validation that fails fast on empty data, missing columns, or non-positive weights.
- **Gold (`src/gold/report.py`)** — runs Bronze → Silver and publishes the table: `output/indicadores_regionales_seed42.csv` and the underlying `output/microdatos_simulados_seed42.csv`.

`src/housing_microdata_model.py` keeps the original `HousingMicrodataAnalytics` class API as a thin facade over the three layers, so existing imports keep working.

```bash
pip install -r requirements.txt

python -m src.housing_microdata_model   # prints the regional + national table, writes output/*.csv
pytest -v                                # 22 tests, all passing
```

## Method notes

- **Horvitz-Thompson** for totals: the expanded household count is Σ factor_expansion. If each sampled row stands for *w* homes, the estimated universe is the sum of what each row stands for — no model, just arithmetic on the design.
- **Hájek** for means and rates: Σ(w·y)/Σw, the ratio of two Horvitz-Thompson totals. It is the estimator INEGI/CONEVAL publish for a mean income or a deficit rate. The unweighted mean is biased whenever the sampling probabilities correlate with the outcome — the silent bias this repo exists to avoid.
- **Kish n_eff**: unequal weights inflate variance as if the sample were smaller. Reporting n_eff next to n is the honest way to show what the weighting cost.
- **Housing deficit (rezago habitacional)**: a household is in deficit if it has overcrowding *or* precarious construction materials (CONEVAL/SEDATU definition). **Cost burden**: housing expenditure above 30% of current income.

## Limitations

- The microdata are **simulated** (seed 42): no number in the Results table describes real Mexican households. The value here is the survey method and the arithmetic, not the figures.
- The regional probabilities (overcrowding 0.22 in SUR_SURESTE vs 0.09 elsewhere) are assumptions wired into the generator, so regional differences are built in, not discovered.
- Income and deficit are generated independently, so the table supports no causal claim (e.g. income does not "explain" the deficit gap here).
- No standard errors or confidence intervals yet: the point estimates are published; Taylor-linearized variances for the Hájek ratios are the natural next step.
- **To run this on real data:** replace the Bronze layer with a loader for the ENVI/ENIGH microdata (INEGI open data) mapping the survey's `factor` column to `factor_expansion` and its income, overcrowding and materials variables to the column names in `src/silver/indicators.py` (`REQUIRED_COLUMNS`). Silver and Gold run unchanged.

## Author

Wembley Emmanuel Ibarra Tepato — December 2026. Balance Risk Specialist, Bancomext.

## License

MIT. See [LICENSE](LICENSE).

---

## Contact

Do you work at INEGI, INFONAVIT, SHF or a housing-policy team and need survey-weighted indicators from microdata — expansion factors, deficit rates, affordability stress by region? I offer econometric microdata analysis and reproducible pipelines for public policy: <wembleibarra@gmail.com> · [LinkedIn](https://www.linkedin.com/in/wembley-ibarra) · [github.com/Wembley003](https://github.com/Wembley003)
