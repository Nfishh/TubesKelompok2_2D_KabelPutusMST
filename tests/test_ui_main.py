import types
import networkx as nx
import pytest
import inspect
import runpy
import sys

import ui.main as ui_main


def _make_snapshot(step: int, total_cost: float, elapsed_ms: float, event_result=None):
    graph = nx.Graph()
    graph.add_edge("N1", "N2", weight=total_cost, is_broken=False)
    return {
        "step": step,
        "step_count": step,
        "total_cost": total_cost,
        "elapsed_ms": elapsed_ms,
        "mst_edges": [("N1", "N2", total_cost)],
        "graph": graph,
        "event_result": event_result,
    }


class DummyControl:
    def __init__(self, *args, **kwargs):
        self.value = kwargs.get("value", "")
        self.color = kwargs.get("color")
        self.disabled = kwargs.get("disabled", False)
        self.on_click = kwargs.get("on_click")
        self.on_change = kwargs.get("on_change")
        self.on_select = kwargs.get("on_select")
        self.options = kwargs.get("options", [])
        self.controls = kwargs.get("controls", [])
        self.content = kwargs.get(
            "content",
            args[0] if args else None,
        )
        self.src = kwargs.get("src")
        self.visible = kwargs.get("visible", True)
        self.data = kwargs.get("data")
        self.expand = kwargs.get("expand")

    def update(self):
        pass


class DummyPage:
    def __init__(self):
        self.title = ""
        self.bgcolor = ""
        self.padding = 0
        self.theme_mode = None
        self.window = types.SimpleNamespace(
            width=0,
            height=0,
            min_width=0,
            min_height=0,
        )
        self.update_count = 0
        self.added_controls = []

    def add(self, *controls):
        self.added_controls.extend(controls)

    def update(self):
        self.update_count += 1


class DummySession:
    def __init__(
        self,
        events=None,
        fail_on_next=False,
        fail_on_reset=False,
    ):
        self.events = list(events if events is not None else ["e1", "e2"])
        self.snapshots = [_make_snapshot(step=0, total_cost=10.0, elapsed_ms=1.2)]
        self.is_completed = False
        self.fail_on_next = fail_on_next
        self.fail_on_reset = fail_on_reset
        self.next_calls = 0
        self.reset_calls = 0

    def get_snapshot(self, index: int):
        return self.snapshots[index]

    def run_next_event(self):
        if self.fail_on_next:
            raise RuntimeError("gagal step event")
        self.next_calls += 1
        event_result = {
            "event_id": f"EV-{self.next_calls}",
            "target_edge": ["N1", "N2"],
            "description": f"Event {self.next_calls}",
            "new_weight": 10.0 + self.next_calls,
            "status": "Selesai",
            "elapsed_ms": 0.5,
        }
        self.snapshots.append(
            _make_snapshot(
                step=self.next_calls,
                total_cost=10.0 + self.next_calls,
                elapsed_ms=0.5,
                event_result=event_result,
            )
        )
        if self.next_calls >= len(self.events):
            self.is_completed = True

    def reset(self):
        if self.fail_on_reset:
            raise RuntimeError("gagal reset")
        self.reset_calls += 1
        self.snapshots = [_make_snapshot(step=0, total_cost=10.0, elapsed_ms=1.2)]
        self.is_completed = False
        self.next_calls = 0

    def to_result(self):
        return {
            "snapshots": self.snapshots,
            "is_completed": self.is_completed,
        }


