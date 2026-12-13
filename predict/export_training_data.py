"""merged.parquet를 학습 노트북(OptunaTraining_Colab.ipynb 등)의 load_data()가
기대하는 품목별 {item_code}_14y.csv(JSON Lines) 형식으로 내보낸다.

실행: python predict/export_training_data.py [출력 폴더]
(기본 출력 폴더: colab_training_data/)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

BASE_DIR = Path(__file__).resolve().parent.parent
MERGED_PATH = BASE_DIR / "data" / "processed" / "merged.parquet"

NUMERIC_COLS = [
    "retail_price", "wholesale_price", "avg_temp", "max_temp", "min_temp",
    "precipitation", "sunshine_hrs", "cpi_general", "cpi_agri", "production_ton",
]


def export(out_dir: Path) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_parquet(MERGED_PATH)
    df["item_code"] = df["item_code"].astype(str)

    written = 0
    for item_code, group in df.groupby("item_code"):
        group = group.sort_values("date")
        path = out_dir / f"{item_code}_14y.csv"
        with open(path, "w", encoding="utf-8") as f:
            for _, row in group.iterrows():
                record = {"date": str(row["date"]), "item_name": str(row.get("item_name"))}
                for col in NUMERIC_COLS:
                    val = row.get(col)
                    record[col] = None if pd.isna(val) else float(val)
                f.write(json.dumps(record, ensure_ascii=False) + "\n")
        written += 1
        print(f"  {item_code}: {len(group)}행 -> {path}")

    print(f"완료: {written}개 품목, 출력 폴더 {out_dir}")


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else BASE_DIR / "colab_training_data"
    export(out)
