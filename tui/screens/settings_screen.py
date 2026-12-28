from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Label, ListItem, ListView

from locales import get_language, get_language_name, t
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
                Label(t("settings.back"), id="settings-back-label"),
                id="settings-back",
            ),
            ListItem(
                Label(self._base_dir_markup(), id="set-base-dir-label"),
                id="set-base-dir",
            ),
            ListItem(
                Label(self._store_files_markup(), id="set-store-files-label"),
                id="set-store-files",
            ),
            ListItem(
                Label(self._reload_store_markup(), id="reload-store-files-label"),
                id="reload-store-files",
            ),
            ListItem(
                Label(self._embedding_model_markup(), id="set-embedding-model-label"),
                id="set-embedding-model",
            ),
            ListItem(
                Label(self._language_item_markup(), id="set-language-label"),
                id="set-language",
            ),
            id="settings-list",
        )

    @staticmethod
    def _base_dir_markup() -> str:
        return f"◆ {t('settings.base_dir')}\n[#e9d5ff]  {t('settings.base_dir_desc')}[/]"

    @staticmethod
    def _store_files_markup() -> str:
        return f"◆ {t('settings.store_files')}\n[#e9d5ff]  {t('settings.store_files_desc')}[/]"

    @staticmethod
    def _reload_store_markup() -> str:
        return f"◆ {t('settings.reload_store')}\n[#e9d5ff]  {t('settings.reload_store_desc')}[/]"

    @staticmethod
    def _embedding_model_markup() -> str:
        return f"◆ {t('settings.embedding_model')}\n[#e9d5ff]  {t('settings.embedding_model_desc')}[/]"

    @staticmethod
    def _language_item_markup() -> str:
        code = get_language()
        name = get_language_name(code)
        return f"◆ {t('settings.language')}\n[#e9d5ff]  {name} ({code})[/]"

    def refresh_labels(self) -> None:
        self.query_one("#settings-back-label", Label).update(t("settings.back"))
        self.query_one("#set-base-dir-label", Label).update(self._base_dir_markup())
        self.query_one("#set-store-files-label", Label).update(self._store_files_markup())
        self.query_one("#reload-store-files-label", Label).update(self._reload_store_markup())
        self.query_one("#set-embedding-model-label", Label).update(self._embedding_model_markup())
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
                    current_store or t("settings.not_set"),
                    title=f"◇ {t('settings.reload_confirm_title')}",
                    question=t("settings.reload_confirm_question"),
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
                title=f"◆ {t('progress.reload_title')}",
                mode="index",
                target_path=current_store,
                finish_button_label=t("btn.to_settings"),
                return_to_settings=True,
            )
        )
