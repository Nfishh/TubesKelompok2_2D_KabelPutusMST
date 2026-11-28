
import math

import networkx as nx
import pytest

from ui.services.mst_service import create_session


ALGORITHMS = [
    "static_kruskal",
    "static_prim",
    "subtree_repair",
    "dynamic_hdt",
]

SCENARIO_PATH = "cases/scenarios/case_24_kabel_putus.yaml"


@pytest.mark.parametrize("algorithm_id", ALGORITHMS)
def test_case24_mst_all_snapshots(algorithm_id):
    """Memvalidasi MST/MSF empat algoritma pada seluruh snapshot Case 24."""

    session = create_session(SCENARIO_PATH, algorithm_id)
    session.run_all_events()

    assert len(session.snapshots) == 7

    for index in range(7):
        snapshot = session.get_snapshot(index)
        graph = snapshot["graph"]

        # Bangun graf yang hanya berisi sisi aktif.
        active_graph = nx.Graph()
        active_graph.add_nodes_from(graph.nodes())

        for u, v, data in graph.edges(data=True):
            weight = float(data.get("weight", 1.0))

            if data.get("is_broken", False) or weight >= 9999:
                continue

            if not math.isfinite(weight):
                continue

            active_graph.add_edge(u, v, weight=weight)

        # Bangun graf hasil MST/MSF.
        forest = nx.Graph()
        forest.add_nodes_from(active_graph.nodes())
        forest.add_weighted_edges_from(snapshot["mst_edges"])

        # Pastikan seluruh sisi hasil MST masih aktif.
        for u, v, weight in snapshot["mst_edges"]:
            assert active_graph.has_edge(u, v), (
                f"{algorithm_id}, snapshot {index}: "
                f"sisi ({u}, {v}) tidak aktif"
            )
            assert math.isclose(
                float(weight),
                active_graph[u][v]["weight"],
                rel_tol=1e-9,
                abs_tol=1e-9,
            )

        # MST/MSF harus berupa forest tanpa siklus.
        assert nx.is_forest(forest)

        # Jumlah sisi harus sesuai jumlah komponen graf aktif.
        expected_edges = (
            active_graph.number_of_nodes()
            - nx.number_connected_components(active_graph)
        )

        assert forest.number_of_edges() == expected_edges

        # Setiap komponen graf aktif harus terhubung dalam forest.
        for component in nx.connected_components(active_graph):
            assert nx.is_connected(forest.subgraph(component))

        # Periksa total bobot.
        calculated_cost = sum(
            float(weight)
            for _, _, weight in snapshot["mst_edges"]
        )

        assert math.isclose(
            calculated_cost,
            float(snapshot["total_cost"]),
            rel_tol=1e-9,
            abs_tol=1e-9,
        )

        # Bandingkan dengan minimum spanning forest NetworkX.
        expected_forest = nx.minimum_spanning_tree(
            active_graph,
            algorithm="kruskal",
            weight="weight",
        )

        expected_cost = expected_forest.size(weight="weight")

        assert math.isclose(
            calculated_cost,
            expected_cost,
            rel_tol=1e-9,
            abs_tol=1e-9,
        ), (
            f"{algorithm_id}, snapshot {index}: "
            f"cost aktual {calculated_cost}, "
            f"cost minimum {expected_cost}"
        )
