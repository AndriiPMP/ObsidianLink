from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static
from dotenv import load_dotenv, set_key

from locales import t
from script.assembled.assembled_create_links import create_links
from tui.screens.approve_screen import ConfirmScreen
from tui.screens.progress_screen import ProgressScreen
from tui.ui_info import get_dashboard_info, preview_target_path


class AdressScreen(Screen):
    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, action: str = "create-links") -> None:
        self.action = action
        super().__init__()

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
                f"[bold #f5b971]● {t('adress.step1')}[/]  [#352e4a]──────[/]  [#6b6185]○ {t('adress.step2')}[/]",
                classes="breadcrumb",
            ),
            Label("TARGET_DIR", classes="prompt-label"),
            Input(
                value="",
                placeholder=t("adress.placeholder"),
                id="target-dir",
            ),
            Static(t("adress.hint"), id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(t("btn.launch_linking"), id="start"),
                Button(t("btn.back"), id="back"),
                classes="button-row",
            ),
            id="main-panel",
        )
        panel.border_title = f"◆ {t('adress.title')}"
        panel.border_subtitle = t("adress.step")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] Tab [/][/] [#9f95b8]{t('keybar.focus')}[/]   "
                f"[on #282040][#f5b971] Esc [/][/] [#9f95b8]{t('keybar.back')}[/]",
                id="keybar-left",
            ),
            Static(f"[#f5b971]◇[/] {t('adress.awaiting')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.query_one("#target-dir", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "target-dir":
            return
        found, message = preview_target_path(event.value)
        preview = self.query_one("#path-preview", Static)
        preview.update(message)
        preview.set_class(found, "preview-ok")
        preview.set_class(bool(event.value.strip()) and not found, "preview-miss")

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return

        if event.button.id != "start":
            return

        error = self.query_one("#error-text", Static)
        target_dir = self.query_one("#target-dir", Input).value.strip()
        if not target_dir:
            error.update(t("adress.fill_all"))
            return

        error.update("")
        self.app.push_screen(ConfirmScreen(target_dir), self.on_confirm)

    def on_confirm(self, confirmed: bool) -> None:
        if not confirmed:
            return

        target_dir = self.query_one("#target-dir", Input).value.strip()
        set_key(".env", "TARGET_DIR", target_dir)
        load_dotenv(dotenv_path=".env", override=True)

        if self.action == "create-links":
            target = create_links
        else:
            return

        self.app.push_screen(ProgressScreen(target))
