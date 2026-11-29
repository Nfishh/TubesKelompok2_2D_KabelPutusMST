from pathlib import Path

from ui.services.mst_service import run_mst_simulation


SCENARIO_PATH = (
    Path("cases")
    / "scenarios"
    / "case_24_kabel_putus.yaml"
)


def test_run_mst_simulation_processes_all_events():
    result = run_mst_simulation(
        str(SCENARIO_PATH),
        "dynamic_hdt",
    )

    assert result["algorithm_id"] == "dynamic_hdt"
    assert result["metadata"]["case_id"] == "case_24_palapa_kabel_putus"
    assert result["metadata"]["title"] == (
        "Palapa Ring Timur: Simulasi Failover MST Akibat Kabel Putus"
    )

    assert result["graph_before"].number_of_nodes() == 44
    assert result["graph_after"].number_of_nodes() == 44

    assert len(result["initial_mst"]) > 0
    assert len(result["final_mst"]) > 0

    assert len(result["event_results"]) == 6
    assert all(
        event["status"] == "applied"
        for event in result["event_results"]
    )

    assert result["initial_cost"] >= 0
    assert result["final_cost"] >= 0

    assert result["initial_ms"] >= 0
    assert result["total_ms"] >= result["initial_ms"]

    assert result["total_steps"] >= result["initial_steps"]
    assert result["event_steps"] == (
        result["total_steps"] - result["initial_steps"]
    )


def test_run_mst_simulation_records_event_details():
    result = run_mst_simulation(
        str(SCENARIO_PATH),
        "dynamic_hdt",
    )

    first_event = result["event_results"][0]
    last_event = result["event_results"][-1]

    assert first_event["description"].startswith("Gempa!")
    assert first_event["target_edge"] == [6, 28]
    assert first_event["new_weight"] == 9999.0

    assert last_event["target_edge"] == [9, 10]
    assert last_event["new_weight"] == 250.0
    assert last_event["status"] == "applied"


def test_run_mst_simulation_skips_unsupported_event(tmp_path):
    scenario = {
        "case_id": "test_unsupported_event",
        "title": "Pengujian Event Tidak Didukung",
        "description": "Skenario pengujian.",
        "nodes": [
            {"id": 0, "pos": [0, 0]},
            {"id": 1, "pos": [1, 1]},
        ],
        "edges": [
            {"from": 0, "to": 1, "weight": 10.0},
        ],
        "execution_plan": {
            "start_node": 0,
            "goal_node": 1,
            "events": [
                {
                    "id": "E1",
                    "type": "UNSUPPORTED_EVENT",
                    "target_edge": [0, 1],
                    "new_weight": 20.0,
                    "description": "Event pengujian tidak didukung.",
                }
            ],
        },
    }

    import yaml

    scenario_path = tmp_path / "unsupported_event.yaml"
    scenario_path.write_text(
        yaml.safe_dump(scenario),
        encoding="utf-8",
    )

    result = run_mst_simulation(
        str(scenario_path),
        "dynamic_hdt",
    )

    assert len(result["event_results"]) == 1

    event_result = result["event_results"][0]

    assert event_result["status"] == "skipped"
    assert event_result["description"] == (
        "Event pengujian tidak didukung."
    )
    assert event_result["target_edge"] == [0, 1]
    assert event_result["new_weight"] == 20.0
    assert event_result["elapsed_ms"] == 0.0
    assert event_result["cost"] == result["initial_cost"]

    assert result["final_mst"] == result["initial_mst"]
    assert result["final_cost"] == result["initial_cost"]
    assert result["metadata"] == {
        "case_id": "test_unsupported_event",
        "title": "Pengujian Event Tidak Didukung",
        "description": "Skenario pengujian.",
    }
