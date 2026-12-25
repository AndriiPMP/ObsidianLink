from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from tui.ui_info import preview_target_path


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(self, target_dir: str) -> None:
        super().__init__()
        self.target_dir = target_dir

    def compose(self) -> ComposeResult:
        _ok, summary = preview_target_path(self.target_dir)
        dialog = Vertical(
            Label(self.target_dir, id="confirm-target", markup=False),
            Static(summary, id="confirm-meta", markup=False),
            Static("Start processing?", id="confirm-question"),
            Horizontal(
                Button("Yes", id="yes"),
                Button("No", id="no"),
                classes="button-row",
            ),
            id="confirm-dialog",
        )
        dialog.border_title = "◇ Confirm Run"
        yield dialog

    def on_mount(self) -> None:
        self.query_one("#yes", Button).focus()

    def action_cancel(self) -> None:
        self.dismiss(False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")
