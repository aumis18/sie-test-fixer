"""Split a Python tree into function chunks the retriever can rank."""

from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path

MAX_CHARS = 1600


@dataclass(frozen=True)
class Chunk:
    id: str
    path: str
    qualname: str
    text: str
    start_line: int


def exact_function_sources(src_root: Path, chunk_ids: set[str]) -> str:
    """Return the full source of the named functions, with no truncation."""
    if not chunk_ids or not src_root.is_dir():
        return ""
    blocks: list[str] = []
    for path in sorted(src_root.rglob("*.py")):
        rel = path.relative_to(src_root.parent).as_posix()
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for chunk in _functions(rel, source, tree, limit=None):
            if chunk.id in chunk_ids:
                blocks.append(chunk.text)
    return "\n\n".join(blocks)


def chunk_tree(src_root: Path) -> list[Chunk]:
    """Chunk every function under ``src_root``. ``src_root`` is the ``src`` directory."""
    chunks: list[Chunk] = []
    if not src_root.is_dir():
        return chunks
    for path in sorted(src_root.rglob("*.py")):
        rel = path.relative_to(src_root.parent).as_posix()
        source = path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        chunks.extend(_functions(rel, source, tree, limit=MAX_CHARS))
    return chunks


def _functions(rel: str, source: str, tree: ast.AST, *, limit: int | None) -> list[Chunk]:
    found: list[Chunk] = []

    class Visitor(ast.NodeVisitor):
        def __init__(self) -> None:
            self.stack: list[str] = []

        def visit_ClassDef(self, node: ast.ClassDef) -> None:
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

        def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
            self._add(node)

        def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
            self._add(node)

        def _add(self, node: ast.AST) -> None:
            assert isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
            qual = ".".join([*self.stack, node.name])
            segment = ast.get_source_segment(source, node) or ""
            header = f"file: {rel}\nfunction: {qual}\n"
            text = header + segment
            if limit is not None:
                text = text[:limit]
            found.append(
                Chunk(
                    id=f"{rel}::{qual}",
                    path=rel,
                    qualname=qual,
                    text=text,
                    start_line=getattr(node, "lineno", 1),
                )
            )
            self.stack.append(node.name)
            self.generic_visit(node)
            self.stack.pop()

    Visitor().visit(tree)
    return found
