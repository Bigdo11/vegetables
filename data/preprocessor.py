"""
전처리: 수집된 원시 데이터를 일별 통합 테이블로 병합
- 입력: data/raw/ 각 소스별 CSV
- 출력: data/processed/merged.parquet
  - 1행 = 특정 날짜 x 특정 품목

실행: python src/data/preprocessor.py
"""

import yaml
import pandas as pd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[1]
CONFIG_PATH = BASE_DIR / "config" / "config.yaml"
ITEMS_PATH = BASE_DIR / "config" / "items.yaml"
REGION_PATH = BASE_DIR / "config" / "region_map.yaml"
EXCLUDED_ITEM_CODES = set()  # 111,123,124,125


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_items():
    with open(ITEMS_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_kamis(raw_dir: Path) -> pd.DataFrame:
    """
    KAMIS 소매가격 로드
    A) raw_kamis/*.csv
    B) raw_kamis/daily/*_retail.csv
    결과: (date, item_code, item_name, retail_price)
    """
    with open(REGION_PATH, encoding="utf-8") as f:
        region_map = yaml.safe_load(f)
    target_codes = set(str(k) for k in region_map.keys()) - EXCLUDED_ITEM_CODES

    item_files = list(raw_dir.glob("*.csv"))
    daily_files = list((raw_dir / "daily").glob("*_retail.csv")) if (raw_dir / "daily").exists() else []

    dfs = []

    for f in item_files:
        dfs.append(pd.read_csv(f, encoding="utf-8-sig"))

    for f in daily_files:
        df = pd.read_csv(f, encoding="utf-8-sig")
        df = df[df["rank_code"] == 4]
        dfs.append(df[["date", "item_code", "item_name", "price_kg"]])

    if not dfs:
        print("  [KAMIS] 파일 없음")
        return pd.DataFrame()

    df = pd.concat(dfs, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df["item_code"] = df["item_code"].astype(str)
    df = df[df["item_code"].isin(target_codes)]

    items_cfg = load_items()
    name_map = {}
    for category in items_cfg.values():
        if not isinstance(category, list):
            continue
        for entry in category:
            if isinstance(entry, list) and len(entry) >= 3:
                name_map[str(entry[1])] = entry[2]

    df = (
        df.groupby(["date", "item_code"])["price_kg"]
        .mean()
        .reset_index()
        .rename(columns={"price_kg": "retail_price"})
    )
    df["item_name"] = df["item_code"].map(name_map)

    print(
        f"  [KAMIS] {len(df):,}행 | 품목 {df['item_code'].nunique()}개 | "
        f"{df['date'].min().date()} ~ {df['date'].max().date()}"
    )
    print(f"  [KAMIS] 임시 제외 품목 코드: {sorted(EXCLUDED_ITEM_CODES)}")
    return df


def load_kamis_wholesale(raw_dir: Path) -> pd.DataFrame:
    """
    KAMIS daily 도매가격 로드
    - raw_kamis/daily/*_wholesale.csv
    - rank_code 4(상품) 우선 사용
    결과: (date, item_code, item_name, wholesale_price)
    """
    daily_dir = raw_dir / "daily"
    files = list(daily_dir.glob("*_wholesale.csv")) if daily_dir.exists() else []
    if not files:
        print("  [KAMIS 도매] 파일 없음, 건너뜀")
        return pd.DataFrame()

    dfs = []
    for f in files:
        df = pd.read_csv(f, encoding="utf-8-sig")
        if "rank_code" in df.columns:
            rank4 = df[df["rank_code"] == 4].copy()
            df = rank4 if not rank4.empty else df.copy()
        dfs.append(df[["date", "item_code", "item_name", "price_kg"]])

    df = pd.concat(dfs, ignore_index=True)
    df["date"] = pd.to_datetime(df["date"])
    df["item_code"] = df["item_code"].astype(str)
    df = df[~df["item_code"].isin(EXCLUDED_ITEM_CODES)]

    items_cfg = load_items()
    name_map = {}
    for category in items_cfg.values():
        if not isinstance(category, list):
            continue
        for entry in category:
            if isinstance(entry, list) and len(entry) >= 3:
                name_map[str(entry[1])] = entry[2]

    df = (
        df.groupby(["date", "item_code"])["price_kg"]
        .mean()
        .reset_index()
        .rename(columns={"price_kg": "wholesale_price"})
    )
    df["item_name"] = df["item_code"].map(name_map)

    print(
        f"  [KAMIS 도매] {len(df):,}행 | 품목 {df['item_code'].nunique()}개 | "
        f"{df['date'].min().date()} ~ {df['date'].max().date()}"
    )
    return df


def load_cpi(raw_dir: Path) -> pd.DataFrame:
    """월별 CPI를 일별 병합용 month 키로 로드."""
    targets = {
        "cpi_general": "cpi_general",
        "cpi_agri_petro": "cpi_agri",
    }

    monthly = {}
    for folder, col in targets.items():
        folder_path = raw_dir / folder
        if not folder_path.exists():
            continue
        files = list(folder_path.glob("*.csv"))
        if not files:
            continue

        dfs = [pd.read_csv(f, encoding="utf-8-sig") for f in files]
        df = pd.concat(dfs, ignore_index=True)

        df["c1_nm"] = df["c1_nm"].astype(str)
        mask = df["c1_nm"].str.contains("총지수", na=False)
        sub = df[mask] if mask.any() else df
        sub = sub.groupby("year_month")["value"].mean().reset_index()
        sub["year_month"] = pd.to_datetime(sub["year_month"].astype(str).str[:7] + "-01")
        monthly[col] = sub.rename(columns={"year_month": "month", "value": col})

    if not monthly:
        print("  [CPI] 파일 없음, 건너뜀")
        return pd.DataFrame()

    cpi = None
    for col, df in monthly.items():
        cpi = df if cpi is None else cpi.merge(df, on="month", how="outer")

    cpi = cpi.sort_values("month").reset_index(drop=True)
    print(f"  [CPI] {len(cpi)}개월치 로드")
    return cpi


def load_weather(raw_dir: Path) -> tuple:
    """
    weather/{station_id}/YYYY.csv
    반환: (weather_df, region_map)
    """
    with open(REGION_PATH, encoding="utf-8") as f:
        region_map = yaml.safe_load(f)

    station_dirs = [d for d in raw_dir.iterdir() if d.is_dir()] if raw_dir.exists() else []
    if not station_dirs:
        print("  [기상] 파일 없음, 건너뜀")
        return pd.DataFrame(), region_map

    dfs = []
    for station_dir in station_dirs:
        for f in station_dir.glob("*.csv"):
            df = pd.read_csv(
                f,
                encoding="utf-8-sig",
                names=["date", "station_id", "avg_temp", "max_temp", "min_temp", "precipitation", "sunshine_hrs"],
                header=0,
            )
            dfs.append(df)

    if not dfs:
        print("  [기상] 파일 없음, 건너뜀")
        return pd.DataFrame(), region_map

    weather = pd.concat(dfs, ignore_index=True)
    weather["date"] = pd.to_datetime(weather["date"])
    weather["station_id"] = weather["station_id"].astype(int)

    print(f"  [기상] {len(weather):,}행 | 관측소 {weather['station_id'].nunique()}개")
    return weather, region_map


def load_production(raw_dir: Path) -> pd.DataFrame:
    """연도별 생산량 로드."""
    files = list(raw_dir.glob("*.csv"))
    if not files:
        print("  [생산량] 파일 없음, 건너뜀")
        return pd.DataFrame()

    dfs = [pd.read_csv(f, encoding="utf-8-sig") for f in files]
    df = pd.concat(dfs, ignore_index=True)
    df["year"] = df["year"].astype(str).str[:4].astype(int)
    df["item_name"] = df["item_name"].astype(str).str.split(":").str[0].str.strip()
    df["item_name"] = df["item_name"].replace({"찹쌀": "쌀", "논벼": "쌀", "밭벼": "쌀"})

    mask_ton = df["unit"].astype(str).str.contains("t|생산", case=False, na=False)
    df = df[mask_ton] if mask_ton.any() else df

    prod = (
        df.groupby(["year", "item_name"])["value"]
        .max()
        .reset_index()
        .rename(columns={"value": "production_ton"})
    )

    print(f"  [생산량] {len(prod)}행 (연별) | 품목: {sorted(prod['item_name'].unique())[:10]}...")
    return prod


def merge_all(kamis, kamis_wholesale, weather, region_map, cpi, production) -> pd.DataFrame:
    if kamis.empty:
        print("오류: KAMIS 데이터가 없습니다.")
        return pd.DataFrame()

    df = kamis.copy()

    if not kamis_wholesale.empty:
        df = df.merge(
            kamis_wholesale[["date", "item_code", "wholesale_price"]],
            on=["date", "item_code"],
            how="left",
        )
        matched = df["wholesale_price"].notna().sum()
        print(f"  KAMIS 도매 JOIN: {matched:,}행 매칭 ({matched / len(df) * 100:.1f}%)")

    if not weather.empty and region_map:
        weather_cols = ["avg_temp", "max_temp", "min_temp", "precipitation", "sunshine_hrs"]
        item_weather_list = []

        for item_code, station_ids in region_map.items():
            stations = weather[weather["station_id"].isin(station_ids)]
            if stations.empty:
                continue
            agg = stations.groupby("date")[weather_cols].mean().reset_index()
            agg["item_code"] = str(item_code)
            item_weather_list.append(agg)

        if item_weather_list:
            weather_by_item = pd.concat(item_weather_list, ignore_index=True)
            df = df.merge(weather_by_item, on=["date", "item_code"], how="left")
            matched = df["avg_temp"].notna().sum()
            print(f"  기상 JOIN: {matched:,}행 매칭 ({matched / len(df) * 100:.1f}%)")

    if not cpi.empty:
        df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()
        df = df.merge(cpi, on="month", how="left")
        df = df.drop(columns=["month"])
        print("  CPI JOIN 완료")

    if not production.empty:
        df["year"] = df["date"].dt.year
        df["_prod_name"] = df["item_name"].replace({"찹쌀": "쌀"})

        # KOSIS 생산량 통계는 당해 연도 집계가 늦게 발표되어(예: 2026년 데이터가
        # 아직 없음), 요청 연도에 해당 품목 데이터가 없으면 그 품목에서 구할 수 있는
        # 가장 최근 연도 값으로 대체한다(연간 통계이므로 다음 발표 전까지 최신값 유지가 타당).
        latest_year_by_name = production.groupby("item_name")["year"].max()
        df["_prod_year"] = df.apply(
            lambda row: min(row["year"], latest_year_by_name.get(row["_prod_name"], row["year"])),
            axis=1,
        )

        df = df.merge(
            production.rename(columns={"item_name": "_prod_name", "year": "_prod_year"}),
            on=["_prod_year", "_prod_name"],
            how="left",
        )
        df = df.drop(columns=["year", "_prod_name", "_prod_year"])
        matched = df["production_ton"].notna().sum()
        print(f"  생산량 JOIN: {matched:,}행 매칭")

    df = df.sort_values(["item_code", "date"]).reset_index(drop=True)
    return df


def main():
    cfg = load_config()

    start_date = cfg.get("preprocess", {}).get("start_date")
    end_date = cfg.get("preprocess", {}).get("end_date")

    raw_kamis = BASE_DIR / cfg["paths"]["raw_kamis"]
    raw_weather = BASE_DIR / cfg["paths"]["raw_weather"]
    raw_cpi = BASE_DIR / cfg["paths"]["raw_cpi"]
    raw_production = BASE_DIR / cfg["paths"]["raw_production"]
    out_dir = BASE_DIR / cfg["paths"]["processed"]

    print("=" * 55)
    print("전처리 시작")
    print(f"  기간: {start_date or '전체'} ~ {end_date or '전체'}")
    print("  (변경: config/config.yaml > preprocess)")
    print("=" * 55)

    print("\n[1/5] KAMIS 소매가격 로드...")
    kamis = load_kamis(raw_kamis)

    print("\n[2/5] KAMIS 도매가격 로드...")
    kamis_wholesale = load_kamis_wholesale(raw_kamis)

    print("\n[3/5] 기상청 ASOS 로드...")
    weather, region_map = load_weather(raw_weather)

    print("\n[4/5] CPI 로드...")
    cpi = load_cpi(raw_cpi)

    print("\n[5/5] 재배면적·생산량 로드...")
    production = load_production(raw_production)

    print("\n병합 중...")
    merged = merge_all(kamis, kamis_wholesale, weather, region_map, cpi, production)

    if merged.empty:
        return

    if start_date:
        merged = merged[merged["date"] >= pd.Timestamp(start_date)]
    if end_date:
        merged = merged[merged["date"] <= pd.Timestamp(end_date)]

    if merged.empty:
        print("지정한 날짜 범위에 데이터가 없습니다.")
        return

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "merged.parquet"
    merged["date"] = merged["date"].dt.strftime("%Y%m%d")
    merged.to_parquet(out_path, index=False)

    print("\n" + "=" * 55)
    print("완료")
    print(f"  행수  : {len(merged):,}행 x {len(merged.columns)}열")
    print(f"  기간  : {merged['date'].min()} ~ {merged['date'].max()}")
    print(f"  품목수: {merged['item_code'].nunique()}개")
    print(f"  컬럼  : {list(merged.columns)}")
    print(f"  저장  : {out_path}")


if __name__ == "__main__":
    main()
