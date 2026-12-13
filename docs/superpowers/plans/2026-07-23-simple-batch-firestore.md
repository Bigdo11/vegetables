# 단순 배치 파이프라인 (수집 -> 예측 -> Firestore) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 기존에 학습된 모델(`saved_models/`)과 기존 데이터 수집 스크립트(`data/`)를 재사용해서, 로컬에서
스크립트 하나(`predict/run_predict.py`)로 최신 시세를 수집하고 7/14/30일 예측을 계산해 Firestore에
저장한다.

**Architecture:** 데이터 수집 스크립트(`data/*.py`)의 잘못된 `BASE_DIR` 경로 계산을 먼저 고치고,
백업에서 복원한 `predictor.py`/`firestore_writer.py`를 `predict/` 폴더에 배치한 뒤, 이 둘을 오케스트레이션하는
`run_predict.py`를 새로 작성한다. Cloud Run/Docker/GCS 동기화는 이번 범위에서 제외 — 전부 로컬 실행.

**Tech Stack:** Python 3.11, pandas, lightgbm, xgboost, torch, google-cloud-firestore, pyyaml, pytest

## Global Constraints

- 스펙 문서: `docs/superpowers/specs/2026-07-23-simple-batch-firestore-design.md`
- Cloud Run Job, Docker, GCS 동기화, Flutter 앱은 이번 계획의 범위 밖 (스펙의 "범위 밖" 섹션 참고)
- `config/config.yaml`에 실제 API 키가 평문으로 있음 — git에 커밋하지 않는다
- 예측에 필요한 모델 입력 피처는 `saved_models/`를 학습한 원본 `predictor.py`(백업에서 복원, 아래 Task 3)의
  `FEATURE_COLS`를 그대로 따른다 — 임의로 피처를 바꾸지 않는다

---

## Task 1: 데이터 수집 스크립트 BASE_DIR 경로 버그 수정

수집 스크립트들이 `src/data/파일.py`(2단계 깊이) 기준으로 상위 폴더 개수를 세도록 작성되어 있는데,
실제로는 `data/파일.py`(1단계 깊이)에 있어서 `BASE_DIR`이 저장소 루트의 한 단계 위 폴더로 잘못
계산된다. 이 버그가 있으면 `config/config.yaml`을 못 찾아 모든 수집 스크립트가 즉시 실패한다.

**Files:**
- Modify: `data/kamis_collector.py:14`
- Modify: `data/kamis_daily_collector.py:24`
- Modify: `data/weather_collector.py:19`
- Modify: `data/cpi_collector.py:18`
- Modify: `data/production_collector.py:18`
- Modify: `data/trade_collector.py:16`
- Modify: `data/preprocessor.py:14`
- Test: `tests/test_paths.py`

**Interfaces:**
- Produces: 각 모듈의 최상위 `BASE_DIR` 변수(문자열 6개 모듈 + `preprocessor.py`는 `pathlib.Path`)가
  저장소 루트(`c:\Projects\vegetables`)를 가리킴. 이후 모든 태스크가 이 변수에 의존.

- [ ] **Step 1: 실패하는 테스트 작성**

`tests/test_paths.py` 새로 작성:

```python
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

MODULES_WITH_STR_BASE_DIR = [
    "kamis_collector",
    "kamis_daily_collector",
    "cpi_collector",
    "production_collector",
    "trade_collector",
    "weather_collector",
]


def _import(module_name):
    import importlib
    import sys
    sys.path.insert(0, str(REPO_ROOT / "data"))
    try:
        return importlib.import_module(module_name)
    finally:
        sys.path.pop(0)


def test_str_base_dir_modules_resolve_to_repo_root():
    for name in MODULES_WITH_STR_BASE_DIR:
        module = _import(name)
        assert Path(module.BASE_DIR).resolve() == REPO_ROOT, (
            f"{name}.BASE_DIR resolved to {module.BASE_DIR}, expected {REPO_ROOT}"
        )


def test_preprocessor_base_dir_resolves_to_repo_root():
    module = _import("preprocessor")
    assert module.BASE_DIR.resolve() == REPO_ROOT
```

- [ ] **Step 2: 테스트 실행해서 실패 확인**

Run: `python -m pytest tests/test_paths.py -v`
Expected: 두 테스트 모두 FAIL (`BASE_DIR`이 `C:\Projects`를 가리켜서 assert 실패)

- [ ] **Step 3: 각 파일의 `BASE_DIR` 계산에서 상위 폴더 한 단계 제거**

`data/kamis_collector.py:14`, `data/kamis_daily_collector.py:24`, `data/weather_collector.py:19`,
`data/cpi_collector.py:18`, `data/production_collector.py:18`, `data/trade_collector.py:16` 각각에서:

```python
# 변경 전
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
```
```python
# 변경 후
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
```

(각 파일에서 들여쓰기/변수명 정렬은 원본 그대로 유지하고 `dirname` 호출 개수만 3개 -> 2개로 줄인다)

`data/preprocessor.py:14`:

