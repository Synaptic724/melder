<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: the loader at import (the packaged caches of Melder's own built files)

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

## Behavior (`src_components.md`, "Registration Refusal (Internal-Bind Manifest)")
- before: "The loader hydrates it through a `.meldercache` under `__melder_cache__/__bind_guard__/` that is an
          ACCELERATOR, never the source"
- after:  the `.meldercache` lies under the cache folder that `StorageFolders` names. Still an accelerator.
- after:  the loader closes every file that it opens (#506). Today each bundle it reads is left to Python.

## Failure modes
- stays: `import melder` never fails because of a cache, or of a wrong `MELDER_HOME`.

No change: interface, state. Order: after `StorageFolders`. Validation: `import melder` with open files as errors.
