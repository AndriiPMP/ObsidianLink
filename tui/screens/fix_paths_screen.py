from collections.abc import Callable

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from locales import t
from script.others.set_base_dir import normalize_dir_path
from tui.ui_info import get_dashboard_info


def _run_fix_paths_stub(target_path: str) -> None:
    """Placeholder handler called with the user-provided path on Confirm."""
    _ = target_path


class FixPathsScreen(Screen):
    """Screen for entering a path whose broken wikilinks will be repaired."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, on_confirm: Callable[[str], None] | None = None) -> None:
        super().__init__()
        self._on_confirm = on_confirm if on_confirm is not None else _run_fix_paths_stub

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
                f"[bold #f5b971]● {t('fix_paths.step1')}[/]  [#352e4a]──────[/]  [#6b6185]○ {t('fix_paths.step2')}[/]",
                classes="breadcrumb",
            ),
            Label(t("fix_paths.label"), classes="prompt-label"),
            Input(
                value="",
                placeholder=t("fix_paths.placeholder"),
                id="fix-paths-input",
            ),
            Static(t("fix_paths.hint"), id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(t("btn.confirm"), id="confirm-fix-paths", disabled=True),
                Button(t("btn.back"), id="back"),
                classes="button-row",
            ),
            id="main-panel",
        )
        panel.border_title = f"◇ {t('fix_paths.title')}"
        panel.border_subtitle = t("fix_paths.subtitle")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] Tab [/][/] [#9f95b8]{t('keybar.focus')}[/]   "
                f"[on #282040][#f5b971] Esc [/][/] [#9f95b8]{t('keybar.back')}[/]",
                id="keybar-left",
            ),
            Static(f"[#f5b971]◇[/] {t('fix_paths.awaiting')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.query_one("#fix-paths-input", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id != "fix-paths-input":
            return
        has_text = bool(event.value.strip())
        self.query_one("#confirm-fix-paths", Button).disabled = not has_text

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return
        if event.button.id == "confirm-fix-paths":
            self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "fix-paths-input":
            btn = self.query_one("#confirm-fix-paths", Button)
            if not btn.disabled:
                self._submit()

    def _submit(self) -> None:
        raw_value = self.query_one("#fix-paths-input", Input).value
        cleaned = normalize_dir_path(raw_value)
        if not cleaned:
            return
        self._on_confirm(cleaned)