```python
# 변경 전
BASE_DIR = Path(__file__).resolve().parents[2]
```
```python
# 변경 후
BASE_DIR = Path(__file__).resolve().parents[1]
```

- [ ] **Step 4: 테스트 실행해서 통과 확인**

Run: `python -m pytest tests/test_paths.py -v`
Expected: PASS (2 passed)

- [ ] **Step 5: 커밋**

```bash
git add data/kamis_collector.py data/kamis_daily_collector.py data/weather_collector.py data/cpi_collector.py data/production_collector.py data/trade_collector.py data/preprocessor.py tests/test_paths.py
git commit -m "fix: correct BASE_DIR path depth for data/ scripts (one level, not two)"
```

---

## Task 2: 설정 파일 정리 (item_groups.yaml 복원 + 비밀키 커밋 방지)

`config/item_groups.yaml`(그룹 모델 폴백 매핑)이 사라진 상태라 `predictor.py`가 그룹 대체 로직을
전혀 못 쓴다. 또한 `config/config.yaml`에 평문 API 키가 있는데 `.gitignore`가 없어 다음 커밋에
그대로 올라갈 위험이 있다.

**Files:**
- Create: `config/item_groups.yaml`
- Create: `config/config.yaml.example`
- Create: `.gitignore`

**Interfaces:**
- Produces: `config/item_groups.yaml` — `predictor.py`(Task 3)가 `_load_groups()`에서 읽는 파일
- Produces: `.gitignore`가 `config/config.yaml`, `data/raw/`, `data/processed/`, `saved_models/`,
  `__pycache__/`, `.pytest_cache/`를 제외

- [ ] **Step 1: `config/item_groups.yaml` 작성**

```yaml
#
# saved_models 에는 개별 모델이 없는 일부 품목을 위해 group_gourd(박과),
# group_leafy(엽채/근채) 폴백 모델이 존재한다.
#   - group_gourd: 박과 채소 중 개별 모델이 없는 수박/참외/멜론
#     (오이=221, 호박=222 는 이미 개별 모델이 있어서 제외)
#   - group_leafy: 엽채/근채 중 개별 모델이 없는 무/대파
#     (배추=211, 양배추=213, 상추=225, 시금치=226 은 이미 개별 모델이 있어서 제외)
#
# 마늘(232), 생강(233), 감귤(415)은 어느 그룹에도 속하지 않아 개별/그룹
# 모델이 모두 없다 — predictions 필드가 null로 저장되는 게 정상이다.
group_gourd:
  - "418"  # 수박
  - "419"  # 참외
  - "420"  # 메론
group_leafy:
  - "212"  # 무
  - "215"  # 대파
```

- [ ] **Step 2: `config/config.yaml.example` 작성 (플레이스홀더, 실제 키는 config.yaml에만)**

```yaml
kamis:
  cert_key: "YOUR_KAMIS_CERT_KEY"
  cert_id: "YOUR_KAMIS_CERT_ID"
  base_url: "https://www.kamis.or.kr/service/price/xml.do"
  start_day: "2026-01-01"
  end_day: "2026-01-01"

kosis:
  api_key: "YOUR_KOSIS_API_KEY"
  base_url: "https://kosis.kr/openapi/Param/statisticsParameterData.do"
  start_month: "202601"
  end_month: "202601"
  start_year: "2026"
  end_year: "2026"
  trade:
    org_id: "749"
    tbl_id: "DT_749001_H000002"

wholesale:
  api_key: "YOUR_WHOLESALE_API_KEY"
  start_day: "2026-01-01"
  end_day: "2026-01-01"

weather:
  api_key: "YOUR_WEATHER_API_KEY"
  base_url: "http://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList"

preprocess:
  start_date: "2026-01-01"
  end_date: "2026-01-01"

paths:
  raw_kamis: "data/raw/kamis"
  raw_wholesale: "data/raw/wholesale"
  raw_weather: "data/raw/weather"
  raw_cpi: "data/raw/cpi"
  raw_production: "data/raw/production"
  raw_trade: "data/raw/trade"
  processed: "data/processed"
  features: "data/features"
```

- [ ] **Step 3: `.gitignore` 작성**

```
config/config.yaml
data/raw/
data/processed/
data/features/
saved_models/
__pycache__/
*.pyc
.pytest_cache/
```

- [ ] **Step 4: `config/config.yaml`이 이미 git에 추적되고 있지 않은지 확인**

Run: `git status --short config/config.yaml`
Expected: 아무 출력 없음 (아직 한 번도 커밋된 적 없으므로 untracked 상태였을 것 — `.gitignore` 추가 후에도
`git status`에 나타나면 안 됨)

- [ ] **Step 5: 커밋**

```bash
git add config/item_groups.yaml config/config.yaml.example .gitignore
git commit -m "chore: restore group fallback mapping, add .gitignore for secrets"
```

---

## Task 3: 예측 로직 + Firestore 쓰기 로직 복원

이전 세션에서 삭제되기 전 백업해둔 git 번들(`vegetables-old-history.bundle`)에 원본 `predictor.py`
(7종 모델 앙상블 + 그룹 폴백)와 `firestore_writer.py`(Firestore 문서 스키마 upsert)가 그대로 있다.
`predict/` 폴더로 옮기면서 모델 경로만 `saved_models/`로 고친다.

