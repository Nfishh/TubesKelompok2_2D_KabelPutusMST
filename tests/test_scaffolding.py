import traceback
from typing import Type
from cases.scenario_loader import ScenarioLoader
from core.base_algorithm import BaseGraphAlgorithm
from types import SimpleNamespace
from unittest.mock import patch

class SOTAScaffoldingAuditor:
    """Modul Scaffolding untuk mendiagnosis dan membedah eror pada algoritma SOTA mahasiswa."""

    def __init__(self, algorithm_class: Type[BaseGraphAlgorithm], yaml_path: str):
        self.algorithm_class = algorithm_class
        self.yaml_path = yaml_path
        self.loader = ScenarioLoader(yaml_path)
        self.metadata = self.loader.get_metadata()
        self.plan = self.loader.get_execution_plan()
        self.model = self.loader.build_graph_model()
        self.solver = None

    def run_full_diagnostic(self) -> bool:
        print(f"\n============================================================")
        print(f"  DIAGNOSTIC AUDIT: {self.algorithm_class.__name__}")
        print(f"  Case: {self.metadata.get('title', 'Unknown Case')}")
        print(f"============================================================\n")

        if not self._audit_class_structure():
            return False
        if not self._audit_initial_run():
            return False
        if not self._audit_dynamic_events():
            return False
        if not self._audit_trace_integrity():
            return False

        print(f"\n[PASSED] ALL TESTS PASSED! Algoritma Anda Valid & Robust.")
        return True

    def _audit_class_structure(self) -> bool:
        print("[STAGE 1/4] Auditing Class Inheritance & Interface...")
        if not issubclass(self.algorithm_class, BaseGraphAlgorithm):
            print("❌ FAIL: Kelas harus menuruni 'BaseGraphAlgorithm'!")
            return False
        try:
            self.solver = self.algorithm_class(self.model)
            print("  ✓ Class Instantiation Success.")
            return True
        except Exception as e:
            print(f"❌ FAIL: Eror saat inisialisasi kelas {self.algorithm_class.__name__}: {e}")
            traceback.print_exc()
            return False

    def _audit_initial_run(self) -> bool:
        print("\n[STAGE 2/4] Auditing Initial Search (Phase 1)...")
        start, goal = self.plan["start_node"], self.plan["goal_node"]
        try:
            path, cost = self.solver.run(start, goal)
            if not isinstance(path, list) or len(path) == 0:
                print(f"❌ FAIL: Rute tidak valid atau kosong: {path}")
                return False
            if path[0] != start or path[-1] != goal:
                print(f"❌ FAIL: Rute salah! Start={path[0]} (harus {start}), Goal={path[-1]} (harus {goal}).")
                return False
            print(f"  ✓ Initial Path Valid: {path} | Cost: {cost}")
            return True
        except Exception as e:
            print(f"❌ FAIL: Crash pada method run():")
            traceback.print_exc()
            return False

    def _audit_dynamic_events(self) -> bool:
        print("\n[STAGE 3/4] Auditing Dynamic Event Handling (Phase 2)...")
        start, goal = self.plan["start_node"], self.plan["goal_node"]

        for idx, event in enumerate(self.plan.get("events", []), 1):
            target_edge = tuple(event["target_edge"])
            new_weight = event["new_weight"]
            event_data = {"edge": target_edge, "new_weight": new_weight, "start": start, "goal": goal}

            print(f"  -> Testing Event #{idx}: Edge {target_edge} weight -> {new_weight}")
            try:
                path, cost = self.solver.handle_dynamic_event(event_data)
                if not isinstance(path, list) or len(path) == 0:
                    print(f"❌ FAIL pada Event #{idx}: Rute tidak valid: {path}")
                    return False
                print(f"  ✓ Dynamic Event #{idx} Success -> Path: {path} | Cost: {cost}")
            except Exception as e:
                print(f"❌ FAIL: Crash pada handle_dynamic_event() Event #{idx}:")
                traceback.print_exc()
                return False
        return True

    def _audit_trace_integrity(self) -> bool:
        print("\n[STAGE 4/4] Auditing Quantitative Trace Log Integrity...")
        if self.solver.step_count == 0 or len(self.solver.delta_logs) == 0:
            print("❌ FAIL: 'delta_logs' kosong! Panggil 'self.log_step()' di dalam algoritma Anda.")
            return False
        print(f"  ✓ Trace Log Integrity OK. Total Logged Steps: {self.solver.step_count}")
        return True


