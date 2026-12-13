import numpy as np
import pandas as pd

from predict.features import FEATURE_NAMES, clean_for_features, create_features


def _make_df(n=100, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    base = 1000 + np.cumsum(rng.normal(0, 5, size=n))
    return pd.DataFrame({
        "date": dates,
        "retail_price": base,
        "wholesale_price": base * 0.8,
        "avg_temp": rng.normal(15, 5, size=n),
        "max_temp": rng.normal(20, 5, size=n),
        "min_temp": rng.normal(10, 5, size=n),
        "precipitation": rng.uniform(0, 10, size=n),
        "sunshine_hrs": rng.uniform(0, 10, size=n),
        "cpi_general": rng.normal(110, 1, size=n),
        "cpi_agri": rng.normal(120, 1, size=n),
        "production_ton": rng.normal(1000, 50, size=n),
    })


def test_create_features_returns_46_named_columns_in_fixed_order():
    df = _make_df()
    cleaned = clean_for_features(df)
    feat_df, targets, feature_names = create_features(cleaned, [7, 14, 30])

    assert feature_names == FEATURE_NAMES
    assert len(feature_names) == 46
    assert list(feat_df.columns) == feature_names
    assert set(targets.keys()) == {7, 14, 30}
    assert not feat_df.isna().any().any()


def test_create_features_target_is_percent_change_not_price():
    df = _make_df()
    cleaned = clean_for_features(df)
    feat_df, targets, _ = create_features(cleaned, [7])

    # 타겟은 (미래가-현재가)/현재가*100 이므로 일반적으로 수백 단위 가격보다 훨씬 작다.
    assert targets[7].abs().max() < 100


def test_clean_for_features_fills_precipitation_na_with_zero():
    df = _make_df()
    df.loc[5, "precipitation"] = np.nan
    cleaned = clean_for_features(df)
    assert cleaned.loc[5, "precipitation"] == 0