**Files:**
- Create: `predict/__init__.py` (빈 파일)
- Create: `predict/predictor.py`
- Create: `predict/firestore_writer.py`
- Create: `requirements.txt`
- Test: `tests/test_predictor.py`
- Test: `tests/test_firestore_writer.py`

**Interfaces:**
- Consumes: `config/item_groups.yaml` (Task 2), `saved_models/*.pt` / `*.txt` (기존 파일)
- Produces: `predict.predictor.predict(item_code: str, df_item: pd.DataFrame) -> dict | None`
  (반환값: `{"7d": float|None, "14d": float|None, "30d": float|None}` 또는 `None`)
- Produces: `predict.predictor.has_models(item_code: str) -> bool`
- Produces: `predict.firestore_writer.build_item_doc(item_code: str, item_name: str, df_item: pd.DataFrame, predictions: dict | None) -> dict`
- Produces: `predict.firestore_writer.upsert_items(db, docs: dict[str, dict]) -> None`
- 이 네 함수/속성이 Task 5(`run_predict.py`)가 의존하는 전체 인터페이스다.

- [ ] **Step 1: 빈 패키지 파일 생성**

`predict/__init__.py`: 빈 파일

- [ ] **Step 2: 실패하는 테스트 작성 — `tests/test_predictor.py`**

```python
import numpy as np
import pandas as pd
import lightgbm as lgb

from predict import predictor


def _make_history_df(n=120, seed=0):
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
    feat_df = predictor.make_features(df)
    feat_df["target"] = feat_df[predictor.TARGET_COL].shift(-horizon)
    feat_df = feat_df.dropna(subset=predictor.FEATURE_COLS + ["target"])
    model = lgb.train(
        {"objective": "regression", "verbosity": -1},
        lgb.Dataset(feat_df[predictor.FEATURE_COLS], label=feat_df["target"]),
        num_boost_round=5,
    )
    path = tmp_path / f"{item_prefix}_lightgbm_{horizon}d.txt"
    model.save_model(str(path))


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
    assert predictor.has_models("419") is False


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
```

- [ ] **Step 3: 실패하는 테스트 작성 — `tests/test_firestore_writer.py`**

```python
from unittest.mock import MagicMock

import pandas as pd

from predict import firestore_writer


def _df():
    dates = pd.date_range("2026-06-01", periods=100, freq="D")
    prices = [1000 + i for i in range(100)]
    return pd.DataFrame({"date": dates, "retail_price": prices})


def test_build_item_doc_shape():
    doc = firestore_writer.build_item_doc(
        "211", "배추", _df(),
        predictions={"7d": {"price": 1200.0, "change_pct": 1.5}},
    )
    assert doc["item_name"] == "배추"
    assert doc["category"] == "채소류"
    assert doc["unit"] == "1kg"
    assert doc["price_krw"] == 1099
    assert doc["change_pct"] != 0.0
    assert len(doc["history"]) <= 90
    assert doc["predictions"]["7d"]["price"] == 1200.0


def test_build_item_doc_handles_null_predictions():
    doc = firestore_writer.build_item_doc("232", "마늘", _df(), predictions=None)
    assert doc["predictions"] is None


def test_upsert_items_writes_batch_set_per_item():
    fake_batch = MagicMock()
    fake_doc_ref = MagicMock()
    fake_collection = MagicMock()
    fake_collection.document.return_value = fake_doc_ref
    fake_db = MagicMock()
    fake_db.batch.return_value = fake_batch
    fake_db.collection.return_value = fake_collection

    docs = {"211": {"item_name": "배추"}}
    firestore_writer.upsert_items(fake_db, docs)

    fake_collection.document.assert_called_once_with("211")
    fake_batch.set.assert_called_once_with(fake_doc_ref, {"item_name": "배추"})
    fake_batch.commit.assert_called_once()
```

- [ ] **Step 4: 테스트 실행해서 실패 확인 (모듈이 아직 없음)**

Run: `python -m pytest tests/test_predictor.py tests/test_firestore_writer.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'predict.predictor'` (또는 `firestore_writer`)

- [ ] **Step 5: `predict/predictor.py` 작성**

