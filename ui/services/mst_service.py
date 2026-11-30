from __future__ import annotations

import time
from pathlib import Path
from typing import Any
import copy

import networkx as nx
import yaml

# Import modul ini agar seluruh algoritma MST mendaftarkan dirinya ke registry.
import algorithms.spanning_tree  # noqa: F401
from algorithms.registry import AlgorithmRegistry
from core.palapa_simulator import PalapaSimulator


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


class MSTSimulationSession:
    """Mengelola satu sesi simulasi MST berbasis PalapaSimulator dengan riwayat snapshot."""

    def __init__(
        self,
        scenario_path: str,
        algorithm_id: str,
        compare_algorithms: list[str] | None = None,
    ):
        self.scenario_path = Path(scenario_path)
        self.algorithm_id = algorithm_id
        self.compare_algorithms = list(compare_algorithms or [])
        self._initialize()

    def _initialize(self):
        """Membangun ulang PalapaSimulator dan riwayat snapshot dari kondisi awal."""
        self.simulator = PalapaSimulator(
            self.scenario_path,
            algorithm_key=self.algorithm_id,
        )
        if self.compare_algorithms:
            self.simulator.set_active_algorithms(
                self.algorithm_id, self.compare_algorithms
            )
        self.model = self.simulator.model
        self.solver = self.simulator.solver
        self.plan = self.simulator.execution_plan
        self.events = self.simulator.plan_events
        self.metadata = dict(self.simulator.metadata)
        if not self.metadata:
            self.metadata = {
                "case_id": self.scenario_path.stem,
                "title": self.scenario_path.stem,
                "description": "",
            }

        self.graph_before = copy.deepcopy(self.model.nx_graph)
        self.initial_mst = list(self.simulator.mst_edges)
        self.initial_cost = float(self.simulator.initial_cost)
        self.event_results: list[dict[str, Any]] = []

        initial_ms = (
            float(self.simulator.last_benchmark[0]["elapsed_ms"])
            if self.simulator.last_benchmark
            else 0.0
        )
        self.total_ms = initial_ms

        self.snapshots: list[dict[str, Any]] = []
        self._save_snapshot(
            stage="initial",
            title="Kondisi Awal",
            event_result=None,
            elapsed_ms=initial_ms,
        )

    @property
    def next_event_index(self) -> int:
        return self.simulator.plan_cursor

    def _save_snapshot(
        self,
        stage: str,
        title: str,
        event_result: dict | None,
        elapsed_ms: float = 0.0,
    ):
        """Menyimpan snapshot independen dari kondisi graf dan MST."""
        summary = self.simulator.get_state_summary()
        snapshot = {
            "index": len(self.snapshots),
            "stage": stage,
            "title": title,
            "graph": copy.deepcopy(self.model.nx_graph),
            "mst_edges": copy.deepcopy(summary["mst_edges"]),
            "total_cost": float(summary["total_mst_cost"]),
            "event_result": copy.deepcopy(event_result),
            "elapsed_ms": float(elapsed_ms),
            "step_count": int(self.solver.step_count),
            "summary": summary,
            "benchmark": copy.deepcopy(summary["benchmark"]),
        }

        self.snapshots.append(snapshot)

    def run_next_event(self) -> dict | None:
        """Menjalankan tepat satu event berikutnya dari execution_plan via PalapaSimulator."""
        if self.is_completed:
            return None

        event = self.events[self.simulator.plan_cursor]
        event_number = self.simulator.plan_cursor + 1
        event_id = event.get("id", f"E{event_number}")
        event_type = event.get("type")
        target_edge = event.get("target_edge", [])

        supported = getattr(self.solver, "SUPPORTED_EVENT_TYPES", None)
        if supported is not None and event_type not in supported:
            self.simulator.plan_cursor += 1
            result = {
                "event_id": event_id,
                "description": event.get("description", "Event tidak didukung"),
                "status": "skipped",
                "target_edge": list(target_edge),
                "new_weight": event.get("new_weight"),
                "elapsed_ms": 0.0,
                "cost": float(self.simulator.total_cost),
            }
        else:
            step_res = self.simulator.step_execution_plan()
            if step_res is None:
                return None

            elapsed = (
                float(step_res["benchmark"][0]["elapsed_ms"])
                if step_res.get("benchmark")
                else 0.0
            )
            self.total_ms += elapsed
            result = {
                "event_id": event_id,
                "description": step_res.get("description") or "Dynamic event",
                "status": "applied",
                "target_edge": list(step_res["edge"]),
                "new_weight": float(step_res["new_weight"]),
                "action": step_res["action"],
                "elapsed_ms": elapsed,
                "cost": float(step_res["summary"]["total_mst_cost"]),
                "mst_edges": list(step_res["summary"]["mst_edges"]),
                "benchmark": list(step_res["benchmark"]),
            }

        self.event_results.append(result)
        self._save_snapshot(
            stage=event_id,
            title=f"Setelah {event_id}",
            event_result=result,
            elapsed_ms=result["elapsed_ms"],
        )

        return self.snapshots[-1]

    def trigger_random_disaster(self, disaster_type: str) -> dict | None:
        """Memutus 1 edge aktif secara acak sesuai kategori bencana dan menyimpan snapshot."""
        res = self.simulator.trigger_random_failure(disaster_type)
        if res is None:
            return None

        elapsed = (
            float(res["benchmark"][0]["elapsed_ms"])
            if res.get("benchmark")
            else 0.0
        )
        self.total_ms += elapsed

        u, v = res["edge"]
        label_u = self.model.get_node_label(u)
        label_v = self.model.get_node_label(v)
        conn_type = res.get("connection_type", "")
        reason = res.get("reason", disaster_type)
        event_id = f"B{len(self.event_results) + 1}"

        summary = self.simulator.get_state_summary()
        result = {
            "event_id": event_id,
            "description": f"{reason}: {label_u} - {label_v} putus ({conn_type})",
            "status": "applied",
            "target_edge": [u, v],
            "new_weight": float(res["new_weight"]),
            "action": "break",
            "connection_type": conn_type,
            "disaster_type": res.get("disaster_type", disaster_type),
            "reason": reason,
            "elapsed_ms": elapsed,
            "cost": float(summary["total_mst_cost"]),
            "mst_edges": list(summary["mst_edges"]),
            "benchmark": list(res.get("benchmark", [])),
        }

        self.event_results.append(result)
        self._save_snapshot(
            stage=event_id,
            title=f"{reason} ({event_id})",
            event_result=result,
            elapsed_ms=elapsed,
        )

        return self.snapshots[-1]

    def list_edges(self) -> list[dict[str, Any]]:
        """Mengembalikan daftar seluruh edge beserta status aktif/putus untuk dropdown UI."""
        edges = []
        for u, v, data in self.model.nx_graph.edges(data=True):
            weight = float(data.get("weight", 1.0))
            is_broken = bool(data.get("is_broken", False) or weight >= 9999.0)
            name_u = self.model.nx_graph.nodes[u].get("label", str(u))
            name_v = self.model.nx_graph.nodes[v].get("label", str(v))
            conn_type = data.get("connection_type", "")
            status_tag = "[PUTUS]" if is_broken else "[AKTIF]"
            edges.append({
                "key": f"{u}-{v}",
                "u": u,
                "v": v,
                "label": f"{status_tag} {name_u} - {name_v} ({conn_type})",
                "connection_type": conn_type,
                "weight": weight,
                "original_weight": float(data.get("original_weight", weight)),
                "is_broken": is_broken,
            })
        return edges

    def break_edge_manual(
        self, u: int, v: int, reason: str = "Manual"
    ) -> dict | None:
        """Memutus satu edge spesifik secara bebas dan menyimpan snapshot."""
        res = self.simulator.break_edge(u, v, reason=reason)
        if res is None:
            return None

        elapsed = (
            float(res["benchmark"][0]["elapsed_ms"])
            if res.get("benchmark")
            else 0.0
        )
        self.total_ms += elapsed

        eu, ev = res["edge"]
        label_u = self.model.get_node_label(eu)
        label_v = self.model.get_node_label(ev)
        conn_type = res.get("connection_type", "")
        event_id = f"M{len(self.event_results) + 1}"

        summary = self.simulator.get_state_summary()
        result = {
            "event_id": event_id,
            "description": f"{reason}: {label_u} - {label_v} putus ({conn_type})",
            "status": "applied",
            "target_edge": [eu, ev],
            "new_weight": float(res["new_weight"]),
            "action": "break",
            "connection_type": conn_type,
            "reason": reason,
            "elapsed_ms": elapsed,
            "cost": float(summary["total_mst_cost"]),
            "mst_edges": list(summary["mst_edges"]),
            "benchmark": list(res.get("benchmark", [])),
        }

        self.event_results.append(result)
        self._save_snapshot(
            stage=event_id,
            title=f"Putus Manual ({event_id})",
            event_result=result,
            elapsed_ms=elapsed,
        )
        return self.snapshots[-1]

    def restore_edge_manual(self, u: int, v: int) -> dict | None:
        """Memulihkan satu edge yang putus ke bobot aslinya dan menyimpan snapshot."""
        res = self.simulator.restore_edge(u, v)
        if res is None:
            return None

        elapsed = (
            float(res["benchmark"][0]["elapsed_ms"])
            if res.get("benchmark")
            else 0.0
        )
        self.total_ms += elapsed

        eu, ev = res["edge"]
        label_u = self.model.get_node_label(eu)
        label_v = self.model.get_node_label(ev)
        conn_type = res.get("connection_type", "")
        event_id = f"R{len(self.event_results) + 1}"

        summary = self.simulator.get_state_summary()
        result = {
            "event_id": event_id,
            "description": f"Pemulihan: {label_u} - {label_v} aktif kembali ({conn_type})",
            "status": "applied",
            "target_edge": [eu, ev],
            "new_weight": float(res["restored_weight"]),
            "action": "restore",
            "connection_type": conn_type,
            "reason": "Pemulihan Manual",
            "elapsed_ms": elapsed,
            "cost": float(summary["total_mst_cost"]),
            "mst_edges": list(summary["mst_edges"]),
            "benchmark": list(res.get("benchmark", [])),
        }

        self.event_results.append(result)
        self._save_snapshot(
            stage=event_id,
            title=f"Pulihkan ({event_id})",
            event_result=result,
            elapsed_ms=elapsed,
        )
        return self.snapshots[-1]

    def set_compare_algorithms(
        self, compare_algorithms: list[str] | None
    ) -> dict[str, Any]:
        """Mengatur daftar algoritma pembanding untuk benchmark real-time."""
        self.compare_algorithms = list(compare_algorithms or [])
        config = self.simulator.set_active_algorithms(
            self.algorithm_id, self.compare_algorithms
        )
        self.solver = self.simulator.solver
        if self.snapshots:
            summary = self.simulator.get_state_summary()
            self.snapshots[-1]["summary"] = summary
            self.snapshots[-1]["benchmark"] = copy.deepcopy(summary["benchmark"])
        return config

    def run_full_plan_benchmark(
        self, algorithm_keys: list[str] | None = None
    ) -> dict[str, Any]:
        """Menjalankan benchmark penuh execution_plan tanpa mengubah state simulasi aktif."""
        keys = (
            list(ALGORITHM_LABELS.keys())
            if algorithm_keys is None
            else list(algorithm_keys)
        )
        return self.simulator.run_execution_plan_benchmark(keys)

    def get_snapshot(self, index: int) -> dict:
        """Mengambil snapshot berdasarkan indeks tahap."""
        if not 0 <= index < len(self.snapshots):
            raise IndexError("Indeks snapshot tidak tersedia.")
        return self.snapshots[index]

    def run_all_events(self):
        """Menjalankan seluruh event; berguna untuk pengujian."""
        while self.run_next_event() is not None:
            pass
        return self.snapshots

    def reset(self):
        """Mengulang simulasi ke kondisi awal via PalapaSimulator."""
        self.simulator.reset_execution_plan()
        self.model = self.simulator.model
        self.solver = self.simulator.solver
        self.event_results = []
        initial_ms = (
            float(self.simulator.last_benchmark[0]["elapsed_ms"])
            if self.simulator.last_benchmark
            else 0.0
        )
        self.total_ms = initial_ms
        self.snapshots = []
        self._save_snapshot(
            stage="initial",
            title="Kondisi Awal",
            event_result=None,
            elapsed_ms=initial_ms,
        )
        return self.snapshots[0]

    @property
    def is_completed(self) -> bool:
        return self.simulator.plan_cursor >= len(self.events)

    def to_result(self) -> dict[str, Any]:
        """Menghasilkan struktur kompatibel dengan fungsi visualisasi lama."""
        latest = self.snapshots[-1]

        return {
            "metadata": self.metadata,
            "algorithm_id": self.algorithm_id,
            "algorithm_name": ALGORITHM_LABELS.get(
                self.algorithm_id, self.algorithm_id
            ),
            "graph_before": self.graph_before,
            "graph_after": latest["graph"],
            "initial_mst": list(self.initial_mst),
            "final_mst": list(latest["mst_edges"]),
            "initial_cost": self.initial_cost,
            "final_cost": latest["total_cost"],
            "initial_ms": self.snapshots[0]["elapsed_ms"],
            "event_results": list(self.event_results),
            "total_ms": self.total_ms,
            "initial_steps": self.snapshots[0]["step_count"],
            "total_steps": self.solver.step_count,
            "event_steps": (
                self.solver.step_count
                - self.snapshots[0]["step_count"]
            ),
            "solver": self.solver,
            "snapshots": self.snapshots,
        }


