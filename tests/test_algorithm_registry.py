import pytest

from algorithms.registry import AlgorithmRegistry, resolve_algorithm_key
from algorithms.spanning_tree.static_kruskal import StaticKruskal
from unittest.mock import Mock

@pytest.fixture(autouse=True)
def clean_registry():
    original_algorithms = AlgorithmRegistry._algorithms.copy()
    original_aliases = AlgorithmRegistry._aliases.copy()

    AlgorithmRegistry._algorithms.clear()
    AlgorithmRegistry._aliases.clear()

    yield

    AlgorithmRegistry._algorithms.clear()
    AlgorithmRegistry._algorithms.update(original_algorithms)

    AlgorithmRegistry._aliases.clear()
    AlgorithmRegistry._aliases.update(original_aliases)


def test_register_and_resolve_algorithm():
    AlgorithmRegistry.register("kruskal", StaticKruskal)

    assert AlgorithmRegistry.resolve("kruskal") == "kruskal"


def test_register_alias_and_resolve():
    AlgorithmRegistry.register("kruskal", StaticKruskal)
    AlgorithmRegistry.register_alias("mst", "kruskal")

    assert AlgorithmRegistry.resolve("mst") == "kruskal"


def test_resolve_unknown_algorithm_raises_key_error():
    with pytest.raises(KeyError, match="tidak terdaftar"):
        AlgorithmRegistry.resolve("unknown")


def test_create_algorithm_from_registry():
    AlgorithmRegistry.register("kruskal", StaticKruskal)

    graph_model = Mock()
    graph_model.nx_graph = Mock()

    algorithm = AlgorithmRegistry.create("kruskal", graph_model)

    assert isinstance(algorithm, StaticKruskal)
    assert algorithm.model is graph_model

def test_available_returns_sorted_algorithm_ids():
    AlgorithmRegistry.register("z_algorithm", StaticKruskal)
    AlgorithmRegistry.register("a_algorithm", StaticKruskal)

    assert AlgorithmRegistry.available() == [
        "a_algorithm",
        "z_algorithm",
    ]


def test_resolve_algorithm_key_uses_cli_override_first():
    result = resolve_algorithm_key(
        "cli_algorithm",
        {"algorithm": "plan_algorithm"},
        {"algorithm": "metadata_algorithm"},
        "default_algorithm",
    )

    assert result == "cli_algorithm"


def test_resolve_algorithm_key_uses_plan_when_cli_missing():
    result = resolve_algorithm_key(
        None,
        {"algorithm": "plan_algorithm"},
        {"algorithm": "metadata_algorithm"},
        "default_algorithm",
    )

    assert result == "plan_algorithm"


def test_resolve_algorithm_key_uses_metadata_when_cli_and_plan_missing():
    result = resolve_algorithm_key(
        None,
        {},
        {"algorithm": "metadata_algorithm"},
        "default_algorithm",
    )

    assert result == "metadata_algorithm"


def test_resolve_algorithm_key_uses_default_when_others_missing():
    result = resolve_algorithm_key(
        None,
        {},
        {},
        "default_algorithm",
    )

    assert result == "default_algorithm"
