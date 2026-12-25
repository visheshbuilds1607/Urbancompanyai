"""Read-only loaders for the generated files (cached per serverless instance)."""
import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[1] / "data"


@lru_cache(maxsize=1)
def bookings() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "bookings.csv.gz")


@lru_cache(maxsize=1)
def availability() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "availability.csv.gz")


@lru_cache(maxsize=1)
def partners() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "partners.csv")


@lru_cache(maxsize=1)
def forecasts() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "forecasts.csv.gz")


@lru_cache(maxsize=1)
def model_metrics() -> dict:
    return json.loads((DATA_DIR / "model_metrics.json").read_text())
