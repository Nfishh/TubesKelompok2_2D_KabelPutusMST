from pathlib import Path
import math

import networkx as nx
import pytest

from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR, DEFAULT_ALGORITHM, SCENARIO_FILE_PATTERNS

def _discover_scenario_files() -> list:
    files = []
    for pattern in SCENARIO_FILE_PATTERNS:
        files.extend(CASES_DIR.glob(pattern))
    return sorted(set(files))


def _build_active_graph(model):
    """Membangun graf tak berarah yang hanya berisi edge aktif."""
    G = model.nx_graph
    active_graph = nx.Graph()
    active_graph.add_nodes_from(G.nodes)

    for u, v, data in G.edges(data=True):
        weight = float(data.get("weight", 1.0))

        if data.get("is_broken", False) or weight >= 9999.0:
            continue

        if not math.isfinite(weight):
            continue

        # Jika ada edge dua arah, gunakan bobot terkecil.
        if active_graph.has_edge(u, v):
            active_graph[u][v]["weight"] = min(
                active_graph[u][v]["weight"], weight
            )
        else:
            active_graph.add_edge(u, v, weight=weight)

    return active_graph


def _validate_mst_result(model, mst_edges, total_cost, scenario_name):
    """Memvalidasi struktur, spanning, dan optimalitas MST/MSF."""

    assert isinstance(mst_edges, list), (
        f"{scenario_name}: hasil MST harus berupa list edge"
    )

    active_graph = _build_active_graph(model)

    forest = nx.Graph()
    forest.add_nodes_from(active_graph.nodes)

    calculated_cost = 0.0

    for edge in mst_edges:
        assert isinstance(edge, (tuple, list)) and len(edge) == 3, (
            f"{scenario_name}: format edge MST tidak valid: {edge}"
        )

        u, v, weight = edge

        assert active_graph.has_edge(u, v), (
            f"{scenario_name}: edge MST ({u}, {v}) tidak aktif"
        )

        assert not forest.has_edge(u, v), (
            f"{scenario_name}: edge ({u}, {v}) muncul lebih dari sekali"
        )

        forest.add_edge(u, v, weight=float(weight))
        calculated_cost += float(weight)

    # MST/MSF tidak boleh memiliki siklus.
    assert nx.is_forest(forest), (
        f"{scenario_name}: hasil MST/MSF mengandung siklus"
    )

    # Jumlah edge = jumlah node - jumlah komponen terhubung.
    component_count = nx.number_connected_components(active_graph)
    expected_edge_count = len(active_graph.nodes) - component_count

    assert len(mst_edges) == expected_edge_count, (
        f"{scenario_name}: jumlah edge salah. "
        f"Aktual={len(mst_edges)}, Expected={expected_edge_count}"
    )

    # Setiap komponen aktif harus terhubung sepenuhnya dalam hasil MSF.
    active_components = {
        frozenset(component)
        for component in nx.connected_components(active_graph)
    }
    forest_components = {
        frozenset(component)
        for component in nx.connected_components(forest)
    }

    assert active_components == forest_components, (
        f"{scenario_name}: hasil MST/MSF tidak mencakup seluruh komponen graf"
    )

    # Total bobot harus sama dengan jumlah bobot edge.
    assert math.isclose(
        float(total_cost),
        calculated_cost,
        rel_tol=1e-9,
        abs_tol=1e-9,
    ), (
        f"{scenario_name}: total cost tidak sesuai. "
        f"Aktual={total_cost}, hasil perhitungan={calculated_cost}"
    )

    # Bandingkan dengan MST referensi NetworkX untuk memastikan optimal.
    expected_forest = nx.minimum_spanning_tree(
        active_graph,
        algorithm="kruskal",
        weight="weight",
    )
    expected_cost = sum(
        data["weight"]
        for _, _, data in expected_forest.edges(data=True)
    )

    assert math.isclose(
        float(total_cost),
        expected_cost,
        rel_tol=1e-9,
        abs_tol=1e-9,
    ), (
        f"{scenario_name}: hasil bukan MST/MSF minimum. "
        f"Aktual={total_cost}, Expected={expected_cost}"
    )


SCENARIO_FILES = _discover_scenario_files()


