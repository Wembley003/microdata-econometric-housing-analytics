"""Compatibility facade: the original class API, now delegating to the layers.

The project used to be a single module; the logic now lives in
``src/bronze`` (ENIGH microdata loading), ``src/silver`` (weighted
estimators) and ``src/gold`` (published tables). This class keeps the
original public API working so existing imports and tests don't break.
The synthetic generator is gone: Bronze now loads the real ENIGH 2024.
"""

from .bronze import load_enigh_microdata, load_enigh_sample
from .gold import run_pipeline
from .silver import compute_national_indicators, compute_weighted_regional_indicators


class HousingMicrodataAnalytics:
    """Microdatos de vivienda ponderados (ENIGH 2024) — API original."""

    def load_enigh_microdata(self, concentrado_csv, viviendas_csv):
        return load_enigh_microdata(concentrado_csv, viviendas_csv)

    def load_enigh_sample(self):
        return load_enigh_sample()

    @staticmethod
    def compute_weighted_regional_indicators(df):
        return compute_weighted_regional_indicators(df)

    @staticmethod
    def compute_national_indicators(df):
        return compute_national_indicators(df)

    def run(self, sample=False, output_dir=None):
        return run_pipeline(sample=sample, output_dir=output_dir)


if __name__ == "__main__":
    from .gold import main

    main()
