"""Hierarchical replacement-index dynamic MST (HDT-inspired).

Implementasi ini memakai level/bucket untuk mengorganisasi kandidat replacement
edge dan pencarian replacement bertingkat. Ini bukan implementasi penuh paper
Holm-de Lichtenberg-Thorup dengan seluruh invariant dan batas kompleksitasnya.
Untuk tugas ini, ia menyediakan mekanisme hierarkis yang dapat diuji terhadap
StaticKruskal pada perubahan bobot edge.
"""

import math
from algorithms.registry import AlgorithmRegistry
from algorithms.spanning_tree.subtree_repair import SubtreeRepair


class DynamicHDT(SubtreeRepair):
    def __init__(self, model):
        super().__init__(model)
        self.max_level = max(1, math.ceil(math.log2(max(2, self.graph.number_of_nodes()))))
        self.edge_levels = {}
        self.level_buckets = {level: [] for level in range(self.max_level + 1)}

    def _build_level_index(self):
        """Buat indeks hierarkis kandidat berdasarkan peringkat bobot edge.

        Edge berbobot kecil ditempatkan di level bawah; kandidat dengan rank
        lebih tinggi ditempatkan di level lebih tinggi. Semua edge tetap ada
        pada indeks sehingga pencarian tetap lengkap.
        """
        edges = sorted(self._get_undirected_edges(), key=lambda e: (e[2], e[0], e[1]))
        self.level_buckets = {level: [] for level in range(self.max_level + 1)}
        self.edge_levels = {}
        for rank, (u, v, weight) in enumerate(edges):
            level = min(self.max_level, int(math.log2(rank + 1)))
            key = self._edge_key(u, v)
            self.edge_levels[key] = level
            self.level_buckets[level].append((u, v, weight))
        self.log_step(
            "HDT_LEVEL_INDEX_BUILT",
            {"max_level": self.max_level,
            "edge_count_by_level": {str(k): len(v) for k, v in self.level_buckets.items()}},
        )

    def run(self, start_node=None, goal_node=None):
        result = super().run(start_node, goal_node)
        self._build_level_index()
        return result

    def _find_replacement_edge(self, component_a, component_b):
        """Cari edge crossing cut mulai dari level tinggi ke rendah."""
        for level in range(self.max_level, -1, -1):
            candidates = []
            for u, v, weight in self.level_buckets.get(level, []):
                if self._edge_key(u, v) in self._mst_map:
                    continue
                if (u in component_a and v in component_b) or (v in component_a and u in component_b):
                    candidates.append((u, v, weight))
            if candidates:
                selected = min(candidates, key=lambda e: (e[2], e[0], e[1]))
                self.log_step(
                    "HDT_REPLACEMENT_FOUND",
                    {"searched_level": level, "candidate_count": len(candidates),
                    "replacement_edge": [selected[0], selected[1]],
                    "replacement_weight": selected[2]},
                )
                # Perlu membandingkan semua level lebih rendah juga agar hasil
                # benar-benar minimum; level dipakai sebagai indeks pencarian.
                lower_candidates = []
                for lower in range(level - 1, -1, -1):
                    for a, b, w in self.level_buckets.get(lower, []):
                        if self._edge_key(a, b) not in self._mst_map and (
                            (a in component_a and b in component_b) or
                            (b in component_a and a in component_b)
                        ):
                            lower_candidates.append((a, b, w))
                if lower_candidates:
                    selected = min([selected] + lower_candidates, key=lambda e: (e[2], e[0], e[1]))
                return selected
        return None


    def _write_edge_weight(self, u, v, new_weight):
        """Perbarui bobot graf dan sinkronkan indeks hierarki."""
        old_weight = super()._write_edge_weight(u, v, new_weight)

        # Indeks harus mencerminkan graf terbaru sebelum proses repair.
        self._build_level_index()

        return old_weight
    def handle_dynamic_event(self, event_data):
        # SubtreeRepair menerapkan perubahan bobot dan memperbaiki tree.
        # _write_edge_weight yang dioverride akan memperbarui indeks
        # sebelum pencarian replacement edge dilakukan.
        result = super().handle_dynamic_event(event_data)

        self.log_step(
            "HDT_DYNAMIC_UPDATE_COMPLETED",
            {
                "mst_edge_count": len(self.mst_edges),
                "total_cost": self.total_cost,
                "indexed_edges": len(self.edge_levels),
            },
        )

        return result



AlgorithmRegistry.register("dynamic_hdt", DynamicHDT)
