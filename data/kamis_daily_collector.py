"""
KAMIS 일별 소매·도매가격 수집 - dailyPriceByCategoryList
- 카테고리(100/200/300/400)별, 소매(01)·도매(02) 각각 수집
- 날짜 범위: config/config.yaml 의 start_day ~ end_day 에서 수정
- 저장:
    data/raw/kamis/daily/YYYY-MM-DD_retail.csv    (소매)
    data/raw/kamis/daily/YYYY-MM-DD_wholesale.csv (도매)

사용법:
    python kamis_daily_collector.py              # config.yaml 날짜 범위 전체
    python kamis_daily_collector.py 2026-03-06   # 특정 날짜 1일
    python kamis_daily_collector.py 2026-03-01 2026-03-06  # 날짜 범위 직접 지정
"""

import urllib.request
import json
import time
import os
import csv
import sys
import yaml
from datetime import date, timedelta

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.yaml")

# 수집 카테고리 - 500=수산물, 600=축산물 제외
CATEGORIES = [
    ("100", "식량작물"),
    ("200", "채소류"),
    ("300", "버섯/특용작물"),
    ("400", "과일류"),
]

# 소매(01) / 도매(02)
PRICE_TYPES = [
    ("01", "retail",    "소매"),
    ("02", "wholesale", "도매"),
]

FIELDNAMES = [
    "date", "price_type", "category_code", "category_name",
    "item_code", "item_name", "kind_name", "kind_code",
    "rank", "rank_code", "unit", "price_kg",
]


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_daily(cfg, regday: str, category_code: str, cls_code: str):
    """
    dailyPriceByCategoryList 호출
    - p_item_category_code : 카테고리 (100/200/300/400)
    - p_product_cls_code   : 01=소매, 02=도매
    - p_convert_kg_yn      : Y → kg 단위 통일
    """
    url = (
        f"{cfg['kamis']['base_url']}?action=dailyPriceByCategoryList"
        f"&p_cert_key={cfg['kamis']['cert_key']}"
        f"&p_cert_id={cfg['kamis']['cert_id']}"
        f"&p_returntype=json"
        f"&p_regday={regday}"
        f"&p_item_category_code={category_code}"
        f"&p_product_cls_code={cls_code}"
        f"&p_convert_kg_yn=Y"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def parse_rows(raw, regday: str, price_type: str, category_code: str, category_name: str):
    data = raw.get("data", {})
    if isinstance(data, list):
        return []
    if data.get("error_code") != "000":
        return []

    rows = []
    for rec in data.get("item", []):
        price_str = rec.get("dpr1", "")  # dpr1 = 당일 가격
        if not price_str or price_str == "-":
            continue
        try:
            price_val = float(price_str.replace(",", ""))
        except ValueError:
            continue

        rows.append({
            "date":          regday,
            "price_type":    price_type,
            "category_code": category_code,
            "category_name": category_name,
            "item_code":     rec.get("item_code", ""),
            "item_name":     rec.get("item_name", ""),
            "kind_name":     rec.get("kind_name", ""),
            "kind_code":     rec.get("kind_code", ""),
            "rank":          rec.get("rank", ""),
            "rank_code":     rec.get("rank_code", ""),
            "unit":          rec.get("unit", ""),
            "price_kg":      price_val,
        })
    return rows


def save_csv(rows, filepath: str):
    os.makedirs(os.path.dirname(filepath), exist_ok=True)
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def collect_one_day(cfg, regday: str, save_dir: str):
    for cls_code, type_key, type_name in PRICE_TYPES:
        filepath = os.path.join(save_dir, f"{regday}_{type_key}.csv")
        if os.path.exists(filepath):
            print(f"  [{type_name}] 이미 수집됨, 건너뜀")
            continue

        all_rows = []
        print(f"  [{type_name}({cls_code})]")
        for category_code, category_name in CATEGORIES:
            try:
                raw  = fetch_daily(cfg, regday, category_code, cls_code)
                rows = parse_rows(raw, regday, type_key, category_code, category_name)
                all_rows.extend(rows)
                print(f"    {category_name}({category_code}): {len(rows)}건")
            except Exception as e:
                print(f"    {category_name}({category_code}): 오류 - {e}")
            time.sleep(0.3)

        if all_rows:
            save_csv(all_rows, filepath)
            print(f"    -> {len(all_rows)}행 저장: {filepath}")
        else:
            print(f"    -> 데이터 없음 (휴장일 가능)")


def date_range(start: str, end: str):
    d = date.fromisoformat(start)
    e = date.fromisoformat(end)
    while d <= e:
        yield d.isoformat()
        d += timedelta(days=1)


def main():
    cfg      = load_config()
    save_dir = os.path.join(BASE_DIR, cfg["paths"]["raw_kamis"], "daily")

    args = sys.argv[1:]
    if len(args) == 0:
        start = cfg["kamis"]["start_day"]
        end   = cfg["kamis"]["end_day"]
        dates = list(date_range(start, end))
    elif len(args) == 1:
        dates = [args[0]]
    else:
        dates = list(date_range(args[0], args[1]))

    print(f"수집 기간: {dates[0]} ~ {dates[-1]} ({len(dates)}일)")
    print(f"저장 위치: {save_dir}")
    print(f"  (날짜 변경: config/config.yaml 의 start_day / end_day)\n")

    for regday in dates:
        retail_path    = os.path.join(save_dir, f"{regday}_retail.csv")
        wholesale_path = os.path.join(save_dir, f"{regday}_wholesale.csv")
        if os.path.exists(retail_path) and os.path.exists(wholesale_path):
            continue
        print(f"[{regday}]")
        collect_one_day(cfg, regday, save_dir)
        time.sleep(0.3)

    print("\n완료")


if __name__ == "__main__":
    main()
