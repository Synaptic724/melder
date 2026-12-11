"""
Unit: Melder's own source keeps three typing rules (0.2.8323, GitHub #357).

The project's typing rules spell a union with `Optional` and `Union`, never with PEP 604's `A | B`, and ban
`type: ignore` and `from __future__ import annotations`. These tests read src/melder with `ast` and `tokenize` -
nothing is imported and no third-party tool runs - and fail on any annotation that holds a `|` union (a quoted
annotation included), any `type: ignore` comment and any `from __future__ import annotations`.

Each detector is first shown to flag a crafted violation and to pass clean code, so a broken detector cannot pass
the tree vacuously. The generated manifests and payloads under `_build_assets` are written by the asset builders
and are not checked here. GitHub #325 extends this module to the project's other mechanical rules.
"""
import ast
import io
import re
import tokenize
from pathlib import Path
from typing import List, Tuple

import pytest


class SourceTypingRules:
    """
    The three detectors, each a pure function of one module's source text.

    Contract:
        - Each detector returns the violations it finds as `(line, text)` pairs in source order, and an empty list
          for a module that keeps the rule. They never import, execute or modify the module.
        - `union_annotations` checks every annotation of a parameter, a return and an annotated assignment; a
          quoted annotation is parsed and checked the same way. A `|` anywhere else (bitwise or set
          arithmetic, a default value) is not an annotation and is not reported.
        - `type_ignore_comments` reads comments only, so prose that names the rule in a docstring is not reported.
        - `future_annotations_imports` reports `from __future__ import annotations` and no other future import.
    """

    # A comment that silences the type checker, with or without an error code in brackets after it.
    TYPE_IGNORE = re.compile(r"#\s*type:\s*ignore\b")

    @staticmethod
    def union_annotations(source: str) -> List[Tuple[int, str]]:
        """
        Report every annotation that spells a union with `|`.

        Args:
            source: The module's source text.

        Returns:
            List[Tuple[int, str]]: `(line, annotation text)` for each offending annotation.
        """
        violations: List[Tuple[int, str]] = []
        for annotation in SourceTypingRules._annotations(ast.parse(source)):
            if SourceTypingRules._holds_union(annotation):
                violations.append((annotation.lineno, ast.unparse(annotation)))
        return violations

    @staticmethod
    def type_ignore_comments(source: str) -> List[Tuple[int, str]]:
        """
        Report every comment that silences the type checker.

        Args:
            source: The module's source text.

        Returns:
            List[Tuple[int, str]]: `(line, comment)` for each `type: ignore` comment.
        """
        tokens = tokenize.generate_tokens(io.StringIO(source).readline)
        return [(token.start[0], token.string) for token in tokens
                if token.type == tokenize.COMMENT and SourceTypingRules.TYPE_IGNORE.search(token.string)]

    @staticmethod
    def future_annotations_imports(source: str) -> List[Tuple[int, str]]:
        """
        Report every `from __future__ import annotations`.

        Args:
            source: The module's source text.

        Returns:
            List[Tuple[int, str]]: `(line, statement)` for each such import.
        """
        return [(node.lineno, ast.unparse(node)) for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.ImportFrom) and node.module == "__future__"
                and any(alias.name == "annotations" for alias in node.names)]

    @staticmethod
    def _annotations(tree: ast.AST) -> List[ast.expr]:
        """
        Collect the annotations of every parameter, return and annotated assignment in a module.

        Args:
            tree: The parsed module.

        Returns:
            List[ast.expr]: The annotation expressions, in walk order.
        """
        found: List[ast.expr] = []
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                arguments = node.args
                for argument in arguments.posonlyargs + arguments.args + arguments.kwonlyargs:
                    if argument.annotation is not None:
                        found.append(argument.annotation)
                for argument in (arguments.vararg, arguments.kwarg):
                    if argument is not None and argument.annotation is not None:
                        found.append(argument.annotation)
                if node.returns is not None:
                    found.append(node.returns)
            elif isinstance(node, ast.AnnAssign):
                found.append(node.annotation)
        return found

    @staticmethod
    def _holds_union(annotation: ast.expr) -> bool:
        """
        Whether an annotation, or the expression a quoted annotation spells, contains a `|` union.

        A quoted annotation that does not parse but contains `|` counts as a union: it cannot be shown clean.

        Args:
            annotation: One annotation expression.

        Returns:
            bool: True when a `|` union is anywhere inside it.
        """
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str):
            if "|" not in annotation.value:
                return False
            try:
                annotation = ast.parse(annotation.value, mode="eval").body
            except SyntaxError:
                return True
        return any(isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr) for node in ast.walk(annotation))


