import random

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


def test_break_and_restore_single_edge():
    sim = PalapaSimulator(CASE_24_PATH)
    initial_cost = sim.initial_cost

    # Putus manual dengan arah terbalik (34, 33)
    broken = sim.break_edge(34, 33, reason="Manual")
    assert broken is not None
    assert broken["edge"] == (33, 34)
    assert sim.break_edge(33, 34) is None  # sudah putus -> no-op

    summary = sim.get_state_summary()
    assert len(summary["broken_edges"]) == 1
    assert summary["is_connected"] is True
    assert summary["total_mst_cost"] != initial_cost

    # Pulihkan kembali
    restored = sim.restore_edge(34, 33)
    assert restored is not None
    assert restored["restored_weight"] == 418.0
    assert sim.restore_edge(33, 34) is None  # sudah aktif -> no-op

    summary_after = sim.get_state_summary()
    assert len(summary_after["broken_edges"]) == 0
    assert summary_after["total_mst_cost"] == pytest.approx(initial_cost)


def test_forest_detection_and_restore_all():
    sim = PalapaSimulator(CASE_24_PATH, algorithm_key="dynamic_hdt")
    sim.break_edge(6, 28, reason="Gempa")
    sim.break_edge(33, 34, reason="Nelayan")
    sim.break_edge(9, 10, reason="Gempa")

    summary = sim.get_state_summary()
    assert summary["is_connected"] is False
    assert summary["component_count"] == 2
    assert sorted(summary["component_sizes"]) == [10, 34]
    assert len(summary["broken_edges"]) == 3

    reset_summary = sim.restore_all_edges()
    assert reset_summary["is_connected"] is True
    assert reset_summary["component_count"] == 1
    assert len(reset_summary["broken_edges"]) == 0
    assert reset_summary["total_mst_cost"] == pytest.approx(sim.initial_cost)


def test_disaster_candidate_filters():
    sim = PalapaSimulator(CASE_24_PATH)
    G = sim.model.nx_graph

    nelayan_edges = sim.get_candidate_edges("nelayan")
    assert len(nelayan_edges) > 0
    assert all(G[u][v]["connection_type"].startswith("OSP Laut") for u, v in nelayan_edges)

    galian_edges = sim.get_candidate_edges("proyek_galian")
    assert len(galian_edges) > 0
    assert all(G[u][v]["connection_type"] == "OSP Darat" for u, v in galian_edges)

    gempa_edges = sim.get_candidate_edges("gempa")
    assert len(gempa_edges) == G.number_of_edges()
    assert len(gempa_edges) > len(nelayan_edges) + len(galian_edges)

    # Edge yang sudah putus tidak boleh muncul di kandidat
    u_galian, v_galian = galian_edges[0]
    sim.break_edge(u_galian, v_galian, reason="Proyek Galian")
    assert (u_galian, v_galian) not in sim.get_candidate_edges("proyek_galian")
    assert (u_galian, v_galian) not in sim.get_candidate_edges("gempa")


def test_invalid_disaster_type_raises_value_error():
    sim = PalapaSimulator(CASE_24_PATH)
    with pytest.raises(ValueError):
        sim.get_candidate_edges("tambang")


def test_trigger_random_failure_by_disaster_type():
    rng = random.Random(42)

    sim_nelayan = PalapaSimulator(CASE_24_PATH)
    res_nelayan = sim_nelayan.trigger_random_failure("nelayan", rng=rng)
    assert res_nelayan is not None
    assert res_nelayan["disaster_type"] == "nelayan"
    assert res_nelayan["connection_type"].startswith("OSP Laut")
    assert len(sim_nelayan.get_state_summary()["broken_edges"]) == 1

    sim_galian = PalapaSimulator(CASE_24_PATH)
    res_galian = sim_galian.trigger_random_failure("proyek_galian", rng=rng)
    assert res_galian is not None
    assert res_galian["disaster_type"] == "proyek_galian"
    assert res_galian["connection_type"] == "OSP Darat"
    assert len(sim_galian.get_state_summary()["broken_edges"]) == 1

    sim_gempa = PalapaSimulator(CASE_24_PATH)
    res_gempa = sim_gempa.trigger_random_failure("gempa", rng=rng)
    assert res_gempa is not None
    assert res_gempa["disaster_type"] == "gempa"
    assert len(sim_gempa.get_state_summary()["broken_edges"]) == 1


def test_trigger_random_failure_returns_none_when_exhausted():
    sim = PalapaSimulator(CASE_24_PATH)
    for u, v in sim.get_candidate_edges("proyek_galian"):
        sim.break_edge(u, v, reason="Setup")

    assert sim.trigger_random_failure("proyek_galian") is None
