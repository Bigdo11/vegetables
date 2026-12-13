"""로컬 실행 진입점: 최근 데이터 수집 -> merged.parquet 생성 -> 앙상블 예측 -> Firestore 저장.
실행: python predict/run_predict.py
"""
from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import yaml
from google.cloud import firestore

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from predict.firestore_writer import build_item_doc, upsert_items  # noqa: E402
from predict.predictor import predict  # noqa: E402

DATA_DIR = BASE_DIR / "data"
CONFIG_PATH = BASE_DIR / "config" / "config.yaml"
MERGED_PATH = BASE_DIR / "data" / "processed" / "merged.parquet"

def roll_config_dates(today: date | None = None) -> None:
    """config.yaml의 종료 날짜만 오늘로 갱신한다. 시작 날짜는 건드리지 않는다.

    predict.predictor는 품목별 전체 이력으로 매번 스케일러를 다시 맞추는 방식이라
    (saved_models 학습 시 스케일러가 저장되지 않아, 원본과 동일한 전체 이력 위에서
    재구성해야 한다), 수집/전처리 범위를 항상 넓게(설정된 과거 시작일 전체) 유지해야
    한다. kamis_daily_collector.py는 이미 수집된 날짜를 건너뛰므로, 매일 실행해도
    그날 새로 필요한 날짜만 수집한다."""
    today = today or date.today()

    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    cfg["kamis"]["end_day"] = today.isoformat()
    cfg["wholesale"]["end_day"] = today.isoformat()
    cfg["kosis"]["end_month"] = today.strftime("%Y%m")
    cfg["kosis"]["end_year"] = str(today.year)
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

    db = firestore.Client(project="veggie-price-predict")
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
