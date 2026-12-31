# Troubleshooting by symptom

Start with the operation that refused and the boundary named by its error. Keep
the complete exception or report while diagnosing; an empty result, unavailable
surface, and denied operation can mean different things.

| Symptom | Check | Next step |
| --- | --- | --- |
| Import warns about Python or the GIL | The interpreter selected by your shell or environment | [Install and first run](../beginner/install.md) |
| `conjure` takes seconds | How long your longest chain of dependencies is | [Long dependency chains](../intermediate/configuration.md#long-dependency-chains-make-conjure-slower) |
| A meld cannot find a named registration | Spellframe, binding name, and whether the target is a human name or explicit ID | [Address law](../beginner/addresses.md) |
| A second bind or conjure is refused | Existing registration and the one-root-per-book rule | [Errors](../beginner/errors.md) |
| One class is refused in a second world or under a second name | One object is one spell: its spell ID is its code, unique across the process, with no frame or binding name in it | [World boundaries](../advanced/worlds.md) |
| Constructor configuration seems ignored | Bind parameters versus meld overrides or a configured factory | [Flat overrides](../intermediate/overrides.md) |
| Configuration edits fail | Defaults/set-once properties and whether conjure froze the object | [Configuration](../intermediate/configuration.md) |
| A child scope retains memory | The actual owner and whether its cleanup ran | [Scopes that end](../intermediate/scopes.md) |
| A linked borrower cannot resolve a spell | Both roots exist, the borrower pulled from the actual owner, and permissions fit | [Links and permissions](../intermediate/permissions.md) |
| A meld of a borrowed class is refused and names a part | The borrower holds that part too | Borrow it, or pass it by name: [a borrow brings the parts](../intermediate/permissions.md#a-borrow-brings-the-parts) |
| A late-bound constructor still has a descriptor | Complete provider → consumer → link → pull → meld for each edge | [Connected systems](../intermediate/connected-subsystems.md) |
| A cluster reports no creations store | Linking, membership, and leader election order | [Clusters](../advanced/clusters.md) |
| An override is refused or affects later calls | Match count/path grammar and the target's lifetime | [Deep overrides](../advanced/overrides.md) |
| A Rift cannot attach to a frame | Observer policy, frame posture, descriptor publication, and target budget | [Agent room setup](../expert/agent-rooms.md) |
| Viewer fields seem missing | Selected frame and visible versus withheld sections | [Viewer reads](../advanced/viewers.md) |
| Codegen returns a rejected result | Validation issues, execution errors, and the explicit target frame | [Codegen](../expert/codegen.md) |
| Research appears unavailable | Root activation, custody setup, and the selected record/set | [Research](../expert/research.md) |
| A clean flush has no remote copy | Store wiring, failure counters, and remote delivery policy | [External storage](../expert/external-storage.md) |
| Restore refuses before building | Modules that can't be imported, source drift, and the admission report | [Restore](../expert/restore.md) |
| A load is refused because something is there already | What the error names, and how it says to clear it. A frame stays after its last conduit has ended | [Restore](../expert/restore.md) |
| A start is refused because a checkpoint file is damaged | The file that the error names. Put a copy of it back, or delete it | [Restore](../expert/restore.md) |
| A checkpoint or a formation can't be saved | The folder that the error names, and whether `MELDER_HOME` leads to one that can be written | [Where Melder stores things](storage.md) |
| A start is refused because a module isn't importable | Whether another program saves under the same profile | [Give each program a profile](storage.md) |
| A start is refused because another program has saved the world | The two programs that the error names. One of them may be yours, before its file was renamed | [Give each program a profile](storage.md) |
| A research join refuses | Anchor, receiver tip, and whether a supersede is actually intended | [Governed change](../expert/governed-change.md) |

The [public error reference](api/errors.md) describes catchable exception types.
Use the [complete examples](../examples/index.md) to compare your setup with a
small runnable case before changing a larger application.
