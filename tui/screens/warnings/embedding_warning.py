from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Static

from script.check_embedding_model import get_embedding_model_name
from script.others.ai_integr import client as ai_client
from tui.ui_info import get_dashboard_info


class EmbeddingWarningScreen(Screen[None]):
    """Warning shown when the configured embedding model is not running."""

    BINDINGS = [("escape", "return_to_settings", "Back")]

    def __init__(self, reason: str = "") -> None:
        super().__init__()
        self._reason = reason.strip()

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        model = get_embedding_model_name()
        endpoint = str(ai_client.base_url).rstrip("/")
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

        detail_text = self._reason or "Запустите локальный сервер эмбеддингов и повторите попытку."
        panel = Vertical(
            Static(
                "[bold #ff3b5c]⚠[/]  "
                "[bold #fecdd3]Эмбеддинг-модель не запущена[/]",
                id="warning-banner",
            ),
            Static(f"Модель: {model}", classes="spec-line", markup=False),
            Static(f"Сервер: {endpoint}", classes="spec-line", markup=False),
            Static(detail_text, id="embedding-error-detail", markup=False),
            Horizontal(
                Button("Окей", id="ok-embedding-warning", classes="warning-confirm"),
                classes="button-row",
            ),
            id="main-panel",
            classes="warning-panel",
        )
        panel.border_title = "⚠ Предупреждение"
        panel.border_subtitle = "модель недоступна"

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Enter [/][/] [#9f95b8]Окей[/]   "
                "[on #282040][#f5b971] Esc [/][/] [#9f95b8]К настройкам[/]",
                id="keybar-left",
            ),
            Static("[#ff3b5c]⚠[/] модель не запущена", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.query_one("#ok-embedding-warning", Button).focus()

    def action_return_to_settings(self) -> None:
        for screen in self.app.screen_stack:
            if hasattr(screen, "_open_settings_on_resume"):
                screen._open_settings_on_resume = True
        self.app._go_home()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "ok-embedding-warning":
            self.action_return_to_settings()