```python
"""ML 추론: LightGBM + XGBoost + PyTorch(LSTM/GRU/TCN/Transformer/TiDE) 앙상블.
개별 품목 모델이 없으면 config/item_groups.yaml에 정의된 그룹 모델로 대체한다.
"""
from __future__ import annotations

import os
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

warnings.filterwarnings("ignore")

BASE_DIR = Path(__file__).resolve().parent.parent
MODELS_DIR = Path(os.environ.get("MODELS_DIR", str(BASE_DIR / "saved_models")))
GROUPS_PATH = BASE_DIR / "config" / "item_groups.yaml"

TARGET_COL = "retail_price"
SEQ_LEN = 30

FEATURE_COLS = [
    "wholesale_price",
    "avg_temp", "max_temp", "min_temp",
    "precipitation", "sunshine_hrs", "temp_range",
    "cpi_general", "cpi_agri", "production_ton",
    "month", "day", "dayofweek", "weekofyear", "quarter",
    f"{TARGET_COL}_lag_1", f"{TARGET_COL}_lag_7",
    f"{TARGET_COL}_lag_14", f"{TARGET_COL}_lag_28",
    "wholesale_price_lag_1", "wholesale_price_lag_7",
    f"{TARGET_COL}_roll_mean_7", f"{TARGET_COL}_roll_std_7",
    f"{TARGET_COL}_roll_mean_28",
]

BASE_INPUT_COLS = [
    TARGET_COL, "wholesale_price",
    "avg_temp", "max_temp", "min_temp",
    "precipitation", "sunshine_hrs",
    "cpi_general", "cpi_agri", "production_ton",
]

_lgbm_cache: dict = {}
_xgb_cache: dict = {}
_pt_cache: dict = {}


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


def make_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    out["month"] = out["date"].dt.month
    out["day"] = out["date"].dt.day
    out["dayofweek"] = out["date"].dt.dayofweek
    out["weekofyear"] = out["date"].dt.isocalendar().week.astype(int)
    out["quarter"] = out["date"].dt.quarter
    out["temp_range"] = out["max_temp"] - out["min_temp"]
    for lag in [1, 7, 14, 28]:
        out[f"{TARGET_COL}_lag_{lag}"] = out[TARGET_COL].shift(lag)
    for lag in [1, 7]:
        out[f"wholesale_price_lag_{lag}"] = out["wholesale_price"].shift(lag)
    out[f"{TARGET_COL}_roll_mean_7"] = out[TARGET_COL].shift(1).rolling(7).mean()
    out[f"{TARGET_COL}_roll_std_7"] = out[TARGET_COL].shift(1).rolling(7).std()
    out[f"{TARGET_COL}_roll_mean_28"] = out[TARGET_COL].shift(1).rolling(28).mean()
    return out


def prepare_inference_data(df: pd.DataFrame) -> pd.DataFrame:
    out = df.sort_values("date").reset_index(drop=True).copy()
    if "precipitation" in out:
        out["precipitation"] = out["precipitation"].fillna(0)
    for col in BASE_INPUT_COLS:
        if col in out.columns and col != TARGET_COL:
            out[col] = out[col].ffill().bfill()
    return out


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


def _load_pt(prefix: str, arch: str, horizon: int):
    key = f"{prefix}_{arch}_{horizon}d"
    if key not in _pt_cache:
        path = MODELS_DIR / f"{prefix}_{arch}_{horizon}d.pt"
        if not path.exists():
            _pt_cache[key] = None
        else:
            try:
                import torch
                ckpt = torch.load(str(path), map_location="cpu", weights_only=False)
                if isinstance(ckpt, dict):
                    ckpt["_arch"] = arch
                _pt_cache[key] = ckpt
            except Exception:
                _pt_cache[key] = None
    return _pt_cache[key]


def _build_lstm(config: dict):
    import torch.nn as nn
    class LSTM(nn.Module):
        def __init__(self, input_dim, hidden_dim, num_layers, dropout):
            super().__init__()
            self.lstm = nn.LSTM(input_dim, hidden_dim, num_layers,
                                 batch_first=True, dropout=dropout if num_layers > 1 else 0.0)
            self.fc = nn.Linear(hidden_dim, 1)
        def forward(self, x):
            out, _ = self.lstm(x)
            return self.fc(out[:, -1, :]).squeeze(-1)
    arch = config["arch"]
    return LSTM(config["input_dim"], arch["hidden_dim"], arch["num_layers"], arch["dropout"])


def _build_gru(config: dict):
    import torch.nn as nn
    class GRU(nn.Module):
        def __init__(self, input_dim, hidden_dim, num_layers, dropout):
            super().__init__()
            self.gru = nn.GRU(input_dim, hidden_dim, num_layers,
                               batch_first=True, dropout=dropout if num_layers > 1 else 0.0)
            self.fc = nn.Linear(hidden_dim, 1)
        def forward(self, x):
            out, _ = self.gru(x)
            return self.fc(out[:, -1, :]).squeeze(-1)
    arch = config["arch"]
    return GRU(config["input_dim"], arch["hidden_dim"], arch["num_layers"], arch["dropout"])


def _build_tcn(config: dict):
    import torch.nn as nn
    class TemporalBlock(nn.Module):
        def __init__(self, in_ch, out_ch, kernel_size, dilation, dropout):
            super().__init__()
            pad = (kernel_size - 1) * dilation
            self.conv1 = nn.utils.weight_norm(
                nn.Conv1d(in_ch, out_ch, kernel_size, dilation=dilation, padding=pad))
            self.conv2 = nn.utils.weight_norm(
                nn.Conv1d(out_ch, out_ch, kernel_size, dilation=dilation, padding=pad))
            self.relu = nn.ReLU()
            self.dropout = nn.Dropout(dropout)
            self.downsample = nn.Conv1d(in_ch, out_ch, 1) if in_ch != out_ch else None
        def forward(self, x):
            y = self.dropout(self.relu(self.conv1(x)[:, :, :x.size(2)]))
            y = self.dropout(self.relu(self.conv2(y)[:, :, :x.size(2)]))
            res = x if self.downsample is None else self.downsample(x)
            return self.relu(y + res)

    class TCN(nn.Module):
        def __init__(self, input_dim, num_channels, kernel_size, dropout):
            super().__init__()
            layers = []
            for i, out_ch in enumerate(num_channels):
                in_ch = input_dim if i == 0 else num_channels[i - 1]
                layers.append(TemporalBlock(in_ch, out_ch, kernel_size, 2**i, dropout))
            self.network = nn.Sequential(*layers)
            self.fc = nn.Linear(num_channels[-1], 1)
        def forward(self, x):
            y = self.network(x.permute(0, 2, 1))
            return self.fc(y[:, :, -1]).squeeze(-1)
    arch = config["arch"]
    return TCN(config["input_dim"], arch["num_channels"], arch["kernel_size"], arch["dropout"])


def _build_transformer(config: dict):
    import torch.nn as nn
    class TransformerModel(nn.Module):
        def __init__(self, input_dim, d_model, nhead, num_layers, dropout):
            super().__init__()
            self.input_proj = nn.Linear(input_dim, d_model)
            enc_layer = nn.TransformerEncoderLayer(
                d_model=d_model, nhead=nhead, dim_feedforward=d_model * 4,
                dropout=dropout, batch_first=True)
            self.transformer = nn.TransformerEncoder(enc_layer, num_layers=num_layers)
            self.fc = nn.Linear(d_model, 1)
        def forward(self, x):
            y = self.transformer(self.input_proj(x))
            return self.fc(y[:, -1, :]).squeeze(-1)
    arch = config["arch"]
    return TransformerModel(config["input_dim"], arch["d_model"], arch["nhead"],
                             arch["num_layers"], arch["dropout"])


def _build_tide(config: dict):
    import torch.nn as nn
    class TiDEModel(nn.Module):
        def __init__(self, input_dim, seq_len, hidden_dim, encoder_layers, decoder_layers, dropout):
            super().__init__()
            flat_dim = seq_len * input_dim
            enc = [nn.Linear(flat_dim, hidden_dim), nn.ReLU(), nn.Dropout(dropout)]
            for _ in range(max(0, encoder_layers - 1)):
                enc += [nn.Linear(hidden_dim, hidden_dim), nn.ReLU(), nn.Dropout(dropout)]
            self.encoder = nn.Sequential(*enc)
            dec = []
            for _ in range(decoder_layers):
                dec += [nn.Linear(hidden_dim, hidden_dim), nn.ReLU(), nn.Dropout(dropout)]
            self.decoder = nn.Sequential(*dec)
            self.out_proj = nn.Linear(hidden_dim, 1)
            self.residual = nn.Linear(flat_dim, 1)
        def forward(self, x):
            flat = x.reshape(x.size(0), -1)
            return (self.out_proj(self.decoder(self.encoder(flat))).squeeze(-1)
                    + self.residual(flat).squeeze(-1))
    arch = config["arch"]
    return TiDEModel(config["input_dim"], config.get("seq_len", SEQ_LEN),
                      arch["hidden_dim"], arch["encoder_layers"], arch["decoder_layers"], arch["dropout"])


_BUILDERS = {
    "lstm": _build_lstm,
    "gru": _build_gru,
    "tcn": _build_tcn,
    "transformer": _build_transformer,
    "tide": _build_tide,
}


def _pt_infer(ckpt: dict, X_seq: np.ndarray) -> float | None:
    try:
        import torch
        config = ckpt["config"]
        arch = ckpt.get("_arch")
        sd_keys = list(ckpt["state_dict"].keys())
        if arch is None:
            for a in _BUILDERS:
                if any(a in k for k in sd_keys):
                    arch = a
                    break
        if arch is None:
            return None

        model = _BUILDERS[arch](config)
        model.load_state_dict(ckpt["state_dict"])
        model.eval()

        scaler_X = ckpt.get("scaler_X")
        scaler_y = ckpt.get("scaler_y")
        if scaler_X is None or scaler_y is None:
            return None

        X_scaled = scaler_X.transform(X_seq)
        inp = torch.tensor(X_scaled, dtype=torch.float32).unsqueeze(0)
        with torch.no_grad():
            pred_scaled = model(inp).item()
        return float(scaler_y.inverse_transform([[pred_scaled]])[0][0])
    except Exception:
        return None


def predict(item_code: str, df_item: pd.DataFrame) -> dict | None:
    """{"7d": price|None, "14d": price|None, "30d": price|None} 또는 None."""
    prefix = _model_prefix(item_code)
    if prefix is None:
        return None

    df_sorted = prepare_inference_data(df_item)
    if df_sorted[TARGET_COL].dropna().shape[0] < 7:
        return None

    feat_df = make_features(df_sorted)
    feat_df = feat_df.dropna(subset=FEATURE_COLS).reset_index(drop=True)
    if feat_df.empty:
        return None

    last_row = feat_df.iloc[[-1]]
    X_flat = last_row[FEATURE_COLS].values
    X_seq = feat_df[FEATURE_COLS].values[-SEQ_LEN:]

    results = {}
    for horizon in [7, 14, 30]:
        key = f"{horizon}d"
        preds = []

        lgbm = _load_lgbm(prefix, horizon)
        if lgbm is not None:
            try:
                preds.append(float(lgbm.predict(X_flat)[0]))
            except Exception:
                pass

        xgb_m = _load_xgb(prefix, horizon)
        if xgb_m is not None:
            try:
                import xgboost as xgb
                preds.append(float(xgb_m.predict(xgb.DMatrix(X_flat))[0]))
            except Exception:
                pass

        if len(feat_df) >= SEQ_LEN:
            for arch in ["lstm", "gru", "tcn", "transformer", "tide"]:
                ckpt = _load_pt(prefix, arch, horizon)
                if ckpt is not None:
                    val = _pt_infer(ckpt, X_seq)
                    if val is not None and val > 0:
                        preds.append(val)

        results[key] = round(float(np.mean(preds)), 0) if preds else None

    if all(v is None for v in results.values()):
        return None
    return results
```

