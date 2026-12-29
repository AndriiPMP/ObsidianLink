"""Repair broken Obsidian wikilinks inside a target folder using BASE_DIR as the vault index."""

from __future__ import annotations

import os
import re
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from locales import t
from script.others.set_base_dir import get_base_dir, normalize_dir_path

_IGNORED_DIRS = frozenset({".obsidian", ".trash", ".git"})
_LINK_RE = re.compile(r"\[\[([^\[\]]+)\]\]")


def _inline_code_spans(line: str) -> list[tuple[int, int]]:
    """Return [start, end) ranges of single/multi-backtick inline code spans."""
    spans: list[tuple[int, int]] = []
    i = 0
    n = len(line)
    while i < n:
        if line[i] != "`":
            i += 1
            continue
        j = i
        while j < n and line[j] == "`":
            j += 1
        tick = line[i:j]
        end = line.find(tick, j)
        if end == -1:
            i = j
            continue
        after = end + len(tick)
        if after < n and line[after] == "`":
            i = j
            continue
        spans.append((i, after))
        i = after
    return spans


def _in_spans(pos: int, spans: list[tuple[int, int]]) -> bool:
    return any(s <= pos < e for s, e in spans)


def _parse_link(inner: str) -> tuple[str, str, str]:
    if "|" in inner:
        target_part, alias = inner.split("|", 1)
        alias_suffix = "|" + alias
    else:
        target_part, alias_suffix = inner, ""
    if "#" in target_part:
        path_part, anchor = target_part.split("#", 1)
        anchor_suffix = "#" + anchor
    else:
        path_part, anchor_suffix = target_part, ""
    return path_part.strip(), anchor_suffix, alias_suffix


def _build_vault_index(
    vault: Path,
) -> tuple[set[str], dict[str, str], dict[str, list[str]], dict[str, list[str]], set[str], set[str]]:
    all_md_rel: set[str] = set()
    all_md_rel_lower: dict[str, str] = {}
    by_stem: dict[str, list[str]] = defaultdict(list)
    by_stem_lower: dict[str, list[str]] = defaultdict(list)
    other_rel_lower: set[str] = set()
    other_name_lower: set[str] = set()

    for root, dirs, files in os.walk(vault):
        dirs[:] = [d for d in dirs if d not in _IGNORED_DIRS]
        root_path = Path(root)
        for fn in files:
            full = root_path / fn
            rel_full = full.relative_to(vault).as_posix()
            if fn.lower().endswith(".md"):
                rel = rel_full[:-3]
                all_md_rel.add(rel)
                all_md_rel_lower[rel.lower()] = rel
                stem = full.stem
                by_stem[stem].append(rel)
                by_stem_lower[stem.lower()].append(rel)
            else:
                other_rel_lower.add(rel_full.lower())
                other_name_lower.add(fn.lower())

    return all_md_rel, all_md_rel_lower, by_stem, by_stem_lower, other_rel_lower, other_name_lower


def _disambiguate(norm_p: str, cands: list[str]) -> str | None:
    """Choose the unique candidate sharing the longest trailing folder path with norm_p."""
    p_parts = [x.lower() for x in norm_p.split("/") if x and x not in (".", "..")]
    if len(p_parts) <= 1:
        return None
    best: str | None = None
    best_score = 0.0
    tie = False
    for cand in cands:
        c_parts = [x.lower() for x in cand.split("/")]
        score = 0.0
        for pp, cp in zip(reversed(p_parts[:-1]), reversed(c_parts[:-1])):
            if pp == cp or pp.rstrip(" +") == cp.rstrip(" +"):
                score += 1.0
            else:
                break
        if score == 0.0 and p_parts[-2] in c_parts[:-1]:
            score = 0.5
        if score > best_score:
            best_score = score
            best = cand
            tie = False
        elif score == best_score and score > 0.0:
            tie = True
    return best if (best_score > 0.0 and not tie) else None


def _collect_target_notes(target: Path) -> list[Path]:
    if target.is_file():
        return [target] if target.suffix.lower() == ".md" else []
    notes: list[Path] = []
    for root, dirs, files in os.walk(target):
        dirs[:] = [d for d in dirs if d not in _IGNORED_DIRS]
        root_path = Path(root)
        for fn in files:
            if fn.lower().endswith(".md"):
                notes.append(root_path / fn)
    return notes


