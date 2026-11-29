from pathlib import Path

from ui.services.mst_service import create_session


SCENARIO_PATH = (
    Path("cases")
    / "scenarios"
    / "case_24_kabel_putus.yaml"
)


def create_test_session():
    return create_session(str(SCENARIO_PATH), "dynamic_hdt")


def test_session_starts_at_initial_snapshot():
    session = create_test_session()

    assert session.next_event_index == 0
    assert len(session.snapshots) == 1
    assert session.snapshots[0]["stage"] == "initial"
    assert session.event_results == []
    assert not session.is_completed


def test_run_next_event_processes_only_one_event():
    session = create_test_session()

    snapshot = session.run_next_event()

    assert snapshot is not None
    assert session.next_event_index == 1
    assert len(session.snapshots) == 2
    assert len(session.event_results) == 1
    assert snapshot["stage"] == "E1"

def test_old_snapshot_remains_unchanged_after_next_event():
    session = create_test_session()

    initial_snapshot = session.get_snapshot(0)
    initial_graph = initial_snapshot["graph"].copy()

    session.run_next_event()

    current_initial_graph = session.get_snapshot(0)["graph"]

    assert set(current_initial_graph.nodes) == set(initial_graph.nodes)
    assert set(current_initial_graph.edges) == set(initial_graph.edges)

    assert session.next_event_index == 1

def test_get_old_snapshot_does_not_advance_event_progress():
    session = create_test_session()

    old_snapshot = session.get_snapshot(0)

    assert old_snapshot["stage"] == "initial"
    assert session.next_event_index == 0

    session.run_next_event()

    assert session.next_event_index == 1
    assert session.snapshots[-1]["stage"] == "E1"


def test_reset_returns_session_to_initial_state():
    session = create_test_session()
    session.run_next_event()
    session.run_next_event()

    session.reset()

    assert session.next_event_index == 0
    assert len(session.snapshots) == 1
    assert session.snapshots[0]["stage"] == "initial"
    assert session.event_results == []
    assert not session.is_completed
