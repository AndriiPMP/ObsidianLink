from textual.app import ComposeResult
from textual.containers import Vertical
from textual.widgets import Label, ListItem, ListView

from tui.screens.base_dir_screen import BaseDirScreen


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
            id="settings-list",
        )

    def focus_first(self) -> None:
        settings_list = self.query_one("#settings-list", ListView)
        settings_list.index = 0
        settings_list.focus()

    def handle_selection(self, item_id: str | None) -> None:
        if item_id == "set-base-dir":
            self.app.push_screen(BaseDirScreen())
