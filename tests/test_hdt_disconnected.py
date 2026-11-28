import math

import networkx as nx

from core.graph_model import SpatialGraphModel
from algorithms.spanning_tree.dynamic_hdt import DynamicHDT


def assert_valid_mst_forest(algorithm):
    """Memastikan hasil DynamicHDT valid sebagai minimum spanning forest."""

    active_graph = nx.Graph()
    active_graph.add_nodes_from(algorithm.graph.nodes())

    for u, v, weight in algorithm._get_undirected_edges():
        active_graph.add_edge(u, v, weight=weight)

    expected = nx.minimum_spanning_tree(
        active_graph,
        algorithm="kruskal",
        weight="weight",
    )

    forest = nx.Graph()
    forest.add_nodes_from(algorithm.graph.nodes())
    forest.add_weighted_edges_from(algorithm.mst_edges)

    expected_edges = (
        active_graph.number_of_nodes()
        - nx.number_connected_components(active_graph)
    )

    actual_cost = sum(
        weight for _, _, weight in algorithm.mst_edges
    )
    expected_cost = expected.size(weight="weight")

    assert nx.is_forest(forest)
    assert forest.number_of_edges() == expected_edges

    assert math.isclose(
        actual_cost,
        expected_cost,
        rel_tol=1e-9,
        abs_tol=1e-9,
    )

    for component in nx.connected_components(active_graph):
        assert nx.is_connected(forest.subgraph(component))


def test_dynamic_hdt_bridge_break_and_restore():
    """Memastikan DynamicHDT memperbarui forest saat kabel putus dan pulih."""

    model = SpatialGraphModel()

    for node in ["A", "B", "C", "D"]:
        model.add_spatial_node(node)

    model.add_weighted_edge("A", "B", 1)
    model.add_weighted_edge("B", "C", 2)
    model.add_weighted_edge("C", "D", 3)

    algorithm = DynamicHDT(model)
    algorithm.run()

    # Kondisi awal: seluruh graf terhubung.
    assert_valid_mst_forest(algorithm)
    assert len(algorithm.mst_edges) == 3

    # Putuskan kabel B-C dengan menaikkan bobot menjadi 9999.
    algorithm.handle_dynamic_event({
        "edge": ("B", "C"),
        "new_weight": 9999,
    })

    assert_valid_mst_forest(algorithm)
    assert len(algorithm.mst_edges) == 2

    # Pulihkan kabel B-C ke bobot awal.
    algorithm.handle_dynamic_event({
        "edge": ("B", "C"),
        "new_weight": 2,
    })

    assert_valid_mst_forest(algorithm)
    assert len(algorithm.mst_edges) == 3