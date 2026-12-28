from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from locales import t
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
                f"[#7e7498]{t('app.subtitle')}[/]",
                id="brand-left",
            ),
            Static(
                f"[#9f95b8]{t('brand.vault')}[/] [#ede9fe]{info['vault_name']}[/]  "
                f"[#352e4a]│[/]  "
                f"[#5eead4]{info['dimensions']}d[/]",
                id="brand-badges",
            ),
            id="brand-bar",
        )

        panel = Vertical(
            Static(
                f"[bold #ff3b5c]⚠[/]  [bold #fecdd3]{t('warning.store_files_missing')}[/]",
                id="warning-banner",
            ),
            Label("STORE_FILES", classes="prompt-label"),
            Input(
                value="",
                placeholder=t("store_files.placeholder"),
                id="store-files-input",
            ),
            Static(t("store_files.hint"), id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(
                    t("btn.confirm"),
                    id="confirm-store-files",
                    classes="warning-confirm",
                    disabled=True,
                ),
                classes="button-row",
            ),
            id="main-panel",
            classes="warning-panel",
        )
        panel.border_title = f"⚠ {t('warning.title')}"
        panel.border_subtitle = t("warning.store_files_subtitle")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] Tab [/][/] [#9f95b8]{t('keybar.focus')}[/]   "
                f"[on #282040][#f5b971] Enter [/][/] [#9f95b8]{t('keybar.confirm')}[/]",
                id="keybar-left",
            ),
            Static(f"[#ff3b5c]⚠[/] {t('warning.setup_required')}", id="keybar-right"),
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
            preview.update(t("store_files.hint"))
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
                title=f"◆ {t('progress.build_title')}",
                mode="index",
                target_path=cleaned,
                finish_button_label=t("btn.to_menu"),
                return_to_settings=False,
            )
        )
