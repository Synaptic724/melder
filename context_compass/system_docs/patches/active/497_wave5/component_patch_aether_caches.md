<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Aether: it releases the compiled-plan caches

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

Components: "Component: Aether Singleton", "Component: SpellCompiler and Validation Pipeline".

## Behavior
- new: the Aether owns the two caches of compiled plans and releases them at the end of its cleanup, on every path;
  it releases the cache behind `SpellInputUtils.normalize_frame_key` there too, which held classes of the program
  (#492). Today nothing ends them.

## State, lifecycle, ordering
One owner, the Aether (D64); released last in its cleanup.

## Unknowns
None.
