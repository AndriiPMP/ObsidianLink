from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from script.check_store_files import validate_store_files
from script.others.set_base_dir import normalize_dir_path
from script.rebuild_store_files import rebuild_store_files
from tui.screens.progress_screen import ProgressScreen
from tui.ui_info import get_dashboard_info


class StoreFilesWarningScreen(Screen[bool]):
    """Startup warning shown when STORE_FILES is not configured in .env."""

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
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
                "[bold #ff3b5c]⚠[/]  "
                "[bold #fecdd3]Не указано место, откуда брать заметки для создания связей[/]",
                id="warning-banner",
            ),
            Label("STORE_FILES", classes="prompt-label"),
            Input(
                value="",
                placeholder="Путь к папке с заметками для создания связей",
                id="store-files-input",
            ),
            Static("Введите путь к существующей папке", id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(
                    "Подтвердить",
                    id="confirm-store-files",
                    classes="warning-confirm",
                    disabled=True,
                ),
                classes="button-row",
            ),
            id="main-panel",
            classes="warning-panel",
        )
        panel.border_title = "⚠ Предупреждение"
        panel.border_subtitle = "STORE_FILES не задан"

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Tab [/][/] [#9f95b8]Focus[/]   "
                "[on #282040][#f5b971] Enter [/][/] [#9f95b8]Подтвердить[/]",
                id="keybar-left",
            ),
            Static("[#ff3b5c]⚠[/] требуется настройка", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.query_one("#store-files-input", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "store-files-input":
            return

        has_text = bool(event.value.strip())
        confirm_btn = self.query_one("#confirm-store-files", Button)
        confirm_btn.disabled = not has_text

        preview = self.query_one("#path-preview", Static)
        error = self.query_one("#error-text", Static)
        if not has_text:
            preview.update("Введите путь к существующей папке")
            preview.set_class(False, "preview-ok")
            preview.set_class(False, "preview-miss")
            error.update("")
            return

        ok, message = validate_store_files(event.value)
        preview.update(message)
        preview.set_class(ok, "preview-ok")
        preview.set_class(not ok, "preview-miss")
        if ok:
            error.update("")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "confirm-store-files":
            return
        self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "store-files-input" and event.value.strip():
            self._submit()

    def _submit(self) -> None:
        raw_value = self.query_one("#store-files-input", Input).value
        error = self.query_one("#error-text", Static)
        ok, message = validate_store_files(raw_value)
        if not ok:
            error.update(message)
            return

        error.update("")
        cleaned = normalize_dir_path(raw_value)

        def job(on_progress=None):
            return rebuild_store_files(cleaned, on_progress=on_progress)

        self.app.push_screen(
            ProgressScreen(
                job,
                title="◆ Build Store",
                mode="index",
                target_path=cleaned,
                finish_button_label="Вернуться в меню",
                return_to_settings=False,
            )
        )
