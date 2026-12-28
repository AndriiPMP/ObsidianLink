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


_GRAPH_NODES: tuple[tuple[float, float, str, str], ...] = (
    (0.50, 0.48, "◉", "bold #f5b971"),
    (0.32, 0.30, "●", "#a78bfa"),
    (0.69, 0.28, "●", "#5eead4"),
    (0.31, 0.72, "●", "#5eead4"),
    (0.68, 0.74, "●", "#a78bfa"),
    (0.50, 0.16, "○", "#c4b5fd"),
    (0.51, 0.85, "○", "#c4b5fd"),
    (0.15, 0.48, "○", "#c4b5fd"),
    (0.86, 0.49, "○", "#c4b5fd"),
    (0.17, 0.19, "○", "#a78bfa"),
    (0.83, 0.16, "○", "#a78bfa"),
    (0.13, 0.82, "○", "#a78bfa"),
    (0.88, 0.82, "○", "#5eead4"),
    (0.04, 0.12, "·", "#7e7498"),
    (0.04, 0.36, "·", "#7e7498"),
    (0.03, 0.66, "·", "#7e7498"),
    (0.24, 0.94, "·", "#7e7498"),
    (0.36, 0.06, "·", "#7e7498"),
    (0.64, 0.05, "·", "#7e7498"),
    (0.96, 0.08, "·", "#7e7498"),
    (0.97, 0.35, "·", "#7e7498"),
    (0.96, 0.66, "·", "#7e7498"),
    (0.76, 0.94, "·", "#7e7498"),
    (0.41, 0.56, "·", "#9f95b8"),
    (0.60, 0.42, "·", "#9f95b8"),
    (0.45, 0.95, "·", "#7e7498"),
)

_GRAPH_EDGES: tuple[tuple[int, int], ...] = (
    (0, 1), (0, 2), (0, 3), (0, 4), (0, 5), (0, 23), (0, 24),
    (1, 5), (1, 7), (1, 9),
    (2, 5), (2, 8), (2, 10),
    (3, 6), (3, 7), (3, 11), (3, 23),
    (4, 6), (4, 8), (4, 12), (4, 24),
    (9, 13), (9, 14), (7, 14), (7, 15), (11, 15),
    (11, 16), (3, 16), (6, 25),
    (5, 17), (9, 17),
    (5, 18), (10, 18),
    (10, 19), (10, 20), (8, 20),
    (8, 21), (12, 21), (12, 22), (4, 22),
)

_BRAILLE_DOTS = (
    (0x01, 0x08),
    (0x02, 0x10),
    (0x04, 0x20),
    (0x40, 0x80),
)


def build_graph_art(
    samples: list[str] | None = None,
    target_set: bool = False,
    *,
    width: int = 41,
    height: int = 12,
) -> str:
    """Return a static Obsidian-style Braille graph dynamically scaled to width x height."""
    w = max(16, width)
    h = max(6, height)
    pw, ph = w * 2, h * 4
    bits = [[0] * w for _ in range(h)]

    def plot(px: int, py: int) -> None:
        if 0 <= px < pw and 0 <= py < ph:
            bits[py // 4][px // 2] |= _BRAILLE_DOTS[py % 4][px % 2]

    def draw_line(x0: int, y0: int, x1: int, y1: int) -> None:
        steps = max(abs(x1 - x0), abs(y1 - y0))
        if steps == 0:
            plot(x0, y0)
            return
        for s in range(steps + 1):
            plot(round(x0 + (x1 - x0) * s / steps), round(y0 + (y1 - y0) * s / steps))

    pad_x = 1 if w >= 20 else 0
    span_x = max(1, w - 1 - 2 * pad_x)
    span_y = max(1, h - 1)
    pts = [(round(pad_x + x * span_x), round(y * span_y)) for x, y, _, _ in _GRAPH_NODES]

    for a, b in _GRAPH_EDGES:
        ax, ay = pts[a]
        bx, by = pts[b]
        draw_line(ax * 2 + 1, ay * 4 + 2, bx * 2 + 1, by * 4 + 2)

    node_map = {
        (cx, cy): (glyph, color)
        for (cx, cy), (_, _, glyph, color) in zip(pts, _GRAPH_NODES)
    }

    rows: list[str] = []
    for y in range(h):
        parts: list[str] = []
        edge_buf: list[str] = []

        def flush_edge() -> None:
            if edge_buf:
                parts.append(f"[#4c436b]{''.join(edge_buf)}[/]")
                edge_buf.clear()

        for x in range(w):
            node = node_map.get((x, y))
            if node is not None:
                flush_edge()
                glyph, color = node
                parts.append(f"[{color}]{glyph}[/]")
            elif bits[y][x]:
                edge_buf.append(chr(0x2800 + bits[y][x]))
            else:
                flush_edge()
                parts.append(" ")
        flush_edge()
        rows.append("".join(parts))

    return "\n".join(rows)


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