- [ ] **Step 6: `predict/firestore_writer.py` 작성**

```python
"""품목별 Firestore 문서 스키마 생성 및 upsert.
스키마: items/{item_code} = {item_name, category, unit, price_krw, change_pct,
updated_at, history[], predictions|null}
"""
from __future__ import annotations

from datetime import timedelta
from typing import Optional

import pandas as pd

CATEGORY_MAP = {
    "111": "식량작물", "112": "식량작물", "141": "식량작물", "142": "식량작물",
    "151": "식량작물", "152": "식량작물",
    "211": "채소류", "212": "채소류", "213": "채소류", "214": "채소류", "215": "채소류",
    "221": "채소류", "222": "채소류", "223": "채소류", "224": "채소류", "225": "채소류",
    "226": "채소류", "231": "채소류", "232": "채소류", "233": "채소류",
    "411": "과일류", "412": "과일류", "413": "과일류", "414": "과일류", "415": "과일류",
    "416": "과일류", "418": "과일류", "419": "과일류", "420": "과일류",
}
UNIT_MAP = {"231": "600g"}
DEFAULT_UNIT = "1kg"
HISTORY_DAYS = 90


def build_item_doc(item_code: str, item_name: str, df_item: pd.DataFrame,
                    predictions: Optional[dict]) -> dict:
    """df_item: 특정 item_code의 행들. date, retail_price 컬럼 필요, 정렬은 함수 내부에서 처리."""
    df_item = df_item.sort_values("date")
    last = df_item.iloc[-1]
    price_now = float(last["retail_price"])

    week_ago_cutoff = last["date"] - timedelta(days=7)
    week_ago_rows = df_item[df_item["date"] <= week_ago_cutoff]
    if not week_ago_rows.empty and week_ago_rows.iloc[-1]["retail_price"] > 0:
        price_then = float(week_ago_rows.iloc[-1]["retail_price"])
        change_pct = round((price_now - price_then) / price_then * 100, 1)
    else:
        change_pct = 0.0

    history_cutoff = last["date"] - timedelta(days=HISTORY_DAYS)
    history_rows = df_item[df_item["date"] > history_cutoff]
    history = [
        {"date": row["date"].strftime("%Y-%m-%d"), "price": round(float(row["retail_price"]), 0)}
        for _, row in history_rows.iterrows()
        if pd.notna(row["retail_price"])
    ]

    return {
        "item_name": item_name,
        "category": CATEGORY_MAP.get(item_code, "기타"),
        "unit": UNIT_MAP.get(item_code, DEFAULT_UNIT),
        "price_krw": round(price_now, 0),
        "change_pct": change_pct,
        "updated_at": last["date"].strftime("%Y-%m-%d"),
        "history": history,
        "predictions": predictions,
    }


def upsert_items(db, docs: dict[str, dict]) -> None:
    """docs: {item_code: doc_dict}. db는 google.cloud.firestore.Client."""
    batch = db.batch()
    collection = db.collection("items")
    for item_code, doc in docs.items():
        batch.set(collection.document(item_code), doc)
    batch.commit()
```

