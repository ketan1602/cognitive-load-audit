from __future__ import annotations

import ast
import re
from pathlib import Path

_BLANK_RE = re.compile(r"^\s*$")
_COMMENT_RE = re.compile(r"^\s*#")


def _is_docstring(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _count_docstring_lines(source: str) -> int:
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return 0
    count = 0
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Module)):
            body = node.body
            if body and _is_docstring(body[0]):
                docstring_node = body[0]
                start = docstring_node.lineno
                end = docstring_node.end_lineno or start
                count += end - start + 1
    return count


class DocBurdenCounter:
    """Counts documentation lines (comments + docstrings) in Python source files."""

    def __init__(self, extensions: tuple[str, ...] = (".py",)) -> None:
        self._extensions = extensions

    def count_file(self, path: Path) -> dict[str, int]:
        source = path.read_text(encoding="utf-8")
        lines = source.splitlines()
        comment_lines = sum(1 for ln in lines if _COMMENT_RE.match(ln))
        docstring_lines = _count_docstring_lines(source)
        blank_lines = sum(1 for ln in lines if _BLANK_RE.match(ln))
        total_lines = len(lines)
        return {
            "total_lines": total_lines,
            "comment_lines": comment_lines,
            "docstring_lines": docstring_lines,
            "blank_lines": blank_lines,
            "doc_burden_lines": comment_lines + docstring_lines,
            "code_lines": total_lines - comment_lines - docstring_lines - blank_lines,
        }

    def count_directory(self, directory: str | Path) -> dict[str, int]:
        root = Path(directory)
        totals: dict[str, int] = {
            "total_lines": 0,
            "comment_lines": 0,
            "docstring_lines": 0,
            "blank_lines": 0,
            "doc_burden_lines": 0,
            "code_lines": 0,
        }
        for path in root.rglob("*"):
            if path.suffix in self._extensions and path.is_file():
                counts = self.count_file(path)
                for key in totals:
                    totals[key] += counts.get(key, 0)
        return totals
