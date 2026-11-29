import base64
import networkx as nx

from ui.services.mst_service import render_graph


def create_test_graph(include_positions=True):
    graph = nx.DiGraph()

    node_a = {"label": "Node A"}
    node_b = {"label": "Node B"}
    node_c = {"label": "Node C"}

    if include_positions:
        node_a["pos"] = (0.0, 0.0)
        node_b["pos"] = (1.0, 0.0)
        node_c["pos"] = (2.0, 0.0)

    graph.add_node(0, **node_a)
    graph.add_node(1, **node_b)
    graph.add_node(2, **node_c)

    graph.add_edge(0, 1, weight=10.0)
    graph.add_edge(1, 2, weight=9999.0, is_broken=True)

    return graph


def assert_valid_png(result):
    assert isinstance(result, str)
    assert result

    image_bytes = base64.b64decode(result)

    assert image_bytes.startswith(b"\x89PNG\r\n\x1a\n")


def test_render_graph_supports_session_snapshot_format():
    graph = create_test_graph()

    result = render_graph({
        "graph": graph,
        "mst_edges": [
            (0, 1, 10.0),
            (1, 2, 9999.0),
        ],
    })

    assert_valid_png(result)


def test_render_graph_supports_legacy_before_and_after_format():
    graph_before = create_test_graph()
    graph_after = create_test_graph()

    result = {
        "graph_before": graph_before,
        "graph_after": graph_after,
        "initial_mst": [(0, 1, 10.0)],
        "final_mst": [(0, 1, 10.0)],
    }

    before_image = render_graph(result, state="before")
    after_image = render_graph(result, state="after")

    assert_valid_png(before_image)
    assert_valid_png(after_image)


def test_render_graph_uses_spring_layout_when_positions_missing():
    graph = create_test_graph(include_positions=False)

    result = render_graph({
        "graph": graph,
        "mst_edges": [(0, 1, 10.0)],
    })

    assert_valid_png(result)


def test_render_graph_handles_bidirectional_edges_and_broken_status():
    graph = nx.DiGraph()

    graph.add_node(0, label="Node A", pos=(0.0, 0.0))
    graph.add_node(1, label="Node B", pos=(1.0, 0.0))

    # Representasi dua arah dengan bobot berbeda.
    graph.add_edge(0, 1, weight=10.0, is_broken=False)
    graph.add_edge(1, 0, weight=9999.0, is_broken=True)

    result = render_graph({
        "graph": graph,
        "mst_edges": [(0, 1, 10.0)],
    })

    assert_valid_png(result)


def test_render_graph_detects_broken_edge_from_weight():
    graph = nx.DiGraph()

    graph.add_node(0, label="Node A", pos=(0.0, 0.0))
    graph.add_node(1, label="Node B", pos=(1.0, 0.0))

    # Tidak ada is_broken, tetapi bobot mencapai batas kabel putus.
    graph.add_edge(0, 1, weight=9999.0)

    result = render_graph({
        "graph": graph,
        "mst_edges": [(0, 1, 9999.0)],
    })

    assert_valid_png(result)

