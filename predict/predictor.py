"""ML 추론: LightGBM + XGBoost + TCN + TiDE 4-모델 Ridge 스태킹 앙상블.
개별 품목 모델이 없으면 config/item_groups.yaml에 정의된 그룹 모델로 대체한다.

saved_models/의 모델들은 학습 시 품목+기간별로 StandardScaler를 새로 맞춰 썼고,
그 스케일러는 저장되지 않았다(체크포인트/모델 파일에 없음). 정확히 같은 스케일러를
복원할 수는 없지만, 원본 학습 데이터와 사실상 동일한 전체 이력(2012~현재)에 대해
노트북과 동일한 피처 엔지니어링(predict.features)을 적용하고 앞 70%로 스케일러를
다시 맞추면 학습 시점 스케일과 근접한 값을 얻는다(검증 완료, .superpowers/sdd/validate_scaler.py).
그래서 predict()는 매번 호출 시 해당 품목의 전체 이력을 받아 스케일러를 재구성한다.

4개 베이스 모델(LightGBM/XGBoost/TCN/TiDE)의 예측은 predict/train_ridge_meta.py가
학습해 saved_models/ridge_meta_{h}d.pkl에 저장한 Ridge 메타러너로 합친다. 메타러너가
없거나 일부 베이스 모델이 없는 품목(예: input_dim이 46이 아닌 그룹 모델)은 있는
예측값들의 단순 평균으로 대체한다.
"""
from __future__ import annotations

import os
import pickle
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from sklearn.preprocessing import StandardScaler

from predict.features import clean_for_features, create_features

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = Path(os.environ.get("MODELS_DIR", str(BASE_DIR / "saved_models")))
GROUPS_PATH = BASE_DIR / "config" / "item_groups.yaml"

HORIZONS = [7, 14, 30]
TRAIN_SPLIT = 0.7

_lgbm_cache: dict = {}
_xgb_cache: dict = {}
_tcn_cache: dict = {}
_tide_cache: dict = {}
_ridge_cache: dict = {}


def _load_groups() -> dict[str, str]:
    if not GROUPS_PATH.exists():
        return {}
    with open(GROUPS_PATH, encoding="utf-8") as f:
        groups = yaml.safe_load(f) or {}
    mapping = {}
    for group_name, codes in groups.items():
        for code in codes:
            mapping[str(code)] = group_name
    return mapping


_ITEM_TO_GROUP = _load_groups()


def _model_prefix(item_code: str) -> str | None:
    if (MODELS_DIR / f"{item_code}_lightgbm_7d.txt").exists():
        return item_code
    group = _ITEM_TO_GROUP.get(item_code)
    if group and (MODELS_DIR / f"{group}_lightgbm_7d.txt").exists():
        return group
    return None


def has_models(item_code: str) -> bool:
    return _model_prefix(item_code) is not None


def _load_lgbm(prefix: str, horizon: int):
    key = f"{prefix}_{horizon}d"
    if key not in _lgbm_cache:
        path = MODELS_DIR / f"{prefix}_lightgbm_{horizon}d.txt"
        if not path.exists():
            _lgbm_cache[key] = None
        else:
            try:
                import lightgbm as lgb
                _lgbm_cache[key] = lgb.Booster(model_file=str(path))
            except Exception:
                _lgbm_cache[key] = None
    return _lgbm_cache[key]


def _load_xgb(prefix: str, horizon: int):
    key = f"{prefix}_{horizon}d"
    if key not in _xgb_cache:
        path = MODELS_DIR / f"{prefix}_xgboost_{horizon}d.txt"
        if not path.exists():
            _xgb_cache[key] = None
        else:
            try:
                import xgboost as xgb
                m = xgb.Booster()
                m.load_model(str(path))
                _xgb_cache[key] = m
            except Exception:
                _xgb_cache[key] = None
    return _xgb_cache[key]


def _load_tcn(prefix: str, horizon: int):
    key = f"{prefix}_{horizon}d"
    if key not in _tcn_cache:
        path = MODELS_DIR / f"{prefix}_tcn_{horizon}d.pt"
        if not path.exists():
            _tcn_cache[key] = (None, None)
        else:
            try:
                from predict.torch_models import load_tcn
                _tcn_cache[key] = load_tcn(path)
            except Exception:
                _tcn_cache[key] = (None, None)
    return _tcn_cache[key]


def _load_tide(prefix: str, horizon: int):
    key = f"{prefix}_{horizon}d"
    if key not in _tide_cache:
        path = MODELS_DIR / f"{prefix}_tide_{horizon}d.pt"
        if not path.exists():
            _tide_cache[key] = (None, None)
        else:
            try:
                from predict.torch_models import load_tide
                _tide_cache[key] = load_tide(path)
            except Exception:
                _tide_cache[key] = (None, None)
    return _tide_cache[key]


