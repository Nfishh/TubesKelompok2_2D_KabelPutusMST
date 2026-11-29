import yaml

from ui.services.mst_service import MSTSimulationSession


def test_session_skips_unsupported_event(tmp_path):
    scenario = {
        "metadata": {
            "case_id": "test_unsupported",
            "title": "Pengujian Event Tidak Didukung",
        },
        "topology": {
            "nodes": [
                {"id": 1, "pos": [0, 0]},
                {"id": 2, "pos": [1, 0]},
            ],
            "edges": [
                {"from": 1, "to": 2, "weight": 10},
            ],
        },
        "execution_plan": {
            "start_node": 1,
            "goal_node": 2,
            "events": [
                {
                    "id": "E1",
                    "type": "unsupported_event",
                    "description": "Event pengujian tidak didukung",
                    "target_edge": [1, 2],
                    "new_weight": 20,
                }
            ],
        },
    }

    scenario_path = tmp_path / "unsupported_event.yaml"
    scenario_path.write_text(
        yaml.safe_dump(scenario),
        encoding="utf-8",
    )

    session = MSTSimulationSession(
        str(scenario_path),
        "static_kruskal",
    )

    initial_cost = session.solver.total_cost

    snapshot = session.run_next_event()

    assert snapshot["stage"] == "E1"
    assert snapshot["event_result"]["status"] == "skipped"
    assert snapshot["event_result"]["description"] == (
        "Event pengujian tidak didukung"
    )
    assert snapshot["event_result"]["target_edge"] == [1, 2]
    assert snapshot["event_result"]["new_weight"] == 20
    assert snapshot["event_result"]["elapsed_ms"] == 0.0
    assert snapshot["event_result"]["cost"] == initial_cost

    assert session.next_event_index == 1
    assert len(session.event_results) == 1
    assert session.event_results[0]["status"] == "skipped"
    assert session.solver.total_cost == initial_cost