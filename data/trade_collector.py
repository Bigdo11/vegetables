"""
수출입 통관 실적 수집
- 출처: KOSIS 관세청 (orgId=749, tblId=DT_749001_H000002)
- 항목: 품목별 수입량(kg), 수입금액(천달러), 수출량, 수출금액
- 주기: 월별
- 수집 기간: config/config.yaml 의 kosis.start_month ~ end_month
- 저장 위치: data/raw/trade/YYYY.csv
"""

import urllib.request
import json
import os
import csv
import yaml

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.yaml")
BASE_URL    = "https://kosis.kr/openapi/Param/statisticsParameterData.do"

FIELDNAMES = ["year_month", "item_name", "metric", "value", "unit"]


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_range(api_key: str, org_id: str, tbl_id: str, start: str, end: str) -> list:
    """startPrdDe~endPrdDe 방식으로 특정 기간 수집 (YYYYMM 형식)"""
    url = (
        f"{BASE_URL}?method=getList&apiKey={api_key}"
        f"&orgId={org_id}&tblId={tbl_id}"
        f"&itmId=ALL"
        f"&objL1=ALL"
        f"&prdSe=M"
        f"&startPrdDe={start}&endPrdDe={end}"
        f"&jsonVD=Y&format=json"
        f"&outputFields=PRD_DE+DT+NM+ITM_NM+UNIT_NM"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    if isinstance(data, dict) and "err" in data:
        raise RuntimeError(f"API 오류: {data}")
    return data if isinstance(data, list) else []


def parse_rows(data: list) -> list:
    rows = []
    for rec in data:
        if not isinstance(rec, dict):
            continue
        prd = rec.get("PRD_DE", "")
        if not prd:
            continue
        try:
            value = float(str(rec.get("DT", "0")).replace(",", ""))
        except ValueError:
            continue

        year_month = f"{prd[:4]}-{prd[4:6]}" if len(prd) == 6 else prd
        rows.append({
            "year_month": year_month,
            "item_name":  rec.get("NM",      ""),
            "metric":     rec.get("ITM_NM",  ""),   # 수입량, 수입금액, 수출량, 수출금액
            "value":      value,
            "unit":       rec.get("UNIT_NM", ""),
        })
    return rows


def save_csv(rows: list, save_dir: str, year: int) -> str:
    os.makedirs(save_dir, exist_ok=True)
    filepath = os.path.join(save_dir, f"{year}.csv")
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return filepath


def main():
    cfg      = load_config()
    api_key  = cfg["kosis"]["api_key"]
    org_id   = cfg["kosis"]["trade"]["org_id"]
    tbl_id   = cfg["kosis"]["trade"]["tbl_id"]
    start_m  = cfg["kosis"]["start_month"]   # "202001"
    end_m    = cfg["kosis"]["end_month"]     # "202603"
    save_dir = os.path.join(BASE_DIR, cfg["paths"]["raw_trade"])

    # 수집할 개월 수 계산
    start_y, start_mo = int(start_m[:4]), int(start_m[4:])
    end_y,   end_mo   = int(end_m[:4]),   int(end_m[4:])
    months = (end_y - start_y) * 12 + (end_mo - start_mo) + 1

    print(f"수출입 통관 실적 수집")
    print(f"기간: {start_m[:4]}-{start_m[4:]} ~ {end_m[:4]}-{end_m[4:]} ({months}개월, 연도별 분할 요청)")
    print(f"저장: {save_dir}\n")

    # 연도별로 나눠서 요청
    for year in range(start_y, end_y + 1):
        s = f"{year}01" if year > start_y else start_m
        e = f"{year}12" if year < end_y   else end_m
        try:
            raw  = fetch_range(api_key, org_id, tbl_id, s, e)
            rows = parse_rows(raw)
            if not rows:
                print(f"  {year}: 데이터 없음")
                continue
            save_csv(rows, save_dir, year)
            items = sorted({r["item_name"] for r in rows})
            print(f"  {year}: {len(rows)}행 | 품목 {len(items)}개")
        except Exception as e_:
            print(f"  {year}: 오류 - {e_}")

    print("\n완료")


if __name__ == "__main__":
    main()
