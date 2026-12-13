"""학습 노트북(OptunaTraining_Colab.ipynb)의 load_data()/create_features()를
그대로 이식한 피처 엔지니어링. saved_models/의 LightGBM/XGBoost/PyTorch 모델들이
학습 시 사용한 46개 피처 정의와 순서를 그대로 따라야 한다 (임의 변경 금지).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

NUMERIC_COLS = [
    "retail_price", "wholesale_price", "avg_temp", "max_temp",
    "min_temp", "precipitation", "sunshine_hrs", "cpi_general",
    "cpi_agri", "production_ton",
]

FEATURE_NAMES = [
    # 자기회귀
    "price_lag_1", "price_lag_3", "price_lag_5", "price_lag_7",
    "price_lag_14", "price_lag_21", "price_lag_30",
    "rolling_mean_7", "rolling_mean_14", "rolling_mean_30",
    "rolling_std_7", "rolling_std_14", "rolling_std_30",
    "rolling_min_7", "rolling_max_7",
    "rolling_min_14", "rolling_max_14",
    "rolling_min_30", "rolling_max_30",
    "price_change_1d", "price_change_7d", "price_change_14d",
    # 도매
    "ws_lag_1", "ws_lag_7", "ws_rolling_mean_7", "retail_ws_spread",
    # 기상
    "avg_temp", "max_temp", "min_temp", "precipitation", "sunshine_hrs",
    "temp_range", "temp_rolling_7", "precip_sum_7", "sunshine_rolling_7",
    # CPI / 거시
    "cpi_general", "cpi_agri", "cpi_general_change", "cpi_agri_change",
    "production_ton",
    # 시간
    "day_of_week", "sin_month", "cos_month", "quarter", "day_of_year", "year",
]


def clean_for_features(df: pd.DataFrame) -> pd.DataFrame:
    """load_data()와 동일한 정리: 결측 보정."""
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"])
    out = out.sort_values("date").reset_index(drop=True)

    for col in NUMERIC_COLS:
        if col in out.columns:
            out[col] = pd.to_numeric(out[col], errors="coerce")

    out["precipitation"] = out["precipitation"].fillna(0)

    for col in NUMERIC_COLS:
        if col in out.columns and out[col].isnull().all():
            out[col] = 0

    out = out.ffill().bfill()
    return out


def create_features(df: pd.DataFrame, horizons: list[int]) -> tuple[pd.DataFrame, dict, list[str]]:
    """피처 엔지니어링 + 타겟 생성 (노트북과 동일 46개 피처).
    타겟은 절대 가격이 아니라 N일 후 변동률(%)이다.
    """
    data = df.copy()
    price = data["retail_price"]

    for lag in [1, 3, 5, 7, 14, 21, 30]:
        data[f"price_lag_{lag}"] = price.shift(lag)

    for window in [7, 14, 30]:
        data[f"rolling_mean_{window}"] = price.shift(1).rolling(window).mean()
        data[f"rolling_std_{window}"] = price.shift(1).rolling(window).std()
        data[f"rolling_min_{window}"] = price.shift(1).rolling(window).min()
        data[f"rolling_max_{window}"] = price.shift(1).rolling(window).max()

    data["price_change_1d"] = price.pct_change(1)
    data["price_change_7d"] = price.pct_change(7)
    data["price_change_14d"] = price.pct_change(14)

    wp = data["wholesale_price"]
    data["ws_lag_1"] = wp.shift(1)
    data["ws_lag_7"] = wp.shift(7)
    data["ws_rolling_mean_7"] = wp.shift(1).rolling(7).mean()
    data["retail_ws_spread"] = (price.shift(1) - wp.shift(1)) / wp.shift(1)

    data["temp_range"] = data["max_temp"] - data["min_temp"]
    data["temp_rolling_7"] = data["avg_temp"].rolling(7).mean()
    data["precip_sum_7"] = data["precipitation"].rolling(7).sum()
    data["sunshine_rolling_7"] = data["sunshine_hrs"].rolling(7).mean()

    data["cpi_general_change"] = data["cpi_general"].pct_change()
    data["cpi_agri_change"] = data["cpi_agri"].pct_change()

    data["day_of_week"] = data["date"].dt.dayofweek
    data["month"] = data["date"].dt.month
    data["sin_month"] = np.sin(2 * np.pi * data["month"] / 12)
    data["cos_month"] = np.cos(2 * np.pi * data["month"] / 12)
    data["quarter"] = data["date"].dt.quarter
    data["day_of_year"] = data["date"].dt.dayofyear
    data["year"] = data["date"].dt.year

    targets = {}
    for h in horizons:
        data[f"target_{h}d_pct"] = (price.shift(-h) - price) / price * 100
        targets[h] = data[f"target_{h}d_pct"]

    target_cols = [f"target_{h}d_pct" for h in horizons]
    data_clean = data.dropna(subset=FEATURE_NAMES + target_cols).reset_index(drop=True)

    feat_df = data_clean[FEATURE_NAMES]
    targets_clean = {h: data_clean[f"target_{h}d_pct"] for h in horizons}

    return feat_df, targets_clean, FEATURE_NAMES