@pytest.mark.parametrize("yaml_path", SCENARIO_FILES, ids=lambda p: p.stem)
def test_scenario_pipeline_contract(yaml_path: Path):
    """Audit kontrak data-driven: load, build, MST, event, dan trace."""

    loader = ScenarioLoader(yaml_path)

    metadata = loader.get_metadata()
    assert metadata.get("case_id"), (
        f"{yaml_path.name}: case_id tidak ditemukan"
    )
    assert metadata.get("title"), (
        f"{yaml_path.name}: title tidak ditemukan"
    )

    plan = loader.get_execution_plan()
    assert "start_node" in plan, (
        f"{yaml_path.name}: start_node tidak ditemukan"
    )
    assert "goal_node" in plan, (
        f"{yaml_path.name}: goal_node tidak ditemukan"
    )

    model = loader.build_graph_model()
    G = model.nx_graph

    assert len(G.nodes) > 0, f"{yaml_path.name}: graf tanpa node"
    assert len(G.edges) > 0, f"{yaml_path.name}: graf tanpa edge"

    assert plan["start_node"] in G.nodes, (
        f"{yaml_path.name}: start_node tidak ada di graf"
    )
    assert plan["goal_node"] in G.nodes, (
        f"{yaml_path.name}: goal_node tidak ada di graf"
    )

    solver = AlgorithmRegistry.create(DEFAULT_ALGORITHM, model)

    # Pengujian MST awal.
    mst_edges, total_cost = solver.run(
        plan["start_node"],
        plan["goal_node"],
    )

    _validate_mst_result(
        model,
        mst_edges,
        total_cost,
        f"{yaml_path.name} - MST awal",
    )

    supported_types = getattr(solver, "SUPPORTED_EVENT_TYPES", None)

    # Pengujian setiap event secara berurutan.
    for idx, event in enumerate(plan.get("events", []), 1):
        assert event.get("type"), (
            f"{yaml_path.name}: event #{idx} tanpa 'type'"
        )
        assert event.get("description"), (
            f"{yaml_path.name}: event #{idx} tanpa 'description'"
        )

        if supported_types is not None and event["type"] not in supported_types:
            if "target_edge" in event:
                u, v = event["target_edge"]
                assert G.has_edge(u, v) or G.has_edge(v, u), (
                    f"{yaml_path.name}: event #{idx} menunjuk "
                    f"edge ({u}, {v}) yang tidak ada"
                )

            if "target_node" in event:
                assert event["target_node"] in G.nodes, (
                    f"{yaml_path.name}: event #{idx} menunjuk "
                    f"node {event['target_node']} yang tidak ada"
                )

            continue

        event_data = {
            "edge": tuple(event["target_edge"]),
            "new_weight": event["new_weight"],
            "start": plan["start_node"],
            "goal": plan["goal_node"],
        }

        new_mst_edges, new_cost = solver.handle_dynamic_event(event_data)

        _validate_mst_result(
            model,
            new_mst_edges,
            new_cost,
            f"{yaml_path.name} - setelah event #{idx}",
        )

    # Pemeriksaan delta log.
    assert solver.step_count > 0, (
        f"{yaml_path.name}: delta log kosong"
    )
    assert len(solver.delta_logs) == solver.step_count, (
        f"{yaml_path.name}: jumlah log tidak sinkron dengan step_count"
    )

def test_build_active_graph_skips_non_finite_weight():
    """Memastikan edge dengan bobot non-finite tidak dimasukkan."""

    from types import SimpleNamespace

    graph = nx.Graph()
    graph.add_edge("A", "B", weight=float("nan"))
    graph.add_edge("B", "C", weight=2.0)

    model = SimpleNamespace(nx_graph=graph)

    active_graph = _build_active_graph(model)

    assert not active_graph.has_edge("A", "B")
    assert active_graph.has_edge("B", "C")


def test_build_active_graph_keeps_minimum_duplicate_edge_weight():
    """Memastikan bobot terkecil dipilih untuk edge yang sama."""

    from types import SimpleNamespace

    graph = nx.MultiGraph()
    graph.add_edge("A", "B", weight=10.0)
    graph.add_edge("A", "B", weight=5.0)

    model = SimpleNamespace(nx_graph=graph)

    active_graph = _build_active_graph(model)

    assert active_graph["A"]["B"]["weight"] == 5.0