def create_session(
    scenario_path: str,
    algorithm_id: str,
    compare_algorithms: list[str] | None = None,
) -> MSTSimulationSession:
    """Factory untuk membuat sesi simulasi MST."""
    return MSTSimulationSession(
        scenario_path,
        algorithm_id,
        compare_algorithms=compare_algorithms,
    )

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
    """
    Render graf menjadi PNG base64.

    Mendukung dua format:
    1. Hasil simulasi lama: graph_before / graph_after.
    2. Snapshot MSTSimulationSession: graph / mst_edges.
    """
    import base64
    from io import BytesIO

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    # Format snapshot langsung dari MSTSimulationSession.
    if "graph" in result and "mst_edges" in result:
        graph = result["graph"]
        mst_edges = result["mst_edges"]

    # Format hasil simulasi lama.
    else:
        if state == "before":
            graph = result["graph_before"]
            mst_edges = result["initial_mst"]
        else:
            graph = result["graph_after"]
            mst_edges = result["final_mst"]

    # Bentuk graf tak berarah untuk visualisasi.
    undirected = nx.Graph()
    undirected.add_nodes_from(
        (node, dict(attrs))
        for node, attrs in graph.nodes(data=True)
    )

    edge_map = {}

    for u, v, attrs in graph.edges(data=True):
        key = frozenset((u, v))
        weight = float(attrs.get("weight", 1.0))
        is_broken = (
            attrs.get("is_broken", False)
            or weight >= 9999.0
        )
        conn_type = str(attrs.get("connection_type", ""))

        if key not in edge_map:
            edge_map[key] = {
                "u": u,
                "v": v,
                "weight": weight,
                "is_broken": is_broken,
                "connection_type": conn_type,
            }
        else:
            # Jika terdapat representasi dua arah, prioritaskan
            # status putus jika salah satu arah menyatakannya.
            current = edge_map[key]
            current["is_broken"] = (
                current["is_broken"] or is_broken
            )
            current["weight"] = min(
                current["weight"], weight
            )
            if not current["connection_type"] and conn_type:
                current["connection_type"] = conn_type

    active_edges = []
    broken_edges = []

    for edge in edge_map.values():
        u = edge["u"]
        v = edge["v"]

        undirected.add_edge(
            u,
            v,
            weight=edge["weight"],
            is_broken=edge["is_broken"],
            connection_type=edge["connection_type"],
        )

        if edge["is_broken"]:
            broken_edges.append((u, v))
        else:
            active_edges.append((u, v))

    # Posisi node berasal dari data skenario.
    pos = nx.get_node_attributes(undirected, "pos")

    if not pos:
        pos = nx.spring_layout(undirected, seed=7)

    fig, ax = plt.subplots(figsize=(12, 7), dpi=130)
    fig.patch.set_facecolor("#0b1220")
    ax.set_facecolor("#0b1220")

    # Edge aktif non-MST (bedakan microwave putus-titik vs kabel solid).
    backup_solid = [
        (u, v) for u, v in active_edges
        if undirected[u][v].get("connection_type") != "Radio Microwave"
    ]
    backup_microwave = [
        (u, v) for u, v in active_edges
        if undirected[u][v].get("connection_type") == "Radio Microwave"
    ]

    if backup_solid:
        nx.draw_networkx_edges(
            undirected,
            pos,
            ax=ax,
            edgelist=backup_solid,
            edge_color="#46556b",
            width=1.2,
            alpha=0.75,
        )
    if backup_microwave:
        nx.draw_networkx_edges(
            undirected,
            pos,
            ax=ax,
            edgelist=backup_microwave,
            edge_color="#7a7052",
            width=1.3,
            style="dotted",
            alpha=0.75,
        )

    # Edge MST dibedakan berdasarkan jenis koneksi (OSP Laut / OSP Darat / Microwave).
    mst_laut = []
    mst_darat = []
    mst_microwave = []
    mst_other = []

    for u, v, _ in mst_edges:
        if not (
            undirected.has_edge(u, v)
            and not undirected[u][v].get("is_broken", False)
        ):
            continue
        ctype = undirected[u][v].get("connection_type", "")
        if ctype.startswith("OSP Laut"):
            mst_laut.append((u, v))
        elif ctype == "OSP Darat":
            mst_darat.append((u, v))
        elif ctype == "Radio Microwave":
            mst_microwave.append((u, v))
        else:
            mst_other.append((u, v))

    if mst_laut or mst_other:
        nx.draw_networkx_edges(
            undirected,
            pos,
            ax=ax,
            edgelist=mst_laut + mst_other,
            edge_color="#35a7ff",
            width=2.8,
            alpha=0.98,
        )
    if mst_darat:
        nx.draw_networkx_edges(
            undirected,
            pos,
            ax=ax,
            edgelist=mst_darat,
            edge_color="#35c48d",
            width=2.8,
            alpha=0.98,
        )
    if mst_microwave:
        nx.draw_networkx_edges(
            undirected,
            pos,
            ax=ax,
            edgelist=mst_microwave,
            edge_color="#f3c969",
            width=2.6,
            style="dotted",
            alpha=0.98,
        )

    # Kabel yang benar-benar putus pada snapshot.
    if broken_edges:
        nx.draw_networkx_edges(
            undirected,
            pos,
            ax=ax,
            edgelist=broken_edges,
            edge_color="#ff5d73",
            width=3.2,
            style="dashed",
        )

    # Node.
    nx.draw_networkx_nodes(
        undirected,
        pos,
        ax=ax,
        node_size=500,
        node_color="#172b46",
        edgecolors="#56b4ff",
        linewidths=1.4,
    )

    labels = {
        node: attrs.get("label", str(node))
        for node, attrs in undirected.nodes(data=True)
    }

    nx.draw_networkx_labels(
        undirected,
        pos,
        labels=labels,
        ax=ax,
        font_size=5.5,
        font_color="#e6edf7",
        font_weight="bold",
    )

    #tidak perlu cetak edge weight karena sudah ada di tooltip
    # Bobot edge MST.
    # edge_labels = {
    #     (u, v): f"{weight:g}"
    #     for u, v, weight in mst_edges
    #     if undirected.has_edge(u, v)
    #     and not undirected[u][v].get("is_broken", False)
    # }

    # if edge_labels:
    #     nx.draw_networkx_edge_labels(
    #         undirected,
    #         pos,
    #         edge_labels=edge_labels,
    #         ax=ax,
    #         font_size=6.5,
    #         font_color="#d5e7ff",
    #         bbox={
    #             "alpha": 0.65,
    #             "color": "#0b1220",
    #             "pad": 1,
    #         },
    #     )

    ax.legend(
        handles=[
            Line2D(
                [0], [0],
                color="#35a7ff",
                lw=3,
                label="MST · OSP Laut",
            ),
            Line2D(
                [0], [0],
                color="#35c48d",
                lw=3,
                label="MST · OSP Darat",
            ),
            Line2D(
                [0], [0],
                color="#f3c969",
                lw=3,
                ls=":",
                label="MST · Radio Microwave",
            ),
            Line2D(
                [0], [0],
                color="#46556b",
                lw=2,
                label="Jalur cadangan (Non-MST)",
            ),
            Line2D(
                [0], [0],
                color="#ff5d73",
                lw=3,
                ls="--",
                label="Kabel / Menara putus",
            ),
        ],
        loc="lower left",
        frameon=True,
        facecolor="#142033",
        edgecolor="#30445f",
        labelcolor="#e6edf7",
        fontsize=8,
    )

    ax.set_axis_off()
    ax.margins(0.08)
    fig.tight_layout(pad=1.0)

    buffer = BytesIO()
    fig.savefig(
        buffer,
        format="png",
        facecolor=fig.get_facecolor(),
        bbox_inches="tight",
    )
    plt.close(fig)

    return base64.b64encode(
        buffer.getvalue()
    ).decode("ascii")




