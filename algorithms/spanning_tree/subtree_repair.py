"""Dynamic MST dengan perbaikan lokal pada tree yang terdampak.

Untuk perubahan bobot satu edge:
- tree edge naik: potong tree pada edge tersebut, lalu cari edge termurah
  yang melintasi dua komponen hasil pemotongan;
- non-tree edge turun: jika lebih murah daripada edge maksimum pada jalur
  tree yang menghubungkan kedua ujungnya, lakukan pertukaran;
- perubahan lain tidak mengubah struktur MST.

Metode ini memindai edge non-tree untuk menemukan replacement. Jadi ini
adalah incremental/local repair, bukan struktur dynamic-tree kompleks.
"""

from algorithms.spanning_tree.static_kruskal import StaticKruskal
from algorithms.registry import AlgorithmRegistry


class SubtreeRepair(StaticKruskal):
    def __init__(self, model):
        super().__init__(model)
        self._mst_map = {}

    def _sync_mst_map(self):
        self._mst_map = {self._edge_key(u, v): float(w) for u, v, w in self.mst_edges}

    def run(self, start_node=None, goal_node=None):
        result = self._kruskal()
        self._sync_mst_map()
        return result

    def _tree_adjacency(self, excluded_edge=None):
        adjacency = {node: [] for node in self.graph.nodes()}
        for u, v, weight in self.mst_edges:
            if excluded_edge == self._edge_key(u, v):
                continue
            adjacency[u].append((v, weight))
            adjacency[v].append((u, weight))
        return adjacency

    @staticmethod
    def _component_from(start, adjacency):
        seen, stack = set(), [start]
        while stack:
            node = stack.pop()
            if node in seen:
                continue
            seen.add(node)
            stack.extend(neighbor for neighbor, _ in adjacency[node] if neighbor not in seen)
        return seen

    def _path_edges(self, start, goal, adjacency):
        """Kembalikan edge pada satu-satunya jalur tree start-goal."""
        stack = [(start, None, [])]
        visited = set()
        while stack:
            node, parent, path = stack.pop()
            if node == goal:
                return path
            if node in visited:
                continue
            visited.add(node)
            for neighbor, weight in adjacency[node]:
                if neighbor != parent and neighbor not in visited:
                    stack.append((neighbor, node, path + [(node, neighbor, weight)]))
        return None

    def _replace_tree_edge(self, old_edge, new_edge):
        old_key = self._edge_key(*old_edge[:2])
        self.mst_edges = [e for e in self.mst_edges if self._edge_key(e[0], e[1]) != old_key]
        u, v, weight = new_edge
        self.mst_edges.append((u, v, float(weight)))
        self.total_cost = sum(float(e[2]) for e in self.mst_edges)
        self._sync_mst_map()
        self.log_step(
            "MST_EDGE_REPLACED",
            {"removed_edge": [old_edge[0], old_edge[1]],
             "added_edge": [u, v], "added_weight": float(weight),
             "new_total_cost": self.total_cost},
        )

    def _find_replacement_edge(self, component_a, component_b):
        candidates = []
        for u, v, weight in self._get_undirected_edges():
            if (u in component_a and v in component_b) or (v in component_a and u in component_b):
                if self._edge_key(u, v) not in self._mst_map:
                    candidates.append((u, v, weight))
        return min(candidates, key=lambda e: (e[2], e[0], e[1])) if candidates else None

    def _repair_increased_tree_edge(self, u, v):
        key = self._edge_key(u, v)
        old_tree_weight = self._mst_map[key]

        # Potong sisi dari struktur tree untuk memperoleh dua komponen.
        adjacency = self._tree_adjacency(excluded_edge=key)

        # Cari kedua komponen dari masing-masing ujung sisi yang dipotong.
        component_a = self._component_from(u, adjacency)
        component_b = self._component_from(v, adjacency)

        # Cari sisi aktif termurah yang menghubungkan kedua komponen.
        replacement = self._find_replacement_edge(
            component_a,
            component_b
        )

        if replacement is None:
            # Periksa apakah sisi yang berubah masih aktif.
            active_edges = {
                self._edge_key(a, b)
                for a, b, weight in self._get_undirected_edges()
            }

            if key in active_edges:
                # Sisi masih aktif: pertahankan dengan bobot terbaru.
                edge_data = self.model.get_edge_data(u, v)
                new_weight = float(edge_data["weight"])

                self.mst_edges = [
                    (a, b, new_weight if self._edge_key(a, b) == key else w)
                    for a, b, w in self.mst_edges
                ]

                self.total_cost = sum(
                    float(edge[2]) for edge in self.mst_edges
                )
                self._sync_mst_map()

                self.log_step(
                    "MST_TREE_EDGE_WEIGHT_UPDATED",
                    {
                        "edge": [u, v],
                        "old_weight": old_tree_weight,
                        "new_weight": new_weight,
                        "reason": "No replacement edge; original edge remains active",
                    },
                )

            else:
                # Sisi benar-benar putus: hapus dan biarkan forest terpisah.
                self.mst_edges = [
                    edge for edge in self.mst_edges
                    if self._edge_key(edge[0], edge[1]) != key
                ]

                self.total_cost = sum(
                    float(edge[2]) for edge in self.mst_edges
                )
                self._sync_mst_map()

                self.log_step(
                    "MST_BECAME_FOREST",
                    {
                        "removed_edge": [u, v],
                        "old_weight": old_tree_weight,
                    },
                )

            return

        # Jika ditemukan pengganti, lakukan pertukaran sisi.
        self._replace_tree_edge(
            (u, v, old_tree_weight),
            replacement
        )

    def _repair_decreased_non_tree_edge(self, u, v, new_weight):
        adjacency = self._tree_adjacency()
        path = self._path_edges(u, v, adjacency)

        if not path:
            # Jika tidak ada jalur di forest, sambungkan kedua komponen.
            self.mst_edges.append((u, v, float(new_weight)))
            self.total_cost = sum(float(e[2]) for e in self.mst_edges)
            self._sync_mst_map()

            self.log_step(
                "MST_FOREST_MERGED",
                {
                    "added_edge": [u, v],
                    "added_weight": float(new_weight),
                    "new_total_cost": self.total_cost,
                },
            )
            return

        heaviest = max(path, key=lambda e: e[2])

        if float(new_weight) < float(heaviest[2]):
            self._replace_tree_edge(
                heaviest,
                (u, v, float(new_weight))
            )


    def handle_dynamic_event(self, event_data):
        u, v = event_data["edge"]
        new_weight = float(event_data["new_weight"])
        key = self._edge_key(u, v)
        old_weight = self._write_edge_weight(u, v, new_weight)
        self.log_step(
            "UPDATE_WEIGHT_EVENT",
            {"target_edge": [u, v], "old_weight": old_weight, "new_weight": new_weight},
        )

        # Pastikan state MST tersedia meskipun event dipanggil sebelum run().
        if not self.mst_edges and self.graph.number_of_nodes() > 1:
            self.run(event_data.get("start"), event_data.get("goal"))

        is_tree_edge = key in self._mst_map
        if is_tree_edge and new_weight > old_weight:
            self._repair_increased_tree_edge(u, v)
        elif not is_tree_edge and new_weight < old_weight:
            self._repair_decreased_non_tree_edge(u, v, new_weight)
        elif is_tree_edge:
            # Penurunan bobot tree edge: struktur tetap MST, hanya bobotnya berubah.
            self.mst_edges = [
                (a, b, new_weight if self._edge_key(a, b) == key else w)
                for a, b, w in self.mst_edges
            ]
            self.total_cost = sum(float(e[2]) for e in self.mst_edges)
            self._sync_mst_map()

        self.log_step(
            "MST_REPAIR_COMPLETED",
            {"changed_edge": [u, v], "is_tree_edge_before_update": is_tree_edge,
             "mst_edge_count": len(self.mst_edges), "total_cost": self.total_cost},
        )
        return list(self.mst_edges), self.total_cost


AlgorithmRegistry.register("subtree_repair", SubtreeRepair)