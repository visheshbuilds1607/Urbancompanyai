"""Train the demand model offline and write forecasts.csv.gz + model_metrics.json.

The API serves these files, so scikit-learn is not needed in production.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from services import config as C  # noqa: E402

DATA = Path(__file__).resolve().parents[1] / "data"
KEYS = ["market", "category", "slot"]
FOLD_DAYS = 14
BACKTEST_START = "2026-08-01"
FESTIVE = ("2026-10-28", "2026-11-07")


def build_frame(bookings):
    """One row per date x market x category x slot, including the forecast horizon."""
    days = pd.date_range(C.HISTORY_START, pd.Timestamp(C.HISTORY_END) + pd.Timedelta(days=C.HORIZON_DAYS))
    idx = pd.MultiIndex.from_product([days, list(C.MARKETS), list(C.CATEGORIES), C.SLOTS], names=["date", *KEYS])
    counts = bookings.groupby(["date", *KEYS]).size()
    df = counts.reindex(idx, fill_value=0).rename("actual").reset_index()
    df["actual"] = df["actual"].astype(float)
    df.loc[df.date > C.HISTORY_END, "actual"] = np.nan

    df["dow"] = df.date.dt.dayofweek
    df["month"] = df.date.dt.month
    df["day_of_month"] = df.date.dt.day
    df["t"] = (df.date - days[0]).dt.days
    df["festive"] = df.date.between(*FESTIVE).astype(int)
    for col, order in (("market", list(C.MARKETS)), ("category", list(C.CATEGORIES)), ("slot", C.SLOTS)):
        df[f"{col}_code"] = df[col].map({v: i for i, v in enumerate(order)})

    # Every lag is at least 14 days old, so the whole 14-day horizon can be forecast directly
    g = df.groupby(KEYS, sort=False)["actual"]
    for lag in (14, 21, 28):
        df[f"lag{lag}"] = g.shift(lag)
    df["roll28"] = g.transform(lambda s: s.shift(14).rolling(28, min_periods=14).mean())
    df["dow4"] = df[["lag14", "lag21", "lag28"]].mean(axis=1)
    mc = df.groupby(["date", "market", "category"], sort=False)["actual"].sum(min_count=1)
    mc_roll = mc.groupby(level=[1, 2], sort=False).transform(lambda s: s.shift(14).rolling(28, min_periods=14).mean())
    df = df.join(mc_roll.rename("mc_roll28"), on=["date", "market", "category"])
    city = df.groupby(["date", "category"]).actual.sum(min_count=1)
    city14 = city.groupby(level=1).transform(lambda s: s.shift(14).rolling(14, min_periods=7).mean())
    df = df.join(city14.rename("city14"), on=["date", "category"])
    # Expanding weekday average (excluding the latest 14 days): the level the model adjusts
    df["hist_dow"] = df.groupby([*KEYS, "dow"], sort=False).actual.transform(lambda s: s.shift(2).expanding().mean())
    return df


FEATURES = ["market_code", "category_code", "slot_code", "dow", "month", "day_of_month", "t", "festive",
            "lag14", "lag21", "lag28", "roll28", "dow4", "mc_roll28", "city14", "hist_dow"]


def fit_predict(df, origin):
    """Train on everything before `origin`, predict the following 14 days."""
    train = df[(df.date < origin) & df.roll28.notna()]
    test = df[(df.date >= origin) & (df.date < origin + pd.Timedelta(days=FOLD_DAYS))]
    # The forest predicts demand relative to the historical weekday level, then we scale back up
    level = train.hist_dow.clip(lower=0.2)
    model = RandomForestRegressor(n_estimators=100, min_samples_leaf=80, max_features=0.6,
                                  random_state=C.SEED, n_jobs=-1)
    model.fit(train[FEATURES], train.actual / level, sample_weight=level)

    # Baseline: plain historical average for the same market, category, slot and weekday
    base = df[df.date < origin].groupby([*KEYS, "dow"]).actual.mean().rename("baseline")
    out = test[["date", *KEYS, "dow", "actual"]].join(base, on=[*KEYS, "dow"])
    out["forecast"] = model.predict(test[FEATURES]) * test.hist_dow.clip(lower=0.2)
    return out.drop(columns="dow")


def score(df, column):
    daily_mc = df.groupby(["date", "market", "category"])[["actual", column]].sum()
    city = df.groupby("date")[["actual", column]].sum()
    return dict(
        mae_slot=round(float((df.actual - df[column]).abs().mean()), 3),
        rmse_slot=round(float(np.sqrt(((df.actual - df[column]) ** 2).mean())), 3),
        mae_market_category_day=round(float((daily_mc.actual - daily_mc[column]).abs().mean()), 3),
        wape_city_day=round(float((city.actual - city[column]).abs().sum() / city.actual.sum()), 4),
        bias=round(float(df[column].sum() / df.actual.sum() - 1), 4),
    )


def main():
    bookings = pd.read_csv(DATA / "bookings.csv.gz", parse_dates=["date"])
    df = build_frame(bookings)
    end = pd.Timestamp(C.HISTORY_END)

    folds = []
    origin = pd.Timestamp(BACKTEST_START)
    while origin <= end:
        folds.append(fit_predict(df, origin))
        origin += pd.Timedelta(days=FOLD_DAYS)
    backtest = pd.concat(folds)
    backtest = backtest[backtest.date <= end]
    future = fit_predict(df, end + pd.Timedelta(days=1))

    out = pd.concat([backtest, future])
    out["date"] = out.date.dt.date.astype(str)
    out[["forecast", "baseline"]] = out[["forecast", "baseline"]].round(3)
    out.to_csv(DATA / "forecasts.csv.gz", index=False, compression={"method": "gzip", "mtime": 0})

    metrics = dict(
        model="Random Forest (scikit-learn), predicting demand relative to the historical weekday level",
        baseline="Historical average for the same market, category, time slot and weekday",
        backtest_start=BACKTEST_START, backtest_end=C.HISTORY_END, folds=len(folds), horizon_days=FOLD_DAYS,
        model_scores=score(backtest, "forecast"), baseline_scores=score(backtest, "baseline"),
    )
    (DATA / "model_metrics.json").write_text(json.dumps(metrics, indent=2))
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
