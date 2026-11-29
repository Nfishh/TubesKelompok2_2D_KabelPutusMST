from pathlib import Path

import yaml

from ui.services import mst_service


def test_list_scenarios_reads_yaml_metadata(tmp_path, monkeypatch):
    scenario_dir = tmp_path / "scenarios"
    scenario_dir.mkdir()

    scenario_data = {
        "metadata": {
            "title": "Skenario Pengujian",
            "case_id": "test_case",
        }
    }

    scenario_file = scenario_dir / "test_case.yaml"
    scenario_file.write_text(
        yaml.safe_dump(scenario_data),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        mst_service,
        "SCENARIO_DIR",
        scenario_dir,
    )

    result = mst_service.list_scenarios()

    assert result == [
        {
            "path": str(scenario_file),
            "title": "Skenario Pengujian",
            "case_id": "test_case",
        }
    ]


def test_list_scenarios_uses_filename_as_fallback(tmp_path, monkeypatch):
    scenario_dir = tmp_path / "scenarios"
    scenario_dir.mkdir()

    scenario_file = scenario_dir / "fallback_case.yaml"
    scenario_file.write_text(
        yaml.safe_dump({}),
        encoding="utf-8",
    )

    monkeypatch.setattr(
        mst_service,
        "SCENARIO_DIR",
        scenario_dir,
    )

    result = mst_service.list_scenarios()

    assert result[0]["title"] == "fallback_case"
    assert result[0]["case_id"] == "fallback_case"


def test_list_scenarios_skips_invalid_yaml(tmp_path, monkeypatch):
    scenario_dir = tmp_path / "scenarios"
    scenario_dir.mkdir()

    invalid_file = scenario_dir / "invalid.yaml"
    invalid_file.write_text(
        "metadata: [invalid yaml structure",
        encoding="utf-8",
    )

    monkeypatch.setattr(
        mst_service,
        "SCENARIO_DIR",
        scenario_dir,
    )

    assert mst_service.list_scenarios() == []