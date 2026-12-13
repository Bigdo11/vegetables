import pandas as pd
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "data"))
import preprocessor  # noqa: E402


def test_merge_all_carries_forward_latest_production_year_when_current_year_missing():
    kamis = pd.DataFrame({
        "date": pd.to_datetime(["2026-03-01"]),
        "item_code": ["245"],
        "retail_price": [3000.0],
        "item_name": ["감자"],
    })
    production = pd.DataFrame({
        "year": [2023, 2024, 2025],
        "item_name": ["감자", "감자", "감자"],
        "production_ton": [100.0, 110.0, 120.0],
    })

    merged = preprocessor.merge_all(
        kamis, pd.DataFrame(), pd.DataFrame(), {}, pd.DataFrame(), production,
    )

    assert merged.loc[0, "production_ton"] == 120.0  # 2026에 없으니 최신인 2025값 사용


def test_merge_all_uses_exact_year_match_when_available():
    kamis = pd.DataFrame({
        "date": pd.to_datetime(["2024-06-01"]),
        "item_code": ["245"],
        "retail_price": [3000.0],
        "item_name": ["감자"],
    })
    production = pd.DataFrame({
        "year": [2023, 2024, 2025],
        "item_name": ["감자", "감자", "감자"],
        "production_ton": [100.0, 110.0, 120.0],
    })

    merged = preprocessor.merge_all(
        kamis, pd.DataFrame(), pd.DataFrame(), {}, pd.DataFrame(), production,
    )

    assert merged.loc[0, "production_ton"] == 110.0  # 2024는 정확히 있으니 그대로 사용


def test_merge_all_leaves_null_when_item_name_never_in_production():
    kamis = pd.DataFrame({
        "date": pd.to_datetime(["2026-03-01"]),
        "item_code": ["999"],
        "retail_price": [3000.0],
        "item_name": ["존재하지않는품목"],
    })
    production = pd.DataFrame({
        "year": [2025],
        "item_name": ["감자"],
        "production_ton": [120.0],
    })

    merged = preprocessor.merge_all(
        kamis, pd.DataFrame(), pd.DataFrame(), {}, pd.DataFrame(), production,
    )

    assert pd.isna(merged.loc[0, "production_ton"])