- [ ] **Step 7: `requirements.txt` 작성 (저장소 루트)**

```
pandas==3.0.0
numpy
pyarrow
pyyaml
scikit-learn
lightgbm==4.6.0
xgboost==3.2.0
torch
google-cloud-firestore
pytest
```

- [ ] **Step 8: 테스트 실행해서 통과 확인**

Run: `python -m pytest tests/test_predictor.py tests/test_firestore_writer.py -v`
Expected: 9 passed

- [ ] **Step 9: 커밋**

```bash
git add predict/__init__.py predict/predictor.py predict/firestore_writer.py requirements.txt tests/test_predictor.py tests/test_firestore_writer.py
git commit -m "feat: restore ensemble predictor and Firestore writer under predict/"
```

---

## Task 4: Firebase 프로젝트 생성 + Firestore 활성화

로컬 스크립트가 쓸 Firestore 데이터베이스가 아직 없다. 새 Firebase 프로젝트를 만들고 Firestore를
네이티브 모드로 활성화한 뒤, 로컬 실행용 인증(Application Default Credentials)을 설정한다.

**Files:**
- 없음 (외부 설정 작업만)

**Interfaces:**
- Produces: Firestore 프로젝트 ID (환경변수 `GOOGLE_CLOUD_PROJECT`로 노출) — Task 5의
  `run_predict.py`가 `firestore.Client()` 생성 시 사용

