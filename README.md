# Weighted Survey Microdata & Housing Deficit Analytics (ENVI / ENIGH / CONEVAL)

**Author:** Wembley Emmanuel Ibarra Tepato ([github.com/Wembley003](https://github.com/Wembley003))  
**Focus:** Complex Survey Sample Design (`factor_expansion`), Housing Deficit Indicators (CONEVAL / SEDATU), and Affordability Stress Ratios.

## Overview
Quantitative pipeline in Python designed for institutional policy, housing finance (Infonavit / SHF), and socioeconomic microdata analysis (INEGI ENVI / ENIGH):
- **Design-Weighted Estimators (Horvitz-Thompson / Hájek)**: Properly applies household expansion weights (`factor_expansion`) rather than unweighted sample averages.
- **Housing Deficit & Affordability Metrics**: Computes overcrowding, precarious construction materials, and the $>30\%$ housing cost-to-income affordability threshold by region.

```bash
pip install -r requirements.txt
python -m src.housing_microdata_model
pytest -v
```
