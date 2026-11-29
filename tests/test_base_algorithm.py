import pytest

from core.base_algorithm import BaseGraphAlgorithm
from core.graph_model import SpatialGraphModel


def test_base_algorithm_cannot_be_instantiated_directly():
    """Memastikan kelas abstrak tidak bisa dibuat secara langsung."""

    model = SpatialGraphModel()

    with pytest.raises(TypeError):
        BaseGraphAlgorithm(model)


def test_abstract_methods_can_be_called_through_super():
    """Memastikan implementasi abstrak induk dapat dipanggil secara eksplisit."""

    class ConcreteAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            return super().run(start_node, goal_node)

        def handle_dynamic_event(self, event_data):
            return super().handle_dynamic_event(event_data)

    algorithm = ConcreteAlgorithm(SpatialGraphModel())

    assert algorithm.run("A", "B") is None
    assert algorithm.handle_dynamic_event({}) is None