- [ ] **Step 1: Firebase 프로젝트 생성**

`mcp__plugin_firebase_firebase__firebase_create_project` 도구 호출:
- `project_id`: `veggie-price-predict` (이미 사용 중이면 `veggie-price-predict-2` 등으로 재시도)
- `display_name`: `농산물 가격 예측`

- [ ] **Step 2: Firestore Native 모드 데이터베이스 생성**

Run: `gcloud firestore databases create --project=veggie-price-predict --location=asia-northeast3 --type=firestore-native`
Expected: `Success` 메시지, 데이터베이스 `(default)` 생성됨

(만약 `gcloud` CLI가 없거나 프로젝트에 결제 계정이 연결되어 있지 않아 실패하면, Firebase 콘솔에서
수동으로 Firestore Native 모드를 활성화하도록 사용자에게 안내한다.)

- [ ] **Step 3: 로컬 인증 설정**

Run: `gcloud auth application-default login`
Expected: 브라우저 로그인 완료 후 `Credentials saved to file: [...]application_default_credentials.json`

- [ ] **Step 4: 프로젝트 ID를 환경변수로 저장 확인**

Run (PowerShell): `$env:GOOGLE_CLOUD_PROJECT = "veggie-price-predict"`
Expected: 이후 같은 셸 세션에서 `python -c "import os; print(os.environ['GOOGLE_CLOUD_PROJECT'])"` 실행 시
`veggie-price-predict` 출력

(커밋 없음 — 외부 클라우드 설정 작업)

---

## Task 5: 오케스트레이션 스크립트 (`run_predict.py`) + 수동 1회 실행

`config.yaml`의 날짜 범위가 2025-12-31로 고정되어 있어 그대로 두면 최신 데이터를 못 가져온다. 예측에는
전체 이력(2012~)이 아니라 최근 구간(피처의 최대 lookback인 28일 + 여유분)만 있으면 충분하므로,
실행 시마다 `config.yaml`의 날짜 범위를 `[오늘 - 150일, 오늘]`로 갱신한 뒤 수집 스크립트를 돌린다.

**Files:**
- Create: `predict/run_predict.py`
- Test: `tests/test_run_predict.py`

**Interfaces:**
- Consumes: `predict.predictor.predict`, `predict.firestore_writer.build_item_doc`,
  `predict.firestore_writer.upsert_items` (Task 3)
- Consumes: `data/kamis_daily_collector.py`, `data/weather_collector.py`, `data/cpi_collector.py`,
  `data/production_collector.py`, `data/trade_collector.py`, `data/preprocessor.py` (Task 1)
- Produces: `predict.run_predict.roll_config_dates(today: date | None = None) -> None`
  (Task 실행 파일 자체 — 다른 태스크가 이 함수를 소비하지 않음, 이번 태스크의 테스트 대상)

- [ ] **Step 1: 실패하는 테스트 작성 — `tests/test_run_predict.py`**

```python
from datetime import date

import yaml

from predict import run_predict


def test_roll_config_dates_updates_window(tmp_path, monkeypatch):
    cfg = {
        "kamis": {"start_day": "2025-01-01", "end_day": "2025-12-31"},
        "wholesale": {"start_day": "2025-01-01", "end_day": "2025-12-31"},
        "kosis": {"start_month": "202501", "end_month": "202512",
                  "start_year": "2025", "end_year": "2025"},
        "preprocess": {"start_date": "2025-01-01", "end_date": "2025-12-31"},
        "paths": {"raw_kamis": "data/raw/kamis"},
    }
    config_path = tmp_path / "config.yaml"
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f)

    monkeypatch.setattr(run_predict, "CONFIG_PATH", config_path)
    run_predict.roll_config_dates(today=date(2026, 7, 23))

    with open(config_path, encoding="utf-8") as f:
        updated = yaml.safe_load(f)

    assert updated["kamis"]["end_day"] == "2026-07-23"
    assert updated["kamis"]["start_day"] == "2026-02-23"  # 150일 전
    assert updated["preprocess"]["end_date"] == "2026-07-23"
    assert updated["kosis"]["end_month"] == "202607"
    assert updated["kosis"]["end_year"] == "2026"
```

- [ ] **Step 2: 테스트 실행해서 실패 확인**

Run: `python -m pytest tests/test_run_predict.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'predict.run_predict'`

- [ ] **Step 3: `predict/run_predict.py` 작성**

