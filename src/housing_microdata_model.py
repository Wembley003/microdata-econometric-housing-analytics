"""Compatibility facade: the original class API, now delegating to the layers.

The project used to be a single module; the logic now lives in
``src/bronze`` (generation), ``src/silver`` (weighted estimators) and
``src/gold`` (published tables). This class keeps the original public API
working so existing imports and tests don't break.
"""

from .bronze import simulate_envi_microdata
from .gold import run_pipeline
from .silver import compute_national_indicators, compute_weighted_regional_indicators


class HousingMicrodataAnalytics:
    """Microdatos de vivienda ponderados (ENVI/ENIGH) — API original."""

    def __init__(self, random_seed: int = 42):
        self.random_seed = random_seed

    def simulate_envi_microdata(self, n_households: int = 2500):
        return simulate_envi_microdata(
            n_households=n_households, random_seed=self.random_seed
        )

    @staticmethod
    def compute_weighted_regional_indicators(df):
        return compute_weighted_regional_indicators(df)

    @staticmethod
    def compute_national_indicators(df):
        return compute_national_indicators(df)

    def run(self, n_households: int = 2500, output_dir=None):
        return run_pipeline(
            n_households=n_households,
            random_seed=self.random_seed,
            output_dir=output_dir,
        )


if __name__ == "__main__":
    from .gold import main

    main()
