from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from locales import t
from script.others.set_embedding_model import (
    get_embedding_model,
    get_vector_dimensions,
    set_embedding_settings,
    validate_embedding_settings,
)
from tui.ui_info import get_dashboard_info


class EmbeddingModelScreen(Screen):
    """Settings screen for configuring EMBEDDING_MODEL and VECTOR_DIMENSIONS in .env."""

    BINDINGS = [("escape", "go_back", "Back")]

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        current_model = get_embedding_model()
        current_dims = get_vector_dimensions()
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
                f"[bold #f5b971]● {t('embedding.step1')}[/]  [#352e4a]──────[/]  [#6b6185]○ {t('embedding.step2')}[/]",
                classes="breadcrumb",
            ),
            Label(t("embedding.model_label"), classes="prompt-label"),
            Input(
                value="",
                placeholder=t("embedding.model_placeholder", model=current_model),
                id="embedding-model-input",
            ),
            Label(t("embedding.dims_label"), classes="prompt-label prompt-label-spaced"),
            Input(
                value="",
                placeholder=t("embedding.dims_placeholder", dims=current_dims),
                id="vector-dimensions-input",
            ),
            Static(t("embedding.fill_both"), id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(t("btn.confirm"), id="confirm-model-settings", disabled=True),
                Button(t("btn.back"), id="back"),
                classes="button-row",
            ),
            id="main-panel",
        )
        panel.border_title = f"◇ {t('embedding.title')}"
        panel.border_subtitle = t("option.settings_mode")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] Tab [/][/] [#9f95b8]{t('keybar.focus')}[/]   "
                f"[on #282040][#f5b971] Esc [/][/] [#9f95b8]{t('keybar.back')}[/]",
                id="keybar-left",
            ),
            Static(f"[#f5b971]◇[/] {t('embedding.awaiting')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.query_one("#embedding-model-input", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id not in ("embedding-model-input", "vector-dimensions-input"):
            return
        self._update_state()

    def _update_state(self) -> None:
        model_val = self.query_one("#embedding-model-input", Input).value
        dims_val = self.query_one("#vector-dimensions-input", Input).value
        both_filled = bool(model_val.strip()) and bool(dims_val.strip())

        btn = self.query_one("#confirm-model-settings", Button)
        btn.disabled = not both_filled

        preview = self.query_one("#path-preview", Static)
        error = self.query_one("#error-text", Static)
        if not both_filled:
            preview.update(t("embedding.fill_both"))
            preview.set_class(False, "preview-ok")
            preview.set_class(False, "preview-miss")
            error.update("")
            return

        ok, message = validate_embedding_settings(model_val, dims_val)
        preview.update(message)
        preview.set_class(ok, "preview-ok")
        preview.set_class(not ok, "preview-miss")
        if ok:
            error.update("")

    def action_go_back(self) -> None:
        self.app.pop_screen()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self.app.pop_screen()
            return

        if event.button.id != "confirm-model-settings":
            return

        self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "embedding-model-input":
            self.query_one("#vector-dimensions-input", Input).focus()
        elif event.input.id == "vector-dimensions-input":
            btn = self.query_one("#confirm-model-settings", Button)
            if not btn.disabled:
                self._submit()

    def _submit(self) -> None:
        model_val = self.query_one("#embedding-model-input", Input).value
        dims_val = self.query_one("#vector-dimensions-input", Input).value
        error = self.query_one("#error-text", Static)
        try:
            set_embedding_settings(model_val, dims_val)
        except ValueError as exc:
            error.update(str(exc))
            return

        error.update("")
        for screen in self.app.screen_stack:
            if hasattr(screen, "_open_settings_on_resume"):
                screen._open_settings_on_resume = True
        self.app._go_home()
