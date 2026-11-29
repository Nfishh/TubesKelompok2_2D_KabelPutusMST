import pytest

from core.graph_model import SpatialGraphModel
from algorithms.spanning_tree.static_prim import StaticPrim


def test_write_edge_weight_raises_key_error_for_missing_edge():
    """Memastikan KeyError muncul jika edge tidak ditemukan."""

    model = SpatialGraphModel()
    model.add_spatial_node("A")
    model.add_spatial_node("B")

    algorithm = StaticPrim(model)

    with pytest.raises(
        KeyError,
        match=r"Edge \(A, B\) tidak ditemukan dalam graf\.",
    ):
        algorithm._write_edge_weight("A", "B", 5)

def test_write_edge_weight_uses_reverse_edge_direction():
    """Memastikan edge dapat diperbarui melalui arah sebaliknya."""

    model = SpatialGraphModel()
    model.add_spatial_node("A")
    model.add_spatial_node("B")
    model.add_weighted_edge("B", "A", 10)

    algorithm = StaticPrim(model)

    old_weight = algorithm._write_edge_weight(
        "A", "B", 5, reason="Pengujian kabel"
    )

    assert old_weight == 10.0
    assert model.nx_graph["B"]["A"]["weight"] == 5.0
    assert model.nx_graph["B"]["A"]["is_broken"] is False
    assert model.nx_graph["B"]["A"]["broken_reason"] is None

def test_prim_skips_heap_edge_when_both_nodes_are_unvisited(monkeypatch):
    """Memastikan edge heap yang tidak terhubung ke node visited dilewati."""

    model = SpatialGraphModel()
    model.add_spatial_node("A")
    model.add_spatial_node("B")
    model.add_weighted_edge("A", "B", 5)

    algorithm = StaticPrim(model)

    def fake_heappush(queue, item):
        queue.append((1.0, "X", "Y"))

    monkeypatch.setattr(
        "algorithms.spanning_tree.static_prim.heapq.heappush",
        fake_heappush,
    )

    mst_edges, total_cost = algorithm.run()

    assert mst_edges == []
    assert total_cost == 0.0