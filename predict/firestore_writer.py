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
    "211": "채소류", "212": "채소류", "213": "채소류", "214": "채소류",
    "223": "채소류", "224": "채소류", "225": "채소류", "226": "채소류",
    "231": "채소류", "241": "채소류", "245": "채소류", "246": "채소류",
    "247": "채소류", "258": "채소류",
    "411": "과일류", "412": "과일류", "413": "과일류", "414": "과일류", "415": "과일류",
    "416": "과일류", "418": "과일류", "419": "과일류", "420": "과일류",
}
UNIT_MAP = {"241": "600g"}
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
