<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: AethericFrame Services (the frame's configuration)

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

## Behavior and interface
- **Goes:** `resolve_system_cache_root_path()` and `resolve_conjure_cache_root_path()` on the frame's configuration.
  Both are public today. The release note names them.
- "Caching posture travels with the rest (2026-09-26): bind_frame_configuration's copy branch carries
  system_caching_enabled and system_cache_root_path into the frame-owned posture."
  stays true. What changes is what the path means: it names a folder inside Melder's cache folder, no longer inside the
  package.

No change: state, lifecycle, order. Failure modes: see the Spellbook's. Open: none.
