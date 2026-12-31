# Create, seal, and read a checkpoint

Prerequisite: [configuration ownership](posture.md). These entry lessons introduce
recording without requiring the complete [Expert persistence guide](../expert/persistence.md).

Configure and activate Crystallizer before creating checkpoints. The creation
lesson gets a checkpoint ID, lists it, describes it, and confirms that another
checkpoint receives a different ID.

Only a dynamic world is recorded. Your program builds an automatic one anew at every
start, so a checkpoint doesn't hold it, and a load says "complete" and builds nothing.

A saved world is for the Python version that saved it; moving it to another one
[isn't supported for now](../expert/restore.md#a-saved-world-belongs-to-its-python-version).

## Know which operation completed

| Operation | What you can conclude |
| --- | --- |
| `create_checkpoint(...)` | A checkpoint exists in the running record, and holds the whole recorded world |
| `flush_checkpoint(...)` | The checkpoint is sealed locally; inspect remote delivery separately. Without an ID, it takes every checkpoint that isn't stored yet |
| `list_cached_checkpoint_ids()` | Which checkpoint IDs remain in the bounded local cache |
| `reload_cached_checkpoint(...)` | A cached record is read back into the record system |
| `verify_checkpoint_chain(...)` | Which checkpoint is the newest, and whether it can be loaded |

The files lie in your own data folder, with a folder for each profile. Read
[where Melder stores things](../reference/storage.md) when a folder has to move, or
when several programs save on one computer.

A bounded cache can evict older entries. The others still load, because each one holds
the whole recorded world. A successful local seal does not establish
remote durability. Reloading a record is also different from rebuilding its runtime
objects: use [restore and cold boot](../expert/restore.md) for that next step.
