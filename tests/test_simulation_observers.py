from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from core.simulation_observers import (
    ConsoleReportObserver,
    TraceExportObserver,
    VisualizerSnapshotObserver,
)


def make_result():
    return SimpleNamespace(
        metadata={
            "title": "Kasus Pengujian",
            "case_id": "case_test",
        },
        algorithm_name="DynamicHDT",
        initial_path=["A", "B", "C"],
        initial_cost=10,
    )


def make_reroute():
    return SimpleNamespace(
        description="Kabel A-B putus",
        path=["A", "C"],
        cost=15,
        target_edge=("A", "B"),
    )


def test_console_observer_initial_route(capsys):
    observer = ConsoleReportObserver()
    observer.on_initial_route(make_result())

    output = capsys.readouterr().out

    assert "RUNNING SIMULATION" in output
    assert "DynamicHDT" in output
    assert "A" in output
    assert "10" in output


def test_console_observer_reroute(capsys):
    observer = ConsoleReportObserver()
    observer.on_reroute(make_result(), make_reroute())

    output = capsys.readouterr().out

    assert "EVENT INJECTED" in output
    assert "Kabel A-B putus" in output
    assert "15" in output


def test_console_observer_event_skipped(capsys):
    observer = ConsoleReportObserver()
    event = {"type": "edge_failure"}

    observer.on_event_skipped(make_result(), event)

    output = capsys.readouterr().out

    assert "EVENT SKIPPED" in output
    assert "edge_failure" in output
    assert "DynamicHDT" in output


@patch("core.simulation_observers.SimpleGraphVisualizer")
def test_visualizer_observer_initial_route(mock_visualizer):
    graph = MagicMock()
    observer = VisualizerSnapshotObserver(graph)

    observer.on_initial_route(make_result())

    mock_visualizer.assert_called_once_with(graph)
    mock_visualizer.return_value.draw_snapshot.assert_called_once()

    kwargs = mock_visualizer.return_value.draw_snapshot.call_args.kwargs

    assert "Kondisi Normal" in kwargs["title"]
    assert kwargs["active_path"] == ["A", "B", "C"]


@patch("core.simulation_observers.SimpleGraphVisualizer")
def test_visualizer_observer_reroute(mock_visualizer):
    observer = VisualizerSnapshotObserver(MagicMock())

    observer.on_reroute(make_result(), make_reroute())

    kwargs = mock_visualizer.return_value.draw_snapshot.call_args.kwargs

    assert "Kabel A-B putus" in kwargs["title"]
    assert kwargs["active_path"] == ["A", "C"]
    assert kwargs["highlighted_edge"] == ("A", "B")


def test_trace_export_observer(capsys):
    solver = MagicMock()
    solver.export_trace_json.return_value = "output/output_case_test.json"

    observer = TraceExportObserver(solver)
    observer.on_complete(make_result())

    solver.export_trace_json.assert_called_once_with(
        "output_case_test.json",
        metadata={
            "title": "Kasus Pengujian",
            "case_id": "case_test",
            "algorithm": "DynamicHDT",
        },
    )

    output = capsys.readouterr().out
    assert "SUCCESS" in output
    assert "output/output_case_test.json" in output
