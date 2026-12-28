<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: Spellbook Core: saved build plans (CachingSystem)

- **From:** commit 52edd4360 (Melder 0.2.8353). Not built. Design patch: `architecture_design_patch.md`, in this folder.
- **Built from:** the plan in part 2 of #488. The owner has said yes to the plan (melder_0, 2026-12-28).

## Behavior
- "The Book owns one CachingSystem for its selected frame/conduit cache path when caching is enabled."
  stays. after: the path lies in the cache folder of this version and installed copy.
- after:  all worlds share one folder there, and a file is named after its world and its root. A world that sets
          `system_cache_root_path` keeps a folder of its own inside the cache folder.
- new:    at most 100 build plans in a folder. The one saved longest ago goes first (#509). Today nothing deletes one.
- stays:  anything in the cache may be deleted at any time; the plan is built again. Several processes may write one
          file, each whole; the last one wins.

## Failure modes
- stays:  a build plan that can't be saved fails no conjure and no meld.

## Cost (the plan, one computer)
- A conjure of a new world with one spell takes 7.0 ms; a new file in a full folder adds 0.8 ms; a world with a plan
  already, 0.01 ms.

No change: interface, envelope, cache generations. Order: after `StorageFolders`.
Validation: 101 pairs of world and root conduit leave 100 files. Open: none.
