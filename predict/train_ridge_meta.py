"""Ridge 메타러너 학습: LightGBM/XGBoost/TCN/TiDE 4개 베이스 모델의 예측을
합치는 방법을 논문(동명대 배추도사무도사)의 Stacking 앙상블 방식대로 데이터에서
직접 배운다. 기존 predict/predictor.py는 이 4개를 단순 평균으로 합쳤는데,
이 스크립트가 학습한 Ridge 가중치를 saved_models/ridge_meta_{h}d.pkl로 저장하면
predictor.py가 자동으로 그걸 사용한다(없으면 단순 평균으로 폴백).

방법:
  각 품목에 대해 전체 이력의 앞 70%로 스케일러를 맞추고(predictor.py와 동일),
  나머지 30%(스케일러가 보지 않은 미래 구간)를 검증 구간으로 써서 4개 베이스
  모델의 예측과 실제 관측된 N일 후 변동률을 모은다. 여러 품목의 검증 구간을
  기간(7d/14d/30d)별로 풀링해 Ridge를 하나씩 학습한다 — 논문이 "품목이 아니라
  기간에 따라 가중치가 달라진다(horizon-adaptive)"고 설명하는 것과 일치시키기
  위해 품목별이 아니라 기간별로 하나씩만 학습한다.

  TCN/TiDE는 체크포인트가 46차원 피처로 학습된 개별 품목 모델만 대상으로 한다
  (그룹 폴백 모델인 group_gourd는 48차원으로 학습돼 있어 피처 차원이 안 맞고,
  이건 predictor.py에서도 이미 원래부터 스킵되던 부분이라 이 스크립트의 책임
  범위 밖이다).

실행: python predict/train_ridge_meta.py
"""
from __future__ import annotations

import pickle
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import torch
import yaml
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error
from sklearn.preprocessing import StandardScaler

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from predict import predictor as pred  # noqa: E402
from predict.features import clean_for_features, create_features  # noqa: E402

warnings.filterwarnings("ignore")

MERGED_PATH = BASE_DIR / "data" / "processed" / "merged.parquet"
ITEMS_PATH = BASE_DIR / "config" / "items.yaml"
MODEL_ORDER = ["lgbm", "xgb", "tcn", "tide"]
MIN_VAL_ROWS = 40


def _active_item_codes() -> list[str]:
    with open(ITEMS_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    codes = []
    for group in ("food_crops", "vegetables", "fruits"):
        for row in cfg.get(group, []):
            codes.append(str(row[1]))
    return codes


def _batched_forward(model, windows: np.ndarray, batch_size: int = 512) -> np.ndarray:
    outs = []
    with torch.no_grad():
        for i in range(0, len(windows), batch_size):
            chunk = torch.tensor(windows[i : i + batch_size], dtype=torch.float32)
            outs.append(model(chunk).numpy())
    return np.concatenate(outs)


def _collect_item_horizon(item_code: str, df_item: pd.DataFrame, horizon: int):
    """품목+기간 하나에 대해 (4-모델 예측, 실제 타겟) 검증 샘플을 만든다. 실패 시 None."""
    lgbm = pred._load_lgbm(item_code, horizon)
    xgb_m = pred._load_xgb(item_code, horizon)
    tide_model, tide_cfg = pred._load_tide(item_code, horizon)
    tcn_model, tcn_cfg = pred._load_tcn(item_code, horizon)
    if lgbm is None or xgb_m is None or tide_model is None or tcn_model is None:
        return None

    cleaned = clean_for_features(df_item)
    feat_df, targets, _ = create_features(cleaned, [horizon])
    if feat_df.empty:
        return None

    X = feat_df.values.astype(np.float64)
    y = targets[horizon].values.astype(np.float64)
    if X.shape[1] != tide_cfg["input_dim"] or X.shape[1] != tcn_cfg["input_dim"]:
        return None

    n_train = int(len(X) * pred.TRAIN_SPLIT)
    seq_len = tide_cfg["seq_len"]
    if n_train < max(30, seq_len) or len(X) - n_train < MIN_VAL_ROWS:
        return None

    scaler = StandardScaler()
    scaler.fit(X[:n_train])
    X_scaled = scaler.transform(X)

    val_idx = np.arange(n_train, len(X))
    X_val = X_scaled[val_idx]

    lgbm_pred = lgbm.predict(X_val)

    import xgboost as xgb
    xgb_pred = xgb_m.predict(xgb.DMatrix(X_val))

    windows = np.stack([X_scaled[i - seq_len + 1 : i + 1] for i in val_idx])
    tcn_pred = _batched_forward(tcn_model, windows)
    tide_pred = _batched_forward(tide_model, windows)

    y_val = y[val_idx]
    base_preds = np.column_stack([lgbm_pred, xgb_pred, tcn_pred, tide_pred])
    mask = np.isfinite(base_preds).all(axis=1) & np.isfinite(y_val)
    if mask.sum() < MIN_VAL_ROWS:
        return None
    return base_preds[mask], y_val[mask]


def main() -> None:
    df_all = pd.read_parquet(MERGED_PATH)
    df_all["item_code"] = df_all["item_code"].astype(str)
    df_all["date"] = pd.to_datetime(df_all["date"].astype(str), format="%Y%m%d")

    codes = _active_item_codes()

    for horizon in pred.HORIZONS:
        pooled_X, pooled_y = [], []
        used_items = []
        for code in codes:
            df_item = df_all[df_all["item_code"] == code].sort_values("date")
            if df_item.empty:
                continue
            result = _collect_item_horizon(code, df_item, horizon)
            if result is None:
                continue
            Xh, yh = result
            pooled_X.append(Xh)
            pooled_y.append(yh)
            used_items.append(code)

        if not pooled_X:
            print(f"[{horizon}d] 학습 가능한 품목 없음, 스킵")
            continue

        Xmeta = np.vstack(pooled_X)
        ymeta = np.concatenate(pooled_y)

        ridge = RidgeCV(alphas=np.logspace(-2, 6, 17))
        ridge.fit(Xmeta, ymeta)

        mean_pred = Xmeta.mean(axis=1)
        mae_ridge = mean_absolute_error(ymeta, ridge.predict(Xmeta))
        mae_mean = mean_absolute_error(ymeta, mean_pred)

        print(
            f"[{horizon}d] 품목 {len(used_items)}개, 샘플 {len(ymeta)}개 | "
            f"alpha={ridge.alpha_:.3g} | Ridge MAE={mae_ridge:.3f} vs 단순평균 MAE={mae_mean:.3f} | "
            f"coef(lgbm,xgb,tcn,tide)={np.round(ridge.coef_, 3).tolist()} intercept={ridge.intercept_:.3f}"
        )

        out_path = pred.MODELS_DIR / f"ridge_meta_{horizon}d.pkl"
        with open(out_path, "wb") as f:
            pickle.dump(
                {
                    "order": MODEL_ORDER,
                    "coef": ridge.coef_.tolist(),
                    "intercept": float(ridge.intercept_),
                    "alpha": float(ridge.alpha_),
                    "n_items": len(used_items),
                    "n_samples": int(len(ymeta)),
                },
                f,
            )
        print(f"  저장 -> {out_path}")


if __name__ == "__main__":
    main()
