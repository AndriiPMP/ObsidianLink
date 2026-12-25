import shutil
from pathlib import Path

from script.others.ai_integr import generate_text


def move_file_by_model(task):
    prompt = task["task"]
    folders = "\n".join(task["folders"])
    sort_text = task["sort"]
    full_prompt = f"{prompt}\n\nFOLDERS:\n{folders}\n\nSORT:\n{sort_text}"
    model_path = generate_text(full_prompt).strip()

    source = Path(task["path"])
    if model_path != task["fallback"] and model_path not in task["folders"]:
        raise ValueError(f"Модель выбрала неизвестную папку: {model_path}")

    target_dir = Path(model_path)
    target_dir.mkdir(parents=True, exist_ok=True)

    target = target_dir / source.name
    if source.resolve() == target.resolve():
        return
    if target.exists():
        raise FileExistsError(target)
    shutil.move(str(source), str(target))
