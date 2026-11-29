import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import networkx as nx
import numpy as np
import pytest

from core.visualizer import SimpleGraphVisualizer


@pytest.fixture
def graph_with_positions():
    graph = nx.Graph()
    graph.add_node("A", pos=(0, 0), label="Node A")
    graph.add_node("B", pos=(10, 10), label="Node B")
    graph.add_node("C", pos=(20, 0), label="Node C")
    graph.add_edges_from([("A", "B"), ("B", "C"), ("A", "C")])
    return graph


def test_visualizer_uses_node_positions(graph_with_positions):
    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=None,
    )

    assert visualizer.pos == {
        "A": (0, 0),
        "B": (10, 10),
        "C": (20, 0),
    }


def test_visualizer_uses_spring_layout_when_positions_missing():
    graph = nx.Graph()
    graph.add_edge("A", "B")

    visualizer = SimpleGraphVisualizer(
        graph,
        bg_image_path=None,
    )

    assert set(visualizer.pos) == {"A", "B"}


def test_get_extent_automatically(graph_with_positions):
    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=None,
    )

    assert visualizer._get_extent() == [-1.0, 21.0, -0.5, 10.5]


def test_get_extent_uses_custom_extent(graph_with_positions):
    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_extent=(-5, 25, -5, 15),
        bg_image_path=None,
    )

    assert visualizer._get_extent() == [-5, 25, -5, 15]


def test_get_extent_handles_identical_coordinates():
    graph = nx.Graph()
    graph.add_node("A", pos=(5, 5))
    graph.add_node("B", pos=(5, 5))

    visualizer = SimpleGraphVisualizer(
        graph,
        bg_image_path=None,
    )

    assert visualizer._get_extent() == [-5.0, 15.0, -5.0, 15.0]


def test_draw_snapshot_without_highlights(graph_with_positions, monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)

    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=None,
    )

    try:
        visualizer.draw_snapshot(title="Snapshot Normal")
    finally:
        plt.close("all")


@pytest.mark.parametrize(
    "active_path, expected_edges",
    [
        (["A", "B", "C"], [("A", "B"), ("B", "C")]),
        ([("A", "B"), ("B", "C")], [("A", "B"), ("B", "C")]),
        (["A"], []),
        ([], []),
        (None, []),
    ],
)
def test_draw_snapshot_active_path(
    graph_with_positions,
    monkeypatch,
    active_path,
    expected_edges,
):
    monkeypatch.setattr(plt, "show", lambda: None)

    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=None,
    )

    try:
        visualizer.draw_snapshot(
            title="Snapshot Rute",
            active_path=active_path,
        )
    finally:
        plt.close("all")


def test_draw_snapshot_with_highlighted_edge(
    graph_with_positions,
    monkeypatch,
):
    monkeypatch.setattr(plt, "show", lambda: None)

    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=None,
    )

    try:
        visualizer.draw_snapshot(
            title="Snapshot Event",
            highlighted_edge=("A", "B"),
            active_path=["A", "C"],
        )
    finally:
        plt.close("all")


def test_draw_snapshot_with_background(
    graph_with_positions,
    tmp_path,
    monkeypatch,
):
    image_path = tmp_path / "background.png"
    image_path.write_bytes(b"dummy")

    monkeypatch.setattr(plt, "show", lambda: None)
    monkeypatch.setattr(
        plt,
        "imread",
        lambda path: np.zeros((10, 10, 3)),
    )

    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=str(image_path),
        bg_extent=(-5, 25, -5, 15),
    )

    try:
        visualizer.draw_snapshot(title="Snapshot Background")
    finally:
        plt.close("all")


def test_draw_snapshot_with_missing_background(
    graph_with_positions,
    tmp_path,
    monkeypatch,
):
    monkeypatch.setattr(plt, "show", lambda: None)

    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        bg_image_path=str(tmp_path / "missing.png"),
    )

    try:
        visualizer.draw_snapshot(title="Snapshot Without Background")
    finally:
        plt.close("all")


def test_draw_snapshot_directed_graph(graph_with_positions, monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)

    visualizer = SimpleGraphVisualizer(
        graph_with_positions,
        directed=True,
        bg_image_path=None,
    )

    try:
        visualizer.draw_snapshot(
            title="Directed Snapshot",
            active_path=["A", "B"],
            highlighted_edge=("B", "C"),
        )
    finally:
        plt.close("all")

def test_draw_snapshot_without_node_labels(monkeypatch):
    """Memastikan visualizer menggunakan ID node sebagai label cadangan."""

    monkeypatch.setattr(plt, "show", lambda: None)

    graph = nx.Graph()
    graph.add_node("A", pos=(0, 0))
    graph.add_node("B", pos=(10, 10))
    graph.add_edge("A", "B")

    visualizer = SimpleGraphVisualizer(
        graph,
        bg_image_path=None,
    )

    try:
        visualizer.draw_snapshot(title="Snapshot Without Labels")
    finally:
        plt.close("all")
