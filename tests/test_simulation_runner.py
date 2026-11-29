from types import SimpleNamespace

from core.base_algorithm import BaseGraphAlgorithm
from core.simulation_runner import SimulationObserver, SimulationRunner


class FakeSolver(BaseGraphAlgorithm):
    SUPPORTED_EVENT_TYPES = frozenset({"edge_update"})

    def __init__(self):
        super().__init__(SimpleNamespace(nx_graph=None))
        self.received_events = []

    def run(self, start_node, goal_node):
        return [start_node, goal_node], 10.0

    def handle_dynamic_event(self, event_data):
        self.received_events.append(event_data)
        return [event_data["start"], 2, event_data["goal"]], 8.0


class FakeSolverWithoutEventRestriction(FakeSolver):
    SUPPORTED_EVENT_TYPES = None


class RecordingObserver(SimulationObserver):
    def __init__(self):
        self.calls = []

    def on_initial_route(self, result):
        self.calls.append(("initial", result.initial_cost))

    def on_reroute(self, result, reroute):
        self.calls.append(("reroute", reroute.cost))

    def on_event_skipped(self, result, event):
        self.calls.append(("skipped", event["type"]))

    def on_complete(self, result):
        self.calls.append(("complete", len(result.reroutes)))


def make_plan(events=None):
    return {
        "start_node": 1,
        "goal_node": 3,
        "events": events or [],
    }


def make_event(event_type="edge_update", description="Update edge"):
    return {
        "type": event_type,
        "target_edge": [1, 3],
        "new_weight": 5.0,
        "description": description,
    }


def test_runner_executes_initial_route():
    solver = FakeSolver()
    metadata = {"case_id": "case_test"}

    runner = SimulationRunner(
        solver,
        make_plan(),
        metadata,
    )

    result = runner.execute()

    assert result.initial_path == [1, 3]
    assert result.initial_cost == 10.0
    assert result.algorithm_name == "FakeSolver"
    assert result.metadata is metadata
    assert result.initial_elapsed_ms >= 0


def test_runner_processes_supported_event():
    solver = FakeSolver()
    event = make_event()

    runner = SimulationRunner(
        solver,
        make_plan([event]),
        {},
    )

    result = runner.execute()

    assert len(result.reroutes) == 1
    assert result.reroutes[0].target_edge == (1, 3)
    assert result.reroutes[0].new_weight == 5.0
    assert result.reroutes[0].path == [1, 2, 3]
    assert result.reroutes[0].cost == 8.0
    assert result.reroutes[0].description == "Update edge"
    assert result.reroutes[0].elapsed_ms >= 0

    assert solver.received_events == [{
        "edge": (1, 3),
        "new_weight": 5.0,
        "start": 1,
        "goal": 3,
    }]


def test_runner_skips_unsupported_event():
    solver = FakeSolver()
    event = make_event("unknown_event")

    runner = SimulationRunner(
        solver,
        make_plan([event]),
        {},
    )

    result = runner.execute()

    assert result.reroutes == []
    assert result.skipped_events == [event]
    assert solver.received_events == []


def test_runner_processes_all_events_without_type_restriction():
    solver = FakeSolverWithoutEventRestriction()
    event = make_event("unknown_event")

    runner = SimulationRunner(
        solver,
        make_plan([event]),
        {},
    )

    result = runner.execute()

    assert len(result.reroutes) == 1
    assert result.skipped_events == []
    assert len(solver.received_events) == 1


def test_runner_notifies_observer_in_correct_order():
    solver = FakeSolver()
    observer = RecordingObserver()

    events = [
        make_event("edge_update"),
        make_event("unknown_event"),
    ]

    runner = SimulationRunner(
        solver,
        make_plan(events),
        {},
        observers=[observer],
    )

    runner.execute()

    assert observer.calls == [
        ("initial", 10.0),
        ("reroute", 8.0),
        ("skipped", "unknown_event"),
        ("complete", 1),
    ]


def test_runner_attach_adds_observer():
    solver = FakeSolver()
    observer = RecordingObserver()

    runner = SimulationRunner(
        solver,
        make_plan(),
        {},
    )

    runner.attach(observer)
    runner.execute()

    assert observer.calls == [
        ("initial", 10.0),
        ("complete", 0),
    ]


def test_runner_uses_empty_description_when_missing():
    solver = FakeSolver()
    event = make_event()
    event.pop("description")

    runner = SimulationRunner(
        solver,
        make_plan([event]),
        {},
    )

    result = runner.execute()

    assert result.reroutes[0].description == ""


def test_default_observer_methods_do_nothing():
    observer = SimulationObserver()

    observer.on_initial_route(None)
    observer.on_reroute(None, None)
    observer.on_event_skipped(None, {})
    observer.on_complete(None)
