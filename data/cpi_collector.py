"""
소비자물가지수(CPI) 수집 - 연도별 CSV 저장
- 출처: KOSIS 통계청 (월별)
- 테이블:
    DT_1J22003 : 소비자물가지수    → data/raw/cpi/cpi_general/YYYY.csv
    DT_1J22004 : 신선식품지수      → data/raw/cpi/cpi_fresh_food/YYYY.csv
    DT_1J22007 : 농산물및석유류    → data/raw/cpi/cpi_agri_petro/YYYY.csv
- 수집 기간: config/config.yaml 의 kosis.start_month ~ end_month 에서 수정
  (형식: YYYYMM, 예: "201901" ~ "202602")
"""

import urllib.request
import json
import os
import csv
import yaml

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.yaml")
BASE_URL    = "https://kosis.kr/openapi/Param/statisticsParameterData.do"

# (tblId, objL파라미터, 저장폴더명)
TABLES = [
    ("DT_1J22003", "&objL1=T10",           "cpi_general"),      # 소비자물가지수 총지수만
    ("DT_1J22004", "&objL1=ALL&objL2=ALL", "cpi_fresh_food"),   # 신선식품지수 (미사용)
    ("DT_1J22007", "&objL1=QC",            "cpi_agri_petro"),   # 농산물및석유류지수만
]

FIELDNAMES = ["year_month", "item_name", "c1_nm", "value", "unit"]


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def fetch_year(api_key, tbl_id, objl_param, year: int):
    start = f"{year}01"
    end   = f"{year}12"
    url = (
        f"{BASE_URL}?method=getList&apiKey={api_key}"
        f"&orgId=101&tblId={tbl_id}"
        f"&itmId=ALL{objl_param}"
        f"&prdSe=M&startPrdDe={start}&endPrdDe={end}"
        f"&jsonVD=Y&format=json"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))
    if isinstance(data, dict) and "err" in data:
        raise RuntimeError(f"API 오류: {data}")
    return data


def parse_rows(data):
    rows = []
    for rec in data:
        if not isinstance(rec, dict):
            continue
        if "과일류" in rec.get("C1_NM", ""):
            continue
        try:
            value = float(str(rec.get("DT", "0")).replace(",", ""))
        except ValueError:
            continue
        prd = rec.get("PRD_DE", "")
        if not prd:
            continue
        year_month = f"{prd[:4]}-{prd[4:6]}" if len(prd) == 6 else prd
        rows.append({
            "year_month": year_month,
            "item_name":  rec.get("ITM_NM", ""),
            "c1_nm":      rec.get("C1_NM", ""),
            "value":      value,
            "unit":       rec.get("UNIT_NM", ""),
        })
    return rows


def save_csv(rows, folder: str, year: int):
    os.makedirs(folder, exist_ok=True)
    filepath = os.path.join(folder, f"{year}.csv")
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return filepath


def year_range(start_month: str, end_month: str):
    start_y = int(start_month[:4])
    end_y   = int(end_month[:4])
    return range(start_y, end_y + 1)


def main():
    cfg      = load_config()
    api_key  = cfg["kosis"]["api_key"]
    start_m  = cfg["kosis"]["start_month"]   # 예: "201901"
    end_m    = cfg["kosis"]["end_month"]     # 예: "202602"
    save_base = os.path.join(BASE_DIR, cfg["paths"]["raw_cpi"])

    print(f"수집 기간: {start_m[:4]}년 ~ {end_m[:4]}년")
    print(f"저장 위치: {save_base}")
    print(f"  (기간 변경: config/config.yaml 의 kosis.start_month / end_month)\n")

    for tbl_id, objl_param, folder_name in TABLES:
        folder = os.path.join(save_base, folder_name)
        print(f"[{tbl_id}] -> {folder_name}/")

        for year in year_range(start_m, end_m):
            csv_path = os.path.join(folder, f"{year}.csv")
            if os.path.exists(csv_path):
                print(f"  {year}: 이미 수집됨, 건너뜀")
                continue
            try:
                raw  = fetch_year(api_key, tbl_id, objl_param, year)
                rows = parse_rows(raw)
                if rows:
                    path = save_csv(rows, folder, year)
                    print(f"  {year}: {len(rows)}행 -> {path}")
                else:
                    print(f"  {year}: 데이터 없음")
            except Exception as e:
                print(f"  {year}: 오류 - {e}")
        print()


if __name__ == "__main__":
    main()
