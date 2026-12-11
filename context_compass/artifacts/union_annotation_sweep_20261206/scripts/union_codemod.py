"""
Codemod (melder_0, 2026-12-06; GitHub #357, patch union_annotation_sweep_2026_12_06): rewrite the PEP 604 unions in
src/melder's annotations to `Optional`/`Union`, deterministically. A dry run unless `--write` is given.

    python union_codemod.py <repo_root> <report.json>                      # dry run, unquoted annotations only
    python union_codemod.py <repo_root> <report.json> --strings            # dry run, quoted annotations too
    python union_codemod.py <repo_root> <report.json> --strings --write    # the run the sweep made

What it rewrites: every annotation of a function parameter, a return and an annotated assignment under src/melder
(the generated manifests and payloads under _build_assets excluded). Each maximal `A | B | ...` chain becomes
`Union[A, B, ...]`; a chain holding `None` becomes `Optional[X]` or `Optional[Union[A, B, ...]]`. Members keep their
own source text and order (None moves to the Optional wrapper); unions nested inside a member's subscripts are
rewritten the same way. With `--strings` a quoted annotation holding `|` is rewritten inside its quotes, which are
kept. Nothing outside an annotation's span is touched except the module's `from typing import` statement, which
gains the names the rewrite uses (a new `from typing import` line when the module has none).

What it proves for every changed module before anything is written, raising instead of writing when it fails:
- the module AST is identical to the old one once each annotation is normalized - a union, `Optional[...]` and
  `Union[...]` become one sorted multiset of members, a quoted annotation compares by the expression it spells -
  and `Optional`/`Union` are dropped from the typing imports, so nothing but annotation spelling and that import
  can differ;
- the module's line endings are kept (CRLF stays CRLF, LF stays LF).
It reports, without fixing: unions outside annotations whose operands look like types, multi-line unions, modules
that need a new typing import line, name clashes with an existing `Optional`/`Union`, and changed lines longer than
120 characters (the sweep wrapped those five by hand).
"""
import ast
import difflib
import json
import pathlib
import re
import sys
from typing import Dict, List, Set, Tuple


def is_union(node: ast.AST) -> bool:
    """
    Whether a node is a PEP 604 union (`A | B`).

    Args:
        node: Any AST node.

    Returns:
        bool: True for a `BinOp` whose operator is `|`.
    """
    return isinstance(node, ast.BinOp) and isinstance(node.op, ast.BitOr)


def members(node: ast.AST) -> List[ast.AST]:
    """
    Flatten a union chain into its members, left to right.

    Args:
        node: A union node, or any other node (a one-member chain).

    Returns:
        List[ast.AST]: The members; `(A | B) | C` and `A | (B | C)` both give `[A, B, C]`.
    """
    if is_union(node):
        return members(node.left) + members(node.right)
    return [node]


def is_none(node: ast.AST) -> bool:
    """
    Whether a node is the constant `None`.

    Args:
        node: Any AST node.

    Returns:
        bool: True for `ast.Constant(None)`.
    """
    return isinstance(node, ast.Constant) and node.value is None


class Text:
    """
    A source text with the offsets needed to splice it by AST positions.

    AST columns are UTF-8 byte offsets within a line; this class turns `(lineno, byte column)` into a character
    offset in the text, so a splice is exact on lines holding non-ASCII characters.
    """

    def __init__(self, text: str) -> None:
        """
        Index the text's line starts.

        Args:
            text: The source text, line endings as they are on disk.
        """
        self.text = text
        self.lines = text.splitlines(keepends=True)
        self.starts = [0]
        for line in self.lines:
            self.starts.append(self.starts[-1] + len(line))

    def offset(self, lineno: int, byte_col: int) -> int:
        """
        The character offset of an AST position.

        Args:
            lineno: 1-based line number.
            byte_col: UTF-8 byte column within that line.

        Returns:
            int: The offset into `self.text`.
        """
        line = self.lines[lineno - 1]
        return self.starts[lineno - 1] + len(line.encode("utf-8")[:byte_col].decode("utf-8"))

    def span(self, node: ast.AST) -> Tuple[int, int]:
        """
        The character span of a node.

        Args:
            node: A node with position attributes.

        Returns:
            Tuple[int, int]: `(start, end)` offsets into `self.text`.
        """
        return self.offset(node.lineno, node.col_offset), self.offset(node.end_lineno, node.end_col_offset)


