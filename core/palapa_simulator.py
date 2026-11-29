import copy
import math
import random
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import networkx as nx

import algorithms  # noqa: F401 - memastikan seluruh algoritma terdaftar di AlgorithmRegistry
from algorithms.registry import AlgorithmRegistry
from cases.scenario_loader import ScenarioLoader
from core.graph_model import SpatialGraphModel


class PalapaSimulator:
    """Controller simulasi dan benchmark topologi MST Palapa Ring."""

    DISASTER_RULES: Dict[str, Dict[str, Any]] = {
        "nelayan": {
            "label": "Aktivitas Nelayan (Jangkar/Penangkapan Ikan)",
            "matcher": lambda conn_type: conn_type.startswith("OSP Laut"),
        },
        "proyek_galian": {
            "label": "Proyek Galian / Pengerukan",
            "matcher": lambda conn_type: conn_type == "OSP Darat",
        },
        "gempa": {
            "label": "Gempa Bumi",
            "matcher": lambda conn_type: True,
        },
    }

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
        self.compare_keys: List[str] = []
        self.compare_models: Dict[str, SpatialGraphModel] = {}
        self.compare_solvers: Dict[str, Any] = {}
        self.last_benchmark: List[Dict[str, Any]] = []
        self.plan_events: List[Dict[str, Any]] = list(self.execution_plan.get("events", []))
        self.plan_cursor: int = 0

        self._rebuild_solvers()
        self.initial_cost = self.total_cost

    @staticmethod
    def _count_mst_components(
        model: SpatialGraphModel, mst_edges: Sequence[Tuple[int, int, float]]
    ) -> int:
        """Menghitung jumlah komponen terhubung berdasarkan edge MST/Forest."""
        tree_graph = nx.Graph()
        tree_graph.add_nodes_from(model.nx_graph.nodes())
        for u, v, _ in mst_edges:
            tree_graph.add_edge(u, v)
        return nx.number_connected_components(tree_graph)

    def _measure_solver_call(
        self,
        key: str,
        solver: Any,
        model: SpatialGraphModel,
        fn,
    ) -> Tuple[List[Tuple[int, int, float]], float, Dict[str, Any]]:
        """Menjalankan fungsi solver dan mencatat metrik performa terukur."""
        steps_before = int(solver.step_count)
        t_start = time.perf_counter()
        mst_edges, total_cost = fn()
        elapsed_ms = (time.perf_counter() - t_start) * 1000.0

        mst_list = list(mst_edges)
        cost_val = float(total_cost)
        metric = {
            "algorithm": key,
            "elapsed_ms": elapsed_ms,
            "delta_steps": int(solver.step_count) - steps_before,
            "total_steps": int(solver.step_count),
            "total_cost": cost_val,
            "component_count": self._count_mst_components(model, mst_list),
        }
        return mst_list, cost_val, metric

    def _rebuild_solvers(self) -> None:
        """Membangun ulang solver utama dan salinan terisolasi solver pembanding."""
        self.solver = AlgorithmRegistry.create(self.algorithm_key, self.model)
        mst_edges, total_cost, primary_metric = self._measure_solver_call(
            self.algorithm_key, self.solver, self.model, self.solver.run
        )
        self.mst_edges = mst_edges
        self.total_cost = total_cost

        benchmarks = [primary_metric]
        self.compare_models = {}
        self.compare_solvers = {}
        for key in self.compare_keys:
            cloned_model = copy.deepcopy(self.model)
            compare_solver = AlgorithmRegistry.create(key, cloned_model)
            _, _, comp_metric = self._measure_solver_call(
                key, compare_solver, cloned_model, compare_solver.run
            )
            self.compare_models[key] = cloned_model
            self.compare_solvers[key] = compare_solver
            benchmarks.append(comp_metric)

        self.last_benchmark = benchmarks

    @staticmethod
    def _set_broken_metadata(
        model: SpatialGraphModel,
        u: int,
        v: int,
        is_broken: bool,
        reason: Optional[str],
    ) -> None:
        """Memperbarui metadata status putus tanpa mengubah weight sebelum handle_dynamic_event."""
        data = model.get_edge_data(u, v)
        if "original_weight" not in data:
            data["original_weight"] = data.get("weight", 1.0)
        data["is_broken"] = is_broken
        data["broken_reason"] = reason

    def set_active_algorithms(
        self,
        primary_key: str,
        compare_keys: Optional[Sequence[str]] = None,
    ) -> Dict[str, Any]:
        """Mengatur algoritma utama dan daftar algoritma pembanding secara terisolasi."""
        resolved_primary = AlgorithmRegistry.resolve(primary_key)
        resolved_compare: List[str] = []
        for raw_key in compare_keys or ():
            resolved = AlgorithmRegistry.resolve(raw_key)
            if resolved != resolved_primary and resolved not in resolved_compare:
                resolved_compare.append(resolved)

        self.algorithm_key = resolved_primary
        self.compare_keys = resolved_compare
        self._rebuild_solvers()

        return {
            "primary": self.algorithm_key,
            "compare": list(self.compare_keys),
        }

    def _apply_dynamic_event(self, u: int, v: int, new_weight: float) -> None:
        """Meneruskan event perubahan bobot ke solver utama dan pembanding sambil mengukur performa."""
        event_payload = {"edge": (u, v), "new_weight": float(new_weight)}
        mst_edges, total_cost, primary_metric = self._measure_solver_call(
            self.algorithm_key,
            self.solver,
            self.model,
            lambda: self.solver.handle_dynamic_event(dict(event_payload)),
        )
        self.mst_edges = mst_edges
        self.total_cost = total_cost

        benchmarks = [primary_metric]
        for key in self.compare_keys:
            comp_solver = self.compare_solvers[key]
            comp_model = self.compare_models[key]
            _, _, comp_metric = self._measure_solver_call(
                key,
                comp_solver,
                comp_model,
                lambda s=comp_solver: s.handle_dynamic_event(dict(event_payload)),
            )
            benchmarks.append(comp_metric)

        self.last_benchmark = benchmarks

    @staticmethod
    def _set_broken_metadata(
        model: SpatialGraphModel,
        u: int,
        v: int,
        is_broken: bool,
        reason: Optional[str],
    ) -> None:
        """Memperbarui metadata status putus tanpa mengubah weight sebelum handle_dynamic_event."""
        data = model.get_edge_data(u, v)
        if "original_weight" not in data:
            data["original_weight"] = data.get("weight", 1.0)
        data["is_broken"] = is_broken
        data["broken_reason"] = reason

    def get_candidate_edges(self, disaster_type: str) -> List[Tuple[int, int]]:
        """Mengembalikan daftar edge aktif yang memenuhi filter jenis bencana."""
        key = disaster_type.strip().lower()
        if key not in self.DISASTER_RULES:
            raise ValueError(
                f"Jenis bencana '{disaster_type}' tidak dikenal. "
                f"Pilihan valid: {sorted(self.DISASTER_RULES)}"
            )

        matcher = self.DISASTER_RULES[key]["matcher"]
        candidates: List[Tuple[int, int]] = []
        for u, v, data in self.model.nx_graph.edges(data=True):
            weight = float(data.get("weight", 1.0))
            if data.get("is_broken", False) or weight >= 9999.0:
                continue
            if matcher(data.get("connection_type", "")):
                candidates.append((u, v))
        return candidates

    def trigger_random_failure(
        self, disaster_type: str, rng: Optional[random.Random] = None
    ) -> Optional[Dict[str, Any]]:
        """Memutus tepat 1 edge aktif secara acak sesuai kategori bencana."""
        key = disaster_type.strip().lower()
        candidates = self.get_candidate_edges(key)
        if not candidates:
            return None

        chooser = rng if rng is not None else random
        u, v = chooser.choice(candidates)
        reason = self.DISASTER_RULES[key]["label"]

        result = self.break_edge(u, v, reason=reason)
        if result is not None:
            result["disaster_type"] = key
        return result

    def break_edge(
        self, u: int, v: int, reason: str = "Manual", broken_weight: float = 9999.0
    ) -> Optional[Dict[str, Any]]:
        """Memutus satu edge secara manual/spesifik dan menghitung ulang MST."""
        eu, ev = self.model.resolve_edge(u, v)
        data = self.model.get_edge_data(eu, ev)
        if data.get("is_broken", False):
            return None

        self._set_broken_metadata(self.model, eu, ev, is_broken=True, reason=reason)
        for comp_model in self.compare_models.values():
            self._set_broken_metadata(comp_model, eu, ev, is_broken=True, reason=reason)

        self._apply_dynamic_event(eu, ev, broken_weight)
        return {
            "edge": (eu, ev),
            "connection_type": data.get("connection_type", ""),
            "reason": reason,
            "original_weight": float(data.get("original_weight", 1.0)),
            "new_weight": float(broken_weight),
            "benchmark": list(self.last_benchmark),
        }

    def restore_edge(self, u: int, v: int) -> Optional[Dict[str, Any]]:
        """Memulihkan satu edge yang putus ke bobot aslinya."""
        eu, ev = self.model.resolve_edge(u, v)
        data = self.model.get_edge_data(eu, ev)
        if not data.get("is_broken", False):
            return None

        restored_weight = float(data.get("original_weight", data.get("weight", 1.0)))
        self._set_broken_metadata(self.model, eu, ev, is_broken=False, reason=None)
        for comp_model in self.compare_models.values():
            self._set_broken_metadata(comp_model, eu, ev, is_broken=False, reason=None)

        self._apply_dynamic_event(eu, ev, restored_weight)
        return {
            "edge": (eu, ev),
            "connection_type": data.get("connection_type", ""),
            "restored_weight": restored_weight,
            "benchmark": list(self.last_benchmark),
        }

    def restore_all_edges(self) -> Dict[str, Any]:
        """Memulihkan seluruh edge ke kondisi awal dan mereset solver."""
        self.plan_cursor = 0
        self.model.restore_all_edges()
        self._rebuild_solvers()
        return self.get_state_summary()

    def reset_execution_plan(self) -> Dict[str, Any]:
        """Mengembalikan posisi playback execution_plan ke awal (step 0)."""
        return self.restore_all_edges()

    def step_execution_plan(self) -> Optional[Dict[str, Any]]:
        """Menjalankan 1 langkah berikutnya dari execution_plan beserta benchmark-nya."""
        if self.plan_cursor >= len(self.plan_events):
            return None

        event = self.plan_events[self.plan_cursor]
        u, v = event["target_edge"]
        eu, ev = self.model.resolve_edge(u, v)
        new_weight = float(event["new_weight"])
        description = event.get("description", "")
        step_num = event.get("step", self.plan_cursor + 1)

        is_break = new_weight >= 9999.0 or math.isinf(new_weight)
        reason = (description or f"Plan Step {step_num}") if is_break else None

        self._set_broken_metadata(self.model, eu, ev, is_broken=is_break, reason=reason)
        for comp_model in self.compare_models.values():
            self._set_broken_metadata(comp_model, eu, ev, is_broken=is_break, reason=reason)

        self._apply_dynamic_event(eu, ev, new_weight)
        self.plan_cursor += 1

        return {
            "step": step_num,
            "cursor": self.plan_cursor,
            "total_steps": len(self.plan_events),
            "has_next": self.plan_cursor < len(self.plan_events),
            "edge": (eu, ev),
            "new_weight": new_weight,
            "action": "break" if is_break else "restore",
            "description": description,
            "benchmark": list(self.last_benchmark),
            "summary": self.get_state_summary(),
        }

    def run_execution_plan_benchmark(
        self, algorithm_keys: Optional[Sequence[str]] = None
    ) -> Dict[str, Any]:
        """Menjalankan benchmark penuh execution_plan secara terisolasi tanpa mengubah state aktif."""
        raw_keys = (
            [self.algorithm_key] + self.compare_keys
            if algorithm_keys is None
            else list(algorithm_keys)
        )
        if not raw_keys:
            raise ValueError("Minimal satu algoritma harus dipilih untuk benchmark.")

        resolved_keys: List[str] = []
        for raw_key in raw_keys:
            resolved = AlgorithmRegistry.resolve(raw_key)
            if resolved not in resolved_keys:
                resolved_keys.append(resolved)

        base_model = copy.deepcopy(self.model)
        base_model.restore_all_edges()

        summary_rows: List[Dict[str, Any]] = []
        per_step_by_algo: Dict[str, List[Dict[str, Any]]] = {}

        for algo_key in resolved_keys:
            bench_model = copy.deepcopy(base_model)
            solver = AlgorithmRegistry.create(algo_key, bench_model)

            _, _, init_metric = self._measure_solver_call(
                algo_key, solver, bench_model, solver.run
            )

            step_records: List[Dict[str, Any]] = []
            for idx, event in enumerate(self.plan_events):
                u, v = event["target_edge"]
                eu, ev = bench_model.resolve_edge(u, v)
                new_weight = float(event["new_weight"])
                step_num = event.get("step", idx + 1)
                description = event.get("description", "")

                is_break = new_weight >= 9999.0 or math.isinf(new_weight)
                reason = (description or f"Plan Step {step_num}") if is_break else None
                self._set_broken_metadata(
                    bench_model, eu, ev, is_broken=is_break, reason=reason
                )

                payload = {"edge": (eu, ev), "new_weight": new_weight}
                _, _, step_metric = self._measure_solver_call(
                    algo_key,
                    solver,
                    bench_model,
                    lambda s=solver, p=payload: s.handle_dynamic_event(p),
                )
                step_records.append(
                    {
                        "step": step_num,
                        "edge": (eu, ev),
                        "action": "break" if is_break else "restore",
                        "new_weight": new_weight,
                        "elapsed_ms": step_metric["elapsed_ms"],
                        "delta_steps": step_metric["delta_steps"],
                        "total_cost": step_metric["total_cost"],
                        "component_count": step_metric["component_count"],
                    }
                )

            per_step_by_algo[algo_key] = step_records
            total_reroute_ms = sum(s["elapsed_ms"] for s in step_records)
            total_elapsed_ms = init_metric["elapsed_ms"] + total_reroute_ms
            total_steps = int(solver.step_count)
            initial_steps = int(init_metric["delta_steps"])

            summary_rows.append(
                {
                    "algorithm": algo_key,
                    "initial_ms": init_metric["elapsed_ms"],
                    "total_reroute_ms": total_reroute_ms,
                    "total_elapsed_ms": total_elapsed_ms,
                    "initial_steps": initial_steps,
                    "reroute_steps": total_steps - initial_steps,
                    "total_steps": total_steps,
                    "initial_cost": init_metric["total_cost"],
                    "final_cost": (
                        step_records[-1]["total_cost"]
                        if step_records
                        else init_metric["total_cost"]
                    ),
                    "final_components": (
                        step_records[-1]["component_count"]
                        if step_records
                        else init_metric["component_count"]
                    ),
                }
            )

        baseline_ms = summary_rows[0]["total_elapsed_ms"]
        for row in summary_rows:
            row["speedup_vs_first"] = (
                baseline_ms / row["total_elapsed_ms"]
                if row["total_elapsed_ms"] > 0
                else 1.0
            )

        return {
            "case_id": self.metadata.get("case_id", ""),
            "title": self.metadata.get("title", ""),
            "algorithms": resolved_keys,
            "total_events": len(self.plan_events),
            "summary": summary_rows,
            "per_step": per_step_by_algo,
        }

    def get_state_summary(self) -> Dict[str, Any]:
        """Mengembalikan ringkasan state jaringan untuk GUI dan pengujian."""
        G = self.model.nx_graph
        active_graph = nx.Graph()
        active_graph.add_nodes_from(G.nodes(data=True))

        mst_keys = {tuple(sorted((u, v))) for u, v, _ in self.mst_edges}
        broken_edges = []
        backup_edges = []

        for u, v, data in G.edges(data=True):
            weight = float(data.get("weight", 1.0))
            if data.get("is_broken", False) or weight >= 9999.0:
                broken_edges.append(
                    {
                        "edge": (u, v),
                        "connection_type": data.get("connection_type", ""),
                        "reason": data.get("broken_reason") or "Unknown",
                        "original_weight": float(data.get("original_weight", weight)),
                    }
                )
            else:
                active_graph.add_edge(u, v, weight=weight)
                if tuple(sorted((u, v))) not in mst_keys:
                    backup_edges.append((u, v, weight))

        components = list(nx.connected_components(active_graph))
        component_sizes = sorted((len(c) for c in components), reverse=True)
        component_count = len(components)

        return {
            "algorithm": self.algorithm_key,
            "mst_edges": list(self.mst_edges),
            "backup_edges": backup_edges,
            "broken_edges": broken_edges,
            "total_mst_cost": self.total_cost,
            "initial_mst_cost": self.initial_cost,
            "cost_delta": self.total_cost - self.initial_cost,
            "component_count": component_count,
            "component_sizes": component_sizes,
            "is_connected": component_count == 1,
            "benchmark": list(self.last_benchmark),
            "execution_plan": {
                "cursor": self.plan_cursor,
                "total_events": len(self.plan_events),
                "has_next": self.plan_cursor < len(self.plan_events),
            },
        }
