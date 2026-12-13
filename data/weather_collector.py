"""
기상청 ASOS 일별 관측 데이터 수집
- 출처: 기상청 종관기상관측(ASOS) 일자료 조회서비스
- 변수: 평균기온, 최고기온, 최저기온, 강수량, 일조시간
- 관측소: config/region_map.yaml 에 정의된 품목별 주산지 관측소
- 수집 기간: config/config.yaml 의 kamis.start_day ~ end_day
- 저장 위치: data/raw/weather/{station_id}/YYYY.csv
"""

import urllib.request
import urllib.parse
import json
import os
import csv
import time
import yaml
from datetime import datetime, timedelta

BASE_DIR    = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(BASE_DIR, "config", "config.yaml")
REGION_PATH = os.path.join(BASE_DIR, "config", "region_map.yaml")

FIELDNAMES = ["date", "station_id", "avg_temp", "max_temp", "min_temp",
              "precipitation", "sunshine_hrs"]


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)

def load_stations() -> set:
    """region_map.yaml 에서 수집할 관측소 번호 목록 추출"""
    with open(REGION_PATH, encoding="utf-8") as f:
        region_map = yaml.safe_load(f)
    stations = set()
    for ids in region_map.values():
        stations.update(ids)
    return stations


def fetch_station_year(api_key: str, station_id: int, year: int) -> list:
    """관측소 연간 데이터 한 번에 수집"""
    # 미래 날짜 요청 방지: endDt는 어제까지만
    yesterday = (datetime.today() - timedelta(days=1)).strftime("%Y%m%d")
    end_dt    = min(f"{year}1231", yesterday)
    start_dt  = f"{year}0101"

    if start_dt > yesterday:
        return []   # 아직 시작 안 된 연도

    params = urllib.parse.urlencode({
        "serviceKey": api_key,
        "numOfRows":  400,          # 1년 최대 366일
        "pageNo":     1,
        "dataType":   "JSON",
        "dataCd":     "ASOS",
        "dateCd":     "DAY",
        "startDt":    start_dt,
        "endDt":      end_dt,
        "stnIds":     station_id,
    })
    url = f"http://apis.data.go.kr/1360000/AsosDalyInfoService/getWthrDataList?{params}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.loads(r.read().decode("utf-8"))

    result_code = data["response"]["header"]["resultCode"]
    if result_code != "00":
        msg = data["response"]["header"]["resultMsg"]
        raise RuntimeError(f"API 오류 [{result_code}]: {msg}")

    items = data["response"]["body"]["items"]["item"]
    return items if isinstance(items, list) else [items]


def parse_rows(items: list, station_id: int) -> list:
    rows = []
    for rec in items:
        date_str = rec.get("tm", "")
        if not date_str:
            continue
        def safe_float(val):
            try:
                return float(val) if val not in ("", None) else None
            except ValueError:
                return None

        rows.append({
            "date":          date_str,
            "station_id":    station_id,
            "avg_temp":      safe_float(rec.get("avgTa")),
            "max_temp":      safe_float(rec.get("maxTa")),
            "min_temp":      safe_float(rec.get("minTa")),
            "precipitation": safe_float(rec.get("sumRn")),
            "sunshine_hrs":  safe_float(rec.get("sumSsHr")),
        })
    return rows


def save_csv(rows: list, station_id: int, year: int, save_dir: str):
    folder = os.path.join(save_dir, str(station_id))
    os.makedirs(folder, exist_ok=True)
    filepath = os.path.join(folder, f"{year}.csv")
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)
    return filepath


def year_range(start_day: str, end_day: str):
    start_y = int(start_day[:4])
    end_y   = int(end_day[:4])
    return range(start_y, end_y + 1)


def main():
    cfg      = load_config()
    api_key  = cfg["weather"]["api_key"]
    start_day = cfg["kamis"]["start_day"]
    end_day   = cfg["kamis"]["end_day"]
    save_dir  = os.path.join(BASE_DIR, cfg["paths"]["raw_weather"])
    stations  = load_stations()

    print(f"기상청 ASOS 일별 관측 수집")
    print(f"기간: {start_day[:4]}년 ~ {end_day[:4]}년")
    print(f"관측소: {sorted(stations)}")
    print(f"저장: {save_dir}\n")

    success, fail = 0, 0

    for station_id in sorted(stations):
        print(f"[관측소 {station_id}]")
        for year in year_range(start_day, end_day):
            filepath = os.path.join(save_dir, str(station_id), f"{year}.csv")
            if os.path.exists(filepath):
                print(f"  {year}: 이미 수집됨, 건너뜀")
                continue
            try:
                items = fetch_station_year(api_key, station_id, year)
                rows  = parse_rows(items, station_id)
                if rows:
                    save_csv(rows, station_id, year, save_dir)
                    print(f"  {year}: {len(rows)}일치 저장")
                    success += 1
                else:
                    print(f"  {year}: 데이터 없음")
            except Exception as e:
                print(f"  {year}: 오류 - {e}")
                fail += 1
            time.sleep(0.3)

    print(f"\n완료: 성공 {success}건 / 실패 {fail}건")


if __name__ == "__main__":
    main()
