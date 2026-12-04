"""Bronze layer: synthetic survey microdata generation (ENVI-like)."""

from .microdata import REGION_PROFILES, REGIONS, simulate_envi_microdata

__all__ = ["REGION_PROFILES", "REGIONS", "simulate_envi_microdata"]
