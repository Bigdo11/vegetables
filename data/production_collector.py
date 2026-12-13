"""
KOSIS 재배면적·생산량 데이터 수집 (품목군별 전체)
- 재배면적: DT_1ET0017
- 생산량 합계: DT_1ET0021
- 과채류: DT_1ET0027 / 엽채류: DT_1ET0028 / 근채류: DT_1ET0029
- 조미채소: DT_1ET0291 / 잡곡류: DT_1ET0024 / 두류: DT_1ET0025
- 성과수: DT_1ET0296 / 조곡: DT_1ET0222 / 서류: DT_1ET0026
- 특용작물: DT_1ET0293
- 수록 기간: 최근 15년 (연간)
- 저장 위치: data/raw/production/
"""

import urllib.request
import json
import os
import csv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVE_DIR = os.path.join(BASE_DIR, "data", "raw", "production")
BASE_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"
API_KEY  = "YmY5NTJhNDNjZDZiODZlYzhjMzI3Y2MxOTZlODY1MTE="

# 수집 테이블 정의: (tblId, objL파라미터, 저장파일명)
TABLES = [
    # 재배면적
    #("DT_1ET0017", "&objL1=ALL&objL2=ALL", "cultivation_area.csv"),
    # 생산량 - 합계
    ("DT_1ET0021", "&objL1=ALL",           "production_total.csv"),
    # 생산량 - 품목군별
    ("DT_1ET0027", "&objL1=ALL",           "production_fruit_veg.csv"),    # 과채류
    ("DT_1ET0028", "&objL1=ALL",           "production_leaf_veg.csv"),     # 엽채류
    ("DT_1ET0029", "&objL1=ALL",           "production_root_veg.csv"),     # 근채류
    ("DT_1ET0291", "&objL1=ALL",           "production_seasoning_veg.csv"),# 조미채소
    ("DT_1ET0024", "&objL1=ALL",           "production_misc_grain.csv"),   # 잡곡류
    ("DT_1ET0025", "&objL1=ALL",           "production_legume.csv"),       # 두류
    ("DT_1ET0296", "&objL1=ALL",           "production_fruit_tree.csv"),   # 성과수
    ("DT_1ET0222", "&objL1=ALL",           "production_rough_grain.csv"),  # 조곡
    ("DT_1ET0026", "&objL1=ALL",           "production_tuber.csv"),        # 서류
    ("DT_1ET0293", "&objL1=ALL",           "production_special_crop.csv"), # 특용작물
]


def fetch(tbl_id, objl_param):
    url = (
        f"{BASE_URL}?method=getList&apiKey={API_KEY}"
        f"&orgId=101&tblId={tbl_id}"
        f"&itmId=ALL{objl_param}"
        f"&prdSe=Y&newEstPrdCnt=15&prdInterval=1"
        f"&jsonVD=Y&format=json"
        f"&outputFields=PRD_DE+DT+C1_NM+C2_NM+ITM_NM+UNIT_NM+"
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
        try:
            value_float = float(str(rec.get("DT", "0")).replace(",", ""))
        except ValueError:
            continue
        if not rec.get("ITM_NM") or not rec.get("PRD_DE"):
            continue
        rows.append({
            "year":      rec.get("PRD_DE", ""),
            "item_name": rec.get("ITM_NM", ""),
            "c1_nm":     rec.get("C1_NM", ""),
            "c2_nm":     rec.get("C2_NM", ""),
            "value":     value_float,
            "unit":      rec.get("UNIT_NM", ""),
        })
    return rows


def save_csv(rows, filename):
    os.makedirs(SAVE_DIR, exist_ok=True)
    filepath = os.path.join(SAVE_DIR, filename)
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(
            f, fieldnames=["year", "item_name", "c1_nm", "c2_nm", "value", "unit"]
        )
        writer.writeheader()
        writer.writerows(rows)
    return filepath


def main():
    for tbl_id, objl_param, filename in TABLES:
        print(f"수집: tblId={tbl_id} -> {filename}")
        raw  = fetch(tbl_id, objl_param)
        rows = parse_rows(raw)
        path = save_csv(rows, filename)

        units = sorted({r["unit"] for r in rows})
        items = sorted({r["item_name"] for r in rows})
        years = sorted({r["year"] for r in rows})
        print(f"  {len(rows)}행 | 연도: {years[0]}~{years[-1]} | 단위: {units}")
        print(f"  품목 수: {len(items)}개")
        print(f"  저장 -> {path}\n")


if __name__ == "__main__":
    main()
