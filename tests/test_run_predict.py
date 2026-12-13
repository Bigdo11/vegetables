from datetime import date

import yaml

from predict import run_predict


def test_roll_config_dates_updates_end_dates_only(tmp_path, monkeypatch):
    cfg = {
        "kamis": {"start_day": "2012-01-01", "end_day": "2025-12-31"},
        "wholesale": {"start_day": "2012-01-01", "end_day": "2025-12-31"},
        "kosis": {"start_month": "201201", "end_month": "202512",
                  "start_year": "2012", "end_year": "2025"},
        "preprocess": {"start_date": "2012-01-01", "end_date": "2025-12-31"},
        "paths": {"raw_kamis": "data/raw/kamis"},
    }
    config_path = tmp_path / "config.yaml"
    with open(config_path, "w", encoding="utf-8") as f:
        yaml.safe_dump(cfg, f)

    monkeypatch.setattr(run_predict, "CONFIG_PATH", config_path)
    run_predict.roll_config_dates(today=date(2026, 8, 2))

    with open(config_path, encoding="utf-8") as f:
        updated = yaml.safe_load(f)

    assert updated["kamis"]["end_day"] == "2026-08-02"
    assert updated["kamis"]["start_day"] == "2012-01-01"  # 시작일은 유지
    assert updated["wholesale"]["end_day"] == "2026-08-02"
    assert updated["wholesale"]["start_day"] == "2012-01-01"
    assert updated["preprocess"]["end_date"] == "2026-08-02"
    assert updated["preprocess"]["start_date"] == "2012-01-01"  # 시작일은 유지
    assert updated["kosis"]["end_month"] == "202608"
    assert updated["kosis"]["end_year"] == "2026"
    assert updated["kosis"]["start_month"] == "201201"  # 시작월 유지
