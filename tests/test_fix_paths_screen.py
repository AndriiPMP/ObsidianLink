from __future__ import annotations

import asyncio

import pytest
from textual.widgets import Button, Input, ProgressBar, Static

from script.assembled.assembled_fix_paths import fix_paths
from tui.app import ObsidianAuto
from tui.screens.fix_paths_screen import FixPathsScreen
from tui.screens.option_screen import OptionScreen
from tui.screens.progress_screen import ProgressScreen


def test_fix_paths_repairs_unique_and_disambiguated_links_safely(tmp_path):
    vault = tmp_path / "vault"
    target = vault / "IT" / "Docs"
    target.mkdir(parents=True)

    # Moved unique target note
    unique_note = vault / "IT" / "Backend" / "Search" / "Elastic.md"
    unique_note.parent.mkdir(parents=True)
    unique_note.write_text("elastic", encoding="utf-8")

    # Duplicate-stem notes for disambiguation
    oop_note = vault / "IT" / "Arch" / "OOP" / "Инкапсуляция.md"
    cpp_note = vault / "IT" / "Core" / "C++" / "Инкапсуляция.md"
    oop_note.parent.mkdir(parents=True)
    cpp_note.parent.mkdir(parents=True)
    oop_note.write_text("oop", encoding="utf-8")
    cpp_note.write_text("cpp", encoding="utf-8")

    # Ambiguous tie notes (same stem, no distinguishing parent in link)
    g1 = vault / "IT" / "Tools" / "A" / "Git.md"
    g2 = vault / "IT" / "Tools" / "B" / "Git.md"
    g1.parent.mkdir(parents=True)
    g2.parent.mkdir(parents=True)
    g1.write_text("g1", encoding="utf-8")
    g2.write_text("g2", encoding="utf-8")

    # Attachment
    img = vault / "assets" / "pic.png"
    img.parent.mkdir(parents=True)
    img.write_bytes(b"png")

    note = target / "main.md"
    original = (
        "Unique: [[IT/OldElastic/Elastic#Intro|Еластик]]\r\n"
        "Disambig: [[IT/C++/Инкапсуляция]]\r\n"
        "Tie: [[IT/Git/Git]]\r\n"
        "Missing: [[IT/Gone/MissingNote]]\r\n"
        "Valid anchor: [[#LocalHeading]]\r\n"
        "Valid attach: [[pic.png]]\r\n"
        "Inline code: `[[IT/OldElastic/Elastic]]`\r\n"
        "```bash\r\n"
        "[[IT/OldElastic/Elastic]]\r\n"
        "```\r\n"
    )
    note.write_bytes(b"\xef\xbb\xbf" + original.encode("utf-8"))

    progress: list[tuple[int, int]] = []
    stats = fix_paths(target, on_progress=lambda d, t: progress.append((d, t)), base_dir=vault)

    assert stats["files_scanned"] == 1
    assert stats["files_changed"] == 1
    assert stats["links_fixed"] == 2
    assert stats["links_fixed_unique"] == 1
    assert stats["links_fixed_disambig"] == 1
    assert stats["remaining_ambig"] == 1
    assert stats["remaining_missing"] == 1
    assert progress[0] == (0, 1)
    assert progress[-1] == (1, 1)

    raw_after = note.read_bytes()
    assert raw_after.startswith(b"\xef\xbb\xbf")  # BOM preserved
    text_after = raw_after[3:].decode("utf-8")
    assert "\r\n" in text_after  # CRLF preserved
    assert "[[IT/Backend/Search/Elastic#Intro|Еластик]]" in text_after
    assert "[[IT/Core/C++/Инкапсуляция]]" in text_after
    assert "[[IT/Git/Git]]" in text_after
    assert "[[IT/Gone/MissingNote]]" in text_after
    assert "[[#LocalHeading]]" in text_after
    assert "[[pic.png]]" in text_after
    assert "`[[IT/OldElastic/Elastic]]`" in text_after
    assert "```bash\r\n[[IT/OldElastic/Elastic]]\r\n```" in text_after


def test_fix_paths_validation_errors(tmp_path):
    with pytest.raises(ValueError):
        fix_paths(tmp_path, base_dir=tmp_path / "missing_vault")
    with pytest.raises(ValueError):
        fix_paths(tmp_path / "missing_target", base_dir=tmp_path)


def test_fix_paths_screen_opens_validates_and_runs_repair(tmp_path, monkeypatch):
    vault = tmp_path / "vault"
    target = vault / "IT"
    moved = vault / "IT" / "New" / "NoteA.md"
    target.mkdir(parents=True)
    moved.parent.mkdir(parents=True)
    moved.write_text("target", encoding="utf-8")
    src_note = target / "index.md"
    src_note.write_text("See [[IT/Old/NoteA]]", encoding="utf-8")

    monkeypatch.setenv("BASE_DIR", str(vault))
    monkeypatch.setenv("STORE_FILES", str(vault))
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

            # Non-existent path shows error and stays on screen
            inp.value = str(vault / "no_such_dir")
            await pilot.pause()
            assert confirm_btn.disabled is False
            await pilot.click("#confirm-fix-paths")
            await pilot.pause(0.25)
            assert isinstance(app.screen, FixPathsScreen)
            assert str(app.screen.query_one("#error-text", Static).content)

            # Valid folder runs fix_paths on ProgressScreen and updates the file
            inp.value = f'"{target}"'
            await pilot.pause()
            await pilot.click("#confirm-fix-paths")
            await pilot.pause()
            assert isinstance(app.screen, ProgressScreen)
            await app.workers.wait_for_complete()
            await pilot.pause()

            assert app.screen.query_one(ProgressBar).percentage == 1
            assert src_note.read_text(encoding="utf-8") == "See [[IT/New/NoteA]]"
            await pilot.click("#to-option")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)

            # Back and Escape return to OptionScreen cleanly
            await pilot.press("down", "enter")
            await pilot.pause()
            assert isinstance(app.screen, FixPathsScreen)
            await pilot.press("escape")
            await pilot.pause()
            assert isinstance(app.screen, OptionScreen)

    asyncio.run(run())
