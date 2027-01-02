# System documents

Read this when you need to know how Melder itself works: its design, its parts, or the code behind its traceback.

Level: beginner to expert.

Surface: `md.__architecture__`, `md.__components__`, `md.__graph_network__`, `md.__graph_details__`: `groups()`,
`find()`, `search()`, `index()`, `get()`, `cite()`, `reader()`, `stream()`, `head()`, `verify()`; graph:
`find_nodes()`, `node()`, `edges_from()`, `walk()`, `impact()`, `node_at()`, `nodes_in()`, `describe()`

Four documents about Melder ship with the package and answer right after `import melder`. They are large: find the
section you need, then read only that. They describe Melder, not your program.

## Beginner: Find a section and read only it

```python
"""Find the section that matters and read only that."""

import melder as md


def main() -> None:
    """Map, find, read, cite."""
    architecture = md.__architecture__  # nothing to boot
    assert architecture.available, architecture.reason
    assert architecture.addressing == "section"  # keys are heading paths
    areas = architecture.groups(1)  # one row per top heading: a cheap map
    assert areas and all(row.line_count > 0 for row in areas)
    boot = architecture.find("Boot")[0]  # matches keys
    assert len(architecture.get(boot.key).splitlines()) == boot.line_count
    hits = architecture.search("singleton", limit=3)  # matches the text, most hits first
    assert hits and hits[0].hits >= hits[-1].hits
    assert architecture.cite(hits[0].key, line=hits[0].first_line) == f"src_architecture.md:{hits[0].first_line}"
    try:
        architecture.get("Boot")
    except KeyError as near:
        assert "did you mean" in str(near)  # keys are exact, and the error suggests them
    print(architecture.title, architecture.line_count, "lines; boot is at", architecture.cite(boot.key))


if __name__ == "__main__":
    main()
```

## Intermediate: Size a read and page through it

```python
"""Size before you read, page a large section, and check the shipped text."""

import melder as md


def main() -> None:
    """Stream one section and use a cursor."""
    components = md.__components__
    assert len(components) == len(components.keys())
    # Size first: the largest top section holds hundreds of thousands of characters. Take one you can afford.
    section = max((one for one in components.index() if one.line_count <= 300), key=lambda one: one.line_count)
    assert section.key in components
    chunks = list(components.stream(section.key, line_target=50))
    assert "".join(chunk.text for chunk in chunks) == components.get(section.key)  # stops at its end
    # A chunk can end inside a line when its character budget binds first, so join texts; don't count lines.

    cursor = components.reader(section.key, line_target=20)  # your own cursor; it can run past the section
    chunk = cursor.read()
    assert chunk.start_line == section.start_line - 1  # chunks count from 0, sections and cite() from 1
    assert chunk.end_line - chunk.start_line <= 20 and chunk.has_more
    assert components.head(5).text.startswith("#")
    assert components.verify()  # the shipped text matches the digest in its index
    for refused in (lambda: components.reader(section.key, line_target=101),  # 2 to 100 lines
                    lambda: components.search(""), lambda: components.groups(0)):
        try:
            refused()
        except ValueError as refusal:
            print(refusal)


if __name__ == "__main__":
    main()
```

## Advanced: Walk the graph

```python
"""From a name to its node, its edges, and the files that depend on it."""

import melder as md


def main() -> None:
    """Walk from Conduit."""
    graph = md.__graph_network__
    assert graph.addressing == "source_path"  # keys are file paths
    [conduit] = [node for node in graph.find_nodes("conduit.conduit") if node.name == "Conduit"]
    assert conduit.source == "src/melder/aether/conduit/conduit.py" and conduit.kind == "class"
    owned = graph.edges_from(conduit.node_id, relation="owns_lifecycle_of")
    assert owned and all(edge.origin in ("authored", "derived") for edge in owned)
    for hop, edge in graph.walk(conduit.node_id, depth=3):  # breadth first, so stop when you have it
        if edge.relation == "specializes":
            break
    assert hop == 1 and edge.target.endswith(".Cleanable")
    machine = list(graph.walk(conduit.node_id, depth=1, origin="derived"))  # read from the code, not written by hand
    assert all(edge.origin == "derived" for _, edge in machine)
    dependents = graph.impact(conduit.node_id, depth=1)  # files that use it, nearest first
    assert dependents and dependents[0].hops == 1
    details = md.__graph_details__  # the prose for the same graph, by file
    assert graph.describe(conduit.node_id) == details.get(graph.details_key(conduit.node_id))
    try:
        graph.node("Conduit")  # node ids are full dotted names
    except KeyError as unknown:
        assert "did you mean" in str(unknown)
    walk = graph.walk(conduit.node_id, depth=0)  # a generator: it refuses at the first step, not here
    try:
        next(walk)
    except ValueError as refusal:
        print(refusal)
    print(len(dependents), "files depend on", conduit.node_id)


if __name__ == "__main__":
    main()
```

## Expert: From a Melder traceback to its node

```python
"""Turn a traceback frame inside Melder into a graph node."""

import traceback
from pathlib import Path

import melder as md


def main() -> None:
    """Raise inside Melder and look the frame up."""
    package = Path(md.__file__).parent  # where this copy of Melder is installed
    graph = md.__graph_network__
    book = md.Spellbook()
    conduit = book.conjure()
    try:
        conduit.meld("Missing")
        raise AssertionError("nothing is bound under this name")
    except KeyError as error:
        frames = [frame for frame in traceback.extract_tb(error.__traceback__)
                  if package in Path(frame.filename).parents]
    deepest = frames[-1]
    source = "src/melder/" + Path(deepest.filename).relative_to(package).as_posix()  # the graph's file key
    node = graph.node_at(source, deepest.lineno)
    assert node is not None and node.source == source and node in graph.nodes_in(source)
    # node_at is a guess: the last node that starts at or above the line. Functions are not nodes.
    print(deepest.name, "is in", node.node_id)
    conduit.cleanup()


if __name__ == "__main__":
    main()
```

## Rules and errors

- `KeyError`: a section key or node id that does not exist; the message suggests close ones when there are.
- `ValueError`: an empty search, `groups(0)`, a cursor outside 2 to 100 lines, a walk with `depth` below 1 or a
  direction other than `out`, `in` or `both`.
- `RuntimeError`: reading a document that did not ship; check `available` and read `reason` first.
- Edges carry `origin`: `derived` was read from the code, `authored` was written by hand and may lag behind it.
  Check the source before you rely on an authored edge.
- Size before you `get()`: a top section can be hundreds of thousands of characters, and `render_markdown()`
  returns a whole document. Don't print either into your context.

## Next

- [The frame viewer: read a running frame](../introspection/frame-viewer.md): a live runtime, not
  the documents.
- [Incidents and validation](../introspection/incidents-and-validation.md): what went wrong at runtime.
- [Ids and helpers](../introspection/ids-and-helpers.md): ids you meet in errors.
