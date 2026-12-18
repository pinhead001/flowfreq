"""Every public module-level and class-level name in flowfreq has a docstring."""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent.parent / "flowfreq"


def _is_accessor_variant(node: ast.AST) -> bool:
    """True for ``@name.setter`` / ``@name.deleter`` functions."""
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    for dec in node.decorator_list:
        if isinstance(dec, ast.Attribute) and dec.attr in ("setter", "deleter"):
            return True
    return False


def _is_overload_stub(node: ast.AST) -> bool:
    """True for ``@overload`` stubs; the implementation carries the docstring."""
    if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    for dec in node.decorator_list:
        name = dec.attr if isinstance(dec, ast.Attribute) else getattr(dec, "id", None)
        if name == "overload":
            return True
    return False


def _undocumented(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    module = path.relative_to(PACKAGE.parent).with_suffix("").as_posix()
    found: list[str] = []
    defs = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)

    def visit(body: list[ast.stmt], prefix: str) -> None:
        for node in body:
            if not isinstance(node, defs) or node.name.startswith("_"):
                continue
            if _is_accessor_variant(node) or _is_overload_stub(node):
                continue
            if ast.get_docstring(node) is None:
                found.append(f"{module}:{prefix}{node.name}")
            if isinstance(node, ast.ClassDef):
                visit(node.body, f"{prefix}{node.name}.")

    visit(tree.body, "")
    return found


def test_every_public_name_has_a_docstring() -> None:
    offenders: list[str] = []
    for path in sorted(PACKAGE.rglob("*.py")):
        offenders.extend(_undocumented(path))
    assert not offenders, f"{len(offenders)} public names lack a docstring:\n" + "\n".join(
        offenders
    )