def export_trace(result: dict[str, Any]) -> Path:
    solver = result["solver"]

    case_id = result["metadata"].get(
        "case_id", "mst_simulation"
    )

    filename = (
        f"ui_trace_{case_id}_{result['algorithm_id']}.json"
    )

    # Pertahankan kompatibilitas untuk hasil simulasi lama.
    if not result.get("snapshots"):
        return solver.export_trace_json(
            filename,
            metadata={
                **result["metadata"],
                "algorithm": result["algorithm_name"],
                "total_mst_cost": result["final_cost"],
            },
        )

    from core.graph_model import SpatialGraphModel

    # Ambil topologi dari graf awal, bukan model yang sudah berubah.
    initial_model = SpatialGraphModel(
        copy.deepcopy(result["graph_before"])
    )
    initial_topology = initial_model.get_topology_dict()

    # Siapkan seluruh riwayat snapshot untuk JSON.
    simulation_history = []

    for snapshot in result["snapshots"]:
        snapshot_model = SpatialGraphModel(
            copy.deepcopy(snapshot["graph"])
        )

        simulation_history.append({
            "index": snapshot["index"],
            "stage": snapshot["stage"],
            "title": snapshot["title"],
            "topology": snapshot_model.get_topology_dict(),
            "mst_edges": snapshot["mst_edges"],
            "total_cost": snapshot["total_cost"],
            "event_result": snapshot["event_result"],
            "elapsed_ms": snapshot["elapsed_ms"],
            "step_count": snapshot["step_count"],
        })

    return solver.export_trace_json(
        filename,
        metadata={
            **result["metadata"],
            "algorithm": result["algorithm_name"],
            "total_mst_cost": result["final_cost"],
            "initial_topology": initial_topology,
            "simulation_history": simulation_history,
            "event_results": result["event_results"],
        },
    )