```python
"""로컬 실행 진입점: 최근 데이터 수집 -> merged.parquet 생성 -> 앙상블 예측 -> Firestore 저장.
실행: python predict/run_predict.py
"""
from __future__ import annotations

import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import yaml
from google.cloud import firestore

from predict.firestore_writer import build_item_doc, upsert_items
from predict.predictor import predict

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = BASE_DIR / "config" / "config.yaml"
MERGED_PATH = BASE_DIR / "data" / "processed" / "merged.parquet"

WINDOW_DAYS = 150  # 예측 피처 lookback(최대 28일) + 여유분


def roll_config_dates(today: date | None = None) -> None:
    """config.yaml의 날짜 범위를 [today - WINDOW_DAYS, today]로 갱신한다.
    수집 스크립트들은 config.yaml을 직접 읽으므로 실행 전에 파일을 갱신해야 한다."""
    today = today or date.today()
    start = today - timedelta(days=WINDOW_DAYS)

    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    cfg["kamis"]["start_day"] = start.isoformat()
    cfg["kamis"]["end_day"] = today.isoformat()
    cfg["wholesale"]["start_day"] = start.isoformat()
    cfg["wholesale"]["end_day"] = today.isoformat()
    cfg["kosis"]["end_month"] = today.strftime("%Y%m")
    cfg["kosis"]["end_year"] = str(today.year)
    cfg["preprocess"]["start_date"] = start.isoformat()
    cfg["preprocess"]["end_date"] = today.isoformat()

    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f, allow_unicode=True, sort_keys=False)


def _run(script: str) -> None:
    cmd = [sys.executable, str(DATA_DIR / script)]
    subprocess.run(cmd, check=True, cwd=str(BASE_DIR))


def collect_recent_data() -> None:
    _run("kamis_daily_collector.py")
    _run("weather_collector.py")
    _run("cpi_collector.py")
    _run("production_collector.py")
    _run("trade_collector.py")
    _run("preprocessor.py")


def load_merged() -> pd.DataFrame:
    df = pd.read_parquet(MERGED_PATH)
    df["item_code"] = df["item_code"].astype(str)
    df["date"] = pd.to_datetime(df["date"].astype(str), format="%Y%m%d")
    return df


def run_predictions_and_write(df: pd.DataFrame) -> dict:
    docs = {}
    for item_code, df_item in df.groupby("item_code"):
        df_item = df_item.sort_values("date")
        if df_item["retail_price"].dropna().empty:
            continue

        item_name = str(df_item.iloc[-1]["item_name"])
        raw_preds = predict(item_code, df_item.copy())

        predictions = None
        if raw_preds:
            current_price = float(df_item.iloc[-1]["retail_price"])
            predictions = {}
            for horizon_key, price in raw_preds.items():
                if price is None or price <= 0:
                    continue
                change = round((price - current_price) / current_price * 100, 1)
                predictions[horizon_key] = {"price": price, "change_pct": change}
            if not predictions:
                predictions = None

        docs[item_code] = build_item_doc(item_code, item_name, df_item, predictions)

    db = firestore.Client()
    upsert_items(db, docs)
    print(f"Firestore에 {len(docs)}개 품목 저장 완료")
    return docs


def main() -> None:
    roll_config_dates()
    collect_recent_data()
    df = load_merged()
    run_predictions_and_write(df)


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: 테스트 실행해서 통과 확인**

Run: `python -m pytest tests/test_run_predict.py -v`
Expected: PASS (1 passed)

- [ ] **Step 5: 커밋**

```bash
git add predict/run_predict.py tests/test_run_predict.py
git commit -m "feat: add local orchestration script (collect -> preprocess -> predict -> Firestore)"
```

- [ ] **Step 6: 전체 테스트 스위트 실행**

Run: `python -m pytest tests/ -v`
Expected: 모든 테스트 PASS (Task 1/3/5에서 작성한 테스트 전부)

- [ ] **Step 7: 수동 1회 전체 실행 (실제 API 호출 + 실제 Firestore 쓰기)**

Run (PowerShell, Task 4에서 설정한 `GOOGLE_CLOUD_PROJECT` 환경변수가 같은 세션에 있어야 함):
`python predict/run_predict.py`

Expected: 콘솔에 각 수집 스크립트 진행 로그가 출력된 뒤 마지막에
`Firestore에 N개 품목 저장 완료` 출력 (N은 약 26~29)

- [ ] **Step 8: Firestore 콘솔에서 결과 육안 확인**

Firebase 콘솔 (`https://console.firebase.google.com/project/veggie-price-predict/firestore`) 에서
`items` 컬렉션에 품목 문서가 생성되었는지, `price_krw`가 실제 시세와 비슷한 범위인지,
`predictions.7d/14d/30d`가 채워진 품목과 `null`인 품목(마늘/생강/감귤)이 스펙대로 나뉘는지 확인.

---

## 이번 계획 범위 밖

- Cloud Run Job, Docker, Cloud Scheduler를 통한 매일 자동 실행
- GCS를 통한 data/saved_models 동기화
- Flutter 앱 (별도 스펙/계획으로 진행)
- API 키 Secret Manager 이전
