import pytest

from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR
from core.graph_model import SpatialGraphModel

CASE_24_PATH = CASES_DIR / "case_24_kabel_putus.yaml"


@pytest.fixture
def case24_model():
    return ScenarioLoader(CASE_24_PATH).build_graph_model()


def test_case24_edge_metadata_loaded(case24_model):
    G = case24_model.nx_graph
    assert len(G.nodes) == 44

    for u, v, data in G.edges(data=True):
        assert data["connection_type"] != "", f"Edge ({u}, {v}) kehilangan connection_type"
        assert data["capacity"] is not None, f"Edge ({u}, {v}) kehilangan capacity"
        assert data["original_weight"] == data["weight"]
        assert data["is_broken"] is False
        assert data["broken_reason"] is None


def test_undirected_lookup_break_and_restore(case24_model):
    # Edge tersimpan sebagai (6, 28) di YAML; uji lookup terbalik (28, 6)
    assert case24_model.has_undirected_edge(28, 6) is True
    assert case24_model.resolve_edge(28, 6) == (6, 28)

    case24_model.break_edge(28, 6, reason="Gempa Bumi")
    data = case24_model.get_edge_data(28, 6)
    assert data["is_broken"] is True
    assert data["broken_reason"] == "Gempa Bumi"
    assert data["weight"] == 9999.0
    assert data["original_weight"] == 205.0

    case24_model.restore_edge(28, 6)
    restored = case24_model.get_edge_data(6, 28)
    assert restored["is_broken"] is False
    assert restored["broken_reason"] is None
    assert restored["weight"] == 205.0


def test_restore_all_edges(case24_model):
    case24_model.break_edge(6, 28, reason="Gempa")
    case24_model.break_edge(33, 34, reason="Nelayan")
    case24_model.restore_all_edges()

    for _, _, data in case24_model.nx_graph.edges(data=True):
        assert data["is_broken"] is False
        assert data["broken_reason"] is None
        assert data["weight"] == data["original_weight"]


def test_missing_edge_raises_key_error(case24_model):
    with pytest.raises(KeyError):
        case24_model.resolve_edge(0, 43)


def test_update_edge_weight_breaks_edge_with_reverse_lookup(case24_model):
    # Edge asli adalah (6, 28), tetapi pemanggilan menggunakan (28, 6).
    old_weight = case24_model.update_edge_weight(28, 6, 9999.0)

    assert old_weight == 205.0

    data = case24_model.get_edge_data(28, 6)
    assert data["weight"] == 9999.0
    assert data["is_broken"] is True
    assert data["broken_reason"] == "Dynamic event"
    assert data["original_weight"] == 205.0


def test_update_edge_weight_restores_edge_metadata(case24_model):
    # Putuskan kabel terlebih dahulu.
    case24_model.update_edge_weight(28, 6, 9999.0)

    # Pulihkan kabel menggunakan urutan node terbalik.
    old_weight = case24_model.update_edge_weight(28, 6, 205.0)

    assert old_weight == 9999.0

    data = case24_model.get_edge_data(6, 28)
    assert data["weight"] == 205.0
    assert data["is_broken"] is False
    assert data["broken_reason"] is None
    assert data["original_weight"] == 205.0

def test_model_creates_empty_graph_by_default():
    model = SpatialGraphModel()

    assert isinstance(model.nx_graph, type(__import__("networkx").DiGraph()))
    assert len(model.nx_graph.nodes) == 0
    assert len(model.nx_graph.edges) == 0


def test_add_spatial_node_and_weighted_edge():
    model = SpatialGraphModel()

    model.add_spatial_node(1, "A", (1, 2))
    model.add_spatial_node(2, "B", (3, 4))
    model.add_weighted_edge(
        1, 2, 10.5,
        connection_type="Fiber",
        capacity=100,
    )

    assert model.nx_graph.nodes[1]["label"] == "A"
    assert model.nx_graph.nodes[1]["pos"] == (1, 2)

    edge = model.get_edge_data(1, 2)
    assert edge["weight"] == 10.5
    assert edge["original_weight"] == 10.5
    assert edge["connection_type"] == "Fiber"
    assert edge["capacity"] == 100


def test_get_node_label_with_and_without_label():
    model = SpatialGraphModel()
    model.add_spatial_node(1, "Bandung")
    model.add_spatial_node(2)

    assert model.get_node_label(1) == "1 (Bandung)"
    assert model.get_node_label(2) == "Node_2"
    assert model.get_node_label(99) == "Node_99"


def test_get_positions_returns_node_coordinates():
    model = SpatialGraphModel()
    model.add_spatial_node(1, "A", (10, 20))
    model.add_spatial_node(2, "B", (30, 40))

    assert model.get_positions() == {
        1: (10, 20),
        2: (30, 40),
    }


def test_break_edge_without_original_weight():
    model = SpatialGraphModel()
    model.nx_graph.add_edge(1, 2, weight=15)

    model.break_edge(1, 2, reason="Kabel putus", broken_weight=9999)

    edge = model.get_edge_data(1, 2)
    assert edge["original_weight"] == 15
    assert edge["weight"] == 9999
    assert edge["is_broken"] is True


def test_restore_edge_without_original_weight():
    model = SpatialGraphModel()
    model.nx_graph.add_edge(1, 2, weight=20)

    model.restore_edge(1, 2)

    edge = model.get_edge_data(1, 2)
    assert edge["weight"] == 20
    assert edge["is_broken"] is False
    assert edge["broken_reason"] is None


def test_get_topology_dict():
    model = SpatialGraphModel()
    model.add_spatial_node(1, "A", (10, 20))
    model.add_spatial_node(2, "B")
    model.add_weighted_edge(1, 2, 15)

    topology = model.get_topology_dict()

    assert len(topology["nodes"]) == 2
    assert len(topology["edges"]) == 1
    assert topology["nodes"][0]["label"] == "A"
    assert topology["nodes"][0]["pos"] == [10, 20]
    assert topology["edges"][0] == {
        "from": 1,
        "to": 2,
        "weight": 15,
    }

