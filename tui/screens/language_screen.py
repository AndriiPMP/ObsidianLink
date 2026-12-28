from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, Label, ListItem, ListView, Static

from locales import available_languages, get_language, get_language_name, set_language, t
from tui.ui_info import get_dashboard_info


class LanguageScreen(Screen):
    """Settings screen displaying all available languages with the current one highlighted."""

    BINDINGS = [("escape", "go_back", "Back")]

    def __init__(self) -> None:
        super().__init__()
        self._lang_codes: list[str] = []

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        current_lang = get_language()
        current_name = get_language_name(current_lang)
        languages = available_languages()
        self._lang_codes = list(languages.keys())

        items = []
        for code, name in languages.items():
            is_current = code == current_lang
            if is_current:
                text = (
                    f"[bold #5eead4]●[/] [bold #ede9fe]{name}[/]  "
                    f"[#5eead4]({code} • {t('language.current_badge')})[/]"
                )
            else:
                text = f"[#6b6185]○[/] [#ede9fe]{name}[/]  [#7e7498]({code})[/]"
            items.append(ListItem(Label(text), id=f"lang-{code}"))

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
                f"[#9f95b8]{t('language.current')}[/] [bold #5eead4]{current_name}[/] [#7e7498]({current_lang})[/]",
                id="current-language-line",
                classes="breadcrumb",
            ),
            ListView(*items, id="language-list"),
            Horizontal(
                Button(t("btn.back"), id="back"),
                classes="button-row",
            ),
            id="main-panel",
            classes="compact-panel",
        )
        panel.border_title = f"◇ {t('language.title')}"
        panel.border_subtitle = t("language.subtitle")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] ↑/↓ [/][/] [#9f95b8]{t('language.key_select')}[/]   "
                f"[on #282040][#f5b971] Enter [/][/] [#9f95b8]{t('language.key_apply')}[/]   "
                f"[on #282040][#f5b971] Esc [/][/] [#9f95b8]{t('keybar.back')}[/]",
                id="keybar-left",
            ),
            Static(f"[#f5b971]◇[/] {t('language.status')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        lang_list = self.query_one("#language-list", ListView)
        current_lang = get_language()
        if current_lang in self._lang_codes:
            lang_list.index = self._lang_codes.index(current_lang)
        lang_list.focus()

    def _return_to_settings(self) -> None:
        for screen in self.app.screen_stack:
            if hasattr(screen, "_open_settings_on_resume"):
                screen._open_settings_on_resume = True
        self.app.pop_screen()

    def action_go_back(self) -> None:
        self._return_to_settings()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "back":
            self._return_to_settings()

    def on_list_view_selected(self, event: ListView.Selected) -> None:
        if event.list_view.id != "language-list" or not event.item.id:
            return
        code = event.item.id.removeprefix("lang-")
        set_language(code)
        self._return_to_settings()
