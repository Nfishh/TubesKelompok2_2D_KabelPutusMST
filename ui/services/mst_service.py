from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import networkx as nx
import yaml

# Import modul ini agar seluruh algoritma MST mendaftarkan dirinya ke registry.
import algorithms.spanning_tree  # noqa: F401
from algorithms.registry import AlgorithmRegistry


PROJECT_ROOT = Path(__file__).resolve().parents[2]
SCENARIO_DIR = PROJECT_ROOT / "cases" / "scenarios"


ALGORITHM_LABELS = {
    "static_kruskal": "Static Kruskal",
    "static_prim": "Static Prim",
    "subtree_repair": "Subtree Repair",
    "dynamic_hdt": "Dynamic HDT",
}


def list_scenarios() -> list[dict[str, str]]:
    """Membaca metadata skenario YAML untuk pilihan dropdown UI."""
    scenarios = []
    for path in sorted(SCENARIO_DIR.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            metadata = data.get("metadata", {})
            title = metadata.get("title") or data.get("title") or path.stem
            case_id = metadata.get("case_id") or data.get("case_id") or path.stem
            scenarios.append({
                "path": str(path),
                "title": str(title),
                "case_id": str(case_id),
            })
        except Exception:
            # File YAML yang tidak valid tidak ditampilkan sebagai skenario.
            continue
    return scenarios


def run_mst_simulation(scenario_path: str, algorithm_id: str) -> dict[str, Any]:
    """
    Menjalankan algoritma MST langsung melalui kontrak algoritma proyek.

    Catatan: SimulationRunner saat ini memakai nama initial_path/initial_cost,
    sedangkan algoritma MST mengembalikan (mst_edges, total_cost). Karena itu
    UI memanggil solver.run() dan solver.handle_dynamic_event() secara langsung
    agar hasil edge MST tidak salah diperlakukan sebagai path node.
    """
    path = Path(scenario_path)
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}

    from core.graph_model import SpatialGraphModel

    topology = data.get("topology", data)
    model = SpatialGraphModel()

    for node in topology.get("nodes", []):
        model.add_spatial_node(
            node_id=node["id"],
            label=node.get("label", f"Node {node['id']}"),
            pos=tuple(node.get("pos", (0.0, 0.0))),
        )

    for edge in topology.get("edges", []):
        model.add_weighted_edge(
            edge["from"], edge["to"], float(edge.get("weight", 1.0))
        )

    graph_before = model.nx_graph.copy()
    plan = data.get("execution_plan", {})
    solver = AlgorithmRegistry.create(algorithm_id, model)

    start = time.perf_counter()
    initial_mst, initial_cost = solver.run(
        plan.get("start_node"), plan.get("goal_node")
    )
    initial_ms = (time.perf_counter() - start) * 1000
    initial_steps = solver.step_count

    final_mst = list(initial_mst)
    final_cost = float(initial_cost)
    event_results = []
    supported = getattr(solver, "SUPPORTED_EVENT_TYPES", None)

    for event in plan.get("events", []):
        if supported is not None and event.get("type") not in supported:
            event_results.append({
                "description": event.get("description", "Event tidak didukung"),
                "status": "skipped",
                "target_edge": event.get("target_edge", []),
                "new_weight": event.get("new_weight"),
                "elapsed_ms": 0.0,
                "cost": final_cost,
            })
            continue

        event_start = time.perf_counter()
        mst, cost = solver.handle_dynamic_event({
            "edge": tuple(event["target_edge"]),
            "new_weight": float(event["new_weight"]),
            "start": plan.get("start_node"),
            "goal": plan.get("goal_node"),
        })
        elapsed = (time.perf_counter() - event_start) * 1000
        final_mst = list(mst)
        final_cost = float(cost)
        event_results.append({
            "description": event.get("description", "Dynamic event"),
            "status": "applied",
            "target_edge": list(event["target_edge"]),
            "new_weight": float(event["new_weight"]),
            "elapsed_ms": elapsed,
            "cost": final_cost,
        })

    metadata = data.get("metadata", {})
    if not metadata:
        metadata = {
            "case_id": data.get("case_id", path.stem),
            "title": data.get("title", path.stem),
            "description": data.get("description", ""),
        }

    return {
        "metadata": metadata,
        "algorithm_id": algorithm_id,
        "algorithm_name": ALGORITHM_LABELS.get(algorithm_id, algorithm_id),
        "graph_before": graph_before,
        "graph_after": model.nx_graph.copy(),
        "initial_mst": list(initial_mst),
        "final_mst": final_mst,
        "initial_cost": float(initial_cost),
        "final_cost": final_cost,
        "initial_ms": initial_ms,
        "event_results": event_results,
        "total_ms": initial_ms + sum(x["elapsed_ms"] for x in event_results),
        "initial_steps": initial_steps,
        "total_steps": solver.step_count,
        "event_steps": solver.step_count - initial_steps,
        "solver": solver,
    }


