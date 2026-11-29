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


def test_get_snapshot_raises_error_for_invalid_index():
    import pytest

    session = create_test_session()

    with pytest.raises(IndexError, match="Indeks snapshot tidak tersedia."):
        session.get_snapshot(-1)

    with pytest.raises(IndexError, match="Indeks snapshot tidak tersedia."):
        session.get_snapshot(len(session.snapshots))

def test_dynamic_events_update_edge_metadata():
    session = create_test_session()

    # E1: kabel (6, 28) diputus.
    session.run_next_event()

    broken_edge = session.model.get_edge_data(6, 28)

    assert broken_edge["weight"] == 9999.0
    assert broken_edge["is_broken"] is True
    assert broken_edge["broken_reason"] == "Dynamic event"
    assert broken_edge["original_weight"] == 205.0

    # Lewati E2 dan E3 agar sampai ke E4.
    session.run_next_event()
    session.run_next_event()

    # E4: kabel (6, 28) diperbaiki.
    session.run_next_event()

    restored_edge = session.model.get_edge_data(6, 28)

    assert restored_edge["weight"] == 205.0
    assert restored_edge["is_broken"] is False
    assert restored_edge["broken_reason"] is None
    assert restored_edge["original_weight"] == 205.0

def test_all_six_events_update_edges_cumulatively():
    session = create_test_session()

    expected_states = [
        # E1
        (True, False, False),
        # E2
        (True, True, False),
        # E3
        (True, True, True),
        # E4
        (False, True, True),
        # E5
        (False, False, True),
        # E6
        (False, False, False),
    ]

    edges = [(6, 28), (33, 34), (9, 10)]

    for event_number, expected in enumerate(expected_states, start=1):
        snapshot = session.run_next_event()

        assert snapshot is not None
        assert snapshot["stage"] == f"E{event_number}"
        assert session.next_event_index == event_number

        actual = tuple(
            session.model.get_edge_data(u, v)["is_broken"]
            for u, v in edges
        )

        assert actual == expected

    assert session.is_completed
    assert len(session.snapshots) == 7
    assert len(session.event_results) == 6

def test_reset_restores_graph_and_edge_metadata():
    session = create_test_session()

    initial_graph = session.model.nx_graph.copy()

    session.run_all_events()
    session.reset()

    reset_graph = session.model.nx_graph

    assert set(reset_graph.nodes) == set(initial_graph.nodes)
    assert set(reset_graph.edges) == set(initial_graph.edges)

    for u, v, initial_data in initial_graph.edges(data=True):
        reset_data = reset_graph[u][v]

        assert reset_data["weight"] == initial_data["weight"]
        assert reset_data["original_weight"] == initial_data["original_weight"]
        assert reset_data["is_broken"] is False
        assert reset_data["broken_reason"] is None

    assert session.next_event_index == 0
    assert session.event_results == []
    assert len(session.snapshots) == 1
    assert session.snapshots[0]["stage"] == "initial"
    assert not session.is_completed