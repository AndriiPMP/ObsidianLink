import time

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, ProgressBar, Static

from tui.ui_info import get_dashboard_info, short_path


class ProgressScreen(Screen):
    def __init__(
        self,
        target,
        *,
        title: str = "◆ Link Forge",
        mode: str = "link",
        target_path: str | None = None,
        finish_button_label: str = "Вернуться в меню",
        return_to_settings: bool = False,
    ):
        super().__init__()
        self.target = target
        self._title = title
        self._mode = mode
        self._target_path = target_path
        self._finish_button_label = finish_button_label
        self._return_to_settings = return_to_settings
        self._started_at = time.monotonic()
        self._done = 0
        self._total = 0

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        yield Horizontal(
            Static(
                "[bold #a78bfa]◆[/] [bold #ede9fe]OBSIDIAN[/][bold #f5b971]LINKS[/]  "
                "[#7e7498]semantic vault linker[/]",
                id="brand-left",
            ),
            Static(
                f"[#9f95b8]store[/] [#ede9fe]{info['db_name']}[/]  "
                f"[#352e4a]│[/]  "
                f"[#5eead4]{info['dimensions']}d[/]",
                id="brand-badges",
            ),
            id="brand-bar",
        )

        kpi_tasks = Vertical(
            Static("TASKS", classes="kpi-label"),
            Static("0 / 0", id="run-tasks-val", classes="kpi-value"),
            classes="kpi-tile",
        )
        kpi_phase = Vertical(
            Static("PHASE", classes="kpi-label"),
            Static("PREP", id="run-phase-val", classes="kpi-value"),
            classes="kpi-tile kpi-mid",
        )
        kpi_time = Vertical(
            Static("ELAPSED", classes="kpi-label"),
            Static("0.0s", id="run-elapsed-val", classes="kpi-value"),
            classes="kpi-tile",
        )

        is_index_only = self._mode == "index"
        display_target = self._target_path if self._target_path is not None else str(info["target_dir"])
        breadcrumb = (
            "[#5eead4]✓ 1. Store Path[/]  [#352e4a]──────[/]  [bold #a78bfa]● 2. Rebuild Store[/]"
            if is_index_only
            else "[#5eead4]✓ 1. Target Path[/]  [#352e4a]──────[/]  [bold #a78bfa]● 2. Index & Link[/]"
        )
        phase_strip = (
            "[bold #a78bfa]● 1. Indexing[/]  [#352e4a]──►[/]  [#6b6185]○ Done[/]"
            if is_index_only
            else "[bold #a78bfa]● 1. Indexing[/]  [#352e4a]──►[/]  [#6b6185]○ 2. Linking[/]  [#352e4a]──►[/]  [#6b6185]○ Done[/]"
        )
        target_suffix = "SQLite + NumPy" if is_index_only else "resumable .queue/"

        panel = Vertical(
            Static(breadcrumb, classes="breadcrumb"),
            Static(phase_strip, id="phase-strip", classes="phase-strip"),
            Static("Подготовка файлов…", id="files-left", markup=False),
            ProgressBar(show_eta=False, id="files-bar"),
            Horizontal(kpi_tasks, kpi_phase, kpi_time, id="run-kpis"),
            Static(
                f"target: {short_path(display_target, 44)}  •  {target_suffix}",
                id="run-target-line",
                markup=False,
            ),
            id="main-panel",
            classes="compact-panel",
        )
        panel.border_title = self._title
        panel.border_subtitle = "running"

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                "[on #282040][#f5b971] Enter [/][/] [#9f95b8]Return to menu (when done)[/]",
                id="keybar-left",
            ),
            Static("[#a78bfa]◇[/] processing", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.run_job()

    @work(thread=True)
    def run_job(self) -> None:
        try:
            self.target(on_progress=self.report_progress)
        except Exception as error:
            self.app.call_from_thread(self.finish, f"Ошибка: {error}", True)
        else:
            self.app.call_from_thread(self.finish, "Обработка завершена.", False)

    def report_progress(self, done: int, total: int) -> None:
        self.app.call_from_thread(self.update_progress, done, total)

    def update_progress(self, done: int, total: int) -> None:
        self._done = done
        self._total = total
        elapsed = time.monotonic() - self._started_at
        self.query_one("#files-left", Static).update(f"Осталось задач: {total - done}")
        self.query_one("#files-bar", ProgressBar).update(
            total=total or 1, progress=done if total else 1
        )
        self.query_one("#run-tasks-val", Static).update(f"{done} / {total}")
        self.query_one("#run-elapsed-val", Static).update(f"{elapsed:.1f}s")

        if self._mode == "index":
            self.query_one("#run-phase-val", Static).update("[#a78bfa]INDEX[/]")
            self.query_one("#phase-strip", Static).update(
                "[bold #a78bfa]● 1. Indexing[/]  [#352e4a]──►[/]  [#6b6185]○ Done[/]"
            )
        elif total and done >= total / 2:
            self.query_one("#run-phase-val", Static).update("[#f5b971]LINK[/]")
            self.query_one("#phase-strip", Static).update(
                "[#5eead4]✓ 1. Indexing[/]  [#352e4a]──►[/]  [bold #f5b971]● 2. Linking[/]  [#352e4a]──►[/]  [#6b6185]○ Done[/]"
            )
        else:
            self.query_one("#run-phase-val", Static).update("[#a78bfa]INDEX[/]")
            self.query_one("#phase-strip", Static).update(
                "[bold #a78bfa]● 1. Indexing[/]  [#352e4a]──►[/]  [#6b6185]○ 2. Linking[/]  [#352e4a]──►[/]  [#6b6185]○ Done[/]"
            )

    def finish(self, message: str, is_error: bool = False) -> None:
        elapsed = time.monotonic() - self._started_at
        status = self.query_one("#files-left", Static)
        status.update(message)
        status.add_class("status-error" if is_error else "status-done")
        panel = self.query_one("#main-panel", Vertical)
        panel.border_subtitle = "failed" if is_error else "complete"
        self.query_one("#run-elapsed-val", Static).update(f"{elapsed:.1f}s")

        if is_error:
            self.query_one("#run-phase-val", Static).update("[#fb7185]FAIL[/]")
            interrupted_text = (
                "[#fb7185]✕ Interrupted during store rebuild[/]"
                if self._mode == "index"
                else "[#fb7185]✕ Interrupted — progress saved in .queue/[/]"
            )
            self.query_one("#phase-strip", Static).update(interrupted_text)
            self.query_one("#keybar-right", Static).update("[#fb7185]◇[/] failed")
        else:
            self.query_one("#run-phase-val", Static).update("[#5eead4]DONE[/]")
            done_strip = (
                "[#5eead4]✓ 1. Indexing[/]  [#352e4a]──►[/]  [bold #5eead4]✓ Done[/]"
                if self._mode == "index"
                else "[#5eead4]✓ 1. Indexing[/]  [#352e4a]──►[/]  [#5eead4]✓ 2. Linking[/]  [#352e4a]──►[/]  [bold #5eead4]✓ Done[/]"
            )
            self.query_one("#phase-strip", Static).update(done_strip)
            self.query_one("#keybar-right", Static).update("[#5eead4]◇[/] complete")

        button = Button(self._finish_button_label, id="to-option")
        panel.mount(Horizontal(button, classes="button-row"))
        button.focus()

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "to-option":
            if self._return_to_settings:
                for screen in self.app.screen_stack:
                    if hasattr(screen, "_open_settings_on_resume"):
                        screen._open_settings_on_resume = True
            self.app._go_home()
