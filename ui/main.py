from __future__ import annotations

import flet as ft

from ui.services.mst_service import (
    ALGORITHM_LABELS,
    export_trace,
    list_scenarios,
    render_graph,
    run_mst_simulation,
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

    selected_scenario = scenarios[0]["path"]
    selected_algorithm = "dynamic_hdt"
    selected_state = "after"
    current_result = None

    scenario_dropdown = ft.Dropdown(
        label="Pilih skenario",
        value=selected_scenario,
        options=[
            ft.DropdownOption(
                key=item["path"],
                text=f"{item['case_id']} · {item['title'][:34]}",
            )
            for item in scenarios
        ],
        text_size=12,
        border_color=BORDER,
        focused_border_color=BLUE,
        filled=True,
        fill_color=PANEL_2,
        color=TEXT,
        label_style=ft.TextStyle(color=MUTED),
    )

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

    state_dropdown = ft.Dropdown(
        label="Snapshot graf",
        value=selected_state,
        options=[
            ft.DropdownOption(key="before", text="Kondisi awal"),
            ft.DropdownOption(key="after", text="Setelah dynamic event"),
        ],
        text_size=12,
        border_color=BORDER,
        focused_border_color=BLUE,
        filled=True,
        fill_color=PANEL_2,
        color=TEXT,
        label_style=ft.TextStyle(color=MUTED),
    )

    status_text = ft.Text("Pilih skenario dan algoritma, lalu jalankan simulasi.", color=MUTED, size=11)
    graph_image = ft.Image(
        src=None,
        width=850,
        height=500,
        fit="contain",
        visible=False,
    )
    graph_placeholder = ft.Container(
        content=ft.Column(
            [
                ft.Icon(ft.Icons.HUB_OUTLINED, size=54, color="#526985"),
                ft.Text("Visualisasi graf akan muncul di sini", color=MUTED, size=14),
                ft.Text("Jalankan simulasi untuk melihat MST dan perubahan edge.", color="#71849D", size=11),
            ],
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        ),
        expand=True,
        alignment=ft.Alignment.CENTER,
    )

    kpi_mst = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)
    kpi_time = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)
    kpi_steps = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)
    kpi_edges = ft.Text("--", size=22, weight=ft.FontWeight.BOLD, color=TEXT)

    detail_title = ft.Text("Belum ada simulasi", color=TEXT, size=14, weight=ft.FontWeight.BOLD)
    detail_description = ft.Text(
        "Detail event, edge terdampak, dan hasil MST akan ditampilkan setelah simulasi.",
        color=MUTED, size=11,
    )
    result_rows = ft.Column(spacing=7, scroll=ft.ScrollMode.AUTO)

    def label(text):
        return ft.Text(text.upper(), size=9, color=MUTED, weight=ft.FontWeight.BOLD)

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
        controls = [ft.Text(title, size=15, weight=ft.FontWeight.BOLD, color=TEXT)]
        if subtitle:
            controls.append(ft.Text(subtitle, size=10, color=MUTED))
        return ft.Column(controls, spacing=3)

    def on_scenario_change(e):
        nonlocal selected_scenario
        selected_scenario = e.control.value

    def on_algorithm_change(e):
        nonlocal selected_algorithm
        selected_algorithm = e.control.value

    def on_state_change(e):
        nonlocal selected_state
        selected_state = e.control.value
        refresh_graph()

    scenario_dropdown.on_select = on_scenario_change
    algorithm_dropdown.on_select = on_algorithm_change
    state_dropdown.on_select = on_state_change

    def refresh_graph():
        if current_result is None:
            return
        graph_image.src = render_graph(current_result, selected_state)
        graph_image.visible = True
        graph_placeholder.visible = False
        page.update()

    def run_simulation(e=None):
        nonlocal current_result, selected_state
        run_button.disabled = True
        status_text.value = "Menjalankan algoritma dan memproses dynamic event..."
        status_text.color = "#F3C969"
        page.update()
        try:
            current_result = run_mst_simulation(selected_scenario, selected_algorithm)
            selected_state = "after"
            state_dropdown.value = selected_state

            kpi_mst.value = f"{current_result['final_cost']:,.2f}"
            kpi_time.value = f"{current_result['total_ms']:.3f} ms"
            kpi_steps.value = f"{current_result['total_steps']:,}"
            kpi_edges.value = f"{len(current_result['final_mst'])} / {current_result['graph_after'].number_of_nodes() - 1}"

            graph_image.src = render_graph(current_result, selected_state)
            graph_image.visible = True
            graph_placeholder.visible = False

            metadata = current_result["metadata"]
            detail_title.value = metadata.get("title", "Hasil simulasi")
            events = current_result["event_results"]
            if events:
                event = events[-1]
                edge = event.get("target_edge", [])
                detail_description.value = (
                    f"{event['description']}\n"
                    f"Edge terdampak: {edge} | Bobot baru: {event.get('new_weight')}\n"
                    f"Status: {event['status']} | Waktu event: {event['elapsed_ms']:.3f} ms\n"
                    f"Bobot MST setelah event: {event['cost']:,.2f}"
                )
            else:
                detail_description.value = "Skenario ini tidak memiliki dynamic event."

            result_rows.controls.clear()
            result_rows.controls.extend([
                ft.Row(
                    [
                        ft.Text("Tahap", color=MUTED, size=10, expand=2),
                        ft.Text("Bobot MST", color=MUTED, size=10, expand=1),
                        ft.Text("Waktu", color=MUTED, size=10, expand=1),
                    ]
                ),
                ft.Divider(color=BORDER, height=8),
                ft.Row([
                    ft.Text("Kondisi awal", color=TEXT, size=11, expand=2),
                    ft.Text(f"{current_result['initial_cost']:,.2f}", color=TEXT, size=11, expand=1),
                    ft.Text(f"{current_result['initial_ms']:.3f} ms", color=TEXT, size=11, expand=1),
                ]),
            ])
            for index, event in enumerate(events, start=1):
                result_rows.controls.append(
                    ft.Row([
                        ft.Text(f"Event {index} · {event['status']}", color=TEXT, size=11, expand=2),
                        ft.Text(f"{event['cost']:,.2f}", color=TEXT, size=11, expand=1),
                        ft.Text(f"{event['elapsed_ms']:.3f} ms", color=TEXT, size=11, expand=1),
                    ])
                )
            status_text.value = f"Simulasi selesai · {current_result['algorithm_name']}"
            status_text.color = GREEN
        except Exception as exc:
            status_text.value = f"Simulasi gagal: {exc}"
            status_text.color = RED
        finally:
            run_button.disabled = False
            page.update()

    def reset_simulation(e=None):
        nonlocal current_result, selected_state
        current_result = None
        selected_state = "after"
        state_dropdown.value = selected_state
        graph_image.visible = False
        graph_placeholder.visible = True
        for metric in (kpi_mst, kpi_time, kpi_steps, kpi_edges):
            metric.value = "--"
        detail_title.value = "Belum ada simulasi"
        detail_description.value = "Detail event, edge terdampak, dan hasil MST akan ditampilkan setelah simulasi."
        result_rows.controls.clear()
        status_text.value = "Simulasi di-reset. Pilih konfigurasi lalu jalankan kembali."
        status_text.color = MUTED
        page.update()

    def save_trace(e=None):
        if current_result is None:
            status_text.value = "Jalankan simulasi terlebih dahulu sebelum mengekspor trace."
            status_text.color = RED
        else:
            try:
                saved = export_trace(current_result)
                status_text.value = f"Trace berhasil disimpan: {saved.relative_to(saved.parents[1])}"
                status_text.color = GREEN
            except Exception as exc:
                status_text.value = f"Gagal mengekspor trace: {exc}"
                status_text.color = RED
        page.update()

    run_button = ft.FilledButton(
        content="Jalankan Simulasi",
        icon=ft.Icons.PLAY_ARROW_ROUNDED,
        on_click=run_simulation,
        style=ft.ButtonStyle(bgcolor=BLUE, color="#FFFFFF"),
        expand=True,
    )
    reset_button = ft.OutlinedButton(
        content="Reset",
        icon=ft.Icons.RESTART_ALT,
        on_click=reset_simulation,
        style=ft.ButtonStyle(color=TEXT),
        expand=True,
    )
    export_button = ft.OutlinedButton(
        content="Export Trace JSON",
        icon=ft.Icons.DOWNLOAD_OUTLINED,
        on_click=save_trace,
        style=ft.ButtonStyle(color=TEXT),
        expand=True,
    )

    sidebar = ft.Container(
        width=285,
        bgcolor="#0E1929",
        padding=18,
        content=ft.Column(
            [
                ft.Row(
                    [
                        ft.Container(
                            content=ft.Icon(ft.Icons.HUB, color="#FFFFFF", size=22),
                            bgcolor=BLUE, padding=9, border_radius=9,
                        ),
                        ft.Column(
                            [
                                ft.Text("PALAPA LINK", size=16, weight=ft.FontWeight.BOLD, color=TEXT),
                                ft.Text("DYNAMIC MST SIMULATOR", size=8, color=MUTED),
                            ],
                            spacing=1,
                        ),
                    ],
                    spacing=10,
                ),
                ft.Divider(color=BORDER, height=24),
                label("Konfigurasi simulasi"),
                scenario_dropdown,
                algorithm_dropdown,
                state_dropdown,
                ft.Divider(color=BORDER, height=18),
                label("Kontrol simulasi"),
                run_button,
                ft.Row([reset_button, export_button], spacing=8),
                ft.Container(expand=True),
                ft.Container(
                    bgcolor=PANEL,
                    border=ft.Border.all(1, BORDER),
                    border_radius=9,
                    padding=11,
                    content=ft.Column(
                        [
                            ft.Text("STATUS SISTEM", size=9, color=MUTED, weight=ft.FontWeight.BOLD),
                            status_text,
                        ],
                        spacing=6,
                    ),
                ),
                ft.Text("Graph Project · Flet + Matplotlib", size=9, color="#61758F"),
            ],
            spacing=12,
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
                                ft.Text("Network Topology", size=15, weight=ft.FontWeight.BOLD, color=TEXT),
                                ft.Text("Visualisasi edge jaringan dan Minimum Spanning Tree", size=10, color=MUTED),
                            ],
                            spacing=3,
                            expand=True,
                        ),
                        ft.Container(
                            content=ft.Row(
                                [ft.Container(width=7, height=7, bgcolor=GREEN, border_radius=8),
                                 ft.Text("MST aktif", size=9, color=MUTED)],
                                spacing=5,
                            ),
                            padding=7,
                        ),
                    ]
                ),
                ft.Divider(color=BORDER, height=8),
                ft.Stack(
                    [
                        graph_placeholder,
                        graph_image,
                    ],
                    expand=True,
                ),
            ],
            expand=True,
            spacing=7,
        ),
    )

    detail_panel = ft.Container(
        width=270,
        bgcolor=PANEL,
        border=ft.Border.all(1, BORDER),
        border_radius=12,
        padding=15,
        content=ft.Column(
            [
                section_title("Detail Simulasi", "Informasi skenario dan dynamic event"),
                ft.Divider(color=BORDER, height=12),
                detail_title,
                detail_description,
                ft.Divider(color=BORDER, height=12),
                section_title("Ringkasan Tahapan"),
                result_rows,
            ],
            spacing=10,
            expand=True,
        ),
    )

    header = ft.Row(
        [
            ft.Column(
                [
                    ft.Text("Palapa Link — Simulasi Jaringan Internet", size=19, weight=ft.FontWeight.BOLD, color=TEXT),
                    ft.Text("Monitoring dan evaluasi algoritma Minimum Spanning Tree", size=10, color=MUTED),
                ],
                spacing=3,
                expand=True,
            ),
            ft.Container(
                content=ft.Row(
                    [ft.Icon(ft.Icons.CIRCLE, color=GREEN, size=9),
                     ft.Text("LOCAL SIMULATION", color=MUTED, size=9)],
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
                ft.Row([graph_panel, detail_panel], expand=True, spacing=12),
            ],
            expand=True,
            spacing=14,
        ),
    )

    page.add(ft.Row([sidebar, content], expand=True, spacing=0))


if __name__ == "__main__":
    ft.run(main)
