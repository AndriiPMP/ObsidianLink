from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static
from dotenv import load_dotenv, set_key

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
                "[bold #f5b971]● 1. Target Path[/]  [#352e4a]──────[/]  [#6b6185]○ 2. Index & Link[/]",
                classes="breadcrumb",
            ),
            Label("TARGET_DIR", classes="prompt-label"),
            Input(
                value="",
                placeholder="Path to notes folder or .md file",
                id="target-dir",
            ),
            Static("Enter a folder or note path", id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button("Launch Linking", id="start"),
                Button("Back", id="back"),
                classes="button-row",
            ),
            id="main-panel",
        )
        panel.border_title = "◆ Create Links"
        panel.border_subtitle = "step 1 / 2"

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Tab [/][/] [#9f95b8]Focus[/]   "
                "[on #282040][#f5b971] Esc [/][/] [#9f95b8]Back[/]",
                id="keybar-left",
            ),
            Static("[#f5b971]◇[/] awaiting target", id="keybar-right"),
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
            error.update("Fill all fields")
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
