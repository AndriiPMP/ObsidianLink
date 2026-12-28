from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Button, Label, Static

from locales import t
from tui.ui_info import preview_target_path


class ConfirmScreen(ModalScreen[bool]):
    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(
        self,
        target_dir: str,
        *,
        title: str | None = None,
        question: str | None = None,
        summary: str | None = None,
    ) -> None:
        super().__init__()
        self.target_dir = target_dir
        self._title = title if title is not None else f"◇ {t('confirm.title')}"
        self._question = question if question is not None else t("confirm.question")
        self._summary = summary

    def compose(self) -> ComposeResult:
        if self._summary is None:
            _ok, summary = preview_target_path(self.target_dir)
        else:
            summary = self._summary
        dialog = Vertical(
            Label(self.target_dir, id="confirm-target", markup=False),
            Static(summary, id="confirm-meta", markup=False),
            Static(self._question, id="confirm-question"),
            Horizontal(
                Button(t("btn.yes"), id="yes"),
                Button(t("btn.no"), id="no"),
                classes="button-row",
            ),
            id="confirm-dialog",
        )
        dialog.border_title = self._title
        yield dialog

    def on_mount(self) -> None:
        self.query_one("#yes", Button).focus()

    def action_cancel(self) -> None:
        self.dismiss(False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(event.button.id == "yes")
