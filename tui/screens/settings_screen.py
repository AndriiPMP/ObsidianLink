from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Label, ListItem, ListView

from locales import get_language, get_language_name
from script.check_embedding_model import is_embedding_model_running
from script.check_store_files import get_store_files, validate_store_files
from script.reload_store_files import reload_store_files
from tui.screens.approve_screen import ConfirmScreen
from tui.screens.base_dir_screen import BaseDirScreen
from tui.screens.embedding_model_screen import EmbeddingModelScreen
from tui.screens.language_screen import LanguageScreen
from tui.screens.progress_screen import ProgressScreen
from tui.screens.store_files_screen import StoreFilesScreen
from tui.screens.warnings.embedding_warning import EmbeddingWarningScreen


class SettingsView(Vertical):
    """Selection list displayed inside the Vault Map card when Settings is active."""

    def compose(self) -> ComposeResult:
        yield ListView(
            ListItem(
                Label("..."),
                id="settings-back",
            ),
            ListItem(
                Label("◆ Root directory\n[#e9d5ff]  select vault base folder[/]"),
                id="set-base-dir",
            ),
            ListItem(
                Label("◆ Новый путь для связей\n[#e9d5ff]  rebuild store from STORE_FILES[/]"),
                id="set-store-files",
            ),
            ListItem(
                Label("◆ Перезагрузить пути для связей\n[#e9d5ff]  refresh current STORE_FILES[/]"),
                id="reload-store-files",
            ),
            ListItem(
                Label("◆ Выбор модели для связей\n[#e9d5ff]  set embedding model & dimensions[/]"),
                id="set-embedding-model",
            ),
            ListItem(
                Label(self._language_item_markup(), id="set-language-label"),
                id="set-language",
            ),
            id="settings-list",
        )

    @staticmethod
    def _language_item_markup() -> str:
        code = get_language()
        name = get_language_name(code)
        return f"◆ Выбор языка\n[#e9d5ff]  {name} ({code})[/]"

    def refresh_labels(self) -> None:
        self.query_one("#set-language-label", Label).update(self._language_item_markup())

    def focus_first(self) -> None:
        settings_list = self.query_one("#settings-list", ListView)
        settings_list.index = 0
        settings_list.focus()

    def handle_selection(self, item_id: str | None) -> None:
        if item_id == "set-base-dir":
            self.app.push_screen(BaseDirScreen())
        elif item_id == "set-store-files":
            self.app.push_screen(StoreFilesScreen())
        elif item_id == "set-embedding-model":
            self.app.push_screen(EmbeddingModelScreen())
        elif item_id == "set-language":
            self.app.push_screen(LanguageScreen())
        elif item_id == "reload-store-files":
            current_store = get_store_files()
            _ok, summary = validate_store_files(current_store)
            self.app.push_screen(
                ConfirmScreen(
                    current_store or "(не задан)",
                    title="◇ Перезагрузить пути для связей",
                    question="Пересоздать SQLite БД по текущему STORE_FILES?",
                    summary=summary,
                ),
                self._on_confirm_reload,
            )

    def _on_confirm_reload(self, confirmed: bool) -> None:
        if not confirmed:
            return

        model_ok, reason = is_embedding_model_running()
        if not model_ok:
            self.app.push_screen(EmbeddingWarningScreen(reason=reason))
            return

        current_store = get_store_files()
        self.app.push_screen(
            ProgressScreen(
                reload_store_files,
                title="◆ Reload Store",
                mode="index",
                target_path=current_store,
                finish_button_label="Вернуться к настройкам",
                return_to_settings=True,
            )
        )
