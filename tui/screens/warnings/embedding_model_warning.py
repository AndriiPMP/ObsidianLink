import os

from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Input, Label, Static

from script.others.set_embedding_model import (
    _clean_env_value,
    set_embedding_settings,
    validate_embedding_settings,
)
from tui.ui_info import get_dashboard_info


def _initial_embedding_values() -> tuple[str, str, str]:
    raw_model = _clean_env_value(os.getenv("EMBEDDING_MODEL", ""))
    raw_dims = _clean_env_value(os.getenv("VECTOR_DIMENSIONS", ""))
    dims_ok = raw_dims.isdigit() and int(raw_dims) > 0

    model_value = raw_model
    dims_value = str(int(raw_dims)) if dims_ok else ""

    if not model_value and not dims_value:
        banner = "Не указаны модель для связей и количество векторов"
    elif not model_value:
        banner = "Не указана модель для связей (EMBEDDING_MODEL)"
    else:
        banner = "Не указано или некорректно количество векторов (VECTOR_DIMENSIONS)"

    return model_value, dims_value, banner


class EmbeddingModelWarningScreen(Screen[bool]):
    """Startup warning shown when EMBEDDING_MODEL or VECTOR_DIMENSIONS is missing/invalid."""

    def __init__(self) -> None:
        super().__init__()
        self._init_model, self._init_dims, self._banner_text = _initial_embedding_values()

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

        both_filled = bool(self._init_model.strip()) and bool(self._init_dims.strip())
        panel = Vertical(
            Static(
                f"[bold #ff3b5c]⚠[/]  [bold #fecdd3]{self._banner_text}[/]",
                id="warning-banner",
            ),
            Label("Название модели (EMBEDDING_MODEL)", classes="prompt-label"),
            Input(
                value=self._init_model,
                placeholder="Например: text-embedding-qwen3-embedding-4b",
                id="embedding-model-input",
            ),
            Label("Вектора модели (VECTOR_DIMENSIONS)", classes="prompt-label prompt-label-spaced"),
            Input(
                value=self._init_dims,
                placeholder="Например: 2048",
                id="vector-dimensions-input",
            ),
            Static("Заполните оба поля, чтобы продолжить", id="path-preview", markup=False),
            Static("", id="error-text", markup=False),
            Horizontal(
                Button(
                    "Подтвердить",
                    id="confirm-embedding-model",
                    classes="warning-confirm",
                    disabled=not both_filled,
                ),
                classes="button-row",
            ),
            id="main-panel",
            classes="warning-panel",
        )
        panel.border_title = "⚠ Предупреждение"
        panel.border_subtitle = "модель не задана"

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Tab [/][/] [#9f95b8]Focus[/]   "
                "[on #282040][#f5b971] Enter [/][/] [#9f95b8]Подтвердить[/]",
                id="keybar-left",
            ),
            Static("[#ff3b5c]⚠[/] требуется настройка", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        if self._init_model and not self._init_dims:
            self.query_one("#vector-dimensions-input", Input).focus()
        else:
            self.query_one("#embedding-model-input", Input).focus()

    def on_input_changed(self, event: Input.Changed) -> None:
        if event.input.id not in ("embedding-model-input", "vector-dimensions-input"):
            return
        self._update_state()

    def _update_state(self) -> None:
        model_val = self.query_one("#embedding-model-input", Input).value
        dims_val = self.query_one("#vector-dimensions-input", Input).value
        both_filled = bool(model_val.strip()) and bool(dims_val.strip())

        confirm_btn = self.query_one("#confirm-embedding-model", Button)
        confirm_btn.disabled = not both_filled

        preview = self.query_one("#path-preview", Static)
        error = self.query_one("#error-text", Static)
        if not both_filled:
            preview.update("Заполните оба поля, чтобы продолжить")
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

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id != "confirm-embedding-model":
            return
        self._submit()

    def on_input_submitted(self, event: Input.Submitted) -> None:
        if event.input.id == "embedding-model-input":
            dims_input = self.query_one("#vector-dimensions-input", Input)
            if not dims_input.value.strip():
                dims_input.focus()
            else:
                btn = self.query_one("#confirm-embedding-model", Button)
                if not btn.disabled:
                    self._submit()
        elif event.input.id == "vector-dimensions-input":
            btn = self.query_one("#confirm-embedding-model", Button)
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
        self.dismiss(True)
