from __future__ import annotations

import flet as ft

from ui.services.mst_service import (
    ALGORITHM_LABELS,
    create_session,
    export_trace,
    list_scenarios,
    render_graph,
)


BG = "#0B1220"
PANEL = "#111D2E"
PANEL_2 = "#17263B"
BORDER = "#263A54"
TEXT = "#E8EEF7"
MUTED = "#91A2B8"
BLUE = "#2698F5"
GREEN = "#35C48D"
RED = "#F05B70"


def main(page: ft.Page):
    page.title = "Palapa Link | Dynamic MST Simulator"
    page.theme_mode = ft.ThemeMode.DARK
    page.bgcolor = BG
    page.padding = 0
    page.window.width = 1440
    page.window.height = 900
    page.window.min_width = 1100
    page.window.min_height = 720

    scenarios = list_scenarios()
    if not scenarios:
        page.add(ft.Text("Tidak ada file skenario YAML di cases/scenarios.", color=RED))
        return

    scenario = next(
        (s["path"] for s in scenarios if s["path"].endswith("case_24_kabel_putus.yaml")),
        scenarios[0]["path"],
    )
    selected_algorithm = "dynamic_hdt"
    current_session = None
    snapshot_index = 0
    mst_edges = []

    algorithm_dropdown = ft.Dropdown(
        label="Algoritma MST",
        value=selected_algorithm,
        options=[
            ft.DropdownOption(key=key, text=label)
            for key, label in ALGORITHM_LABELS.items()
        ],
        text_size=12,
        border_color=BORDER,
        focused_border_color=BLUE,
        filled=True,
        fill_color=PANEL_2,
        color=TEXT,
        label_style=ft.TextStyle(color=MUTED),
    )

    compare_all_switch = ft.Switch(
        label="Bandingkan semua algoritma",
        value=True,
        active_color=BLUE,
        label_text_style=ft.TextStyle(color=TEXT, size=11),
    )

    edge_dropdown = ft.Dropdown(
        label="Pilih Edge",
        options=[],
        text_size=11,
        border_color=BORDER,
        focused_border_color=BLUE,
        filled=True,
        fill_color=PANEL_2,
        color=TEXT,
        label_style=ft.TextStyle(color=MUTED),
    )

    status_text = ft.Text(
        "Pilih skenario dan algoritma, lalu jalankan simulasi.",
        color=MUTED,
        size=11,
    )

    graph_image = ft.Image(
        src=None,
        width=850,
        height=500,
        fit="contain",
        visible=True,
        error_content=ft.Container(),
    )

    zoom_graph_image = ft.Container(
        width=850,
        height=500,
        visible=False,
        clip_behavior=ft.ClipBehavior.HARD_EDGE,
        content=ft.InteractiveViewer(
            min_scale=1.0,
            max_scale=4.0,
            pan_enabled=True,
            scale_enabled=True,
            content=graph_image,
        ),
    )

    graph_placeholder = ft.Container(
        content=ft.Column(
            [
                ft.Icon(ft.Icons.HUB_OUTLINED, size=54, color="#526985"),
                ft.Text("Visualisasi graf akan muncul di sini", color=MUTED, size=14),
                ft.Text(
                    "Jalankan simulasi untuk melihat MST dan perubahan edge.",
                    color="#71849D",
                    size=11,
                ),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        ),
        expand=True,
        alignment=ft.Alignment.CENTER,
        visible=True,
    )

    kpi_mst = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)
    kpi_time = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)
    kpi_steps = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)
    kpi_edges = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)

    connectivity_dot = ft.Container(
        width=8,
        height=8,
        bgcolor=MUTED,
        border_radius=8,
    )
    connectivity_label = ft.Text("Belum dimulai", size=10, color=MUTED, weight=ft.FontWeight.BOLD)

    detail_title = ft.Text(
        "Belum ada simulasi",
        color=TEXT,
        size=14,
        weight=ft.FontWeight.BOLD,
    )
    detail_description = ft.Text(
        "Detail event, edge terdampak, dan hasil MST akan ditampilkan setelah simulasi.",
        color=MUTED,
        size=11,
    )
    benchmark_rows = ft.Column(spacing=6)
    result_rows = ft.Column(spacing=7, scroll=ft.ScrollMode.AUTO)

    def label(text):
        return ft.Text(
            text.upper(),
            size=9,
            color=MUTED,
            weight=ft.FontWeight.BOLD,
        )

    def card(title, value_control, accent=BLUE):
        return ft.Container(
            content=ft.Column(
                [ft.Text(title, size=10, color=MUTED), value_control],
                spacing=7,
            ),
            bgcolor=PANEL,
            border=ft.Border.all(1, BORDER),
            border_radius=10,
            padding=14,
            expand=True,
        )

    def section_title(title, subtitle=None):
        controls = [
            ft.Text(title, size=15, weight=ft.FontWeight.BOLD, color=TEXT)
        ]
        if subtitle:
            controls.append(ft.Text(subtitle, size=10, color=MUTED))
        return ft.Column(controls, spacing=3)

    
    def invalidate_session(message):
        nonlocal current_session, snapshot_index

        # Batalkan sesi lama agar tidak bisa dilanjutkan.
        current_session = None
        snapshot_index = 0

        # Kosongkan visualisasi graf.
        graph_image.src = None
        graph_image.visible = True
        zoom_graph_image.visible = False
        graph_placeholder.visible = True

        # Reset KPI.
        kpi_mst.value = "--"
        kpi_time.value = "--"
        kpi_steps.value = "--"
        kpi_edges.value = "--"

        # Reset informasi event.
        detail_title.value = "Belum ada simulasi"
        detail_description.value = (
            "Detail event, edge terdampak, dan hasil MST "
            "akan ditampilkan setelah simulasi."
        )
        result_rows.controls.clear()

        # Atur ulang tombol.
        run_button.disabled = False
        next_event_button.disabled = True
        reset_button.disabled = True
        export_button.disabled = True
        benchmark_plan_button.disabled = True

        status_text.value = message
        status_text.color = "#F3C969"

        update_snapshot_display()
        create_edge_details([])
        update_benchmark_rows([])
        page.update()


    def _active_compare_keys():
        return list(ALGORITHM_LABELS.keys()) if compare_all_switch.value else []

    def on_compare_toggle(e):
        if current_session is not None:
            current_session.set_compare_algorithms(_active_compare_keys())
            update_snapshot_display()
            page.update()

    compare_all_switch.on_change = on_compare_toggle

    def on_algorithm_change(e):
        nonlocal selected_algorithm
        selected_algorithm = e.control.value
        invalidate_session("Algoritma berubah. Silakan mulai simulasi baru.")

    algorithm_dropdown.on_select = on_algorithm_change

    def refresh_graph():
        if current_session is None:
            return

        snapshot = current_session.get_snapshot(snapshot_index)

        graph_image.src = render_graph(snapshot)
        graph_image.visible = True
        graph_placeholder.visible = False

        update_snapshot_display()
        page.update()

    def update_snapshot_display():
        if current_session is None:
            return

        snapshot = current_session.get_snapshot(snapshot_index)

        mst_edges = snapshot["mst_edges"]
        total_cost = snapshot["total_cost"]
        graph = snapshot["graph"]
        elapsed_ms = snapshot.get("elapsed_ms", 0)
        step_count = snapshot.get("step_count", 0)

        updated_edge_card = create_edge_details(mst_edges, graph)

        edge_card.content = updated_edge_card.content

        kpi_mst.value = f"{total_cost:,.2f}"
        kpi_time.value = f"{elapsed_ms:.3f} ms"
        kpi_steps.value = f"{step_count:,}"

        summary = snapshot.get("summary")
        if summary:
            component_count = summary["component_count"]
            component_sizes = summary["component_sizes"]
            is_connected = summary["is_connected"]
            total_nodes = graph.number_of_nodes()
        else:
            import networkx as nx

            active_graph = nx.Graph()
            active_graph.add_nodes_from(graph.nodes(data=True))

            for u, v, data in graph.edges(data=True):
                weight = data.get("weight", 1.0)
                if data.get("is_broken", False):
                    continue
                if weight >= 9999 or not __import__("math").isfinite(weight):
                    continue
                if active_graph.has_edge(u, v):
                    active_graph[u][v]["weight"] = min(
                        active_graph[u][v]["weight"], weight
                    )
                else:
                    active_graph.add_edge(u, v, weight=weight)

            comps = list(nx.connected_components(active_graph))
            component_count = len(comps)
            component_sizes = sorted((len(c) for c in comps), reverse=True)
            is_connected = component_count == 1
            total_nodes = active_graph.number_of_nodes()

        target_edges = total_nodes - component_count
        kpi_edges.value = f"{len(mst_edges)} / {target_edges}"

        if is_connected:
            connectivity_text = f"Terhubung ({total_nodes} node)"
            connectivity_dot.bgcolor = GREEN
            connectivity_label.value = connectivity_text
            connectivity_label.color = GREEN
        else:
            connectivity_text = (
                f"Terpecah: {component_count} komponen {component_sizes}"
            )
            connectivity_dot.bgcolor = RED
            connectivity_label.value = connectivity_text
            connectivity_label.color = RED

        event = snapshot.get("event_result")

        if event:
            edge = event.get("target_edge", [])
            conn_type = event.get("connection_type")
            conn_line = f"Jenis koneksi: {conn_type}\n" if conn_type else ""
            detail_title.value = event.get("description", "Dynamic event")
            detail_description.value = (
                f"Edge terdampak: {edge}\n"
                f"{conn_line}"
                f"Bobot baru: {event.get('new_weight')}\n"
                f"Status: {event.get('status')}\n"
                f"Konektivitas: {connectivity_text}\n"
                f"Waktu event: {event.get('elapsed_ms', 0):.3f} ms\n"
                f"Bobot MST: {total_cost:,.2f}"
            )
        else:
            detail_title.value = "Kondisi awal"
            detail_description.value = (
                f"Graf sebelum dynamic event.\n"
                f"Konektivitas: {connectivity_text}\n"
                f"Jumlah edge MST: {len(mst_edges)}\n"
                f"Bobot MST awal: {total_cost:,.2f}"
            )

        update_benchmark_rows(snapshot.get("benchmark") or [])

    def update_benchmark_rows(rows):
        benchmark_rows.controls.clear()
        if not rows:
            benchmark_rows.controls.append(
                ft.Text("Belum ada data benchmark.", color=MUTED, size=10)
            )
            return

        benchmark_rows.controls.extend([
            ft.Row(
                [
                    ft.Text("Algoritma", color=MUTED, size=9, expand=3),
                    ft.Text("Waktu", color=MUTED, size=9, expand=2),
                    ft.Text("Steps", color=MUTED, size=9, expand=1),
                ]
            ),
            ft.Divider(color=BORDER, height=6),
        ])

        for row in rows:
            algo_id = row["algorithm"]
            is_primary = algo_id == selected_algorithm
            name_color = BLUE if is_primary else TEXT
            benchmark_rows.controls.append(
                ft.Row(
                    [
                        ft.Text(
                            ALGORITHM_LABELS.get(algo_id, algo_id),
                            color=name_color,
                            size=10,
                            weight=ft.FontWeight.BOLD if is_primary else None,
                            expand=3,
                        ),
                        ft.Text(
                            f"{row['elapsed_ms']:.3f} ms",
                            color=TEXT,
                            size=10,
                            expand=2,
                        ),
                        ft.Text(
                            f"{row['delta_steps']}",
                            color=TEXT,
                            size=10,
                            expand=1,
                        ),
                    ]
                )
            )

    def update_edge_dropdown():
        if current_session is None:
            edge_dropdown.options = []
            edge_dropdown.value = None
            return

        edges = current_session.list_edges()
        valid_keys = {e["key"] for e in edges}
        edge_dropdown.options = [
            ft.DropdownOption(key=e["key"], text=e["label"])
            for e in edges
        ]
        if edge_dropdown.value not in valid_keys:
            edge_dropdown.value = edges[0]["key"] if edges else None

    def update_history_dropdown():
        if current_session is None:
            return

        options = []

        for index, snapshot in enumerate(current_session.snapshots):
            if index == 0:
                title = "Kondisi awal"
            else:
                event = snapshot.get("event_result") or {}
                event_id = event.get("event_id", f"Event {index}")
                title = f"{event_id} · {event.get('status', 'Selesai')}"

            options.append(
                ft.DropdownOption(
                    key=str(index),
                    text=title,
                )
            )

    def update_result_rows():
        result_rows.controls.clear()

        if current_session is None:
            return

        result_rows.controls.extend([
            ft.Row(
                [
                    ft.Text("Tahap", color=MUTED, size=10, expand=2),
                    ft.Text("Bobot MST", color=MUTED, size=10, expand=1),
                    ft.Text("Waktu", color=MUTED, size=10, expand=1),
                ]
            ),
            ft.Divider(color=BORDER, height=8),
        ])

        for index, snapshot in enumerate(current_session.snapshots):
            stage = "Kondisi awal" if index == 0 else f"Event {index}"

            result_rows.controls.append(
                ft.Row([
                    ft.Text(stage, color=TEXT, size=11, expand=2),
                    ft.Text(
                        f"{snapshot['total_cost']:,.2f}",
                        color=TEXT,
                        size=11,
                        expand=1,
                    ),
                    ft.Text(
                        f"{snapshot.get('elapsed_ms', 0):.3f} ms",
                        color=TEXT,
                        size=11,
                        expand=1,
                    ),
                ])
            )

    def run_simulation(e=None):
        nonlocal current_session, snapshot_index

        run_button.disabled = True
        next_event_button.disabled = False
        reset_button.disabled = False
        export_button.disabled = False
        benchmark_plan_button.disabled = False
        status_text.value = "Membuat sesi simulasi..."
        status_text.color = "#F3C969"
        page.update()

        try:
            current_session = create_session(
                scenario,
                selected_algorithm,
                compare_algorithms=_active_compare_keys(),
            )

            snapshot_index = 0
            update_edge_dropdown()
            update_history_dropdown()
            refresh_graph()

            status_text.value = (
                f"Sesi dimulai · {ALGORITHM_LABELS[selected_algorithm]} · "
                f"0/{len(current_session.events)} event"
            )
            status_text.color = GREEN

            update_result_rows()

        except Exception as exc:
            current_session = None
            status_text.value = f"Gagal membuat sesi: {exc}"
            status_text.color = RED

        finally:
            zoom_graph_image.visible = True
            graph_image.visible = True
            graph_placeholder.visible = False
            page.update()

    def run_next_event(e=None):
        nonlocal snapshot_index

        if current_session is None:
            status_text.value = "Mulai sesi simulasi terlebih dahulu."
            status_text.color = RED
            page.update()
            return

        if current_session.is_completed:
            status_text.value = "Semua dynamic event telah dijalankan."
            status_text.color = GREEN
            next_event_button.disabled = True
            page.update()
            return

        next_event_button.disabled = True
        status_text.value = "Memproses satu dynamic event..."
        status_text.color = "#F3C969"
        page.update()

        try:
            current_session.run_next_event()

            snapshot_index = len(current_session.snapshots) - 1

            update_edge_dropdown()
            update_history_dropdown()
            refresh_graph()
            update_result_rows()

            completed = current_session.is_completed
            total_events = len(current_session.events)
            completed_events = snapshot_index

            if completed:
                status_text.value = (
                    f"Simulasi selesai · {completed_events}/{total_events} event"
                )
                status_text.color = GREEN
                next_event_button.disabled = True
            else:
                status_text.value = (
                    f"Event diproses · {completed_events}/{total_events} event"
                )
                status_text.color = GREEN
                next_event_button.disabled = False

        except Exception as exc:
            status_text.value = f"Gagal menjalankan event: {exc}"
            status_text.color = RED
            next_event_button.disabled = False

        page.update()


    def run_random_disaster(disaster_type: str, label_name: str):
        nonlocal snapshot_index

        if current_session is None:
            status_text.value = "Mulai sesi simulasi terlebih dahulu."
            status_text.color = RED
            page.update()
            return

        try:
            snap = current_session.trigger_random_disaster(disaster_type)
            if snap is None:
                status_text.value = (
                    f"Tidak ada kabel aktif tersisa untuk kategori {label_name}."
                )
                status_text.color = "#F3C969"
                page.update()
                return

            snapshot_index = len(current_session.snapshots) - 1
            update_edge_dropdown()
            update_history_dropdown()
            refresh_graph()
            update_result_rows()

            ev = snap.get("event_result") or {}
            status_text.value = (
                f"[{label_name}] Edge {ev.get('target_edge')} putus "
                f"({ev.get('connection_type', '')})."
            )
            status_text.color = RED
        except Exception as exc:
            status_text.value = f"Gagal simulasi {label_name}: {exc}"
            status_text.color = RED

        page.update()

    def _parse_selected_edge():
        if not edge_dropdown.value:
            return None
        parts = edge_dropdown.value.split("-")
        if len(parts) != 2:
            return None
        return int(parts[0]), int(parts[1])

    def run_manual_break(e=None):
        nonlocal snapshot_index

        if current_session is None:
            status_text.value = "Mulai sesi simulasi terlebih dahulu."
            status_text.color = RED
            page.update()
            return

        selected = _parse_selected_edge()
        if selected is None:
            status_text.value = "Pilih edge terlebih dahulu."
            status_text.color = "#F3C969"
            page.update()
            return

        u, v = selected
        try:
            snap = current_session.break_edge_manual(u, v, reason="Manual")
            if snap is None:
                status_text.value = f"Edge ({u}, {v}) sudah dalam kondisi putus."
                status_text.color = "#F3C969"
                page.update()
                return

            snapshot_index = len(current_session.snapshots) - 1
            update_edge_dropdown()
            update_history_dropdown()
            refresh_graph()
            update_result_rows()

            ev = snap.get("event_result") or {}
            status_text.value = (
                f"[Manual] Edge {ev.get('target_edge')} diputus "
                f"({ev.get('connection_type', '')})."
            )
            status_text.color = RED
        except Exception as exc:
            status_text.value = f"Gagal memutus edge: {exc}"
            status_text.color = RED

        page.update()

    def run_manual_restore(e=None):
        nonlocal snapshot_index

        if current_session is None:
            status_text.value = "Mulai sesi simulasi terlebih dahulu."
            status_text.color = RED
            page.update()
            return

        selected = _parse_selected_edge()
        if selected is None:
            status_text.value = "Pilih edge terlebih dahulu."
            status_text.color = "#F3C969"
            page.update()
            return

        u, v = selected
        try:
            snap = current_session.restore_edge_manual(u, v)
            if snap is None:
                status_text.value = f"Edge ({u}, {v}) sudah aktif."
                status_text.color = "#F3C969"
                page.update()
                return

            snapshot_index = len(current_session.snapshots) - 1
            update_edge_dropdown()
            update_history_dropdown()
            refresh_graph()
            update_result_rows()

            ev = snap.get("event_result") or {}
            status_text.value = (
                f"[Pemulihan] Edge {ev.get('target_edge')} dipulihkan "
                f"({ev.get('connection_type', '')})."
            )
            status_text.color = GREEN
        except Exception as exc:
            status_text.value = f"Gagal memulihkan edge: {exc}"
            status_text.color = RED

        page.update()

    def reset_simulation(e=None):
        nonlocal current_session, snapshot_index

        try:
            if current_session is not None:
                current_session.reset()
            else:
                current_session = create_session(
                    scenario,
                    selected_algorithm,
                    compare_algorithms=_active_compare_keys(),
                )

            snapshot_index = 0

            update_edge_dropdown()
            update_history_dropdown()
            refresh_graph()
            update_result_rows()

            next_event_button.disabled = False

            status_text.value = "Sesi di-reset ke kondisi awal."
            status_text.color = GREEN

        except Exception as exc:
            status_text.value = f"Gagal melakukan reset: {exc}"
            status_text.color = RED

        page.update()

    def run_full_plan_benchmark_dialog(e=None):
        try:
            session_for_bench = (
                current_session
                if current_session is not None
                else create_session(
                    scenario,
                    selected_algorithm,
                    compare_algorithms=_active_compare_keys(),
                )
            )
            report = session_for_bench.run_full_plan_benchmark(
                list(ALGORITHM_LABELS.keys())
            )
            summary_rows = report["summary"]

            table = ft.DataTable(
                column_spacing=18,
                heading_row_color=PANEL_2,
                columns=[
                    ft.DataColumn(ft.Text("Algoritma", color=MUTED, size=11)),
                    ft.DataColumn(ft.Text("Init (ms)", color=MUTED, size=11), numeric=True),
                    ft.DataColumn(ft.Text("Reroute (ms)", color=MUTED, size=11), numeric=True),
                    ft.DataColumn(ft.Text("Total (ms)", color=MUTED, size=11), numeric=True),
                    ft.DataColumn(ft.Text("Steps", color=MUTED, size=11), numeric=True),
                    ft.DataColumn(ft.Text("Final Cost", color=MUTED, size=11), numeric=True),
                    ft.DataColumn(ft.Text("Speedup", color=MUTED, size=11), numeric=True),
                ],
                rows=[
                    ft.DataRow(
                        cells=[
                            ft.DataCell(
                                ft.Text(
                                    ALGORITHM_LABELS.get(r["algorithm"], r["algorithm"]),
                                    color=BLUE if r["algorithm"] == selected_algorithm else TEXT,
                                    weight=ft.FontWeight.BOLD
                                    if r["algorithm"] == selected_algorithm
                                    else None,
                                    size=11,
                                )
                            ),
                            ft.DataCell(ft.Text(f"{r['initial_ms']:.3f}", color=TEXT, size=11)),
                            ft.DataCell(ft.Text(f"{r['total_reroute_ms']:.3f}", color=TEXT, size=11)),
                            ft.DataCell(ft.Text(f"{r['total_elapsed_ms']:.3f}", color=TEXT, size=11)),
                            ft.DataCell(ft.Text(f"{r['total_steps']:,}", color=TEXT, size=11)),
                            ft.DataCell(ft.Text(f"{r['final_cost']:,.1f}", color=TEXT, size=11)),
                            ft.DataCell(ft.Text(f"{r['speedup_vs_first']:.2f}x", color=GREEN, size=11)),
                        ]
                    )
                    for r in summary_rows
                ],
            )

            dialog = ft.AlertDialog(
                modal=True,
                bgcolor=PANEL,
                title=ft.Text(
                    f"Benchmark Execution Plan ({report['total_events']} Event)",
                    color=TEXT,
                    size=16,
                    weight=ft.FontWeight.BOLD,
                ),
                content=ft.Container(
                    content=ft.Column(
                        [
                            ft.Text(
                                report.get("title") or "Perbandingan performa seluruh algoritma MST",
                                color=MUTED,
                                size=11,
                            ),
                            table,
                        ],
                        tight=True,
                        spacing=10,
                        scroll=ft.ScrollMode.AUTO,
                    ),
                    width=760,
                ),
                actions=[
                    ft.TextButton("Tutup", on_click=lambda _: page.pop_dialog()),
                ],
            )
            page.show_dialog(dialog)
            status_text.value = "Benchmark penuh execution_plan selesai."
            status_text.color = GREEN
        except Exception as exc:
            status_text.value = f"Gagal benchmark execution_plan: {exc}"
            status_text.color = RED

        page.update()

    def save_trace(e=None):
        if current_session is None:
            status_text.value = "Mulai sesi simulasi terlebih dahulu."
            status_text.color = RED
        else:
            try:
                saved = export_trace(current_session.to_result())
                status_text.value = (
                    f"Trace berhasil disimpan: "
                    f"{saved.relative_to(saved.parents[1])}"
                )
                status_text.color = GREEN

            except Exception as exc:
                status_text.value = f"Gagal mengekspor trace: {exc}"
                status_text.color = RED

        page.update()

    def create_edge_details(mst_edges, graph=None):
        edge_items = []

        for u, v, weight in mst_edges:
            name_u = graph.nodes[u].get("label", str(u))
            name_v = graph.nodes[v].get("label", str(v))
            edge_attrs = (
                graph[u][v]
                if graph.has_edge(u, v)
                else (graph[v][u] if graph.has_edge(v, u) else {})
            )
            conn_type = edge_attrs.get("connection_type") or "MST Edge"

            edge_items.append(
                ft.Container(
                    content=ft.Row(
                        controls=[
                            ft.Column(
                                controls=[
                                    ft.Text(
                                        f"{name_u} - {name_v}",
                                        weight=ft.FontWeight.BOLD,
                                        size=13,
                                    ),
                                    ft.Text(
                                        conn_type,
                                        size=10,
                                        color=ft.Colors.GREY_500,
                                    ),
                                ],
                                spacing=2,
                            ),
                            ft.Container(expand=True),
                            ft.Text(
                                f"{weight:,.0f}",
                                weight=ft.FontWeight.BOLD,
                                size=14,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    padding=12,
                    border_radius=8,
                    bgcolor=ft.Colors.with_opacity(
                        0.06, ft.Colors.ON_SURFACE
                    ),
                )
            )

        if not edge_items:
            edge_items.append(
                ft.Text(
                    "Belum ada edge MST.",
                    color=ft.Colors.GREY_500,
                    size=12,
                )
            )

        return ft.Container(
            
            bgcolor=PANEL,
            border=ft.Border.all(1, BORDER),
            border_radius=12,
            padding=15,
            content=ft.Column(
                controls=[
                    ft.Row(
                        controls=[
                            ft.Text(
                                "MST Edge Details",
                                size=17,
                                weight=ft.FontWeight.BOLD,
                            ),
                            ft.Container(expand=True),
                            ft.Text(
                                f"{len(mst_edges)} Edges",
                                size=11,
                                color=ft.Colors.GREY_500,
                            ),
                        ]
                    ),

                    ft.Row(
                        controls=edge_items,
                        spacing=8,
                        scroll=ft.ScrollMode.AUTO,
                        expand=True,
                    ),
                ],
                expand=True,
                spacing=12,
            ),
        )


    edge_card = create_edge_details(mst_edges)

    run_button = ft.FilledButton(
        content="Mulai Sesi Simulasi",
        icon=ft.Icons.PLAY_ARROW_ROUNDED,
        on_click=run_simulation,
        style=ft.ButtonStyle(bgcolor=BLUE, color="#FFFFFF"),
        height=43
    )

    next_event_button = ft.OutlinedButton(
        content="Jalankan Event Berikutnya",
        icon=ft.Icons.SKIP_NEXT_ROUNDED,
        on_click=run_next_event,
        style=ft.ButtonStyle(color=TEXT,),
        height=42,
        disabled=True
    )

    reset_button = ft.OutlinedButton(
        content="Reset",
        icon=ft.Icons.RESTART_ALT,
        on_click=reset_simulation,
        style=ft.ButtonStyle(color=TEXT,),
        height=42,
        disabled=True
    )

    export_button = ft.OutlinedButton(
        content="Export Trace JSON",
        icon=ft.Icons.DOWNLOAD_OUTLINED,
        on_click=save_trace,
        style=ft.ButtonStyle(color=TEXT,),
        height=42,
        disabled=True
    )

    benchmark_plan_button = ft.OutlinedButton(
        content="Benchmark Full Plan",
        icon=ft.Icons.SPEED_ROUNDED,
        on_click=run_full_plan_benchmark_dialog,
        style=ft.ButtonStyle(color=TEXT,),
        height=42,
        disabled=True
    )

    nelayan_button = ft.OutlinedButton(
        content="Aktivitas Nelayan",
        icon=ft.Icons.ANCHOR_ROUNDED,
        on_click=lambda e: run_random_disaster("nelayan", "Aktivitas Nelayan"),
        style=ft.ButtonStyle(color=TEXT),
        height=40,
    )

    galian_button = ft.OutlinedButton(
        content="Proyek Galian",
        icon=ft.Icons.CONSTRUCTION_ROUNDED,
        on_click=lambda e: run_random_disaster("proyek_galian", "Proyek Galian"),
        style=ft.ButtonStyle(color=TEXT),
        height=40,
    )

    gempa_button = ft.OutlinedButton(
        content="Gempa Bumi",
        icon=ft.Icons.WARNING_AMBER_ROUNDED,
        on_click=lambda e: run_random_disaster("gempa", "Gempa Bumi"),
        style=ft.ButtonStyle(color=RED),
        height=40,
    )

    break_edge_button = ft.OutlinedButton(
        content="Putus",
        icon=ft.Icons.LINK_OFF_ROUNDED,
        on_click=run_manual_break,
        style=ft.ButtonStyle(color=RED),
        height=40,
        expand=True,
    )

    restore_edge_button = ft.OutlinedButton(
        content="Pulihkan",
        icon=ft.Icons.LINK_ROUNDED,
        on_click=run_manual_restore,
        style=ft.ButtonStyle(color=GREEN),
        height=40,
        expand=True,
    )

    sidebar = ft.Container(
        width=250,
        bgcolor="#0E1929",
        padding=18,
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,  # semua tombol otomatis rata penuh
            spacing=10,
            scroll=ft.ScrollMode.AUTO,
            controls=
            [
                ft.Row(
                    [
                        ft.Container(
                            content=ft.Icon(ft.Icons.HUB, color="#FFFFFF", size=22),
                            bgcolor=BLUE,
                            padding=9,
                            border_radius=9,
                        ),
                        ft.Column(
                            [
                                ft.Text(
                                    "PALAPA LINK",
                                    size=16,
                                    weight=ft.FontWeight.BOLD,
                                    color=TEXT,
                                ),
                                ft.Text(
                                    "DYNAMIC MST SIMULATOR",
                                    size=8,
                                    color=MUTED,
                                ),
                            ],
                            spacing=1,
                        ),
                    ],
                    spacing=10,
                ),
                ft.Divider(color=BORDER, height=24),
                label("Konfigurasi simulasi"),
                algorithm_dropdown,
                compare_all_switch,
                ft.Divider(color=BORDER, height=18),
                label("Kontrol simulasi"),
                run_button,
                next_event_button,
                benchmark_plan_button,
                reset_button,
                export_button,
                ft.Divider(color=BORDER, height=18),
                label("Simulasi bencana acak"),
                nelayan_button,
                galian_button,
                gempa_button,
                ft.Divider(color=BORDER, height=18),
                label("Kontrol edge manual"),
                edge_dropdown,
                ft.Row([break_edge_button, restore_edge_button], spacing=8),
                ft.Container(height=8),
                ft.Container(
                    bgcolor=PANEL,
                    border=ft.Border.all(1, BORDER),
                    border_radius=9,
                    padding=11,
                    content=ft.Column(
                        [
                            ft.Text(
                                "STATUS SISTEM",
                                size=9,
                                color=MUTED,
                                weight=ft.FontWeight.BOLD,
                            ),
                            status_text,
                        ],
                        spacing=6,
                    ),
                ),
                ft.Text(
                    "Graph Project · Flet + Matplotlib",
                    size=9,
                    color="#61758F",
                ),
            ],
            expand=True,
        ),
    )

    graph_panel = ft.Container(
        expand=True,
        bgcolor=PANEL,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        padding=12,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(
                                    "Network Topology",
                                    size=15,
                                    weight=ft.FontWeight.BOLD,
                                    color=TEXT,
                                ),
                                ft.Text(
                                    "Visualisasi edge jaringan dan Minimum Spanning Tree",
                                    size=10,
                                    color=MUTED,
                                ),
                            ],
                            spacing=3,
                            expand=True,
                        ),
                        ft.Container(
                            content=ft.Row(
                                [
                                    connectivity_dot,
                                    connectivity_label,
                                ],
                                spacing=6,
                            ),
                            bgcolor=PANEL_2,
                            border=ft.Border.all(1, BORDER),
                            border_radius=16,
                            padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                        ),
                    ]
                ),
                ft.Divider(color=BORDER, height=8),
                ft.Stack(
                    [
                        graph_placeholder,
                        zoom_graph_image,
                    ],
                    expand=True,
                ),
            ],
            expand=True,
            spacing=7,
        ),
    )

    detail_panel = ft.Container(
        width=290,
        bgcolor=PANEL,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        padding=15,
        content=ft.Column(
            [
                section_title(
                    "Detail Simulasi",
                    "Informasi skenario dan dynamic event",
                ),
                ft.Divider(color=BORDER, height=12),
                detail_title,
                detail_description,
                ft.Divider(color=BORDER, height=12),
                section_title("Benchmark Real-Time", "Perbandingan pada aksi terakhir"),
                benchmark_rows,
                ft.Divider(color=BORDER, height=12),
                section_title("Ringkasan Tahapan"),
                result_rows,
            ],
            scroll=ft.ScrollMode.AUTO,
            spacing=10,
            expand=True
        ),
    )

    header = ft.Row(
        [
            ft.Column(
                [
                    ft.Text(
                        "Palapa Link — Simulasi Jaringan Internet",
                        size=19,
                        weight=ft.FontWeight.BOLD,
                        color=TEXT,
                    ),
                    ft.Text(
                        "Monitoring dan evaluasi algoritma Minimum Spanning Tree",
                        size=10,
                        color=MUTED,
                    ),
                ],
                spacing=3,
                expand=True,
            ),
            ft.Container(
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.CIRCLE, color=GREEN, size=9),
                        ft.Text("LOCAL SIMULATION", color=MUTED, size=9),
                    ],
                    spacing=7,
                ),
                bgcolor=PANEL,
                border=ft.Border.all(1, BORDER),
                border_radius=20,
                padding=10,
            ),
        ]
    )

    metrics = ft.Row(
        [
            card("TOTAL BOBOT MST", kpi_mst),
            card("EXECUTION TIME", kpi_time),
            card("JUMLAH STEP", kpi_steps),
            card("EDGE MST / TARGET", kpi_edges),
        ],
        spacing=10,
    )

    content = ft.Container(
        expand=True,
        padding=20,
        content=ft.Column(
            [
                header,
                metrics,
                ft.Row([graph_panel, detail_panel], expand=True, spacing=12, vertical_alignment=ft.CrossAxisAlignment.STRETCH),
                edge_card,
            ],
            expand=True,
            spacing=14,
        ),
    )

    page.add(ft.Row([sidebar, content], expand=True, spacing=0))


if __name__ == "__main__":
    ft.run(main)