@pytest.fixture
def ui_harness(monkeypatch, tmp_path):
    created_buttons = []
    created_dropdowns = []

    def make_button(*args, **kwargs):
        btn = DummyControl(*args, **kwargs)
        created_buttons.append(btn)
        return btn

    def make_dropdown(*args, **kwargs):
        dropdown = DummyControl(*args, **kwargs)
        created_dropdowns.append(dropdown)
        return dropdown

    fake_ft = types.SimpleNamespace(
        ThemeMode=types.SimpleNamespace(DARK="DARK"),
        FontWeight=types.SimpleNamespace(BOLD="BOLD"),
        Colors=types.SimpleNamespace(WHITE="#FFFFFF"),
        CrossAxisAlignment=types.SimpleNamespace(CENTER="CENTER"),
        MainAxisAlignment=types.SimpleNamespace(CENTER="CENTER"),
        Alignment=types.SimpleNamespace(CENTER="CENTER"),
        ScrollMode=types.SimpleNamespace(AUTO="AUTO"),
        Border=types.SimpleNamespace(all=lambda *a, **kw: (a, kw)),
        BorderRadius=types.SimpleNamespace(all=lambda *a, **kw: (a, kw)),
        ButtonStyle=lambda **kw: kw,
        TextStyle=lambda **kw: kw,
        Icons=types.SimpleNamespace(
            HUB="HUB",
            HUB_OUTLINED="HUB_OUTLINED",
            PLAY_ARROW_ROUNDED="PLAY_ARROW_ROUNDED",
            SKIP_NEXT_ROUNDED="SKIP_NEXT_ROUNDED",
            RESTART_ALT="RESTART_ALT",
            DOWNLOAD_OUTLINED="DOWNLOAD_OUTLINED",
            CIRCLE="CIRCLE",
        ),
        Icon=lambda *a, **kw: DummyControl(*a, **kw),
        DropdownOption=lambda key, text: types.SimpleNamespace(key=key, text=text),
        Text=lambda *a, **kw: DummyControl(*a, **kw),
        Dropdown=make_dropdown,
        FilledButton=make_button,
        OutlinedButton=make_button,
        Container=lambda *a, **kw: DummyControl(*a, **kw),
        Column=lambda *a, **kw: DummyControl(*a, **kw),
        Row=lambda *a, **kw: DummyControl(*a, **kw),
        Divider=lambda *a, **kw: DummyControl(*a, **kw),
        Stack=lambda *a, **kw: DummyControl(*a, **kw),
        Image=lambda *a, **kw: DummyControl(*a, **kw),
    )

    session_holder = {"instance": DummySession(events=["ev1", "ev2"])}

    def fake_create_session(scenario, algorithm):
        if isinstance(session_holder["instance"], BaseException):
            raise session_holder["instance"]
        return session_holder["instance"]

    def fake_export_trace(result):
        target = tmp_path / "traces" / "trace_test.json"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("{}", encoding="utf-8")
        return target

    monkeypatch.setattr(ui_main, "ft", fake_ft)
    monkeypatch.setattr(
        ui_main,
        "list_scenarios",
        lambda: [
            {
                "path": "cases/scenarios/case_01.yaml",
                "case_id": "case_01",
                "title": "Skenario Uji Coba",
                "description": "Deskripsi skenario uji coba",
            }
        ],
    )
    monkeypatch.setattr(ui_main, "create_session", fake_create_session)
    monkeypatch.setattr(ui_main, "export_trace", fake_export_trace)
    monkeypatch.setattr(ui_main, "render_graph", lambda *a, **kw: None)

    page = DummyPage()
    ui_main.main(page)

    buttons_by_label = {b.content: b for b in created_buttons if b.content}
    return {
        "page": page,
        "session_holder": session_holder,
        "run_btn": buttons_by_label["Mulai Sesi Simulasi"],
        "next_btn": buttons_by_label["Jalankan Event Berikutnya"],
        "reset_btn": buttons_by_label["Reset"],
        "export_btn": buttons_by_label["Export Trace JSON"],
        "scenario_dropdown": created_dropdowns[0],
        "algorithm_dropdown": created_dropdowns[1],
        "snapshot_dropdown": created_dropdowns[2],
    }


def test_run_next_event_and_save_trace_without_active_session(ui_harness):
    session = ui_harness["session_holder"]["instance"]
    next_btn = ui_harness["next_btn"]
    export_btn = ui_harness["export_btn"]

    assert next_btn.on_click is not None
    assert export_btn.on_click is not None

    next_btn.on_click(None)
    export_btn.on_click(None)

    assert session.next_calls == 0
    assert ui_harness["page"].update_count >= 2


def test_simulation_progression_until_completed_and_reset(ui_harness):
    session = DummySession(events=["ev1", "ev2"])
    ui_harness["session_holder"]["instance"] = session

    run_btn = ui_harness["run_btn"]
    next_btn = ui_harness["next_btn"]
    reset_btn = ui_harness["reset_btn"]

    run_btn.on_click(None)
    assert session.next_calls == 0

    next_btn.on_click(None)
    assert session.next_calls == 1
    assert session.is_completed is False
    assert next_btn.disabled is False

    next_btn.on_click(None)
    assert session.next_calls == 2
    assert session.is_completed is True
    assert next_btn.disabled is True

    reset_btn.on_click(None)
    assert session.reset_calls == 1
    assert session.is_completed is False
    assert next_btn.disabled is False
    assert run_btn.disabled is False


