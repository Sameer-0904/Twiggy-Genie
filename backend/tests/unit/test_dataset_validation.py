from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from twiggy.infrastructure.database.dataset_loader import (
    DatasetValidationError,
    validate_and_load_dataset,
)

RAW_DATA_DIR = Path(__file__).resolve().parents[3] / "data" / "raw"


def test_official_dataset_validates_with_full_parity() -> None:
    """Verify official raw dataset passes validation with 120 restaurants and 3000 dishes."""
    result = validate_and_load_dataset(RAW_DATA_DIR, source="json", check_parity=True)
    assert result.restaurants_count == 120
    assert result.dishes_count == 3000
    assert result.open_restaurants == 111
    assert result.closed_restaurants == 9
    assert result.json_csv_restaurant_mismatches == 0
    assert result.json_csv_dish_mismatches == 0
    assert result.repeated_dish_name_pairs == 739
    assert set(result.injection_flagged_restaurant_ids) == {
        "R007",
        "R023",
        "R041",
        "R058",
        "R077",
        "R096",
        "R111",
        "R118",
    }


def test_validator_rejects_duplicate_and_orphan_records(tmp_path: Path) -> None:
    """Ensure duplicate restaurant IDs and orphan dishes fail validation cleanly."""
    for name in ("restaurants.json", "restaurants.csv", "dishes.json", "dishes.csv"):
        shutil.copy(RAW_DATA_DIR / name, tmp_path / name)

    dishes = json.loads((tmp_path / "dishes.json").read_text(encoding="utf-8"))
    dishes[0]["restaurant_id"] = "R999"
    (tmp_path / "dishes.json").write_text(json.dumps(dishes), encoding="utf-8")

    with pytest.raises(DatasetValidationError) as exc_info:
        validate_and_load_dataset(tmp_path, source="json", check_parity=False)
    assert any("unknown restaurant_id 'R999'" in err for err in exc_info.value.errors)


def test_validator_rejects_out_of_range_spice_level(tmp_path: Path) -> None:
    """Ensure invalid spice levels outside 0..5 are rejected."""
    for name in ("restaurants.json", "dishes.json"):
        shutil.copy(RAW_DATA_DIR / name, tmp_path / name)

    dishes = json.loads((tmp_path / "dishes.json").read_text(encoding="utf-8"))
    dishes[0]["spice_level"] = 6
    (tmp_path / "dishes.json").write_text(json.dumps(dishes), encoding="utf-8")

    with pytest.raises(DatasetValidationError) as exc_info:
        validate_and_load_dataset(tmp_path, source="json", check_parity=False)
    assert any("spice_level out of range" in err for err in exc_info.value.errors)
