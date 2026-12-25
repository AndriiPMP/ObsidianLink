from textual import work
from textual.app import ComposeResult
from textual.screen import Screen
from textual.widgets import Button, ProgressBar, Static


class ProgressScreen(Screen):
    def __init__(self, target):
        super().__init__()
        self.target = target

    def compose(self) -> ComposeResult:
        yield Static("Подготовка файлов…", id="files-left", markup=False)
        yield ProgressBar(show_eta=False, id="files-bar")

    def on_mount(self) -> None:
        self.run_job()

    @work(thread=True)
    def run_job(self) -> None:
        try:
            self.target(on_progress=self.report_progress)
        except Exception as error:
            self.app.call_from_thread(self.finish, f"Ошибка: {error}")
        else:
            self.app.call_from_thread(self.finish, "Обработка завершена.")

    def report_progress(self, done: int, total: int) -> None:
        self.app.call_from_thread(self.update_progress, done, total)

    def update_progress(self, done: int, total: int) -> None:
        self.query_one("#files-left", Static).update(f"Осталось задач: {total - done}")
        self.query_one("#files-bar", ProgressBar).update(
            total=total or 1, progress=done if total else 1
        )

    def finish(self, message: str) -> None:
        self.query_one("#files-left", Static).update(message)
        self.mount(Button("Вернуться в меню", id="to-option"))

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "to-option":
            self.app.pop_screen()
            self.app.pop_screen()
