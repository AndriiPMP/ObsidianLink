import time

from textual import work
from textual.app import ComposeResult
from textual.containers import Horizontal, Vertical
from textual.screen import Screen
from textual.widgets import Button, ProgressBar, Static

from locales import t
from tui.ui_info import get_dashboard_info, short_path


class ProgressScreen(Screen):
    def __init__(
        self,
        target,
        *,
        title: str | None = None,
        mode: str = "link",
        target_path: str | None = None,
        finish_button_label: str | None = None,
        return_to_settings: bool = False,
    ):
        super().__init__()
        self.target = target
        self._title = title if title is not None else f"◆ {t('progress.link_title')}"
        self._mode = mode
        self._target_path = target_path
        self._finish_button_label = (
            finish_button_label if finish_button_label is not None else t("btn.to_menu")
        )
        self._return_to_settings = return_to_settings
        self._started_at = time.monotonic()
        self._done = 0
        self._total = 0

    def compose(self) -> ComposeResult:
        info = get_dashboard_info()
        yield Horizontal(
            Static(
                "[bold #a78bfa]◆[/] [bold #ede9fe]OBSIDIAN[/][bold #f5b971]LINKS[/]  "
                f"[#7e7498]{t('app.subtitle')}[/]",
                id="brand-left",
            ),
            Static(
                f"[#9f95b8]{t('brand.store')}[/] [#ede9fe]{info['db_name']}[/]  "
                f"[#352e4a]│[/]  "
                f"[#5eead4]{info['dimensions']}d[/]",
                id="brand-badges",
            ),
            id="brand-bar",
        )

        kpi_tasks = Vertical(
            Static(t("kpi.tasks"), classes="kpi-label"),
            Static("0 / 0", id="run-tasks-val", classes="kpi-value"),
            classes="kpi-tile",
        )
        kpi_phase = Vertical(
            Static(t("kpi.phase"), classes="kpi-label"),
            Static(t("progress.phase_prep"), id="run-phase-val", classes="kpi-value"),
            classes="kpi-tile kpi-mid",
        )
        kpi_time = Vertical(
            Static(t("kpi.elapsed"), classes="kpi-label"),
            Static("0.0s", id="run-elapsed-val", classes="kpi-value"),
            classes="kpi-tile",
        )

        is_index_only = self._mode == "index"
        is_fix_paths = self._mode == "fix"
        display_target = self._target_path if self._target_path is not None else str(info["target_dir"])
        if is_fix_paths:
            breadcrumb = f"[#5eead4]✓ {t('fix_paths.step1')}[/]  [#352e4a]──────[/]  [bold #a78bfa]● {t('fix_paths.step2')}[/]"
            phase_strip = f"[bold #a78bfa]● {t('fix_paths.strip_fixing')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            target_suffix = "BASE_DIR"
        elif is_index_only:
            breadcrumb = f"[#5eead4]✓ {t('store_files.step1')}[/]  [#352e4a]──────[/]  [bold #a78bfa]● {t('store_files.step2')}[/]"
            phase_strip = f"[bold #a78bfa]● {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            target_suffix = "SQLite + NumPy"
        else:
            breadcrumb = f"[#5eead4]✓ {t('adress.step1')}[/]  [#352e4a]──────[/]  [bold #a78bfa]● {t('adress.step2')}[/]"
            phase_strip = f"[bold #a78bfa]● {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_linking')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            target_suffix = t("progress.suffix_queue")

        panel = Vertical(
            Static(breadcrumb, classes="breadcrumb"),
            Static(phase_strip, id="phase-strip", classes="phase-strip"),
            Static(t("progress.preparing"), id="files-left", markup=False),
            ProgressBar(show_eta=False, id="files-bar"),
            Horizontal(kpi_tasks, kpi_phase, kpi_time, id="run-kpis"),
            Static(
                t("progress.target_line", target=short_path(display_target, 44), suffix=target_suffix),
                id="run-target-line",
                markup=False,
            ),
            id="main-panel",
            classes="compact-panel",
        )
        panel.border_title = self._title
        panel.border_subtitle = t("progress.running")

        yield Vertical(panel, id="action-shell")
        yield Horizontal(
            Static(
                f"[on #282040][#f5b971] Enter [/][/] [#9f95b8]{t('keybar.return_when_done')}[/]",
                id="keybar-left",
            ),
            Static(f"[#a78bfa]◇[/] {t('progress.processing')}", id="keybar-right"),
            id="keybar",
        )

    def on_mount(self) -> None:
        self.run_job()

    @work(thread=True)
    def run_job(self) -> None:
        try:
            self.target(on_progress=self.report_progress)
        except Exception as error:
            self.app.call_from_thread(self.finish, t("progress.error", error=error), True)
        else:
            self.app.call_from_thread(self.finish, t("progress.done"), False)

    def report_progress(self, done: int, total: int) -> None:
        self.app.call_from_thread(self.update_progress, done, total)

    def update_progress(self, done: int, total: int) -> None:
        self._done = done
        self._total = total
        elapsed = time.monotonic() - self._started_at
        self.query_one("#files-left", Static).update(
            t("progress.remaining", count=total - done)
        )
        self.query_one("#files-bar", ProgressBar).update(
            total=total or 1, progress=done if total else 1
        )
        self.query_one("#run-tasks-val", Static).update(f"{done} / {total}")
        self.query_one("#run-elapsed-val", Static).update(f"{elapsed:.1f}s")

        if self._mode == "fix":
            self.query_one("#run-phase-val", Static).update(
                f"[#a78bfa]{t('fix_paths.phase_fix')}[/]"
            )
            self.query_one("#phase-strip", Static).update(
                f"[bold #a78bfa]● {t('fix_paths.strip_fixing')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            )
        elif self._mode == "index":
            self.query_one("#run-phase-val", Static).update(
                f"[#a78bfa]{t('progress.phase_index')}[/]"
            )
            self.query_one("#phase-strip", Static).update(
                f"[bold #a78bfa]● {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            )
        elif total and done >= total / 2:
            self.query_one("#run-phase-val", Static).update(
                f"[#f5b971]{t('progress.phase_link')}[/]"
            )
            self.query_one("#phase-strip", Static).update(
                f"[#5eead4]✓ {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [bold #f5b971]● {t('progress.strip_linking')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            )
        else:
            self.query_one("#run-phase-val", Static).update(
                f"[#a78bfa]{t('progress.phase_index')}[/]"
            )
            self.query_one("#phase-strip", Static).update(
                f"[bold #a78bfa]● {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_linking')}[/]  [#352e4a]──►[/]  [#6b6185]○ {t('progress.strip_done')}[/]"
            )

    def finish(self, message: str, is_error: bool = False) -> None:
        elapsed = time.monotonic() - self._started_at
        status = self.query_one("#files-left", Static)
        status.update(message)
        status.add_class("status-error" if is_error else "status-done")
        panel = self.query_one("#main-panel", Vertical)
        panel.border_subtitle = t("progress.failed") if is_error else t("progress.complete")
        self.query_one("#run-elapsed-val", Static).update(f"{elapsed:.1f}s")

        if is_error:
            self.query_one("#run-phase-val", Static).update(
                f"[#fb7185]{t('progress.phase_fail')}[/]"
            )
            if self._mode == "fix":
                interrupted_text = f"[#fb7185]✕ {t('fix_paths.interrupted')}[/]"
            elif self._mode == "index":
                interrupted_text = f"[#fb7185]✕ {t('progress.interrupted_index')}[/]"
            else:
                interrupted_text = f"[#fb7185]✕ {t('progress.interrupted_link')}[/]"
            self.query_one("#phase-strip", Static).update(interrupted_text)
            self.query_one("#keybar-right", Static).update(
                f"[#fb7185]◇[/] {t('progress.failed')}"
            )
        else:
            self.query_one("#run-phase-val", Static).update(
                f"[#5eead4]{t('progress.phase_done')}[/]"
            )
            if self._mode == "fix":
                done_strip = f"[#5eead4]✓ {t('fix_paths.strip_fixing')}[/]  [#352e4a]──►[/]  [bold #5eead4]✓ {t('progress.strip_done')}[/]"
            elif self._mode == "index":
                done_strip = f"[#5eead4]✓ {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [bold #5eead4]✓ {t('progress.strip_done')}[/]"
            else:
                done_strip = f"[#5eead4]✓ {t('progress.strip_indexing')}[/]  [#352e4a]──►[/]  [#5eead4]✓ {t('progress.strip_linking')}[/]  [#352e4a]──►[/]  [bold #5eead4]✓ {t('progress.strip_done')}[/]"
            self.query_one("#phase-strip", Static).update(done_strip)
            self.query_one("#keybar-right", Static).update(
                f"[#5eead4]◇[/] {t('progress.complete')}"
            )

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
