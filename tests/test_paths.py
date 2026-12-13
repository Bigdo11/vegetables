from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

MODULES_WITH_STR_BASE_DIR = [
    "kamis_collector",
    "kamis_daily_collector",
    "cpi_collector",
    "production_collector",
    "trade_collector",
    "weather_collector",
]


def _import(module_name):
    import importlib
    import sys
    sys.path.insert(0, str(REPO_ROOT / "data"))
    try:
        return importlib.import_module(module_name)
    finally:
        sys.path.pop(0)


def test_str_base_dir_modules_resolve_to_repo_root():
    for name in MODULES_WITH_STR_BASE_DIR:
        module = _import(name)
        assert Path(module.BASE_DIR).resolve() == REPO_ROOT, (
            f"{name}.BASE_DIR resolved to {module.BASE_DIR}, expected {REPO_ROOT}"
        )


def test_preprocessor_base_dir_resolves_to_repo_root():
    module = _import("preprocessor")
    assert module.BASE_DIR.resolve() == REPO_ROOT
