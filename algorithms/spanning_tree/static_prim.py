
"""Baseline Minimum Spanning Tree dengan algoritma Prim.

Kontrak hasil:
    (mst_edges, total_cost)

mst_edges adalah list tuple (u, v, weight), bukan path/rute node.
Graf proyek berupa DiGraph, tetapi MST dihitung pada representasi tak berarah.
"""

import heapq
import math

from algorithms.registry import AlgorithmRegistry
from core.base_algorithm import BaseGraphAlgorithm
from core.graph_model import SpatialGraphModel


class StaticPrim(BaseGraphAlgorithm):
    SUPPORTED_EVENT_TYPES = frozenset({"DYNAMIC_EDGE_WEIGHT"})

    def __init__(self, model: SpatialGraphModel):
        super().__init__(model)
        self.mst_edges = []
        self.total_cost = 0.0

    @staticmethod
    def _edge_key(u, v):
        """Kunci edge tak berarah yang konsisten."""
        return (u, v) if u <= v else (v, u)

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

        return [
            (u, v, weight)
            for (u, v), weight in edge_map.items()
        ]

    def _build_adjacency(self, nodes, edges):
        """Membentuk adjacency list dari edge tak berarah."""
        adjacency = {node: [] for node in nodes}

        for u, v, weight in edges:
            adjacency[u].append((v, weight))
            adjacency[v].append((u, weight))

        return adjacency

    def _prim(self):
        nodes = list(self.graph.nodes())
        edges = self._get_undirected_edges()

        adjacency = self._build_adjacency(nodes, edges)

        visited = set()
        self.mst_edges = []
        self.total_cost = 0.0

        self.log_step(
            "INITIALIZATION",
            {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "algorithm": "prim",
            },
        )

        # Menangani graf yang mungkin tidak terhubung.
        # Setiap komponen dihitung sebagai minimum spanning tree
        # sehingga hasil akhirnya merupakan minimum spanning forest.
        for start_node in nodes:

            if start_node in visited:
                continue

            visited.add(start_node)

            # Heap menyimpan (weight, u, v).
            priority_queue = []

            for neighbor, weight in adjacency[start_node]:
                if neighbor not in visited:
                    heapq.heappush(
                        priority_queue,
                        (weight, *self._edge_key(start_node, neighbor)),
                    )

            while priority_queue:
                weight, u, v = heapq.heappop(priority_queue)

                # Abaikan edge jika kedua node sudah dikunjungi.
                if u in visited and v in visited:
                    self.log_step(
                        "EDGE_REJECTED_CYCLE",
                        {
                            "rejected_edge": [u, v],
                            "weight": weight,
                        },
                    )
                    continue

                # Tentukan node yang belum dikunjungi.
                if u in visited:
                    new_node = v
                elif v in visited:
                    new_node = u
                else:
                    continue

                # Tambahkan edge ke MST.
                visited.add(new_node)

                self.mst_edges.append((u, v, weight))
                self.total_cost += weight

                self.log_step(
                    "EDGE_ADDED",
                    {
                        "added_edge": [u, v],
                        "weight": weight,
                        "mst_edge_count": len(self.mst_edges),
                        "total_cost": self.total_cost,
                    },
                )

                # Masukkan edge dari node baru ke kandidat heap.
                for neighbor, neighbor_weight in adjacency[new_node]:

                    if neighbor not in visited:
                        edge_u, edge_v = self._edge_key(
                            new_node, neighbor
                        )

                        heapq.heappush(
                            priority_queue,
                            (neighbor_weight, edge_u, edge_v),
                        )

        # Pemeriksaan apakah seluruh graf terhubung.
        is_spanning_tree = (
            not nodes
            or len(self.mst_edges) == len(nodes) - 1
        )

        if nodes and not is_spanning_tree:
            self.log_step(
                "GRAPH_DISCONNECTED",
                {
                    "components_not_connected": True,
                    "mst_edge_count": len(self.mst_edges),
                    "expected_edge_count": len(nodes) - 1,
                },
            )

        self.log_step(
            "MST_COMPLETED",
            {
                "mst_edge_count": len(self.mst_edges),
                "total_cost": self.total_cost,
                "is_spanning_tree": is_spanning_tree,
            },
        )

        return list(self.mst_edges), self.total_cost

    def run(self, start_node=None, goal_node=None):
        # start_node/goal_node dipertahankan agar sesuai
        # interface BaseGraphAlgorithm.
        return self._prim()

    def _write_edge_weight(self, u, v, new_weight, reason=None):
        """Memperbarui bobot sekaligus status kabel pada DiGraph."""
        new_weight = float(new_weight)

        if self.graph.has_edge(u, v):
            edge_data = self.graph[u][v]
        elif self.graph.has_edge(v, u):
            edge_data = self.graph[v][u]
        else:
            raise KeyError(f"Edge ({u}, {v}) tidak ditemukan dalam graf.")

        old_weight = float(edge_data.get("weight", 1.0))

        edge_data["weight"] = new_weight
        edge_data["is_broken"] = new_weight >= 9999.0
        edge_data["broken_reason"] = (
            reason if new_weight >= 9999.0 else None
        )

        return old_weight

    def handle_dynamic_event(self, event_data):
        """Menangani event perubahan bobot atau kondisi kabel."""
        u, v = event_data["edge"]
        new_weight = float(event_data["new_weight"])

        old_weight = self._write_edge_weight(
            u,
            v,
            new_weight,
            reason=event_data.get("reason", "Dynamic event"),
        )

        self.log_step(
            "UPDATE_WEIGHT_EVENT",
            {
                "target_edge": [u, v],
                "old_weight": old_weight,
                "new_weight": new_weight,
                "is_broken": new_weight >= 9999.0,
                "reason": event_data.get("reason"),
            },
        )

        # Baseline: hitung ulang MST menggunakan Prim.
        return self._prim()


AlgorithmRegistry.register("static_prim", StaticPrim)
