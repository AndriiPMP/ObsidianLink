from __future__ import annotations

import asyncio

from textual.widgets import Button, Input

from tui.app import ObsidianAuto
from tui.screens.fix_paths_screen import FixPathsScreen
from tui.screens.option_screen import OptionScreen


def test_fix_paths_screen_opens_validates_and_passes_input(tmp_path, monkeypatch):
    monkeypatch.setenv("BASE_DIR", str(tmp_path))
    monkeypatch.setenv("STORE_FILES", str(tmp_path))
    monkeypatch.setenv("VECTOR_DB_PATH", str(tmp_path / "vectors.db"))
    monkeypatch.setenv("EMBEDDING_MODEL", "test-model")
    monkeypatch.setenv("VECTOR_DIMENSIONS", "2048")
    monkeypatch.setenv("APP_LANG", "ru")

    async def run():
        app = ObsidianAuto()
        async with app.run_test() as pilot:
            await pilot.pause()
            # Open "Исправление путей" (index 1, between create-links and settings)
            await pilot.press("down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, FixPathsScreen)

            inp = app.screen.query_one("#fix-paths-input", Input)
            confirm_btn = app.screen.query_one("#confirm-fix-paths", Button)
            assert confirm_btn.disabled is True

            # Whitespace keeps Confirm disabled
            inp.value = "   "
            await pilot.pause()
            assert confirm_btn.disabled is True

            # Entering text enables Confirm; default stub is a safe no-op
            inp.value = f'"{tmp_path}"'
            await pilot.pause()
            assert confirm_btn.disabled is False
            await pilot.click("#confirm-fix-paths")
            await pilot.pause()
            assert isinstance(app.screen, FixPathsScreen)

            # Back returns to OptionScreen
            await pilot.click("#back")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)

            # Verify custom handler receives normalized entered path
            received: list[str] = []
            app.push_screen(FixPathsScreen(on_confirm=received.append))
            await pilot.pause()
            app.screen.query_one("#fix-paths-input", Input).value = f'  "{tmp_path}"  '
            await pilot.pause()
            await pilot.click("#confirm-fix-paths")
            await pilot.pause()
            assert received == [str(tmp_path)]

            # Escape returns to OptionScreen
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)

    asyncio.run(run())
