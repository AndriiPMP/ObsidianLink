import os

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from script.check_embedding_model import is_embedding_model_running
from script.check_store_files import validate_store_files
from script.others.set_base_dir import normalize_dir_path
from script.rebuild_store_files import rebuild_store_files
from tui.screens.approve_screen import ConfirmScreen
from tui.screens.progress_screen import ProgressScreen
from tui.screens.warnings.embedding_warning import EmbeddingWarningScreen
from tui.ui_info import get_dashboard_info


class StoreFilesScreen(Screen):
    BINDINGS = [("escape", "go_back", "Back")]

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        current_store = os.getenv("STORE_FILES", "").strip()
        yield Horizontal(
            Static(
                "[bold #a78bfa]◆[/] [bold #ede9fe]OBSIDIAN[/][bold #f5b971]LINKS[/]  "
                "[#7e7498]semantic vault linker[/]",
                id="brand-left",
            ),
            Static(
                f"[#9f95b8]vault[/] [#ede9fe]{info['vault_name']}[/]  "
                f"[#352e4a]│[/]  "
                f"[#5eead4]{info['dimensions']}d[/]",
                id="brand-badges",
            ),
            id="brand-bar",
        )

        panel = Vertical(
            Static(
                "[bold #f5b971]● 1. Store Path[/]  [#352e4a]──────[/]  [#6b6185]○ 2. Rebuild Store[/]",
                classes="breadcrumb",
            ),
            Label("STORE_FILES", classes="prompt-label"),
            Input(
                value=current_store,
                placeholder="Путь к папке с заметками для связей",
                id="store-files",
            ),
            Static("Введите путь к папке с заметками для связей", id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button("Confirm", id="start"),
                Button("Back", id="back"),
                classes="button-row",
            ),
            id="main-panel",
        )
        panel.border_title = "◇ Новый путь для связей"
        panel.border_subtitle = "settings"

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Tab [/][/] [#9f95b8]Focus[/]   "
                "[on #282040][#f5b971] Esc [/][/] [#9f95b8]Back[/]",
                id="keybar-left",
            ),
            Static("[#f5b971]◇[/] awaiting store path", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        input_widget = self.query_one("#store-files", Input)
        self._update_preview(input_widget.value)
        input_widget.focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "store-files":
            return
        self._update_preview(event.value)

    def _update_preview(self, raw_value: str) -> None:
        found, message = validate_store_files(raw_value)
        preview = self.query_one("#path-preview", Static)
        preview.update(message)
        preview.set_class(found, "preview-ok")
        preview.set_class(bool(raw_value.strip()) and not found, "preview-miss")

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return

        if event.button.id != "start":
            return

        error = self.query_one("#error-text", Static)
        raw_value = self.query_one("#store-files", Input).value
        ok, message = validate_store_files(raw_value)
        if not ok:
            error.update(message)
            return

        error.update("")
        cleaned = normalize_dir_path(raw_value)
        self.app.push_screen(
            ConfirmScreen(
                cleaned,
                title="◇ Новый путь для связей",
                question="Удалить старую SQLite БД и переиндексировать эту папку?",
                summary=message,
            ),
            self.on_confirm,
        )

    def on_confirm(self, confirmed: bool) -> None:
        if not confirmed:
            return

        model_ok, reason = is_embedding_model_running()
        if not model_ok:
            self.app.push_screen(EmbeddingWarningScreen(reason=reason))
            return

        cleaned = normalize_dir_path(self.query_one("#store-files", Input).value)

        def job(on_progress=None):
            return rebuild_store_files(cleaned, on_progress=on_progress)

        self.app.push_screen(
            ProgressScreen(
                job,
                title="◆ Rebuild Store",
                mode="index",
                target_path=cleaned,
                finish_button_label="Вернуться к настройкам",
                return_to_settings=True,
            )
        )