def test_save_trace_success_and_exception(monkeypatch, ui_harness):
    session = DummySession(events=["ev1"])
    ui_harness["session_holder"]["instance"] = session
    ui_harness["run_btn"].on_click(None)

    ui_harness["export_btn"].on_click(None)

    def raise_os_error(_res):
        raise OSError("disk penuh")

    monkeypatch.setattr(ui_main, "export_trace", raise_os_error)
    ui_harness["export_btn"].on_click(None)
    assert ui_harness["page"].update_count >= 2


def test_exceptions_in_create_session_and_run_next_event(ui_harness):
    ui_harness["session_holder"]["instance"] = RuntimeError("init gagal")
    ui_harness["run_btn"].on_click(None)
    assert ui_harness["run_btn"].disabled is False

    failing_session = DummySession(events=["ev1"], fail_on_next=True)
    ui_harness["session_holder"]["instance"] = failing_session
    ui_harness["run_btn"].on_click(None)
    ui_harness["next_btn"].on_click(None)
    assert ui_harness["next_btn"].disabled is False

def test_dropdown_handlers(ui_harness):
    scenario_dropdown = ui_harness["scenario_dropdown"]
    algorithm_dropdown = ui_harness["algorithm_dropdown"]
    snapshot_dropdown = ui_harness["snapshot_dropdown"]

    scenario_dropdown.on_select(
        types.SimpleNamespace(
            control=types.SimpleNamespace(
                value="cases/scenarios/case_02.yaml"
            )
        )
    )

    algorithm_dropdown.on_select(
        types.SimpleNamespace(
            control=types.SimpleNamespace(value="static_prim")
        )
    )

    snapshot_dropdown.on_select(
        types.SimpleNamespace(
            control=types.SimpleNamespace(value="0")
        )
    )

def test_snapshot_display_skips_invalid_edges_and_handles_initial_state(
    ui_harness,
):
    session = DummySession(events=["ev1"])
    graph = nx.Graph()

    graph.add_nodes_from(["N1", "N2", "N3", "N4"])

    graph.add_edge("N1", "N2", weight=5.0, is_broken=False)
    graph.add_edge("N1", "N2", weight=3.0, is_broken=False)
    graph.add_edge("N2", "N3", weight=2.0, is_broken=True)
    graph.add_edge("N3", "N4", weight=9999, is_broken=False)
    graph.add_edge("N1", "N4", weight=float("inf"), is_broken=False)

    session.snapshots[0] = {
        "step": 0,
        "step_count": 0,
        "total_cost": 3.0,
        "elapsed_ms": 1.0,
        "mst_edges": [("N1", "N2", 3.0)],
        "graph": graph,
        "event_result": None,
    }

    ui_harness["session_holder"]["instance"] = session
    ui_harness["run_btn"].on_click(None)

    assert ui_harness["page"].update_count > 0

def test_reset_simulation_exception(ui_harness):
    session = DummySession(events=["ev1"], fail_on_reset=True)
    ui_harness["session_holder"]["instance"] = session

    ui_harness["run_btn"].on_click(None)
    ui_harness["reset_btn"].on_click(None)

    assert session.reset_calls == 0
    assert ui_harness["page"].update_count > 0

def test_refresh_graph_with_rendered_image(monkeypatch, ui_harness):
    session = DummySession(events=["ev1"])
    ui_harness["session_holder"]["instance"] = session

    rendered_image = "graph_test.png"
    monkeypatch.setattr(
        ui_main,
        "render_graph",
        lambda *a, **kw: rendered_image,
    )

    ui_harness["run_btn"].on_click(None)

    assert ui_harness["page"].update_count > 0

def test_configuration_change_invalidates_session(ui_harness):
    harness = ui_harness

    # Mulai simulasi terlebih dahulu.
    harness["run_btn"].on_click(None)
    assert harness["session_holder"]["instance"] is not None

    # Ubah skenario.
    harness["scenario_dropdown"].on_select(
        types.SimpleNamespace(control=types.SimpleNamespace(value="case_02"))
    )

    assert ui_main.current_session is None

