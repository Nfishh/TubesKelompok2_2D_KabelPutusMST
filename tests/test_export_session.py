import json
from pathlib import Path

from core import base_algorithm
from ui.services.mst_service import create_session, export_trace


SCENARIO_PATH = (
    Path("cases")
    / "scenarios"
    / "case_24_kabel_putus.yaml"
)


def test_export_session_contains_complete_history(tmp_path, monkeypatch):
    """Memastikan hasil ekspor memuat seluruh riwayat simulasi Case 24."""

    # Arahkan hasil ekspor ke direktori sementara pytest.
    monkeypatch.setattr(base_algorithm, "OUTPUT_DIR", tmp_path)

    session = create_session(
        str(SCENARIO_PATH),
        "dynamic_hdt",
    )

    session.run_all_events()
    result = session.to_result()

    output_path = export_trace(result)

    # Pastikan file berhasil dibuat di direktori sementara.
    assert output_path.exists()
    assert output_path.parent == tmp_path

    with output_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    # Periksa struktur utama hasil ekspor.
    assert "initial_topology" in data
    assert "raw_quantitative_trace" in data
    assert "simulation_history" in data
    assert "event_results" in data

    # Periksa jumlah snapshot dan event.
    assert len(data["simulation_history"]) == 7
    assert len(data["event_results"]) == 6

    # Periksa urutan tahapan simulasi.
    expected_stages = [
        "initial", "E1", "E2", "E3", "E4", "E5", "E6"
    ]

    actual_stages = [
        item["stage"]
        for item in data["simulation_history"]
    ]

    assert actual_stages == expected_stages

    # Periksa biaya awal dan akhir.
    assert data["simulation_history"][0]["total_cost"] == 14793.0
    assert data["simulation_history"][-1]["total_cost"] == 14793.0

def test_export_trace_supports_legacy_result(tmp_path, monkeypatch):
    monkeypatch.setattr(base_algorithm, "OUTPUT_DIR", tmp_path)

    session = create_session(
        str(SCENARIO_PATH),
        "dynamic_hdt",
    )

    result = session.to_result()
    result.pop("snapshots", None)

    output_path = export_trace(result)

    assert output_path.exists()
    assert output_path.parent == tmp_path

    with output_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    assert data["metadata"]["algorithm"] == result["algorithm_name"]
    assert data["metadata"]["total_mst_cost"] == result["final_cost"]