def rewrite_expression(source: str, notes: List[str]) -> str:
    """
    Rewrite every maximal union inside one expression's source text.

    Args:
        source: The expression's exact source text (an annotation, or a member of a union).
        notes: Collects findings to report (a multi-line union).

    Returns:
        str: The text with each maximal union replaced by its `Optional`/`Union` spelling.
    """
    tree = ast.parse("(" + source + ")", mode="eval")
    text = Text("(" + source + ")")
    edits: List[Tuple[int, int, str]] = []

    def walk(node: ast.AST) -> None:
        """Record each maximal union under `node`; a union's members are handled when it is rendered."""
        if is_union(node):
            start, end = text.span(node)
            edits.append((start, end, render(node, text, notes)))
            return
        for child in ast.iter_child_nodes(node):
            walk(child)

    walk(tree.body)
    new = text.text
    for start, end, replacement in sorted(edits, reverse=True):
        new = new[:start] + replacement + new[end:]
    return new[1:-1]


def render(node: ast.AST, text: Text, notes: List[str]) -> str:
    """
    Spell one union chain with `Optional`/`Union`.

    Args:
        node: The union chain.
        text: The text the chain's positions refer to.
        notes: Collects findings to report.

    Returns:
        str: `Union[A, B]`, `Optional[X]` or `Optional[Union[A, B]]`, members keeping their (rewritten) text.

    Raises:
        ValueError: For a union of only `None`.
    """
    parts = members(node)
    if node.lineno != node.end_lineno:
        notes.append("multi-line union")
    rendered: List[str] = []
    has_none = False
    for part in parts:
        if is_none(part):
            has_none = True
            continue
        start, end = text.span(part)
        rendered.append(rewrite_expression(text.text[start:end], notes))
    if not rendered:
        raise ValueError("a union of only None")
    if has_none:
        inner = rendered[0] if len(rendered) == 1 else "Union[" + ", ".join(rendered) + "]"
        return "Optional[" + inner + "]"
    return "Union[" + ", ".join(rendered) + "]"