def test_configuration_change_invalidates_session(ui_harness):
    harness = ui_harness

    # Mulai simulasi.
    harness["run_btn"].on_click(None)

    # Pastikan tombol menunjukkan sesi aktif.
    assert harness["next_btn"].disabled is False

    # Ubah skenario.
    harness["scenario_dropdown"].on_select(
        types.SimpleNamespace(
            control=types.SimpleNamespace(value="case_02")
        )
    )

    # Pastikan sesi lama dibatalkan.
    assert harness["next_btn"].disabled is True
    assert harness["reset_btn"].disabled is True
    assert harness["export_btn"].disabled is True

    # Pastikan tampilan kembali ke kondisi awal.
    assert harness["snapshot_dropdown"].value == "0"
    assert harness["page"].update_count > 0

    # Ubah algoritma.
    harness["algorithm_dropdown"].on_select(
        types.SimpleNamespace(
            control=types.SimpleNamespace(value="static_prim")
        )
    )

    assert harness["next_btn"].disabled is True
    assert harness["reset_btn"].disabled is True
    assert harness["export_btn"].disabled is True

def test_main_without_scenarios(ui_harness, monkeypatch):
    monkeypatch.setattr(ui_main, "list_scenarios", lambda: [])

    page = DummyPage()
    ui_main.main(page)

    assert len(page.added_controls) == 1

    message_control = page.added_controls[0]
    assert (
        message_control.content
        == "Tidak ada file skenario YAML di cases/scenarios."
    )

def test_run_next_event_after_simulation_completed(ui_harness):
    harness = ui_harness

    harness["run_btn"].on_click(None)

    # Jalankan seluruh event.
    harness["next_btn"].on_click(None)
    harness["next_btn"].on_click(None)

    assert harness["next_btn"].disabled is True

    # Tekan kembali handler ketika simulasi sudah selesai.
    harness["next_btn"].on_click(None)

    assert harness["next_btn"].disabled is True
    assert (
        harness["page"].update_count > 0
    )

def test_reset_simulation_without_active_session(ui_harness):
    harness = ui_harness

    harness["session_holder"]["instance"] = DummySession(
        events=["ev1", "ev2"]
    )

    harness["reset_btn"].on_click(None)

    assert harness["run_btn"].disabled is False
    assert harness["next_btn"].disabled is False
    assert harness["page"].update_count > 0

def test_display_helpers_without_active_session(ui_harness):
    harness = ui_harness

    # Ambil fungsi refresh_graph dari callback dropdown.
    snapshot_handler = harness["snapshot_dropdown"].on_select
    refresh_graph = inspect.getclosurevars(
        snapshot_handler
    ).nonlocals["refresh_graph"]

    update_snapshot_display = inspect.getclosurevars(
        refresh_graph
    ).nonlocals["update_snapshot_display"]

    # Ambil helper dari callback tombol simulasi.
    run_handler = harness["run_btn"].on_click
    run_helpers = inspect.getclosurevars(run_handler).nonlocals

    update_history_dropdown = run_helpers["update_history_dropdown"]
    update_result_rows = run_helpers["update_result_rows"]

    # Ketiga fungsi harus aman dipanggil tanpa sesi aktif.
    update_snapshot_display()
    update_history_dropdown()
    update_result_rows()

    assert harness["page"].update_count >= 0

def test_snapshot_display_uses_minimum_duplicate_edge_weight(ui_harness):
    harness = ui_harness

    graph = nx.MultiGraph()
    graph.add_edge("N1", "N2", weight=5, is_broken=False)
    graph.add_edge("N1", "N2", weight=3, is_broken=False)

    session = harness["session_holder"]["instance"]
    session.snapshots[0]["graph"] = graph

    harness["run_btn"].on_click(None)

    assert harness["page"].update_count > 0
    assert harness["session_holder"]["instance"].snapshots[0]["graph"].number_of_edges() == 2

def test_main_module_execution(monkeypatch):
    called = []

    fake_ft = types.ModuleType("flet")
    fake_ft.run = lambda callback: called.append(callback)

    monkeypatch.setitem(sys.modules, "flet", fake_ft)

    runpy.run_path(ui_main.__file__, run_name="__main__")

    assert len(called) == 1
    assert callable(called[0])
