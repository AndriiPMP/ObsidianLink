import os

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from locales import t
from script.others.set_base_dir import normalize_dir_path, set_base_dir, validate_base_dir
from tui.screens.approve_screen import ConfirmScreen
from tui.ui_info import get_dashboard_info


class BaseDirScreen(Screen):
    BINDINGS = [("escape", "go_back", "Back")]

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        current_base = os.getenv("BASE_DIR", "").strip()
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
                f"[bold #f5b971]● {t('base_dir.step1')}[/]  [#352e4a]──────[/]  [#6b6185]○ {t('base_dir.step2')}[/]",
                classes="breadcrumb",
            ),
            Label("BASE_DIR", classes="prompt-label"),
            Input(
                value=current_base,
                placeholder=t("base_dir.placeholder"),
                id="base-dir",
            ),
            Static(t("base_dir.hint"), id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(t("btn.confirm"), id="start"),
                Button(t("btn.back"), id="back"),
                classes="button-row",
            ),
            id="main-panel",
        )
        panel.border_title = f"◇ {t('base_dir.title')}"
        panel.border_subtitle = t("option.settings_mode")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] Tab [/][/] [#9f95b8]{t('keybar.focus')}[/]   "
                f"[on #282040][#f5b971] Esc [/][/] [#9f95b8]{t('keybar.back')}[/]",
                id="keybar-left",
            ),
            Static(f"[#f5b971]◇[/] {t('base_dir.awaiting')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        input_widget = self.query_one("#base-dir", Input)
        self._update_preview(input_widget.value)
        input_widget.focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "base-dir":
            return
        self._update_preview(event.value)

    def _update_preview(self, raw_value: str) -> None:
        found, message = validate_base_dir(raw_value)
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
        raw_value = self.query_one("#base-dir", Input).value
        ok, message = validate_base_dir(raw_value)
        if not ok:
            error.update(message)
            return

        error.update("")
        cleaned = normalize_dir_path(raw_value)
        self.app.push_screen(
            ConfirmScreen(
                cleaned,
                title=f"◇ {t('base_dir.confirm_title')}",
                question=t("base_dir.confirm_question"),
                summary=message,
            ),
            self.on_confirm,
        )

    def on_confirm(self, confirmed: bool) -> None:
        if not confirmed:
            return

        error = self.query_one("#error-text", Static)
        raw_value = self.query_one("#base-dir", Input).value
        try:
            set_base_dir(raw_value)
        except ValueError as exc:
            error.update(str(exc))
            return

        for screen in self.app.screen_stack:
            if hasattr(screen, "_open_settings_on_resume"):
                screen._open_settings_on_resume = True
        self.app._go_home()
