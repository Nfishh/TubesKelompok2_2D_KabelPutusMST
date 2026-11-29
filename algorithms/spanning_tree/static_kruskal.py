"""Baseline Minimum Spanning Tree dengan algoritma Kruskal.

Kontrak hasil:
    (mst_edges, total_cost)

mst_edges adalah list tuple (u, v, weight), bukan path/rute node.
Graf proyek berupa DiGraph, tetapi MST dihitung pada representasi tak berarah.
"""

import math

from algorithms.registry import AlgorithmRegistry
from core.base_algorithm import BaseGraphAlgorithm
from core.graph_model import SpatialGraphModel


class StaticKruskal(BaseGraphAlgorithm):
    SUPPORTED_EVENT_TYPES = frozenset({"DYNAMIC_EDGE_WEIGHT"})

    def __init__(self, model: SpatialGraphModel):
        super().__init__(model)
        self.parent = {}
        self.rank = {}
        self.mst_edges = []
        self.total_cost = 0.0

    @staticmethod
    def _edge_key(u, v):
        """Kunci edge tak berarah yang konsisten."""
        return (u, v) if u <= v else (v, u)

    def _find(self, node):
        if self.parent[node] != node:
            self.parent[node] = self._find(self.parent[node])
        return self.parent[node]

    def _union(self, u, v):
        root_u, root_v = self._find(u), self._find(v)
        if root_u == root_v:
            return False
        if self.rank[root_u] < self.rank[root_v]:
            root_u, root_v = root_v, root_u
        self.parent[root_v] = root_u
        if self.rank[root_u] == self.rank[root_v]:
            self.rank[root_u] += 1
        return True

    def _get_undirected_edges(self):
        """Ambil edge aktif yang unik; abaikan edge putus (is_broken atau weight >= 9999)."""
        edge_map = {}
        for u, v, data in self.graph.edges(data=True):
            weight = float(data.get("weight", 1.0))
            if data.get("is_broken", False) or weight >= 9999.0 or math.isinf(weight):
                continue
            key = self._edge_key(u, v)
            if key not in edge_map or weight < edge_map[key]:
                edge_map[key] = weight
        return [(u, v, w) for (u, v), w in edge_map.items()]

    def _kruskal(self):
        nodes = list(self.graph.nodes())
        self.parent = {node: node for node in nodes}
        self.rank = {node: 0 for node in nodes}
        edges = sorted(self._get_undirected_edges(), key=lambda e: (e[2], e[0], e[1]))
        self.mst_edges = []
        self.total_cost = 0.0

        self.log_step(
            "INITIALIZATION",
            {"node_count": len(nodes), "edge_count": len(edges),
            "sorted_edges": [[u, v, w] for u, v, w in edges]},
        )

        for u, v, weight in edges:
            if self._union(u, v):
                self.mst_edges.append((u, v, weight))
                self.total_cost += weight
                self.log_step(
                    "EDGE_ADDED",
                    {"added_edge": [u, v], "weight": weight,
                    "mst_edge_count": len(self.mst_edges), "total_cost": self.total_cost},
                )
                if len(self.mst_edges) == max(0, len(nodes) - 1):
                    break
            else:
                self.log_step(
                    "EDGE_REJECTED_CYCLE",
                    {"rejected_edge": [u, v], "weight": weight},
                )

        if nodes and len(self.mst_edges) != len(nodes) - 1:
            self.log_step(
                "GRAPH_DISCONNECTED",
                {"components_not_connected": True, "mst_edge_count": len(self.mst_edges),
                "expected_edge_count": len(nodes) - 1},
            )
        self.log_step(
            "MST_COMPLETED",
            {"mst_edge_count": len(self.mst_edges), "total_cost": self.total_cost,
            "is_spanning_tree": (not nodes or len(self.mst_edges) == len(nodes) - 1)},
        )
        return list(self.mst_edges), self.total_cost

    def run(self, start_node=None, goal_node=None):
        # start_node/goal_node dipertahankan agar sesuai interface BaseGraphAlgorithm.
        return self._kruskal()

    def _write_edge_weight(self, u, v, new_weight):
        """Update bobot edge dan sinkronkan metadata status kabel."""
        if self.graph.has_edge(u, v):
            edge_data = self.graph[u][v]
        elif self.graph.has_edge(v, u):
            edge_data = self.graph[v][u]
        else:
            raise KeyError(f"Edge ({u}, {v}) tidak ditemukan dalam graf.")

        old_weight = float(edge_data.get("weight", 1.0))
        new_weight = float(new_weight)

        edge_data["weight"] = new_weight
        edge_data["is_broken"] = new_weight >= 9999.0
        edge_data["broken_reason"] = (
            "Dynamic event" if new_weight >= 9999.0 else None
        )

        return old_weight

    def handle_dynamic_event(self, event_data):
        u, v = event_data["edge"]
        old_weight = self._write_edge_weight(u, v, event_data["new_weight"])
        self.log_step(
            "UPDATE_WEIGHT_EVENT",
            {"target_edge": [u, v], "old_weight": old_weight,
            "new_weight": float(event_data["new_weight"])},
        )
        # Baseline: hitung ulang MST dari seluruh edge.
        return self._kruskal()


AlgorithmRegistry.register("static_kruskal", StaticKruskal)
# Alias kategori default; algoritma lain tetap dapat dipilih dengan ID spesifik.
AlgorithmRegistry.register_alias("spanning_tree", "static_kruskal")
