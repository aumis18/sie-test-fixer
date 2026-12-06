"""Copy the sample project, apply a seeded bug, and keep edits off the original."""

from __future__ import annotations

import shutil
import tempfile
from pathlib import Path


def make_sandbox(sample_dir: Path) -> Path:
    dest = Path(tempfile.mkdtemp(prefix="sie-fixer-"))
    shutil.copytree(
        sample_dir,
        dest,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache", "*.pyc"),
    )
    if dest.resolve() == sample_dir.resolve():
        raise RuntimeError("sandbox resolved to the original sample tree")
    return dest


def apply_unique_edit(root: Path, rel: str, old: str, new: str) -> str | None:
    """Replace ``old`` once. Return an error string instead of raising."""
    path = (root / rel).resolve()
    if not _inside(root, path):
        return "path escapes the sandbox"
    if not path.is_file():
        return f"missing file {rel}"
    text = path.read_text(encoding="utf-8")
    count = text.count(old)
    if count == 1:
        path.write_text(text.replace(old, new, 1), encoding="utf-8")
        return None
    if count > 1:
        return f"{rel} contains {count} copies of the snippet, wanted 1"
    replaced, flexible = _replace_whitespace_equivalent(text, old, new)
    if flexible == 1 and replaced is not None:
        path.write_text(replaced, encoding="utf-8")
        return None
    return f"{rel} contains {flexible} copies of the snippet, wanted 1"


def _replace_whitespace_equivalent(text: str, old: str, new: str) -> tuple[str | None, int]:
    """Match ``old`` when only whitespace differs. Still require one hit."""
    needle = "".join(ch for ch in old if not ch.isspace())
    if not needle:
        return None, 0
    haystack: list[str] = []
    index_of: list[int] = []
    for index, char in enumerate(text):
        if char.isspace():
            continue
        haystack.append(char)
        index_of.append(index)
    compact = "".join(haystack)
    hits: list[int] = []
    start = 0
    while True:
        at = compact.find(needle, start)
        if at < 0:
            break
        hits.append(at)
        start = at + 1
    if len(hits) != 1:
        return None, len(hits)
    at = hits[0]
    file_start = index_of[at]
    file_end = index_of[at + len(needle) - 1] + 1
    return text[:file_start] + new + text[file_end:], 1


def snapshot_sources(root: Path) -> dict[str, str]:
    files: dict[str, str] = {}
    src = root / "src"
    if not src.is_dir():
        return files
    for path in sorted(src.rglob("*.py")):
        rel = path.relative_to(root).as_posix()
        files[rel] = path.read_text(encoding="utf-8")
    return files


def unified_diff(before: dict[str, str], root: Path) -> str:
    import difflib

    after = snapshot_sources(root)
    chunks: list[str] = []
    for rel in sorted(set(before) | set(after)):
        old = before.get(rel, "").splitlines(keepends=True)
        new = after.get(rel, "").splitlines(keepends=True)
        if old == new:
            continue
        chunks.extend(
            difflib.unified_diff(old, new, fromfile=f"a/{rel}", tofile=f"b/{rel}")
        )
    return "".join(chunks)


def _inside(root: Path, path: Path) -> bool:
    try:
        path.relative_to(root.resolve())
    except ValueError:
        return False
    return True