def render_graph(result: dict[str, Any], state: str = "after") -> str:
    """Render snapshot graf menjadi PNG base64 agar dapat ditampilkan di Flet."""
    import base64
    from io import BytesIO
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    graph = result["graph_before"] if state == "before" else result["graph_after"]
    mst_edges = result["initial_mst"] if state == "before" else result["final_mst"]
    event = next(
        (e for e in reversed(result["event_results"]) if e["status"] == "applied"),
        None,
    )
    failed_edge = tuple(event["target_edge"]) if event and state == "after" else None

    undirected = nx.Graph()
    undirected.add_nodes_from(graph.nodes(data=True))
    edge_map = {}
    for u, v, attrs in graph.edges(data=True):
        key = (u, v) if u <= v else (v, u)
        weight = float(attrs.get("weight", 1.0))
        if key not in edge_map or weight < edge_map[key]:
            edge_map[key] = weight
    undirected.add_edges_from((u, v, {"weight": w}) for (u, v), w in edge_map.items())

    pos = nx.get_node_attributes(undirected, "pos")
    if not pos:
        pos = nx.spring_layout(undirected, seed=7)

    fig, ax = plt.subplots(figsize=(12, 7), dpi=130)
    fig.patch.set_facecolor("#0b1220")
    ax.set_facecolor("#0b1220")

    all_edges = list(undirected.edges())
    nx.draw_networkx_edges(
        undirected, pos, ax=ax, edgelist=all_edges,
        edge_color="#46556b", width=1.2, alpha=0.75,
    )

    mst_pairs = [(u, v) for u, v, _ in mst_edges]
    if mst_pairs:
        nx.draw_networkx_edges(
            undirected, pos, ax=ax, edgelist=mst_pairs,
            edge_color="#35a7ff", width=2.7, alpha=0.98,
        )

    if failed_edge and undirected.has_edge(*failed_edge):
        nx.draw_networkx_edges(
            undirected, pos, ax=ax, edgelist=[failed_edge],
            edge_color="#ff5d73", width=3.2, style="dashed",
        )

    nx.draw_networkx_nodes(
        undirected, pos, ax=ax, node_size=330,
        node_color="#172b46", edgecolors="#56b4ff", linewidths=1.4,
    )
    labels = {
        node: attrs.get("label", str(node))
        for node, attrs in undirected.nodes(data=True)
    }
    nx.draw_networkx_labels(
        undirected, pos, labels=labels, ax=ax,
        font_size=7.2, font_color="#e6edf7", font_weight="medium",
    )

    # Bobot hanya ditampilkan untuk edge MST agar peta tidak terlalu padat.
    edge_labels = {(u, v): f"{w:g}" for u, v, w in mst_edges}
    if edge_labels:
        nx.draw_networkx_edge_labels(
            undirected, pos, edge_labels=edge_labels, ax=ax,
            font_size=6.5, font_color="#d5e7ff",
            bbox={"alpha": 0.65, "color": "#0b1220", "pad": 1},
        )

    ax.legend(
        handles=[
            Line2D([0], [0], color="#35a7ff", lw=3, label="Edge MST"),
            Line2D([0], [0], color="#46556b", lw=2, label="Edge non-MST"),
            Line2D([0], [0], color="#ff5d73", lw=3, ls="--", label="Kabel bermasalah"),
        ],
        loc="lower left", frameon=True, facecolor="#142033",
        edgecolor="#30445f", labelcolor="#e6edf7", fontsize=8,
    )
    ax.set_axis_off()
    ax.margins(0.08)
    fig.tight_layout(pad=1.0)

    buffer = BytesIO()
    fig.savefig(buffer, format="png", facecolor=fig.get_facecolor(), bbox_inches="tight")
    plt.close(fig)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def export_trace(result: dict[str, Any]) -> Path:
    solver = result["solver"]
    case_id = result["metadata"].get("case_id", "mst_simulation")
    filename = f"ui_trace_{case_id}_{result['algorithm_id']}.json"
    return solver.export_trace_json(
        filename,
        metadata={
            **result["metadata"],
            "algorithm": result["algorithm_name"],
            "total_mst_cost": result["final_cost"],
        },
    )
