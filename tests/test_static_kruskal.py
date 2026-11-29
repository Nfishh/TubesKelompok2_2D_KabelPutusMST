import pytest

from core.graph_model import SpatialGraphModel
from algorithms.spanning_tree.static_kruskal import StaticKruskal


def test_write_edge_weight_raises_key_error_for_missing_edge():
    model = SpatialGraphModel()
    model.add_spatial_node("A")
    model.add_spatial_node("B")

    algorithm = StaticKruskal(model)

    with pytest.raises(
        KeyError,
        match=r"Edge \(A, B\) tidak ditemukan dalam graf\.",
    ):
        algorithm._write_edge_weight("A", "B", 5)

def test_write_edge_weight_uses_reverse_edge_direction():
    """Memastikan bobot edge dapat diperbarui melalui arah sebaliknya."""

    model = SpatialGraphModel()
    model.add_spatial_node("A")
    model.add_spatial_node("B")
    model.add_weighted_edge("B", "A", 10)

    algorithm = StaticKruskal(model)

    old_weight = algorithm._write_edge_weight("A", "B", 5)

    assert old_weight == 10.0
    assert model.nx_graph["B"]["A"]["weight"] == 5.0