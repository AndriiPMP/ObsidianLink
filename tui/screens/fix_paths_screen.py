from collections.abc import Callable
from pathlib import Path

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from locales import t
from script.assembled.assembled_fix_paths import fix_paths
from script.others.set_base_dir import get_base_dir, normalize_dir_path
from tui.screens.progress_screen import ProgressScreen
from tui.ui_info import get_dashboard_info


class FixPathsScreen(Screen):
    """Screen for entering a folder/file path whose broken wikilinks will be repaired."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self, on_confirm: Callable[[str], None] | None = None) -> None:
        super().__init__()
        self._on_confirm = on_confirm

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
        if not has_text:
            self.query_one("#error-text", Static).update("")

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

        if self._on_confirm is not None:
            self._on_confirm(cleaned)
            return

        error = self.query_one("#error-text", Static)
        base_dir = get_base_dir()
        if not base_dir or not Path(base_dir).expanduser().is_dir():
            error.update(t("fix_paths.base_dir_missing"))
            return

        target_path = Path(cleaned).expanduser()
        if not target_path.exists():
            error.update(t("fix_paths.invalid_path"))
            return

        error.update("")
        resolved_target = str(target_path.resolve())

        def job(on_progress=None):
            return fix_paths(resolved_target, on_progress=on_progress)

        self.app.push_screen(
            ProgressScreen(
                job,
                title=f"◆ {t('fix_paths.title')}",
                mode="fix",
                target_path=resolved_target,
                finish_button_label=t("btn.to_menu"),
                return_to_settings=False,
            )
        )
