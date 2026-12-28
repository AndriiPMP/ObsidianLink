from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Label, ListItem, ListView, Static

from tui.screens.adress_screen import AdressScreen
from tui.screens.settings_screen import SettingsView
from tui.ui_info import build_graph_art, get_dashboard_info, short_path


def _brand_badges_markup(info: dict) -> str:
    return (
        f"[#9f95b8]vault[/] [#ede9fe]{info['vault_name']}[/]  "
        f"[#352e4a]│[/]  "
        f"[#5eead4]{info['dimensions']}d[/]  "
        f"[#352e4a]│[/]  "
        f"[#f5b971]{info['notes_count']} md[/]"
    )


class OptionScreen(Screen):
    BINDINGS = [
        ("c", "toggle_config", "Config"),
        ("o", "show_overview", "Overview"),
        ("escape", "close_settings", "Back"),
        ("q", "quit_app", "Quit"),
    ]

    def __init__(self) -> None:
        super().__init__()
        self._showing_config = False
        self._showing_settings = False
        self._open_settings_on_resume = False

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        yield Horizontal(
            Static(
                "[bold #a78bfa]◆[/] [bold #ede9fe]OBSIDIAN[/][bold #f5b971]LINKS[/]  "
                "[#7e7498]semantic vault linker[/]",
                id="brand-left",
            ),
            Static(_brand_badges_markup(info), id="brand-badges"),
            id="brand-bar",
        )

        # Left stage: live constellation graph / settings list + 3 KPI tiles
        graph_card = Vertical(
            Static(
                build_graph_art(list(info["samples"]), bool(info["target_dir"])),
                id="graph-art",
            ),
            SettingsView(id="settings-view", classes="hidden"),
            id="graph-card",
            classes="glass",
        )
        graph_card.border_title = "◇ Vault Map"
        graph_card.border_subtitle = "preview"

        kpi_notes = Vertical(
            Static("NOTES", classes="kpi-label"),
            Static(str(info["notes_count"]), id="kpi-notes-val", classes="kpi-value"),
            classes="kpi-tile",
        )
        kpi_backups = Vertical(
            Static("BACKUPS", classes="kpi-label"),
            Static(str(info["backups"]), id="kpi-backups-val", classes="kpi-value"),
            classes="kpi-tile kpi-mid",
        )
        queue_count = info["checkpoints"]
        queue_text = f"{queue_count} resume" if queue_count else "0"
        kpi_queue = Vertical(
            Static("QUEUE", classes="kpi-label"),
            Static(queue_text, id="kpi-queue-val", classes="kpi-value"),
            classes="kpi-tile",
        )

        left_stage = Vertical(
            graph_card,
            Horizontal(kpi_notes, kpi_backups, kpi_queue, id="kpi-row"),
            id="left-stage",
        )

        # Right stage: action dock + system specs
        actions_card = Vertical(
            ListView(
                ListItem(
                    Label("◆ Create links\n[#e9d5ff]  index & connect notes[/]"),
                    id="create-links",
                ),
                ListItem(
                    Label("◇ Settings\n[#e9d5ff]  vault & app settings[/]"),
                    id="settings",
                ),
                id="options-list",
            ),
            id="actions-card",
            classes="glass glass-accent",
        )
        actions_card.border_title = "Actions"

        specs_card = Vertical(
            Static(f"[#9f95b8]Model   [/] [#c4b5fd]{info['model_short']}[/]", id="spec-model", classes="spec-line"),
            Static(f"[#9f95b8]Server  [/] [#ede9fe]{info['endpoint']}[/]", id="spec-endpoint", classes="spec-line"),
            Static(
                f"[#9f95b8]Vector  [/] [#5eead4]{info['dimensions']}d[/] [#7e7498]• {info['similarity']}[/]",
                id="spec-vector",
                classes="spec-line",
            ),
            Static(f"[#9f95b8]Store   [/] [#ede9fe]{info['engine']}[/]", id="spec-db", classes="spec-line"),
            Static(f"[#9f95b8]File    [/] [#ede9fe]{info['db_name']}[/]", id="spec-col", classes="spec-line"),
            Static(f"[#9f95b8]Indexed [/] [#5eead4]{info['indexed_count']} notes[/]", id="spec-idx", classes="spec-line"),
            Static("[#7e7498]Press [bold #f5b971]c[/bold #f5b971] for full paths[/]", classes="spec-dim"),
            id="specs-card",
            classes="glass",
        )
        specs_card.border_title = "Engine"

        right_stage = Vertical(actions_card, specs_card, id="right-stage")

        # Full config view (toggled by 'c')
        config_card = Vertical(
            Static(f"[#9f95b8]BASE_DIR   [/] [#ede9fe]{short_path(str(info['base_dir']), 58)}[/]", id="cfg-base", classes="spec-line"),
            Static(f"[#9f95b8]TARGET_DIR [/] [#ede9fe]{short_path(str(info['target_dir']), 58)}[/]", id="cfg-target", classes="spec-line"),
            Static(f"[#9f95b8]MODEL      [/] [#c4b5fd]{info['model']}[/]", id="cfg-model", classes="spec-line"),
            Static(f"[#9f95b8]ENDPOINT   [/] [#ede9fe]{info['endpoint']}[/]", classes="spec-line"),
            Static(f"[#9f95b8]ENGINE     [/] [#ede9fe]{info['engine']}[/]", classes="spec-line"),
            Static(f"[#9f95b8]VECTOR_DB  [/] [#ede9fe]{short_path(str(info['db_path']), 58)}[/]", id="cfg-db", classes="spec-line"),
            Static(f"[#9f95b8]INDEXED    [/] [#5eead4]{info['indexed_count']} notes[/]", id="cfg-indexed", classes="spec-line"),
            Static(f"[#9f95b8]DIMENSIONS [/] [#5eead4]{info['dimensions']}[/]", id="cfg-dimensions", classes="spec-line"),
            Static(f"[#9f95b8]SIMILARITY [/] [#f5b971]{info['similarity']}[/]", classes="spec-line"),
            Static(f"[#9f95b8]MAX LINKS  [/] [#ede9fe]{info['links_limit']} per note[/]", classes="spec-line"),
            Static("", classes="spec-line"),
            Static("[#7e7498]Read-only view from .env & configuration.py — press [bold #f5b971]c[/bold #f5b971] or [bold #f5b971]o[/bold #f5b971] to return[/]", classes="spec-dim"),
            id="config-card",
            classes="glass glass-accent hidden",
        )
        config_card.border_title = "◇ Full Configuration"
        config_card.border_subtitle = "read-only"

        yield Horizontal(left_stage, right_stage, config_card, id="stage")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Enter [/][/] [#9f95b8]Launch[/]   "
                "[on #282040][#f5b971] c [/][/] [#9f95b8]Config[/]   "
                "[on #282040][#f5b971] q [/][/] [#9f95b8]Quit[/]",
                id="keybar-left",
            ),
            Static("[#5eead4]◇[/] local mode", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        options = self.query_one("#options-list", ListView)
        options.index = 0
        options.focus()

    def on_screen_resume(self) -> None:
        self._refresh_info()
        if self._open_settings_on_resume:
            self._open_settings_on_resume = False
            self.action_open_settings()
        else:
            self.action_show_overview()
            options = self.query_one("#options-list", ListView)
            options.index = 0
            options.focus()

    def _refresh_info(self) -> None:
        info = get_dashboard_info()
        self.query_one("#brand-badges", Static).update(_brand_badges_markup(info))
        self.query_one("#graph-art", Static).update(
            build_graph_art(list(info["samples"]), bool(info["target_dir"]))
        )
        self.query_one("#kpi-notes-val", Static).update(str(info["notes_count"]))
        self.query_one("#kpi-backups-val", Static).update(str(info["backups"]))
        qc = info["checkpoints"]
        self.query_one("#kpi-queue-val", Static).update(f"{qc} resume" if qc else "0")
        self.query_one("#spec-model", Static).update(
            f"[#9f95b8]Model   [/] [#c4b5fd]{info['model_short']}[/]"
        )
        self.query_one("#spec-vector", Static).update(
            f"[#9f95b8]Vector  [/] [#5eead4]{info['dimensions']}d[/] [#7e7498]• {info['similarity']}[/]"
        )
        self.query_one("#spec-idx", Static).update(
            f"[#9f95b8]Indexed [/] [#5eead4]{info['indexed_count']} notes[/]"
        )
        self.query_one("#cfg-model", Static).update(
            f"[#9f95b8]MODEL      [/] [#c4b5fd]{info['model']}[/]"
        )
        self.query_one("#cfg-dimensions", Static).update(
            f"[#9f95b8]DIMENSIONS [/] [#5eead4]{info['dimensions']}[/]"
        )
        self.query_one("#cfg-indexed", Static).update(
            f"[#9f95b8]INDEXED    [/] [#5eead4]{info['indexed_count']} notes[/]"
        )
        self.query_one("#cfg-base", Static).update(
            f"[#9f95b8]BASE_DIR   [/] [#ede9fe]{short_path(str(info['base_dir']), 58)}[/]"
        )
        self.query_one("#cfg-target", Static).update(
            f"[#9f95b8]TARGET_DIR [/] [#ede9fe]{short_path(str(info['target_dir']), 58)}[/]"
        )
        self.query_one("#settings-view", SettingsView).refresh_labels()

    def _apply_view(self, show_config: bool, show_settings: bool = False) -> None:
        self._showing_config = show_config
        self._showing_settings = show_settings and not show_config
        self.query_one("#left-stage").set_class(show_config, "hidden")
        self.query_one("#right-stage").set_class(show_config, "hidden")
        self.query_one("#config-card").set_class(not show_config, "hidden")

        graph_card = self.query_one("#graph-card", Vertical)
        self.query_one("#graph-art").set_class(self._showing_settings, "hidden")
        self.query_one("#settings-view").set_class(not self._showing_settings, "hidden")

        if self._showing_settings:
            graph_card.border_title = "◇ Settings"
            graph_card.border_subtitle = "Esc to close"
            self.query_one("#keybar-right", Static).update("[#f5b971]◇[/] settings")
            self.query_one("#settings-view", SettingsView).focus_first()
        else:
            graph_card.border_title = "◇ Vault Map"
            graph_card.border_subtitle = "preview"
            self.query_one("#keybar-right", Static).update(
                "[#f5b971]◇[/] config view" if show_config else "[#5eead4]◇[/] local mode"
            )
            if not show_config:
                self.query_one("#options-list", ListView).focus()

    def action_toggle_config(self) -> None:
        self._apply_view(not self._showing_config)

    def action_show_overview(self) -> None:
        self._apply_view(False, show_settings=False)

    def action_open_settings(self) -> None:
        self._apply_view(False, show_settings=True)

    def action_close_settings(self) -> None:
        if self._showing_settings:
            self._apply_view(False, show_settings=False)

    def action_quit_app(self) -> None:
        self.app.exit()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.list_view.id == "options-list":
            if event.item.id == "create-links":
                self.app.push_screen(AdressScreen(action="create-links"))
            elif event.item.id == "settings":
                self._apply_view(False, show_settings=True)
        elif event.list_view.id == "settings-list":
            if event.item.id == "settings-back":
                self.action_close_settings()
            else:
                self.query_one("#settings-view", SettingsView).handle_selection(event.item.id)
