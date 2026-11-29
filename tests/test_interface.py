from typing import List, Tuple, Dict, Any, Protocol, runtime_checkable

from core.interface import (
    IGraphAlgorithm,
    ITraceable,
    IGraphVisualizer,
)


def test_interfaces_are_protocols():
    assert issubclass(IGraphAlgorithm, Protocol)
    assert issubclass(ITraceable, Protocol)
    assert issubclass(IGraphVisualizer, Protocol)


def test_graph_algorithm_protocol_methods():
    assert callable(IGraphAlgorithm.run)
    assert callable(IGraphAlgorithm.handle_dynamic_event)


def test_traceable_protocol_methods():
    assert callable(ITraceable.log_step)
    assert callable(ITraceable.export_trace_json)


def test_graph_visualizer_protocol_methods():
    assert callable(IGraphVisualizer.draw_snapshot)


def test_graph_algorithm_implementation():
    class DummyAlgorithm:
        def run(self, start_node: int, goal_node: int) -> Tuple[List[int], float]:
            return [start_node, goal_node], 10.0

        def handle_dynamic_event(
            self,
            event_data: Dict[str, Any],
        ) -> Tuple[List[int], float]:
            return ["A", "C"], 15.0

    algorithm = DummyAlgorithm()

    assert algorithm.run(1, 2) == ([1, 2], 10.0)
    assert algorithm.handle_dynamic_event({}) == (["A", "C"], 15.0)


def test_traceable_implementation():
    class DummyTraceable:
        def log_step(
            self,
            event_type: str,
            state_mutations: Dict[str, Any],
        ) -> None:
            self.last_event = (event_type, state_mutations)

        def export_trace_json(
            self,
            filename: str,
            metadata: Dict[str, Any] = None,
        ) -> Any:
            return {
                "filename": filename,
                "metadata": metadata,
            }

    traceable = DummyTraceable()
    traceable.log_step("edge_failure", {"edge": ("A", "B")})

    assert traceable.last_event == (
        "edge_failure",
        {"edge": ("A", "B")},
    )

    assert traceable.export_trace_json(
        "trace.json",
        {"algorithm": "DynamicHDT"},
    ) == {
        "filename": "trace.json",
        "metadata": {"algorithm": "DynamicHDT"},
    }


def test_graph_visualizer_implementation():
    class DummyVisualizer:
        def draw_snapshot(
            self,
            title: str,
            active_path: List[int] = None,
            highlighted_edge: Tuple[int, int] = None,
        ) -> None:
            self.last_snapshot = (
                title,
                active_path,
                highlighted_edge,
            )

    visualizer = DummyVisualizer()
    visualizer.draw_snapshot(
        "Test Snapshot",
        [1, 2, 3],
        (1, 2),
    )

    assert visualizer.last_snapshot == (
        "Test Snapshot",
        [1, 2, 3],
        (1, 2),
    )
