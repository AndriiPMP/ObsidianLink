from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from locales import t
from script.others.set_base_dir import set_base_dir, validate_base_dir
from tui.ui_info import get_dashboard_info


class BaseDirWarningScreen(Screen[bool]):
    """Startup warning shown when BASE_DIR is not configured in .env."""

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
                f"[bold #ff3b5c]⚠[/]  [bold #fecdd3]{t('warning.base_dir_missing')}[/]",
                id="warning-banner",
            ),
            Label("BASE_DIR", classes="prompt-label"),
            Input(
                value="",
                placeholder=t("base_dir.placeholder"),
                id="base-dir-input",
            ),
            Static(t("base_dir.enter_path"), id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(
                    t("btn.confirm"),
                    id="confirm-base-dir",
                    classes="warning-confirm",
                    disabled=True,
                ),
                classes="button-row",
            ),
            id="main-panel",
            classes="warning-panel",
        )
        panel.border_title = f"⚠ {t('warning.title')}"
        panel.border_subtitle = t("warning.base_dir_subtitle")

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
        self.query_one("#base-dir-input", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "base-dir-input":
            return

        has_text = bool(event.value.strip())
        confirm_btn = self.query_one("#confirm-base-dir", Button)
        confirm_btn.disabled = not has_text

        preview = self.query_one("#path-preview", Static)
        error = self.query_one("#error-text", Static)
        if not has_text:
            preview.update(t("base_dir.enter_path"))
            preview.set_class(False, "preview-ok")
            preview.set_class(False, "preview-miss")
            error.update("")
            return

        ok, message = validate_base_dir(event.value)
        preview.update(message)
        preview.set_class(ok, "preview-ok")
        preview.set_class(not ok, "preview-miss")
        if ok:
            error.update("")

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "confirm-base-dir":
            return
        self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "base-dir-input" and event.value.strip():
            self._submit()

    def _submit(self) -> None:
        raw_value = self.query_one("#base-dir-input", Input).value
        error = self.query_one("#error-text", Static)
        try:
            set_base_dir(raw_value)
        except ValueError as exc:
            error.update(str(exc))
            return

        error.update("")
        self.dismiss(True)
