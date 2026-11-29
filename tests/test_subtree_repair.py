import math

import networkx as nx

from core.graph_model import SpatialGraphModel
from algorithms.spanning_tree.subtree_repair import SubtreeRepair


def create_model(edges, nodes=("A", "B", "C")):
    model = SpatialGraphModel()

    for node in nodes:
        model.add_spatial_node(node)

    for u, v, weight in edges:
        model.add_weighted_edge(u, v, weight)

    return model


def edge_set(edges):
    return {
        (min(u, v), max(u, v))
        for u, v, _ in edges
    }


def assert_valid_forest(algorithm):
    """Memastikan hasil merupakan minimum spanning forest."""

    active_graph = nx.Graph()
    active_graph.add_nodes_from(algorithm.graph.nodes())

    for u, v, weight in algorithm._get_undirected_edges():
        active_graph.add_edge(u, v, weight=weight)

    forest = nx.Graph()
    forest.add_nodes_from(algorithm.graph.nodes())
    forest.add_weighted_edges_from(algorithm.mst_edges)

    assert nx.is_forest(forest)

    expected_edges = (
        active_graph.number_of_nodes()
        - nx.number_connected_components(active_graph)
    )
    assert forest.number_of_edges() == expected_edges

    for u, v, weight in algorithm.mst_edges:
        assert active_graph.has_edge(u, v)
        assert math.isclose(
            float(weight),
            active_graph[u][v]["weight"],
            rel_tol=1e-9,
            abs_tol=1e-9,
        )

    expected = nx.minimum_spanning_tree(
        active_graph,
        algorithm="kruskal",
        weight="weight",
    )

    actual_cost = sum(float(w) for _, _, w in algorithm.mst_edges)
    expected_cost = expected.size(weight="weight")

    assert math.isclose(
        actual_cost,
        expected_cost,
        rel_tol=1e-9,
        abs_tol=1e-9,
    )
    assert math.isclose(
        algorithm.total_cost,
        actual_cost,
        rel_tol=1e-9,
        abs_tol=1e-9,
    )


def test_tree_edge_increase_replaced_by_cheaper_crossing_edge():
    model = create_model([
        ("A", "B", 1),
        ("B", "C", 2),
        ("A", "C", 5),
    ])

    algorithm = SubtreeRepair(model)
    algorithm.run()

    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 6,
    })

    assert_valid_forest(algorithm)
    assert edge_set(algorithm.mst_edges) == {
        ("A", "C"),
        ("B", "C"),
    }
    assert math.isclose(algorithm.total_cost, 7.0)


def test_tree_edge_increase_without_replacement_keeps_active_edge():
    model = create_model([
        ("A", "B", 1),
    ], nodes=("A", "B"))

    algorithm = SubtreeRepair(model)
    algorithm.run()

    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 6,
    })

    assert_valid_forest(algorithm)
    assert len(algorithm.mst_edges) == 1
    assert math.isclose(algorithm.total_cost, 6.0)


def test_broken_tree_edge_without_replacement_creates_forest():
    model = create_model([
        ("A", "B", 1),
    ], nodes=("A", "B"))

    algorithm = SubtreeRepair(model)
    algorithm.run()

    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 9999,
    })

    assert algorithm.mst_edges == []
    assert math.isclose(algorithm.total_cost, 0.0)
    assert_valid_forest(algorithm)


def test_decreased_non_tree_edge_replaces_heaviest_path_edge():
    model = create_model([
        ("A", "B", 1),
        ("B", "C", 2),
        ("A", "C", 5),
    ])

    algorithm = SubtreeRepair(model)
    algorithm.run()

    algorithm.handle_dynamic_event({
        "edge": ("A", "C"),
        "new_weight": 1.5,
    })

    assert_valid_forest(algorithm)
    assert edge_set(algorithm.mst_edges) == {
        ("A", "B"),
        ("A", "C"),
    }
    assert math.isclose(algorithm.total_cost, 2.5)


def test_decreased_non_tree_edge_merges_disconnected_forest():
    model = create_model([
        ("A", "B", 1),
    ], nodes=("A", "B", "C"))

    algorithm = SubtreeRepair(model)
    algorithm.run()

    # Tambahkan sisi setelah MST awal terbentuk agar C tetap terpisah.
    model.add_weighted_edge("B", "C", 5)

    algorithm.handle_dynamic_event({
        "edge": ("B", "C"),
        "new_weight": 2,
    })

    assert_valid_forest(algorithm)
    assert edge_set(algorithm.mst_edges) == {
        ("A", "B"),
        ("B", "C"),
    }
    assert math.isclose(algorithm.total_cost, 3.0)


def test_tree_edge_decrease_updates_weight_without_changing_structure():
    model = create_model([
        ("A", "B", 2),
        ("B", "C", 3),
        ("A", "C", 5),
    ])

    algorithm = SubtreeRepair(model)
    algorithm.run()

    original_edges = edge_set(algorithm.mst_edges)

    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 0.5,
    })

    assert_valid_forest(algorithm)
    assert edge_set(algorithm.mst_edges) == original_edges
    assert math.isclose(algorithm.total_cost, 3.5)


def test_dynamic_event_initializes_mst_when_run_was_not_called():
    model = create_model([
        ("A", "B", 2),
        ("B", "C", 3),
        ("A", "C", 5),
    ])

    algorithm = SubtreeRepair(model)

    # Event dipanggil sebelum algorithm.run().
    algorithm.handle_dynamic_event({
        "edge": ("A", "B"),
        "new_weight": 1,
    })

    assert_valid_forest(algorithm)
    assert len(algorithm.mst_edges) == 2
    assert math.isclose(algorithm.total_cost, 4.0)


def test_component_from_skips_already_visited_node():
    adjacency = {
        "A": [("B", 1), ("B", 1)],
        "B": [("A", 1)],
    }

    result = SubtreeRepair._component_from("A", adjacency)

    assert result == {"A", "B"}


def test_path_edges_skips_already_visited_node():
    model = create_model([
        ("A", "B", 1),
    ], nodes=("A", "B"))

    algorithm = SubtreeRepair(model)

    adjacency = {
        "A": [("B", 1), ("B", 1)],
        "B": [("A", 1)],
    }

    result = algorithm._path_edges("A", "C", adjacency)

    assert result is None

