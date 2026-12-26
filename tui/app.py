from textual.app import App

from script.check_store_files import is_store_files_configured
from tui.screens.adress_screen import AdressScreen
from tui.screens.option_screen import OptionScreen
from tui.screens.warnings.store_files_warning import StoreFilesWarningScreen


class ObsidianAuto(App):
    CSS_PATH = "app_style.tcss"
    TITLE = "ObsidianLinks"
    SUB_TITLE = "Semantic Vault Linker"

    SCREENS = {
        "option": OptionScreen,
        "adress": AdressScreen,
    }

    def on_mount(self) -> None:
        self.push_screen("option")
        if not is_store_files_configured():
            self.push_screen(StoreFilesWarningScreen())

    def _go_home(self) -> None:
        while len(self.screen_stack) > 1 and not isinstance(self.screen, OptionScreen):
            self.pop_screen()


if __name__ == "__main__":
    import sys

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")

    ObsidianAuto().run()
