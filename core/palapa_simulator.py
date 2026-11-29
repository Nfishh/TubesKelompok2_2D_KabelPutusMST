import random
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

import networkx as nx

import algorithms  # noqa: F401 - memastikan seluruh algoritma terdaftar di AlgorithmRegistry
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from core.graph_model import SpatialGraphModel


class PalapaSimulator:
    """Controller simulasi dan benchmark topologi MST Palapa Ring."""

    DISASTER_RULES: Dict[str, Dict[str, Any]] = {
        "nelayan": {
            "label": "Aktivitas Nelayan (Jangkar/Penangkapan Ikan)",
            "matcher": lambda conn_type: conn_type.startswith("OSP Laut"),
        },
        "proyek_galian": {
            "label": "Proyek Galian / Pengerukan",
            "matcher": lambda conn_type: conn_type == "OSP Darat",
        },
        "gempa": {
            "label": "Gempa Bumi",
            "matcher": lambda conn_type: True,
        },
    }

    def __init__(
        self,
        source: Union[SpatialGraphModel, str, Path],
        algorithm_key: str = "static_kruskal",
    ):
        if isinstance(source, SpatialGraphModel):
            self.model = source
            self.metadata: Dict[str, Any] = {}
            self.execution_plan: Dict[str, Any] = {}
        elif isinstance(source, (str, Path)):
            loader = ScenarioLoader(source)
            self.model = loader.build_graph_model()
            self.metadata = loader.get_metadata()
            self.execution_plan = loader.get_execution_plan()
        else:
            raise TypeError(
                "source harus berupa SpatialGraphModel atau path file YAML (str/Path)."
            )

        self.algorithm_key = AlgorithmRegistry.resolve(algorithm_key)
        self.solver = AlgorithmRegistry.create(self.algorithm_key, self.model)

        mst_edges, total_cost = self.solver.run()
        self.mst_edges = list(mst_edges)
        self.total_cost = float(total_cost)
        self.initial_cost = self.total_cost

    def _apply_dynamic_event(self, u: int, v: int, new_weight: float) -> None:
        """Meneruskan event perubahan bobot ke solver aktif dan memperbarui state MST."""
        mst_edges, total_cost = self.solver.handle_dynamic_event(
            {"edge": (u, v), "new_weight": float(new_weight)}
        )
        self.mst_edges = list(mst_edges)
        self.total_cost = float(total_cost)

    def get_candidate_edges(self, disaster_type: str) -> List[Tuple[int, int]]:
        """Mengembalikan daftar edge aktif yang memenuhi filter jenis bencana."""
        key = disaster_type.strip().lower()
        if key not in self.DISASTER_RULES:
            raise ValueError(
                f"Jenis bencana '{disaster_type}' tidak dikenal. "
                f"Pilihan valid: {sorted(self.DISASTER_RULES)}"
            )

        matcher = self.DISASTER_RULES[key]["matcher"]
        candidates: List[Tuple[int, int]] = []
        for u, v, data in self.model.nx_graph.edges(data=True):
            weight = float(data.get("weight", 1.0))
            if data.get("is_broken", False) or weight >= 9999.0:
                continue
            if matcher(data.get("connection_type", "")):
                candidates.append((u, v))
        return candidates

    def trigger_random_failure(
        self, disaster_type: str, rng: Optional[random.Random] = None
    ) -> Optional[Dict[str, Any]]:
        """Memutus tepat 1 edge aktif secara acak sesuai kategori bencana."""
        key = disaster_type.strip().lower()
        candidates = self.get_candidate_edges(key)
        if not candidates:
            return None

        chooser = rng if rng is not None else random
        u, v = chooser.choice(candidates)
        reason = self.DISASTER_RULES[key]["label"]

        result = self.break_edge(u, v, reason=reason)
        if result is not None:
            result["disaster_type"] = key
        return result

    def break_edge(
        self, u: int, v: int, reason: str = "Manual", broken_weight: float = 9999.0
    ) -> Optional[Dict[str, Any]]:
        """Memutus satu edge secara manual/spesifik dan menghitung ulang MST."""
        eu, ev = self.model.resolve_edge(u, v)
        data = self.model.get_edge_data(eu, ev)
        if data.get("is_broken", False):
            return None

        self.model.break_edge(eu, ev, reason=reason, broken_weight=broken_weight)
        self._apply_dynamic_event(eu, ev, broken_weight)
        return {
            "edge": (eu, ev),
            "connection_type": data.get("connection_type", ""),
            "reason": reason,
            "original_weight": float(data.get("original_weight", 1.0)),
            "new_weight": float(broken_weight),
        }

    def restore_edge(self, u: int, v: int) -> Optional[Dict[str, Any]]:
        """Memulihkan satu edge yang putus ke bobot aslinya."""
        eu, ev = self.model.resolve_edge(u, v)
        data = self.model.get_edge_data(eu, ev)
        if not data.get("is_broken", False):
            return None

        self.model.restore_edge(eu, ev)
        restored_weight = float(data.get("weight", 1.0))
        self._apply_dynamic_event(eu, ev, restored_weight)
        return {
            "edge": (eu, ev),
            "connection_type": data.get("connection_type", ""),
            "restored_weight": restored_weight,
        }

    def restore_all_edges(self) -> Dict[str, Any]:
        """Memulihkan seluruh edge ke kondisi awal dan mereset solver."""
        self.model.restore_all_edges()
        self.solver = AlgorithmRegistry.create(self.algorithm_key, self.model)
        mst_edges, total_cost = self.solver.run()
        self.mst_edges = list(mst_edges)
        self.total_cost = float(total_cost)
        return self.get_state_summary()

    def get_state_summary(self) -> Dict[str, Any]:
        """Mengembalikan ringkasan state jaringan untuk GUI dan pengujian."""
        G = self.model.nx_graph
        active_graph = nx.Graph()
        active_graph.add_nodes_from(G.nodes(data=True))

        mst_keys = {tuple(sorted((u, v))) for u, v, _ in self.mst_edges}
        broken_edges = []
        backup_edges = []

        for u, v, data in G.edges(data=True):
            weight = float(data.get("weight", 1.0))
            if data.get("is_broken", False) or weight >= 9999.0:
                broken_edges.append(
                    {
                        "edge": (u, v),
                        "connection_type": data.get("connection_type", ""),
                        "reason": data.get("broken_reason") or "Unknown",
                        "original_weight": float(data.get("original_weight", weight)),
                    }
                )
            else:
                active_graph.add_edge(u, v, weight=weight)
                if tuple(sorted((u, v))) not in mst_keys:
                    backup_edges.append((u, v, weight))

        components = list(nx.connected_components(active_graph))
        component_sizes = sorted((len(c) for c in components), reverse=True)
        component_count = len(components)

        return {
            "algorithm": self.algorithm_key,
            "mst_edges": list(self.mst_edges),
            "backup_edges": backup_edges,
            "broken_edges": broken_edges,
            "total_mst_cost": self.total_cost,
            "initial_mst_cost": self.initial_cost,
            "cost_delta": self.total_cost - self.initial_cost,
            "component_count": component_count,
            "component_sizes": component_sizes,
            "is_connected": component_count == 1,
        }