def fix_paths(
    target_dir: str | os.PathLike[str],
    *,
    on_progress: Callable[[int, int], None] | None = None,
    base_dir: str | os.PathLike[str] | None = None,
) -> dict[str, int]:
    """Repair broken wikilinks in target_dir using all notes under BASE_DIR as the index.

    - Leaves already-valid links, same-note #anchors, attachments, and code blocks untouched.
    - Leaves ambiguous ties and links with no matching note anywhere in BASE_DIR untouched.
    - Preserves UTF-8 BOM (if present), exact line endings, #headings, and |aliases.
    """
    raw_base = normalize_dir_path(str(base_dir)) if base_dir is not None else get_base_dir()
    if not raw_base:
        raise ValueError(t("fix_paths.base_dir_missing"))
    vault = Path(raw_base).expanduser().resolve()
    if not vault.is_dir():
        raise ValueError(t("fix_paths.base_dir_missing"))

    raw_target = normalize_dir_path(str(target_dir))
    if not raw_target:
        raise ValueError(t("fix_paths.invalid_path"))
    target = Path(raw_target).expanduser().resolve()
    if not target.exists():
        raise ValueError(t("fix_paths.invalid_path"))

    (
        all_md_rel,
        all_md_rel_lower,
        by_stem,
        by_stem_lower,
        other_rel_lower,
        other_name_lower,
    ) = _build_vault_index(vault)

    def resolves_as_is(path_part: str, src_file: Path) -> bool:
        if not path_part:
            return True
        p = path_part.replace("\\", "/")
        p_low = p.lower()
        if p_low in other_rel_lower or (("/" not in p) and p_low in other_name_lower):
            return True
        p_no_ext = p[:-3] if p_low.endswith(".md") else p
        if "/" in p_no_ext:
            if p_no_ext in all_md_rel or p_no_ext.lower() in all_md_rel_lower:
                return True
            if p_no_ext.startswith("./") or p_no_ext.startswith("../"):
                resolved = os.path.normpath((src_file.parent / p_no_ext).as_posix()).replace("\\", "/")
                try:
                    rel = Path(resolved).relative_to(vault).as_posix()
                    if rel in all_md_rel or rel.lower() in all_md_rel_lower:
                        return True
                except ValueError:
                    pass
            return False
        return p_no_ext in by_stem or p_no_ext.lower() in by_stem_lower

    notes = _collect_target_notes(target)
    total = len(notes)
    if on_progress is not None:
        on_progress(0, total)

    report_step = 1 if total <= 250 else max(1, total // 100)
    stats = {
        "files_scanned": 0,
        "files_changed": 0,
        "links_fixed": 0,
        "links_fixed_unique": 0,
        "links_fixed_disambig": 0,
        "remaining_ambig": 0,
        "remaining_missing": 0,
    }

    for idx, fp in enumerate(notes, start=1):
        stats["files_scanned"] += 1
        raw_bytes = fp.read_bytes()
        has_bom = raw_bytes.startswith(b"\xef\xbb\xbf")
        try:
            text = raw_bytes[3:].decode("utf-8") if has_bom else raw_bytes.decode("utf-8")
        except UnicodeDecodeError:
            if on_progress is not None and (idx % report_step == 0 or idx == total):
                on_progress(idx, total)
            continue

        lines = text.splitlines(keepends=True)
        in_fence = False
        changed = False
        new_lines: list[str] = []

        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith(("```", "~~~")):
                in_fence = not in_fence
                new_lines.append(line)
                continue
            if in_fence or "[[" not in line:
                new_lines.append(line)
                continue

            spans = _inline_code_spans(line) if "`" in line else []

            def replace_match(m: re.Match[str], *, _fp: Path = fp, _spans: list[tuple[int, int]] = spans) -> str:
                nonlocal changed
                if _spans and _in_spans(m.start(), _spans):
                    return m.group(0)

                inner = m.group(1)
                path_part, anchor_suffix, alias_suffix = _parse_link(inner)
                if not path_part or resolves_as_is(path_part, _fp):
                    return m.group(0)

                norm_p = path_part.replace("\\", "/")
                if norm_p.lower().endswith(".md"):
                    norm_p = norm_p[:-3]
                stem = norm_p.split("/")[-1]
                cands = by_stem.get(stem) or by_stem_lower.get(stem.lower()) or []

                if len(cands) == 1:
                    new_target = cands[0]
                    match_kind = "unique"
                elif len(cands) > 1:
                    new_target = _disambiguate(norm_p, cands)
                    if new_target is None:
                        stats["remaining_ambig"] += 1
                        return m.group(0)
                    match_kind = "disambig"
                else:
                    stats["remaining_missing"] += 1
                    return m.group(0)

                new_link = f"[[{new_target}{anchor_suffix}{alias_suffix}]]"
                if new_link != m.group(0):
                    changed = True
                    stats["links_fixed"] += 1
                    if match_kind == "unique":
                        stats["links_fixed_unique"] += 1
                    else:
                        stats["links_fixed_disambig"] += 1
                return new_link

            new_lines.append(_LINK_RE.sub(replace_match, line))

        if changed:
            out_bytes = "".join(new_lines).encode("utf-8")
            if has_bom:
                out_bytes = b"\xef\xbb\xbf" + out_bytes
            fp.write_bytes(out_bytes)
            stats["files_changed"] += 1

        if on_progress is not None and (idx % report_step == 0 or idx == total):
            on_progress(idx, total)

    return stats
