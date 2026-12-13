"""
KAMIS 전 품목 소매가격 데이터 수집
- 수집 기간: config.yaml 기준
- 저장 위치: data/raw/kamis/
"""

import urllib.request
import json
import time
import os
import csv
import yaml

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.yaml")
ITEMS_PATH  = os.path.join(BASE_DIR, "config", "items.yaml")


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)

def load_items():
    with open(ITEMS_PATH, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    items = []
    for group in ["food_crops", "vegetables", "fruits"]:
        for row in data.get(group, []):
            items.append(tuple(str(v) for v in row))
    return items


def fetch_item(cfg, category_code, item_code, kind_code, rank_code):
    url = (
        f"{cfg['kamis']['base_url']}?action=periodProductList"
        f"&p_cert_key={cfg['kamis']['cert_key']}"
        f"&p_cert_id={cfg['kamis']['cert_id']}"
        f"&p_returntype=json"
        f"&p_startday={cfg['kamis']['start_day']}"
        f"&p_endday={cfg['kamis']['end_day']}"
        f"&p_itemcategorycode={category_code}"
        f"&p_itemcode={item_code}"
        f"&p_kindcode={kind_code}"
        f"&p_productrankcode={rank_code}"
        f"&p_convert_kg_yn=Y"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8"))


def parse_rows(raw, item_name, item_code):
    data = raw.get("data", {})
    if isinstance(data, list):
        return []
    if data.get("error_code") != "000":
        return []
    rows = []
    for rec in data.get("item", []):
        yyyy   = rec.get("yyyy", "")
        regday = rec.get("regday", "")
        price  = rec.get("price", "")
        county = rec.get("countyname", "")
        if not yyyy or not regday or not price:
            continue
        try:
            date_str  = f"{yyyy}-{regday.replace('/', '-')}"
            price_val = float(price.replace(",", ""))
        except ValueError:
            continue
        rows.append({
            "date":      date_str,
            "item_code": item_code,
            "item_name": item_name,
            "county":    county,
            "price_kg":  price_val,
        })
    return rows


def save_csv(rows, item_name, item_code, save_dir):
    os.makedirs(save_dir, exist_ok=True)
    filepath = os.path.join(save_dir, f"{item_name}_{item_code}.csv")
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f, fieldnames=["date", "item_code", "item_name", "county", "price_kg"]
        )
        writer.writeheader()
        writer.writerows(rows)
    return filepath


def main():
    cfg   = load_config()
    items = load_items()
    save_dir = os.path.join(BASE_DIR, cfg["paths"]["raw_kamis"])

    print(f"수집 기간: {cfg['kamis']['start_day']} ~ {cfg['kamis']['end_day']}")
    print(f"대상 품목: {len(items)}개\n")

    success, fail = [], []

    for category_code, item_code, item_name, kind_code, rank_code in items:
        try:
            raw  = fetch_item(cfg, category_code, item_code, kind_code, rank_code)
            rows = parse_rows(raw, item_name, item_code)

            if not rows:
                print(f"  [{item_name}({item_code})] 데이터 없음")
                fail.append(item_name)
            else:
                path = save_csv(rows, item_name, item_code, save_dir)
                print(f"  [{item_name}({item_code})] {len(rows)}행 -> {path}")
                success.append(item_name)

        except Exception as e:
            print(f"  [{item_name}({item_code})] 오류: {e}")
            fail.append(item_name)

        time.sleep(0.5)

    print(f"\n완료: 성공 {len(success)}개 / 실패 {len(fail)}개")
    if fail:
        print(f"실패: {fail}")


if __name__ == "__main__":
    main()
