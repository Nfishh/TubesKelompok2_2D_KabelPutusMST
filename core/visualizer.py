from pathlib import Path
import matplotlib.pyplot as plt
import networkx as nx
import numpy as np

BASE_DIR = Path(__file__).resolve().parent

# Hardcode konfigurasi foto latar di visualizer.py
DEFAULT_BG_IMAGE_PATH: str | None = str(BASE_DIR / "kucing.png")
# Isi tuple (xmin, xmax, ymin, ymax) jika ingin mengunci batas peta secara eksplisit,
# atau biarkan None agar otomatis mengikuti koordinat pos node.
DEFAULT_BG_EXTENT: tuple[float, float, float, float] | None = None
DEFAULT_BG_ALPHA: float = 0.55


class SimpleGraphVisualizer:

    def __init__(
        self,
        graph: nx.Graph,
        directed: bool = False,
        bg_image_path: str | None = DEFAULT_BG_IMAGE_PATH,
        bg_extent: tuple[float, float, float, float] | None = DEFAULT_BG_EXTENT,
        bg_alpha: float = DEFAULT_BG_ALPHA,
    ):
        self.graph = graph
        self.directed = directed
        self.bg_image_path = bg_image_path
        self.bg_extent = bg_extent
        self.bg_alpha = bg_alpha

        self.pos = nx.get_node_attributes(graph, "pos")
        if not self.pos:
            self.pos = nx.spring_layout(graph)

    def _get_extent(self) -> list[float]:
        """Menentukan [xmin, xmax, ymin, ymax] sesuai koordinat pos node."""
        if self.bg_extent is not None:
            return list(self.bg_extent)

        xs = [coord[0] for coord in self.pos.values()]
        ys = [coord[1] for coord in self.pos.values()]
        pad_x = (max(xs) - min(xs)) * 0.05 or 10.0
        pad_y = (max(ys) - min(ys)) * 0.05 or 10.0
        return [min(xs) - pad_x, max(xs) + pad_x, min(ys) - pad_y, max(ys) + pad_y]

    def draw_snapshot(
        self,
        title: str,
        active_path=None,
        highlighted_edge=None,
        label_offset: float = 12.0,
    ):
        """Menggambar snapshot kondisi graf saat ini."""
        fig, ax = plt.subplots(figsize=(10, 7))
        # ax.set_title(title, fontsize=12, fontweight="bold")

        # 0. Latar Foto (jika file tersedia)
        if self.bg_image_path and Path(self.bg_image_path).exists():
            img = plt.imread(self.bg_image_path)
            extent = self._get_extent()
            ax.imshow(
                img,
                extent=extent,
                alpha=self.bg_alpha,
                aspect="auto",
                zorder=0,
            )

        # 1. Semua Node
        nx.draw_networkx_nodes(
            self.graph,
            self.pos,
            ax=ax,
            node_size=90,
            node_color="lightblue",
            edgecolors="black",
        )

        # Label Nama Node
        node_labels = nx.get_node_attributes(self.graph, "label")
        if not node_labels:
            node_labels = {n: str(n) for n in self.graph.nodes()}
        nx.draw_networkx_labels(
            self.graph, self.pos, ax=ax, labels=node_labels, font_size=7
        )

        edge_style = {"arrows": self.directed}
        if self.directed:
            edge_style["arrowsize"] = 15

        # 2. Semua Edge
        nx.draw_networkx_edges(
            self.graph,
            self.pos,
            ax=ax,
            edgelist=self.graph.edges(),
            edge_color="gray",
            **edge_style,
        )

        # 3. Highlight Edge Khusus
        if highlighted_edge:
            hl_style = {"arrows": self.directed}
            if self.directed:
                hl_style["arrowsize"] = 20
            nx.draw_networkx_edges(
                self.graph,
                self.pos,
                ax=ax,
                edgelist=[highlighted_edge],
                edge_color="red",
                width=3,
                **hl_style,
            )

        # 4. Highlight MST / Rute Aktif
        if active_path and isinstance(active_path[0], (tuple, list)):
            path_edges = [(e[0], e[1]) for e in active_path]
        elif active_path and len(active_path) > 1:
            path_edges = list(zip(active_path[:-1], active_path[1:]))
        else:
            path_edges = []

        if path_edges:
            active_style = {"arrows": self.directed}
            if self.directed:
                active_style["arrowsize"] = 20
            nx.draw_networkx_edges(
                self.graph,
                self.pos,
                ax=ax,
                edgelist=path_edges,
                edge_color="green",
                width=3.5,
                **active_style,
            )

        if self.bg_image_path and Path(self.bg_image_path).exists():
            xmin, xmax, ymin, ymax = self._get_extent()
            ax.set_xlim(xmin, xmax)
            ax.set_ylim(ymin, ymax)

        ax.axis("off")
        plt.tight_layout()
        plt.show()