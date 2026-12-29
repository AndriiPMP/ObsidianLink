from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Label, ListItem, ListView, Static

from locales import t
from tui.screens.adress_screen import AdressScreen
from tui.screens.fix_paths_screen import FixPathsScreen
from tui.screens.settings_screen import SettingsView
from tui.ui_info import build_graph_art, get_dashboard_info, short_path


def _brand_left_markup() -> str:
    return (
        "[bold #a78bfa]◆[/] [bold #ede9fe]OBSIDIAN[/][bold #f5b971]LINKS[/]  "
        f"[#7e7498]{t('app.subtitle')}[/]"
    )


def _brand_badges_markup(info: dict) -> str:
    return (
        f"[#9f95b8]{t('brand.vault')}[/] [#ede9fe]{info['vault_name']}[/]  "
        f"[#352e4a]│[/]  "
        f"[#5eead4]{info['dimensions']}d[/]  "
        f"[#352e4a]│[/]  "
        f"[#f5b971]{info['notes_count']} md[/]"
    )


def _keybar_left_markup() -> str:
    return (
        f"[on #282040][#f5b971] Enter [/][/] [#9f95b8]{t('keybar.launch')}[/]   "
        f"[on #282040][#f5b971] c [/][/] [#9f95b8]{t('keybar.config')}[/]   "
        f"[on #282040][#f5b971] q [/][/] [#9f95b8]{t('keybar.quit')}[/]"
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
            Static(_brand_left_markup(), id="brand-left"),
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
        graph_card.border_title = f"◇ {t('option.vault_map')}"
        graph_card.border_subtitle = t("option.preview")

        kpi_notes = Vertical(
            Static(t("kpi.notes"), id="kpi-notes-label", classes="kpi-label"),
            Static(str(info["notes_count"]), id="kpi-notes-val", classes="kpi-value"),
            classes="kpi-tile",
        )
        kpi_backups = Vertical(
            Static(t("kpi.backups"), id="kpi-backups-label", classes="kpi-label"),
            Static(str(info["backups"]), id="kpi-backups-val", classes="kpi-value"),
            classes="kpi-tile kpi-mid",
        )
        queue_count = info["checkpoints"]
        queue_text = t("option.queue_resume", count=queue_count) if queue_count else "0"
        kpi_queue = Vertical(
            Static(t("kpi.queue"), id="kpi-queue-label", classes="kpi-label"),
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
                    Label(
                        f"◆ {t('option.create_links')}\n[#e9d5ff]  {t('option.create_links_desc')}[/]",
                        id="create-links-label",
                    ),
                    id="create-links",
                ),
                ListItem(
                    Label(
                        f"◇ {t('option.fix_paths')}\n[#e9d5ff]  {t('option.fix_paths_desc')}[/]",
                        id="fix-paths-label",
                    ),
                    id="fix-paths",
                ),
                ListItem(
                    Label(
                        f"◇ {t('option.settings')}\n[#e9d5ff]  {t('option.settings_desc')}[/]",
                        id="settings-label",
                    ),
                    id="settings",
                ),
                id="options-list",
            ),
            id="actions-card",
            classes="glass glass-accent",
        )
        actions_card.border_title = t("option.actions")

        specs_card = Vertical(
            Static(f"[#9f95b8]{t('option.spec_model'):<8}[/] [#c4b5fd]{info['model_short']}[/]", id="spec-model", classes="spec-line"),
            Static(f"[#9f95b8]{t('option.spec_server'):<8}[/] [#ede9fe]{info['endpoint']}[/]", id="spec-endpoint", classes="spec-line"),
            Static(
                f"[#9f95b8]{t('option.spec_vector'):<8}[/] [#5eead4]{info['dimensions']}d[/] [#7e7498]• {info['similarity']}[/]",
                id="spec-vector",
                classes="spec-line",
            ),
            Static(f"[#9f95b8]{t('option.spec_store'):<8}[/] [#ede9fe]{info['engine']}[/]", id="spec-db", classes="spec-line"),
            Static(f"[#9f95b8]{t('option.spec_file'):<8}[/] [#ede9fe]{info['db_name']}[/]", id="spec-col", classes="spec-line"),
            Static(f"[#9f95b8]{t('option.spec_indexed'):<8}[/] [#5eead4]{t('option.notes_unit', count=info['indexed_count'])}[/]", id="spec-idx", classes="spec-line"),
            Static(
                f"[#7e7498]{t('option.config_hint_rich', key='[bold #f5b971]c[/bold #f5b971]')}[/]",
                id="spec-hint",
                classes="spec-dim",
            ),
            id="specs-card",
            classes="glass",
        )
        specs_card.border_title = t("option.engine")

        right_stage = Vertical(actions_card, specs_card, id="right-stage")

        # Full config view (toggled by 'c')
        config_card = Vertical(
            Static(f"[#9f95b8]BASE_DIR   [/] [#ede9fe]{short_path(str(info['base_dir']), 58)}[/]", id="cfg-base", classes="spec-line"),
            Static(f"[#9f95b8]TARGET_DIR [/] [#ede9fe]{short_path(str(info['target_dir']), 58)}[/]", id="cfg-target", classes="spec-line"),
            Static(f"[#9f95b8]MODEL      [/] [#c4b5fd]{info['model']}[/]", id="cfg-model", classes="spec-line"),
            Static(f"[#9f95b8]ENDPOINT   [/] [#ede9fe]{info['endpoint']}[/]", id="cfg-endpoint", classes="spec-line"),
            Static(f"[#9f95b8]ENGINE     [/] [#ede9fe]{info['engine']}[/]", id="cfg-engine", classes="spec-line"),
            Static(f"[#9f95b8]VECTOR_DB  [/] [#ede9fe]{short_path(str(info['db_path']), 58)}[/]", id="cfg-db", classes="spec-line"),
            Static(f"[#9f95b8]INDEXED    [/] [#5eead4]{t('option.notes_unit', count=info['indexed_count'])}[/]", id="cfg-indexed", classes="spec-line"),
            Static(f"[#9f95b8]DIMENSIONS [/] [#5eead4]{info['dimensions']}[/]", id="cfg-dimensions", classes="spec-line"),
            Static(f"[#9f95b8]SIMILARITY [/] [#f5b971]{info['similarity']}[/]", id="cfg-similarity", classes="spec-line"),
            Static(f"[#9f95b8]MAX LINKS  [/] [#ede9fe]{t('option.links_per_note', count=info['links_limit'])}[/]", id="cfg-links", classes="spec-line"),
            Static("", classes="spec-line"),
            Static(
                f"[#7e7498]{t('option.return_hint_rich', c='[bold #f5b971]c[/bold #f5b971]', o='[bold #f5b971]o[/bold #f5b971]')}[/]",
                id="cfg-return-hint",
                classes="spec-dim",
            ),
            id="config-card",
            classes="glass glass-accent hidden",
        )
        config_card.border_title = f"◇ {t('option.full_config')}"
        config_card.border_subtitle = t("option.read_only")

        yield Horizontal(left_stage, right_stage, config_card, id="stage")
        yield Horizontal(
            Static(_keybar_left_markup(), id="keybar-left"),
            Static(f"[#5eead4]◇[/] {t('option.local_mode')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        options = self.query_one("#options-list", ListView)
        options.index = 0
        options.focus()
        self.call_after_refresh(self._update_graph_art)

    def on_resize(self) -> None:
        self.call_after_refresh(self._update_graph_art)

    def _update_graph_art(self) -> None:
        if not self.is_mounted:
            return
        card = self.query_one("#graph-card", Vertical)
        width = card.content_region.width
        height = card.content_region.height
        if width <= 0 or height <= 0:
            return
        self.query_one("#graph-art", Static).update(
            build_graph_art(width=width, height=height)
        )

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
        self.query_one("#brand-left", Static).update(_brand_left_markup())
        self.query_one("#brand-badges", Static).update(_brand_badges_markup(info))
        self._update_graph_art()
        self.query_one("#kpi-notes-label", Static).update(t("kpi.notes"))
        self.query_one("#kpi-backups-label", Static).update(t("kpi.backups"))
        self.query_one("#kpi-queue-label", Static).update(t("kpi.queue"))
        self.query_one("#kpi-notes-val", Static).update(str(info["notes_count"]))
        self.query_one("#kpi-backups-val", Static).update(str(info["backups"]))
        qc = info["checkpoints"]
        self.query_one("#kpi-queue-val", Static).update(
            t("option.queue_resume", count=qc) if qc else "0"
        )
        self.query_one("#create-links-label", Label).update(
            f"◆ {t('option.create_links')}\n[#e9d5ff]  {t('option.create_links_desc')}[/]"
        )
        self.query_one("#fix-paths-label", Label).update(
            f"◇ {t('option.fix_paths')}\n[#e9d5ff]  {t('option.fix_paths_desc')}[/]"
        )
        self.query_one("#settings-label", Label).update(
            f"◇ {t('option.settings')}\n[#e9d5ff]  {t('option.settings_desc')}[/]"
        )
        self.query_one("#actions-card", Vertical).border_title = t("option.actions")
        self.query_one("#specs-card", Vertical).border_title = t("option.engine")
        self.query_one("#config-card", Vertical).border_title = f"◇ {t('option.full_config')}"
        self.query_one("#config-card", Vertical).border_subtitle = t("option.read_only")

        self.query_one("#spec-model", Static).update(
            f"[#9f95b8]{t('option.spec_model'):<8}[/] [#c4b5fd]{info['model_short']}[/]"
        )
        self.query_one("#spec-endpoint", Static).update(
            f"[#9f95b8]{t('option.spec_server'):<8}[/] [#ede9fe]{info['endpoint']}[/]"
        )
        self.query_one("#spec-vector", Static).update(
            f"[#9f95b8]{t('option.spec_vector'):<8}[/] [#5eead4]{info['dimensions']}d[/] [#7e7498]• {info['similarity']}[/]"
        )
        self.query_one("#spec-db", Static).update(
            f"[#9f95b8]{t('option.spec_store'):<8}[/] [#ede9fe]{info['engine']}[/]"
        )
        self.query_one("#spec-col", Static).update(
            f"[#9f95b8]{t('option.spec_file'):<8}[/] [#ede9fe]{info['db_name']}[/]"
        )
        self.query_one("#spec-idx", Static).update(
            f"[#9f95b8]{t('option.spec_indexed'):<8}[/] [#5eead4]{t('option.notes_unit', count=info['indexed_count'])}[/]"
        )
        self.query_one("#spec-hint", Static).update(
            f"[#7e7498]{t('option.config_hint_rich', key='[bold #f5b971]c[/bold #f5b971]')}[/]"
        )

        self.query_one("#cfg-model", Static).update(
            f"[#9f95b8]MODEL      [/] [#c4b5fd]{info['model']}[/]"
        )
        self.query_one("#cfg-dimensions", Static).update(
            f"[#9f95b8]DIMENSIONS [/] [#5eead4]{info['dimensions']}[/]"
        )
        self.query_one("#cfg-indexed", Static).update(
            f"[#9f95b8]INDEXED    [/] [#5eead4]{t('option.notes_unit', count=info['indexed_count'])}[/]"
        )
        self.query_one("#cfg-base", Static).update(
            f"[#9f95b8]BASE_DIR   [/] [#ede9fe]{short_path(str(info['base_dir']), 58)}[/]"
        )
        self.query_one("#cfg-target", Static).update(
            f"[#9f95b8]TARGET_DIR [/] [#ede9fe]{short_path(str(info['target_dir']), 58)}[/]"
        )
        self.query_one("#cfg-db", Static).update(
            f"[#9f95b8]VECTOR_DB  [/] [#ede9fe]{short_path(str(info['db_path']), 58)}[/]"
        )
        self.query_one("#cfg-links", Static).update(
            f"[#9f95b8]MAX LINKS  [/] [#ede9fe]{t('option.links_per_note', count=info['links_limit'])}[/]"
        )
        self.query_one("#cfg-return-hint", Static).update(
            f"[#7e7498]{t('option.return_hint_rich', c='[bold #f5b971]c[/bold #f5b971]', o='[bold #f5b971]o[/bold #f5b971]')}[/]"
        )
        self.query_one("#keybar-left", Static).update(_keybar_left_markup())
        self.query_one("#settings-view", SettingsView).refresh_labels()

        graph_card = self.query_one("#graph-card", Vertical)
        if self._showing_settings:
            graph_card.border_title = f"◇ {t('settings.title')}"
            graph_card.border_subtitle = t("option.esc_to_close")
            self.query_one("#keybar-right", Static).update(
                f"[#f5b971]◇[/] {t('option.settings_mode')}"
            )
        else:
            graph_card.border_title = f"◇ {t('option.vault_map')}"
            graph_card.border_subtitle = t("option.preview")
            self.query_one("#keybar-right", Static).update(
                f"[#f5b971]◇[/] {t('option.config_view')}"
                if self._showing_config
                else f"[#5eead4]◇[/] {t('option.local_mode')}"
            )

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
            graph_card.border_title = f"◇ {t('settings.title')}"
            graph_card.border_subtitle = t("option.esc_to_close")
            self.query_one("#keybar-right", Static).update(
                f"[#f5b971]◇[/] {t('option.settings_mode')}"
            )
            self.query_one("#settings-view", SettingsView).focus_first()
        else:
            graph_card.border_title = f"◇ {t('option.vault_map')}"
            graph_card.border_subtitle = t("option.preview")
            self.query_one("#keybar-right", Static).update(
                f"[#f5b971]◇[/] {t('option.config_view')}"
                if show_config
                else f"[#5eead4]◇[/] {t('option.local_mode')}"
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
            elif event.item.id == "fix-paths":
                self.app.push_screen(FixPathsScreen())
            elif event.item.id == "settings":
                self._apply_view(False, show_settings=True)
        elif event.list_view.id == "settings-list":
            if event.item.id == "settings-back":
                self.action_close_settings()
            else:
                self.query_one("#settings-view", SettingsView).handle_selection(event.item.id)
