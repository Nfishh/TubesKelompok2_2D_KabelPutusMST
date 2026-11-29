import math

import networkx as nx

from core.graph_model import SpatialGraphModel
from algorithms.spanning_tree.dynamic_hdt import DynamicHDT


def assert_valid_mst(algorithm):
    """Memastikan hasil DynamicHDT sesuai minimum spanning tree NetworkX."""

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

    actual_cost = sum(
        weight for _, _, weight in algorithm.mst_edges
    )
    expected_cost = expected.size(weight="weight")

    assert nx.is_tree(forest)
    assert forest.number_of_edges() == active_graph.number_of_nodes() - 1

    assert math.isclose(
        actual_cost,
        expected_cost,
        rel_tol=1e-9,
        abs_tol=1e-9,
    )


def test_dynamic_hdt_edge_weight_updates():
    """Memastikan DynamicHDT menangani kenaikan dan penurunan bobot sisi."""

    model = SpatialGraphModel()

    for node in ["A", "B", "C"]:
        model.add_spatial_node(node)

    model.add_weighted_edge("A", "B", 1)
    model.add_weighted_edge("B", "C", 2)
    model.add_weighted_edge("A", "C", 5)

    algorithm = DynamicHDT(model)
    algorithm.run()

    # Kondisi awal: MST menggunakan A-B dan B-C.
    assert_valid_mst(algorithm)
    assert len(algorithm.mst_edges) == 2
    assert math.isclose(algorithm.total_cost, 3.0)

    # Naikkan bobot A-B dari 1 menjadi 6.
    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 6,
    })

    assert_valid_mst(algorithm)
    assert len(algorithm.mst_edges) == 2
    assert math.isclose(algorithm.total_cost, 7.0)

    # Turunkan kembali bobot A-B dari 6 menjadi 1.
    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 1,
    })

    assert_valid_mst(algorithm)
    assert len(algorithm.mst_edges) == 2
    assert math.isclose(algorithm.total_cost, 3.0)


def test_dynamic_hdt_checks_lower_level_replacement_candidates():
    """Memastikan kandidat replacement dari level lebih rendah ikut dibandingkan."""

    model = SpatialGraphModel()

    for node in ["A", "B", "C", "D"]:
        model.add_spatial_node(node)

    model.add_weighted_edge("A", "B", 1)
    model.add_weighted_edge("B", "C", 2)
    model.add_weighted_edge("C", "D", 3)
    model.add_weighted_edge("A", "C", 8)
    model.add_weighted_edge("A", "D", 9)
    model.add_weighted_edge("B", "D", 10)

    algorithm = DynamicHDT(model)
    algorithm.run()

    # Naikkan bobot tree edge A-B sehingga perlu dicari replacement.
    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 20,
    })

    assert_valid_mst(algorithm)
    assert math.isclose(algorithm.total_cost, 13.0)
