import pytest

from cases.scenario_loader import ScenarioLoader
from config.settings import CASES_DIR
from core.palapa_simulator import PalapaSimulator

CASE_24_PATH = CASES_DIR / "case_24_kabel_putus.yaml"


def test_init_from_yaml_path():
    sim = PalapaSimulator(CASE_24_PATH)
    assert sim.algorithm_key == "static_kruskal"
    assert sim.metadata.get("case_id") == "case_24_palapa_kabel_putus"
    assert len(sim.execution_plan.get("events", [])) == 6
    assert len(sim.mst_edges) == 43
    assert sim.initial_cost == sim.total_cost


def test_init_from_graph_model():
    model = ScenarioLoader(CASE_24_PATH).build_graph_model()
    sim = PalapaSimulator(model, algorithm_key="static_prim")
    assert sim.model is model
    assert sim.algorithm_key == "static_prim"
    assert len(sim.mst_edges) == 43


def test_init_invalid_algorithm_raises_key_error():
    with pytest.raises(KeyError):
        PalapaSimulator(CASE_24_PATH, algorithm_key="algoritma_tidak_ada")


def test_init_invalid_source_raises_type_error():
    with pytest.raises(TypeError):
        PalapaSimulator(12345)  # type: ignore[arg-type]
