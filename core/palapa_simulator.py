from pathlib import Path
from typing import Any, Dict, Union

import algorithms
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from core.graph_model import SpatialGraphModel


class PalapaSimulator:
    """Controller simulasi dan benchmark topologi MST Palapa Ring."""

    def __init__(
        self,
        source: Union[SpatialGraphModel, str, Path],
        algorithm_key: str = "static_kruskal",
    ):
        if isinstance(source, SpatialGraphModel):
            self.model = source
            self.metadata: Dict[str, Any] = {}
            self.execution_plan: Dict[str, Any] = {}
        elif isinstance(source, (str, Path)):
            loader = ScenarioLoader(source)
            self.model = loader.build_graph_model()
            self.metadata = loader.get_metadata()
            self.execution_plan = loader.get_execution_plan()
        else:
            raise TypeError(
                "source harus berupa SpatialGraphModel atau path file YAML (str/Path)."
            )

        self.algorithm_key = AlgorithmRegistry.resolve(algorithm_key)
        self.solver = AlgorithmRegistry.create(self.algorithm_key, self.model)

        mst_edges, total_cost = self.solver.run()
        self.mst_edges = list(mst_edges)
        self.total_cost = float(total_cost)
        self.initial_cost = self.total_cost