@pytest.fixture(scope="module")
def melder_sources() -> List[Tuple[str, str]]:
    """
    Every hand-written module of src/melder, as `(repo-relative path, source text)`.

    The generated manifests and payloads under `_build_assets` are left out: the asset builders write them.

    Returns:
        List[Tuple[str, str]]: The modules in path order.
    """
    repo_root = Path(__file__).resolve().parents[3]
    modules: List[Tuple[str, str]] = []
    for path in sorted((repo_root / "src" / "melder").rglob("*.py")):
        parts = path.parts
        if "_build_assets" in parts and ("manifest" in parts or "payloads" in parts):
            continue
        modules.append((path.relative_to(repo_root).as_posix(), path.read_text(encoding="utf-8")))
    assert len(modules) > 500, "src/melder was not found where the test expects it"
    return modules


def _report(found: List[Tuple[str, int, str]]) -> str:
    """
    Format violations for an assertion message, at most twenty of them.

    Args:
        found: `(path, line, text)` per violation.

    Returns:
        str: One `path:line: text` line per violation shown, with a count of the rest.
    """
    shown = [f"{path}:{line}: {text}" for path, line, text in found[:20]]
    rest = len(found) - len(shown)
    return "\n".join(shown + ([f"... and {rest} more"] if rest else []))


def test_the_union_detector_flags_every_spelling_of_a_pep604_union() -> None:
    """A parameter, a return, a nested member, an annotated assignment and a quoted annotation are all reported."""
    source = (
        "from typing import Dict\n"
        "def build(logger: int | None, size: Dict[str, int | None]) -> str | bytes:\n"
        "    cached: 'Spell | None' = None\n"
        "    return ''\n"
        "class Holder:\n"
        "    slot: list[int] | None = None\n"
    )
    # ast.walk is breadth-first: the function's own annotations, then its body's, then the class body's.
    assert SourceTypingRules.union_annotations(source) == [
        (2, "int | None"), (2, "Dict[str, int | None]"), (2, "str | bytes"), (3, "'Spell | None'"),
        (6, "list[int] | None"),
    ]


def test_the_union_detector_passes_optional_union_and_bitwise_code() -> None:
    """`Optional`/`Union`, a quoted `Optional` and `|` outside an annotation are not violations."""
    source = (
        "from typing import Optional, Union\n"
        "def build(logger: Optional[int], size: Union[int, str] = 1 | 2) -> 'Optional[str]':\n"
        "    flags: int = 4 | 8\n"
        "    merged = {1} | {2}\n"
        "    return None\n"
    )
    assert SourceTypingRules.union_annotations(source) == []


def test_the_type_ignore_detector_reads_comments_not_prose() -> None:
    """A `type: ignore` comment is reported with its line; a docstring naming the rule is not."""
    source = (
        "def is_valid(value: object) -> bool:\n"
        "    '''Never write type: ignore here.'''\n"
        "    return bool(value)  # type: ignore[arg-type]\n"
        "x = 1  # type:ignore\n"
    )
    assert SourceTypingRules.type_ignore_comments(source) == [
        (3, "# type: ignore[arg-type]"), (4, "# type:ignore"),
    ]


def test_the_future_import_detector_reports_only_annotations() -> None:
    """`from __future__ import annotations` is reported; another future import is not."""
    source = "from __future__ import annotations\nfrom __future__ import generator_stop\n"
    assert SourceTypingRules.future_annotations_imports(source) == [(1, "from __future__ import annotations")]


def test_no_annotation_in_src_melder_spells_a_union_with_a_bar(melder_sources: List[Tuple[str, str]]) -> None:
    """Every union annotation in src/melder is written with `Optional` or `Union`."""
    found = [(path, line, text) for path, source in melder_sources
             for line, text in SourceTypingRules.union_annotations(source)]
    assert found == [], f"{len(found)} annotations spell a union with `|`; use Optional/Union:\n{_report(found)}"


def test_src_melder_holds_no_type_ignore(melder_sources: List[Tuple[str, str]]) -> None:
    """No comment in src/melder silences the type checker."""
    found = [(path, line, text) for path, source in melder_sources
             for line, text in SourceTypingRules.type_ignore_comments(source)]
    assert found == [], f"{len(found)} `type: ignore` comments; fix the typing instead:\n{_report(found)}"


def test_src_melder_holds_no_future_annotations_import(melder_sources: List[Tuple[str, str]]) -> None:
    """No module of src/melder imports `annotations` from `__future__`; 3.14 defers annotations already."""
    found = [(path, line, text) for path, source in melder_sources
             for line, text in SourceTypingRules.future_annotations_imports(source)]
    assert found == [], f"{len(found)} `from __future__ import annotations`; remove them:\n{_report(found)}"
