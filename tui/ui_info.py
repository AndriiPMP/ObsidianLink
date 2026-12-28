"""Safe local metadata helpers for the ObsidianLinks TUI."""

from __future__ import annotations

import os
from pathlib import Path

import configuration
from locales import t
from script.others.ai_integr import client as ai_client
from script.storage.vector_store import count_documents
from script.task_queue import STATE_DIR

_MAX_SCAN_FILES = 5000
_MAX_LIVE_DIRS = 80


def short_path(raw: str | None, max_len: int = 34) -> str:
    if not raw:
        return t("option.not_set")
    text = str(raw).strip()
    if not text:
        return t("option.not_set")
    if len(text) <= max_len:
        return text
    name = Path(text).name or text
    if len(name) + 4 >= max_len:
        return "…" + name[-(max_len - 1) :]
    keep = max_len - len(name) - 4
    return f"{text[:keep]}…\\{name}"


def short_model(name: str | None = None) -> str:
    value = name if name is not None else configuration.EMBEDDING_MODEL
    return value.removeprefix("text-embedding-")


def _scan_notes(directory: str | None, max_dirs: int | None = None) -> tuple[str, list[str]]:
    if not directory:
        return "0", []
    path = Path(directory)
    if path.is_file():
        return ("1", [path.stem]) if path.suffix.lower() == ".md" else ("0", [])
    if not path.is_dir():
        return "0", []

    count = 0
    dirs_seen = 0
    samples: list[str] = []
    truncated = False
    try:
        for _root, _dirs, files in os.walk(path):
            dirs_seen += 1
            if max_dirs is not None and dirs_seen > max_dirs:
                truncated = True
                break
            for name in files:
                if name.lower().endswith(".md"):
                    count += 1
                    if len(samples) < 4:
                        samples.append(Path(name).stem)
                    if count >= _MAX_SCAN_FILES:
                        return f"{_MAX_SCAN_FILES}+", samples
    except OSError:
        return "?", samples
    return (f"{count}+" if truncated else str(count)), samples


def preview_target_path(raw: str) -> tuple[bool, str]:
    text = raw.strip()
    if not text:
        return False, t("adress.hint")
    path = Path(text)
    if len(text) < 3 or not path.exists():
        return False, t("adress.preview_not_found")
    if path.is_file():
        if path.suffix.lower() == ".md":
            return True, t("adress.preview_single", name=path.name)
        return True, t("adress.preview_file", name=path.name)
    count, _ = _scan_notes(text, max_dirs=_MAX_LIVE_DIRS)
    return True, t("adress.preview_ready", count=count)


def _count_checkpoints() -> int:
    if not STATE_DIR.is_dir():
        return 0
    try:
        return sum(1 for p in STATE_DIR.glob("*.json") if p.is_file())
    except OSError:
        return 0


def _count_backups(base_dir: str | None) -> int:
    if not base_dir:
        return 0
    backups = Path(base_dir) / "backups"
    if not backups.is_dir():
        return 0
    try:
        return sum(1 for p in backups.iterdir() if p.is_dir())
    except OSError:
        return 0


def _trim_node(label: str, limit: int = 12) -> str:
    clean = label.strip().replace("[", "").replace("]", "")
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1] + "…"


def build_graph_art(samples: list[str], target_set: bool) -> str:
    defaults = [
        t("option.graph_node_index"),
        t("option.graph_node_notes"),
        t("option.graph_node_links"),
        t("option.graph_node_vault"),
    ]
    if not samples:
        nodes = [_trim_node(n, 11) for n in defaults]
        hint = f"[#7e7498]{t('option.graph_no_notes')}[/]"
    else:
        padded = [samples[i] if i < len(samples) else defaults[i] for i in range(4)]
        nodes = [_trim_node(n, 11) for n in padded]
        status_text = t("option.graph_target_ready") if target_set else t("option.graph_vault_preview")
        hint = (
            f"[#5eead4]◇ {t('option.graph_semantic')}[/]  [#4c436b]•[/]  "
            f"[#9f95b8]{status_text}[/]"
        )

    a, b, c, d = nodes
    lines = [
        f"  [#a78bfa]◆[/] [#ede9fe]{a:<11}[/]  [#4c436b]─────[/]  [#f5b971]◇[/] [#ede9fe]{b}[/]",
        "     [#4c436b]╲              ╱[/]",
        "      [#a78bfa]╲[/]  [#5eead4]cos ≥ 0.775[/]  [#f5b971]╱[/]",
        f"       [#f5b971]◆[/] [#ede9fe]{t('option.graph_vector_hub')}[/]",
        "      [#4c436b]╱              ╲[/]",
        f"  [#5eead4]◇[/] [#ede9fe]{c:<11}[/]  [#4c436b]─────[/]  [#a78bfa]◆[/] [#ede9fe]{d}[/]",
        "",
        f"  {hint}",
    ]
    return "\n".join(lines)


def _get_vector_dimensions() -> int:
    raw = os.getenv("VECTOR_DIMENSIONS", "").strip()
    if raw:
        try:
            value = int(raw)
            if value > 0:
                return value
        except ValueError:
            pass
    return int(configuration.VECTOR_DIMENSIONS)


def get_dashboard_info() -> dict[str, str | int | list[str]]:
    base_dir = os.getenv("BASE_DIR", "").strip()
    target_dir = os.getenv("TARGET_DIR", "").strip()
    model = os.getenv("EMBEDDING_MODEL", "").strip() or configuration.EMBEDDING_MODEL
    dimensions = _get_vector_dimensions()
    db_path = os.getenv("VECTOR_DB_PATH", "").strip() or str(configuration.VECTOR_DB_PATH)
    endpoint = str(ai_client.base_url).rstrip("/").replace("http://", "").replace("https://", "")
    vault_name = Path(base_dir).name if base_dir else t("option.unset")
    scan_dir = target_dir if (target_dir and Path(target_dir).exists()) else base_dir
    notes_count, samples = _scan_notes(scan_dir, max_dirs=_MAX_LIVE_DIRS)
    return {
        "model": model,
        "model_short": short_model(model),
        "endpoint": endpoint,
        "dimensions": dimensions,
        "engine": "SQLite + NumPy",
        "db_name": Path(db_path).name,
        "db_path": db_path,
        "indexed_count": count_documents(db_path),
        "base_dir": base_dir,
        "target_dir": target_dir,
        "vault_name": vault_name or t("option.unset"),
        "notes_count": notes_count,
        "samples": samples,
        "checkpoints": _count_checkpoints(),
        "backups": _count_backups(base_dir),
        "similarity": f"≥ {configuration.SIMILARITY_THRESHOLD}",
        "links_limit": str(configuration.LINKS_LIMIT),
    }
