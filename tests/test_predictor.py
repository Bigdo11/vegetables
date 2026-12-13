import pickle

import numpy as np
import pandas as pd
import lightgbm as lgb
import torch

from predict import predictor
from predict.features import clean_for_features, create_features
from predict.torch_models import TCNNet, TiDENet


def _make_history_df(n=200, seed=0):
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")
    base = 1000 + np.cumsum(rng.normal(0, 5, size=n))
    df = pd.DataFrame({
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
    return df


def _train_tiny_lgbm(item_prefix, horizon, tmp_path, df):
    cleaned = clean_for_features(df)
    feat_df, targets, feature_names = create_features(cleaned, [horizon])
    model = lgb.train(
        {"objective": "regression", "verbosity": -1},
        lgb.Dataset(feat_df[feature_names], label=targets[horizon]),
        num_boost_round=5,
    )
    path = tmp_path / f"{item_prefix}_lightgbm_{horizon}d.txt"
    model.save_model(str(path))


def _train_tiny_xgb(item_prefix, horizon, tmp_path, df):
    import xgboost as xgb

    cleaned = clean_for_features(df)
    feat_df, targets, feature_names = create_features(cleaned, [horizon])
    dtrain = xgb.DMatrix(feat_df[feature_names].values, label=targets[horizon].values)
    model = xgb.train({"objective": "reg:squarederror"}, dtrain, num_boost_round=5)
    model.save_model(str(tmp_path / f"{item_prefix}_xgboost_{horizon}d.txt"))


def _save_tiny_tcn(item_prefix, horizon, tmp_path, seq_len=20, input_dim=46):
    model = TCNNet(input_dim=input_dim, num_channels=[8, 8], kernel_size=3, dropout=0.1)
    model.eval()
    torch.save(
        {
            "state_dict": model.state_dict(),
            "config": {"input_dim": input_dim, "num_channels": [8, 8], "kernel_size": 3, "dropout": 0.1},
        },
        tmp_path / f"{item_prefix}_tcn_{horizon}d.pt",
    )


def _save_tiny_tide(item_prefix, horizon, tmp_path, seq_len=20, input_dim=46):
    model = TiDENet(
        input_dim=input_dim, seq_len=seq_len, hidden_dim=16, encoder_layers=2, decoder_layers=2, dropout=0.1
    )
    model.eval()
    torch.save(
        {
            "state_dict": model.state_dict(),
            "config": {
                "input_dim": input_dim, "seq_len": seq_len, "hidden_dim": 16,
                "encoder_layers": 2, "decoder_layers": 2, "dropout": 0.1,
            },
        },
        tmp_path / f"{item_prefix}_tide_{horizon}d.pt",
    )


def test_models_dir_defaults_to_saved_models(monkeypatch):
    monkeypatch.delenv("MODELS_DIR", raising=False)
    import importlib
    reloaded = importlib.reload(predictor)
    assert reloaded.MODELS_DIR == reloaded.BASE_DIR / "saved_models"


def test_has_models_true_when_individual_model_present(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    df = _make_history_df()
    _train_tiny_lgbm("999", 7, tmp_path, df)
    assert predictor.has_models("999") is True


def test_has_models_false_when_no_model_and_no_group(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    assert predictor.has_models("999") is False


def test_has_models_true_via_group_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(predictor, "_ITEM_TO_GROUP", {"418": "group_gourd"})
    df = _make_history_df()
    _train_tiny_lgbm("group_gourd", 7, tmp_path, df)
    assert predictor.has_models("418") is True
    assert predictor.has_models("419") is False  # 그룹 매핑에 없는 품목


def test_predict_returns_price_for_each_horizon_using_individual_model(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    df = _make_history_df()
    for horizon in [7, 14, 30]:
        _train_tiny_lgbm("999", horizon, tmp_path, df)

    result = predictor.predict("999", df)

    assert result is not None
    assert set(result.keys()) == {"7d", "14d", "30d"}
    for price in result.values():
        assert price is None or price > 0


def test_predict_returns_none_when_no_models_and_no_group(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    df = _make_history_df()
    assert predictor.predict("999", df) is None


def test_predict_returns_none_when_history_too_short(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    df = _make_history_df(n=200)
    _train_tiny_lgbm("999", 7, tmp_path, df)
    short_df = df.iloc[-10:].reset_index(drop=True)
    assert predictor.predict("999", short_df) is None


def test_predict_ignores_xgboost_model_with_mismatched_feature_count(tmp_path, monkeypatch):
    """그룹 모델처럼 학습 시 피처 개수가 다른 XGBoost 모델은 조용히 틀린 값을
    내놓는다(에러 없이 통과) — 피처 개수가 안 맞으면 건너뛰어야 한다."""
    import xgboost as xgb

    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    df = _make_history_df()
    cleaned = clean_for_features(df)
    feat_df, targets, feature_names = create_features(cleaned, [7])

    _train_tiny_lgbm("999", 7, tmp_path, df)

    # 일부러 피처를 하나 추가해서(47개) 학습 시점과 다른 XGBoost 모델을 만든다.
    X_wrong = feat_df.copy()
    X_wrong["extra_col"] = 0.0
    dtrain = xgb.DMatrix(X_wrong.values, label=targets[7].values)
    bad_model = xgb.train({"objective": "reg:squarederror"}, dtrain, num_boost_round=5)
    bad_model.save_model(str(tmp_path / "999_xgboost_7d.txt"))

    result = predictor.predict("999", df)

    assert result is not None
    assert result["7d"] is not None
    current_price = float(df.sort_values("date").iloc[-1]["retail_price"])
    change_pct = (result["7d"] - current_price) / current_price * 100
    # LightGBM 5라운드짜리 장난감 모델의 예측 변동률은 크게 벗어나지 않아야 한다.
    # (XGBoost의 잘못된-피처 예측이 섞였다면 훨씬 크게 벗어날 수 있음)
    assert abs(change_pct) < 50


def test_combine_falls_back_to_mean_without_ridge(monkeypatch):
    monkeypatch.setattr(predictor, "_load_ridge", lambda h: None)
    preds = {"lgbm": 1.0, "xgb": 3.0, "tcn": 5.0, "tide": 7.0}
    assert predictor._combine(preds, 7) == 4.0


def test_combine_uses_ridge_when_available(monkeypatch):
    ridge = {"order": ["lgbm", "xgb", "tcn", "tide"], "coef": [1.0, 0.0, 0.0, 0.0], "intercept": 2.0}
    monkeypatch.setattr(predictor, "_load_ridge", lambda h: ridge)
    preds = {"lgbm": 1.0, "xgb": 100.0, "tcn": 100.0, "tide": 100.0}
    assert predictor._combine(preds, 7) == 3.0


def test_combine_falls_back_to_mean_when_ridge_missing_a_model(monkeypatch):
    ridge = {"order": ["lgbm", "xgb", "tcn", "tide"], "coef": [1, 1, 1, 1], "intercept": 0.0}
    monkeypatch.setattr(predictor, "_load_ridge", lambda h: ridge)
    preds = {"lgbm": 2.0, "xgb": 4.0}  # tcn/tide 없음
    assert predictor._combine(preds, 7) == 3.0


def test_predict_uses_tcn_and_tide_when_present(tmp_path, monkeypatch):
    # 다른 테스트도 "999" 프리픽스를 재사용하는데 _tcn_cache/_tide_cache는
    # (prefix, horizon)로만 캐싱돼 테스트 간에 공유된다 - 캐시 충돌을 피하려고
    # 이 테스트만 쓰는 고유 프리픽스를 쓴다.
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    df = _make_history_df(n=200)
    for horizon in [7, 14, 30]:
        _train_tiny_lgbm("9990", horizon, tmp_path, df)
        _train_tiny_xgb("9990", horizon, tmp_path, df)
        _save_tiny_tcn("9990", horizon, tmp_path, seq_len=20)
        _save_tiny_tide("9990", horizon, tmp_path, seq_len=20)

    seq_preds = predictor._sequence_preds("9990", 7, np.zeros((150, 46)))
    assert set(seq_preds.keys()) == {"tcn", "tide"}

    result = predictor.predict("9990", df)
    assert result is not None
    assert set(result.keys()) == {"7d", "14d", "30d"}


def test_sequence_preds_skips_when_input_dim_mismatch(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    _save_tiny_tcn("9991", 7, tmp_path, seq_len=20, input_dim=46)
    _save_tiny_tide("9991", 7, tmp_path, seq_len=20, input_dim=46)

    # 46이 아닌 48차원 피처를 흘려보내면(그룹 모델처럼 학습 시 피처 개수가 다른 경우)
    # 조용히 건너뛰어야 한다.
    seq_preds = predictor._sequence_preds("9991", 7, np.zeros((150, 48)))
    assert seq_preds == {}


def test_load_ridge_reads_pickle(tmp_path, monkeypatch):
    monkeypatch.setattr(predictor, "MODELS_DIR", tmp_path)
    monkeypatch.setattr(predictor, "_ridge_cache", {})
    payload = {"order": ["lgbm", "xgb", "tcn", "tide"], "coef": [0.1, 0.2, 0.3, 0.4], "intercept": 1.0}
    with open(tmp_path / "ridge_meta_7d.pkl", "wb") as f:
        pickle.dump(payload, f)
    assert predictor._load_ridge(7) == payload