def annotation_nodes(tree: ast.AST) -> List[ast.expr]:
    """
    Collect the annotations of every parameter, return and annotated assignment.

    Args:
        tree: A parsed module.

    Returns:
        List[ast.expr]: The annotation expressions in walk order.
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


def normalize(node: ast.AST) -> object:
    """
    A comparable form of an annotation in which every spelling of one union is the same value.

    Args:
        node: An annotation expression; a quoted annotation compares by the expression it spells.

    Returns:
        object: Nested tuples; a union of any spelling is `("UNION", sorted members)`.
    """
    def typing_name(target: ast.AST, name: str) -> bool:
        """Whether `target` names `typing.<name>`, bare or qualified."""
        return (isinstance(target, ast.Name) and target.id == name) or (
            isinstance(target, ast.Attribute) and target.attr == name
            and isinstance(target.value, ast.Name) and target.value.id == "typing")

    def flat(target: ast.AST) -> List[str]:
        """The members of a union of any spelling, each normalized and encoded as text."""
        if is_union(target):
            return flat(target.left) + flat(target.right)
        if isinstance(target, ast.Subscript) and typing_name(target.value, "Optional"):
            return flat(target.slice) + ["None"]
        if isinstance(target, ast.Subscript) and typing_name(target.value, "Union"):
            items = target.slice.elts if isinstance(target.slice, ast.Tuple) else [target.slice]
            out: List[str] = []
            for item in items:
                out.extend(flat(item))
            return out
        if is_none(target):
            return ["None"]
        return [repr(norm(target))]

    def norm(target: object) -> object:
        """Normalize a node (or a field value) recursively."""
        if is_union(target) or (isinstance(target, ast.Subscript)
                                and (typing_name(target.value, "Optional") or typing_name(target.value, "Union"))):
            return ("UNION", tuple(sorted(flat(target))))
        if isinstance(target, ast.AST):
            fields = []
            for name, value in ast.iter_fields(target):
                if name in ("ctx",):
                    continue
                if isinstance(value, list):
                    fields.append((name, tuple(norm(item) for item in value)))
                else:
                    fields.append((name, norm(value)))
            return (type(target).__name__, tuple(fields))
        return target

    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return ("STRING", norm(ast.parse(node.value, mode="eval").body))
    return norm(node)


def module_signature(tree: ast.AST) -> str:
    """
    The module AST as text, annotations normalized and `Optional`/`Union` dropped from its typing imports.

    Two versions of a module with equal signatures differ only in annotation spelling and those import names.

    Args:
        tree: A parsed module.

    Returns:
        str: The signature text.
    """
    tree = ast.parse(ast.unparse(tree))
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "typing":
            node.names = [alias for alias in node.names if alias.name not in ("Optional", "Union")]
    # A typing import the rewrite created holds only Optional/Union; once those are dropped it is empty.
    tree.body = [node for node in tree.body
                 if not (isinstance(node, ast.ImportFrom) and node.module == "typing" and not node.names)]
    marks: Dict[int, str] = {}
    for annotation in annotation_nodes(tree):
        marks[id(annotation)] = repr(normalize(annotation))

    def dump(node: object) -> str:
        """Dump a node, an annotation by its normalized form."""
        if isinstance(node, ast.AST):
            if id(node) in marks:
                return "ANN" + marks[id(node)]
            inner = []
            for name, value in ast.iter_fields(node):
                if name == "ctx":
                    continue
                inner.append(name + "=" + dump(value))
            return type(node).__name__ + "(" + ",".join(inner) + ")"
        if isinstance(node, list):
            return "[" + ",".join(dump(item) for item in node) + "]"
        return repr(node)

    return dump(tree)


def sort_key(name: str) -> Tuple[int, str]:
    """
    isort's order for imported names: constants, then classes, then the rest, each case-insensitively.

    Args:
        name: An imported name.

    Returns:
        Tuple[int, str]: The sort key.
    """
    return (0 if name.isupper() else 1 if name[:1].isupper() else 2, name.lower())


def add_typing_names(text: str, tree: ast.Module, needed: Set[str], notes: List[str]) -> str:
    """
    Make the module's top-level `from typing import` provide the names the rewrite used.

    A sorted name list gains the names in sort order; an unsorted one gains them at its end. A single-line import
    that would pass 120 characters, or one already in parentheses, is written one name per line. A module with no
    top-level typing import gets `from typing import <names>` after its last leading import.

    Args:
        text: The rewritten module text.
        tree: The rewritten module, parsed.
        needed: The names the rewrite used (`Optional`, `Union`).
        notes: Collects findings to report (a new import line, a wrapped import, a name clash).

    Returns:
        str: The module text with the import completed.

    Raises:
        ValueError: When a module that needs a new import line has no import to place it after.
    """
    imports = [node for node in tree.body if isinstance(node, ast.ImportFrom) and node.module == "typing"
               and node.level == 0]
    have = {alias.name for node in imports for alias in node.names}
    missing = sorted(needed - have)
    if not missing:
        return text
    for node in ast.walk(tree):
        if isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and node.name in missing:
            notes.append("name clash: " + node.name)
        if isinstance(node, (ast.Import, ast.ImportFrom)) and node not in imports:
            for alias in node.names:
                if (alias.asname or alias.name) in missing:
                    notes.append("name clash: " + (alias.asname or alias.name))
    eol = "\r\n" if "\r\n" in text else "\n"
    source = Text(text)
    if not imports:
        notes.append("new typing import line")
        anchor = None
        for node in tree.body:
            if isinstance(node, (ast.Import, ast.ImportFrom)):
                anchor = node
            elif anchor is not None and not (isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant)):
                break
        if anchor is None:
            raise ValueError("no import to anchor a typing import after")
        end = source.starts[anchor.end_lineno]
        return text[:end] + "from typing import " + ", ".join(missing) + eol + text[end:]
    node = imports[0]
    start, end = source.offset(node.lineno, node.col_offset), source.offset(node.end_lineno, node.end_col_offset)
    names = [alias.name if alias.asname is None else alias.name + " as " + alias.asname for alias in node.names]
    plain = [alias.name for alias in node.names if alias.asname is None]
    if plain == sorted(plain, key=sort_key):
        merged = sorted(names + missing, key=lambda item: sort_key(item.split(" as ")[0]))
    else:
        merged = names + missing
    if node.lineno == node.end_lineno:
        single = "from typing import " + ", ".join(merged)
        if len(single) <= 120:
            return text[:start] + single + text[end:]
        notes.append("typing import wrapped")
    else:
        notes.append("typing import multi-line")
    block = "from typing import (" + eol + "".join("    " + name + "," + eol for name in merged) + ")"
    return text[:start] + block + text[end:]


def loose_union_lines(tree: ast.AST) -> List[int]:
    """
    Lines of `|` expressions outside annotations whose operands look like types (reported, never rewritten).

    Args:
        tree: A parsed module.

    Returns:
        List[int]: Sorted line numbers; bitwise and set arithmetic usually lands here as false alarms to check.
    """
    type_names = {"str", "int", "float", "bool", "bytes", "bytearray", "complex", "dict", "list", "tuple", "set",
                  "frozenset", "type", "object", "None"}
    candidates: Set[int] = set()
    for node in ast.walk(tree):
        if is_union(node):
            operands = members(node)
            if any(is_none(op) or (isinstance(op, ast.Name) and op.id in type_names) or isinstance(op, ast.Subscript)
                   for op in operands):
                candidates.add(node.lineno)
    inside: Set[int] = set()
    for annotation in annotation_nodes(tree):
        for sub in ast.walk(annotation):
            if isinstance(sub, (ast.expr, ast.stmt)):
                inside.add(sub.lineno)
    return sorted(candidates - inside)


def process(path: pathlib.Path, strings: bool) -> Dict[str, object]:
    """
    Rewrite one module in memory and prove the rewrite before reporting it.

    Args:
        path: The module.
        strings: Rewrite quoted annotations too.

    Returns:
        dict: The module's report - `file`, `annotations` (rewritten), `notes`, `loose_unions` and, when changed,
        `needed`, `long_lines`, `old_lines`, `new_lines`, `line_map` (difflib opcodes, 1-based) and `new_text`.

    Raises:
        AssertionError: When the rewrite changes anything but annotation spelling, or the line endings.
    """
    text = path.read_bytes().decode("utf-8")
    tree = ast.parse(text)
    source = Text(text)
    notes: List[str] = []
    edits: List[Tuple[int, int, str, int]] = []
    for annotation in annotation_nodes(tree):
        if isinstance(annotation, ast.Constant) and isinstance(annotation.value, str) and "|" in annotation.value:
            notes.append(f"string annotation with | at line {annotation.lineno}")
            if strings:
                # Keep the quotes and their character; rewrite only the union inside them.
                start, end = source.span(annotation)
                quoted = text[start:end]
                quote = quoted[0]
                assert quoted[-1] == quote and quoted.count(quote) == 2, quoted
                inner = rewrite_expression(annotation.value, notes)
                edits.append((start, end, quote + inner + quote, annotation.lineno))
            continue
        if not any(is_union(sub) for sub in ast.walk(annotation)):
            continue
        start, end = source.span(annotation)
        new = rewrite_expression(text[start:end], notes)
        if new != text[start:end]:
            edits.append((start, end, new, annotation.lineno))
    report = {"file": str(path), "annotations": len(edits), "notes": notes, "loose_unions": loose_union_lines(tree)}
    if not edits:
        return report
    new_text = text
    for start, end, replacement, _ in sorted(edits, reverse=True):
        new_text = new_text[:start] + replacement + new_text[end:]
    needed: Set[str] = set()
    for _, _, replacement, _ in edits:
        needed.update(name for name in ("Optional", "Union") if re.search(r"\b" + name + r"\[", replacement))
    new_text = add_typing_names(new_text, ast.parse(new_text), needed, notes)
    new_tree = ast.parse(new_text)
    if module_signature(tree) != module_signature(new_tree):
        raise AssertionError(f"{path}: the rewrite changed more than annotation spelling")
    if ("\r\n" in text) != ("\r\n" in new_text) or new_text.replace("\r\n", "\n").count("\r"):
        raise AssertionError(f"{path}: line endings changed")
    old_lines = text.splitlines()
    new_lines = new_text.splitlines()
    matcher = difflib.SequenceMatcher(a=old_lines, b=new_lines, autojunk=False)
    line_map = []
    long_lines = []
    for tag, a0, a1, b0, b1 in matcher.get_opcodes():
        line_map.append([tag, a0 + 1, a1, b0 + 1, b1])
        if tag != "equal":
            # Only a line the rewrite changed counts; an untouched long line that merely moved is not ours.
            long_lines.extend(index + 1 for index in range(b0, b1) if len(new_lines[index]) > 120)
    report.update({"needed": sorted(needed), "long_lines": long_lines, "old_lines": len(old_lines),
                   "new_lines": len(new_lines), "line_map": line_map, "new_text": new_text})
    return report


def main() -> None:
    """Run over `<repo_root>/src/melder`: print the summary, write the report and, with --write, the modules."""
    root = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2])
    write = "--write" in sys.argv
    strings = "--strings" in sys.argv
    reports = []
    for path in sorted((root / "src" / "melder").rglob("*.py")):
        parts = path.parts
        if "_build_assets" in parts and ("manifest" in parts or "payloads" in parts):
            continue
        report = process(path, strings)
        if report["annotations"] or report["notes"] or report["loose_unions"]:
            reports.append(report)
    changed = [r for r in reports if r["annotations"]]
    sys.stdout.write(f"files changed: {len(changed)} annotations rewritten: {sum(r['annotations'] for r in changed)}\n")
    sys.stdout.write(f"files with a line delta: {sum(1 for r in changed if r['new_lines'] != r['old_lines'])} "
                     f"total delta: {sum(r['new_lines'] - r['old_lines'] for r in changed)}\n")
    sys.stdout.write(f"lines over 120: {sum(len(r['long_lines']) for r in changed)}\n")
    for r in changed:
        if r["long_lines"]:
            sys.stdout.write(f"    {r['file']} {r['long_lines']}\n")
    for r in reports:
        if r["notes"]:
            sys.stdout.write(f"notes {r['file']} {sorted(set(r['notes']))}\n")
        if r["loose_unions"]:
            sys.stdout.write(f"loose unions {r['file']} {r['loose_unions']}\n")
    if write:
        for r in changed:
            with open(r["file"], "w", encoding="utf-8", newline="") as handle:
                handle.write(r["new_text"])
        sys.stdout.write(f"written: {len(changed)}\n")
    for r in reports:
        r.pop("new_text", None)
    out.write_text(json.dumps(reports, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
