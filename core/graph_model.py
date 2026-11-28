from typing import Any, Dict, Optional, Tuple
import networkx as nx


class SpatialGraphModel:
    """Wrapper untuk NetworkX DiGraph yang menyediakan abstraksi operasi spasial."""

    def __init__(self, nx_graph: nx.DiGraph = None):
        self._graph = nx_graph if nx_graph is not None else nx.DiGraph()

    @property
    def nx_graph(self) -> nx.DiGraph:
        """Mengembalikan objek asli NetworkX DiGraph."""
        return self._graph

    def add_spatial_node(self, node_id: int, label: str = "", pos: Tuple[float, float] = (0.0, 0.0)):
        """Menambahkan node dengan metadata spasial dan label."""
        self._graph.add_node(node_id, label=label, pos=tuple(pos))

    def add_weighted_edge(
        self,
        u: int,
        v: int,
        weight: float,
        connection_type: str = "",
        capacity: Optional[float] = None,
        is_broken: bool = False,
        broken_reason: Optional[str] = None,
    ):
        """Menambahkan edge dengan bobot serta metadata koneksi dan status pemutusan."""
        self._graph.add_edge(
            u,
            v,
            weight=weight,
            original_weight=weight,
            connection_type=connection_type,
            capacity=capacity,
            is_broken=is_broken,
            broken_reason=broken_reason,
        )

    def resolve_edge(self, u: int, v: int) -> Tuple[int, int]:
        """Mencari pasangan node edge secara tak berarah (cek (u, v) lalu (v, u))."""
        if self._graph.has_edge(u, v):
            return (u, v)
        if self._graph.has_edge(v, u):
            return (v, u)
        raise KeyError(f"Edge ({u}, {v}) tidak ditemukan dalam graf.")

    def has_undirected_edge(self, u: int, v: int) -> bool:
        """Memeriksa apakah edge antara u dan v ada (mengabaikan arah)."""
        return self._graph.has_edge(u, v) or self._graph.has_edge(v, u)

    def get_edge_data(self, u: int, v: int) -> Dict[str, Any]:
        """Mengambil atribut edge (u, v) secara tak berarah."""
        eu, ev = self.resolve_edge(u, v)
        return self._graph[eu][ev]

    def break_edge(
        self, u: int, v: int, reason: str = "Manual", broken_weight: float = 9999.0
    ) -> Tuple[int, int]:
        """Menandai edge sebagai putus dan mengubah bobotnya tanpa kehilangan bobot asli."""
        eu, ev = self.resolve_edge(u, v)
        data = self._graph[eu][ev]
        if "original_weight" not in data:
            data["original_weight"] = data.get("weight", 1.0)
        data["is_broken"] = True
        data["broken_reason"] = reason
        data["weight"] = broken_weight
        return (eu, ev)

    def restore_edge(self, u: int, v: int) -> Tuple[int, int]:
        """Memulihkan edge putus kembali ke bobot aslinya."""
        eu, ev = self.resolve_edge(u, v)
        data = self._graph[eu][ev]
        data["weight"] = data.get("original_weight", data.get("weight", 1.0))
        data["is_broken"] = False
        data["broken_reason"] = None
        return (eu, ev)

    def restore_all_edges(self) -> None:
        """Memulihkan seluruh edge pada graf ke kondisi awal."""
        for _, _, data in self._graph.edges(data=True):
            data["weight"] = data.get("original_weight", data.get("weight", 1.0))
            data["is_broken"] = False
            data["broken_reason"] = None

    def update_edge_weight(self, u: int, v: int, new_weight: float) -> float:
        """Mengubah bobot edge dan menyinkronkan status kabel."""
        eu, ev = self.resolve_edge(u, v)
        data = self._graph[eu][ev]

        old_weight = data.get("weight", 1.0)
        data["weight"] = new_weight

        if new_weight >= 9999.0:
            data["is_broken"] = True
            data["broken_reason"] = "Dynamic event"
        else:
            data["is_broken"] = False
            data["broken_reason"] = None

        return old_weight

    def get_node_label(self, node_id: int) -> str:
        """Helper membumi untuk mendapatkan nama tempat dari label node."""
        data = self._graph.nodes.get(node_id, {})
        label = data.get("label", "")
        return f"{node_id} ({label})" if label else f"Node_{node_id}"

    def get_positions(self) -> Dict[int, Tuple[float, float]]:
        """Mengambil seluruh koordinat spasial node dari atribut 'pos'."""
        return nx.get_node_attributes(self._graph, "pos")

    def get_topology_dict(self) -> Dict[str, Any]:
        """Ekstraksi struktur topologi awal untuk keperluan logging/JSON export."""
        return {
            "nodes": [
                {
                    "id": n,
                    "label": d.get("label", ""),
                    "pos": list(d.get("pos", [0, 0])),
                }
                for n, d in self._graph.nodes(data=True)
            ],
            "edges": [
                {"from": u, "to": v, "weight": d.get("weight", 1.0)}
                for u, v, d in self._graph.edges(data=True)
            ],
        }