def _load_ridge(horizon: int) -> dict | None:
    if horizon not in _ridge_cache:
        path = MODELS_DIR / f"ridge_meta_{horizon}d.pkl"
        if not path.exists():
            _ridge_cache[horizon] = None
        else:
            try:
                with open(path, "rb") as f:
                    _ridge_cache[horizon] = pickle.load(f)
            except Exception:
                _ridge_cache[horizon] = None
    return _ridge_cache[horizon]


def _sequence_preds(prefix: str, horizon: int, X_scaled: np.ndarray) -> dict[str, float]:
    """마지막 시점까지의 스케일된 피처로 TCN/TiDE 예측을 만든다.
    TCN 체크포인트에는 seq_len이 없으므로(구조상 길이 무관) TiDE와 같은
    윈도우 길이를 쓴다 — 둘 다 노트북의 동일한 시퀀스 생성 파이프라인에서 나왔다.
    """
    out: dict[str, float] = {}

    tide_model, tide_cfg = _load_tide(prefix, horizon)
    seq_len = tide_cfg["seq_len"] if tide_cfg else 30

    import torch

    if tide_model is not None and tide_cfg["input_dim"] == X_scaled.shape[1] and len(X_scaled) >= seq_len:
        window = X_scaled[-seq_len:]
        with torch.no_grad():
            x = torch.tensor(window, dtype=torch.float32).unsqueeze(0)
            try:
                out["tide"] = float(tide_model(x).item())
            except Exception:
                pass

    tcn_model, tcn_cfg = _load_tcn(prefix, horizon)
    if tcn_model is not None and tcn_cfg["input_dim"] == X_scaled.shape[1] and len(X_scaled) >= seq_len:
        window = X_scaled[-seq_len:]
        with torch.no_grad():
            x = torch.tensor(window, dtype=torch.float32).unsqueeze(0)
            try:
                out["tcn"] = float(tcn_model(x).item())
            except Exception:
                pass

    return out


def _combine(preds: dict[str, float], horizon: int) -> float:
    ridge = _load_ridge(horizon)
    if ridge and all(k in preds for k in ridge["order"]):
        x = np.array([preds[k] for k in ridge["order"]], dtype=np.float64)
        return float(np.dot(x, ridge["coef"]) + ridge["intercept"])
    return float(np.mean(list(preds.values())))


def _predict_pct_change(item_code: str, df_item: pd.DataFrame, horizon: int) -> float | None:
    """해당 품목의 전체 이력으로 피처+스케일러를 다시 만들고, N일 후 변동률(%)을 예측한다."""
    prefix = _model_prefix(item_code)
    if prefix is None:
        return None

    lgbm = _load_lgbm(prefix, horizon)
    xgb_m = _load_xgb(prefix, horizon)
    if lgbm is None and xgb_m is None:
        return None

    cleaned = clean_for_features(df_item)
    feat_df, targets, feature_names = create_features(cleaned, [horizon])
    if feat_df.empty:
        return None

    X = feat_df.values.astype(np.float64)
    n_train = int(len(X) * TRAIN_SPLIT)
    if n_train < 30:
        return None

    scaler = StandardScaler()
    scaler.fit(X[:n_train])
    X_scaled = scaler.transform(X)
    X_last = X_scaled[-1:]

    preds: dict[str, float] = {}
    if lgbm is not None and lgbm.num_feature() == X_last.shape[1]:
        try:
            preds["lgbm"] = float(lgbm.predict(X_last)[0])
        except Exception:
            pass
    if xgb_m is not None and xgb_m.num_features() == X_last.shape[1]:
        try:
            import xgboost as xgb
            preds["xgb"] = float(xgb_m.predict(xgb.DMatrix(X_last))[0])
        except Exception:
            pass

    try:
        preds.update(_sequence_preds(prefix, horizon, X_scaled))
    except Exception:
        pass

    if not preds:
        return None
    return _combine(preds, horizon)


def predict(item_code: str, df_item: pd.DataFrame) -> dict | None:
    """df_item: 해당 품목의 전체 이력(가능한 한 길게, 최소 수개월 이상).
    반환: {"7d": price|None, "14d": price|None, "30d": price|None} 또는 None.
    """
    if not has_models(item_code):
        return None

    df_sorted = df_item.sort_values("date").reset_index(drop=True)
    if df_sorted["retail_price"].dropna().shape[0] < 60:
        return None

    current_price = float(df_sorted.iloc[-1]["retail_price"])
    if current_price <= 0:
        return None

    results = {}
    for horizon in HORIZONS:
        pct = _predict_pct_change(item_code, df_sorted, horizon)
        if pct is None:
            results[f"{horizon}d"] = None
            continue
        price = current_price * (1 + pct / 100)
        results[f"{horizon}d"] = round(price, 0) if price > 0 else None

    if all(v is None for v in results.values()):
        return None
    return results