# Fungsi tes otomatis untuk PyTest
def test_static_dijkstra_baseline():
    from algorithms.pathfinding.static_dijkstra import StaticDijkstra
    from config.settings import DEFAULT_YAML_SCENARIO

    auditor = SOTAScaffoldingAuditor(StaticDijkstra, str(DEFAULT_YAML_SCENARIO))
    assert auditor.run_full_diagnostic() is True

def test_auditor_rejects_invalid_algorithm_class(capsys):
    """Memastikan auditor menolak kelas yang bukan turunan BaseGraphAlgorithm."""

    from config.settings import DEFAULT_YAML_SCENARIO

    class InvalidAlgorithm:
        pass

    auditor = SOTAScaffoldingAuditor(
        InvalidAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

    captured = capsys.readouterr()
    assert "Kelas harus menuruni 'BaseGraphAlgorithm'" in captured.out

def test_auditor_handles_initialization_error(capsys):
    """Memastikan auditor menangani kegagalan inisialisasi algoritma."""

    from config.settings import DEFAULT_YAML_SCENARIO

    class BrokenAlgorithm(BaseGraphAlgorithm):
        def __init__(self, model):
            raise RuntimeError("Initialization failed")

        def run(self, start_node=None, goal_node=None):
            return [], 0

        def handle_dynamic_event(self, event_data):
            return [], 0

    auditor = SOTAScaffoldingAuditor(
        BrokenAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False
    assert auditor.solver is None

    captured = capsys.readouterr()
    assert "Initialization failed" in captured.out

def test_auditor_rejects_empty_initial_path():
    from config.settings import DEFAULT_YAML_SCENARIO

    class EmptyPathAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            return [], 0

        def handle_dynamic_event(self, event_data):
            return [], 0

    auditor = SOTAScaffoldingAuditor(
        EmptyPathAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

def test_auditor_rejects_incorrect_initial_path(capsys):
    from config.settings import DEFAULT_YAML_SCENARIO

    class WrongPathAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            return ["WRONG", goal_node], 10

        def handle_dynamic_event(self, event_data):
            return [], 0

    auditor = SOTAScaffoldingAuditor(
        WrongPathAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

    captured = capsys.readouterr()
    assert "Rute salah!" in captured.out

def test_auditor_handles_initial_run_exception(capsys):
    from config.settings import DEFAULT_YAML_SCENARIO

    class CrashingAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            raise RuntimeError("Initial run failed")

        def handle_dynamic_event(self, event_data):
            return [], 0

    auditor = SOTAScaffoldingAuditor(
        CrashingAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

    captured = capsys.readouterr()
    assert "Crash pada method run()" in captured.out

def test_auditor_rejects_empty_dynamic_event_path(capsys):
    from config.settings import DEFAULT_YAML_SCENARIO

    class EmptyDynamicPathAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            return [start_node, goal_node], 10

        def handle_dynamic_event(self, event_data):
            return [], 0

    auditor = SOTAScaffoldingAuditor(
        EmptyDynamicPathAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

    captured = capsys.readouterr()
    assert "Rute tidak valid" in captured.out

def test_auditor_handles_dynamic_event_exception(capsys):
    from config.settings import DEFAULT_YAML_SCENARIO

    class CrashingDynamicAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            return [start_node, goal_node], 10

        def handle_dynamic_event(self, event_data):
            raise RuntimeError("Dynamic event failed")

    auditor = SOTAScaffoldingAuditor(
        CrashingDynamicAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

    captured = capsys.readouterr()
    assert "Crash pada handle_dynamic_event()" in captured.out

def test_auditor_rejects_empty_trace_logs(capsys):
    from config.settings import DEFAULT_YAML_SCENARIO

    class NoTraceAlgorithm(BaseGraphAlgorithm):
        def run(self, start_node=None, goal_node=None):
            return [start_node, goal_node], 10

        def handle_dynamic_event(self, event_data):
            return [event_data["start"], event_data["goal"]], 10

    auditor = SOTAScaffoldingAuditor(
        NoTraceAlgorithm,
        str(DEFAULT_YAML_SCENARIO),
    )

    assert auditor.run_full_diagnostic() is False

    captured = capsys.readouterr()
    assert "'delta_logs' kosong!" in captured.out