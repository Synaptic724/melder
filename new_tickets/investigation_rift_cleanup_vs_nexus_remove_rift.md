# Investigation: `Rift.cleanup()` vs. `Nexus.remove_rift()` Lifecycle & ACL Refresh Contract

- **Type:** Investigation (Behavior & Contract Boundary Question — Not Pre-Judged as a Bug)
- **Status:** Open for Owner Design Decision
- **Measured Environment:** `Python 3.14.7 free-threading build` (`GIL enabled: False`) · `melder 0.2.8316`
- **Related Tickets:** [`investigation_findings_runtime_assumptions.md`](./investigation_findings_runtime_assumptions.md)

> [!IMPORTANT]
> **Epistemic Posture:** This ticket records an observed runtime interaction and documentation tension for investigation—**not** a unilateral claim that the kernel implementation is wrong. Parts of [`Nexus.remove_rift`](../src/melder/nexus/nexus.py) explicitly account for a `Rift` cleaned outside `Nexus`, which means the intended ownership contract between `Rift.cleanup()`, `Nexus.remove_rift()`, and `Nexus` ACL fan-out needs an explicit owner ruling before any code or doc change.

---

## 1. Observed Behavior (Minimal Reproduction)

On `melder 0.2.8316` (`Python 3.14.7t`), when a caller retires a registered `Rift` via `rift.cleanup()` and later commits an ACL change on **any** frame (even a completely separate frame), the ACL commit raises `RuntimeError: Rift has already been cleaned.`:

```python
import melder as md

nexus = md.Nexus()
ncfg = nexus.create_configuration()
ncfg.with_rift_creation_enabled(True)
ncfg.with_allowed_target_frame_names(["frame-a", "frame-b"])
nexus.activate(ncfg)

# Session 1 on frame-a
cfg_a = md.SpellbookConfiguration("frame-a").with_defaults().finalize()
book_a = md.Spellbook(aetheric_frame="frame-a", configuration=cfg_a)
book_a.configure_aether_frame(
    system_state="dynamic", disposal=None, disposal_method_names=None,
    rift_enabled=True, ai_native=True,
)
root_a = book_a.conjure(name="root-a")

rcfg = nexus.create_rift_configuration()
rcfg.with_space_type("static")
rift_a = nexus.create_rift(configuration=rcfg, rift_name="rift-a")
rift_a.mark_active()
rift_a.create_frame_link("frame-a")

# Caller cleans the Rift handle directly (following current doc examples):
rift_a.cleanup()
root_a.cleanup()
book_a.cleanup()

# Later Session 2 configures ACLs on an unrelated frame-b:
acl_b = nexus._frame_acl_manager._get_or_create_frame_acl_builder("frame-b")
acl_b.begin_change("codegen")
acl_b.set_profile_name("permissive")
acl_b.commit_change()  # <-- Raises RuntimeError: Rift has already been cleaned.
```

---

## 2. Why This Happens (Exact Source Trace)

1. **`Rift.cleanup()` cleans local state without unregistering from `Nexus`:**
   - [`Rift.cleanup()`](../src/melder/nexus/rift/rift.py) (`lines 297–331`) marks `self._cleaned = True` and runs `_clean_owned_state()`, deliberately touching no `Nexus` registry state (*"Does not attempt to clean Nexus or Aether-owned global state"* — `line 309`) to preserve the `Nexus._lock -> Rift._lock` lock hierarchy from GitHub `#274`.
   - As a result, `rift_a` remains inside `Nexus._rifts_by_id` (and keeps its slot in `_rift_ids_by_name` and `_target_frame_ref_counts`).

2. **`Nexus.remove_rift()` intentionally refuses an already-cleaned `Rift`:**
   - [`Nexus.remove_rift()`](../src/melder/nexus/nexus.py) (`lines 1404–1406`, `1423–1424`) explicitly checks `rift_to_drain.check_cleaned()` with comment:
     `# A Rift cleaned outside Nexus took its gate with it: refuse before draining or popping anything.`
   - Once `rift.cleanup()` has been called, `nexus.remove_rift(rift.id)` also raises `RuntimeError`, leaving the cleaned entry permanently in `Nexus._rifts_by_id` until `nexus.cleanup()` tears down the whole singleton.

3. **ACL fan-out iterates all `_rifts_by_id` entries unconditionally:**
   - When `acl_b.commit_change()` installs a head configuration on `"frame-b"`, `_on_frame_acl_changed("frame-b")` calls [`Nexus._refresh_rift_projection_sets_for_frames`](../src/melder/nexus/nexus.py) (`lines 2961–2973`).
   - That loop snapshots `rifts = list(self._rifts_by_id.values())` and calls `rift.list_assigned_frame_names()` on every entry—including `rift_a`—before checking whether the Rift is cleaned, raising `RuntimeError: Rift has already been cleaned.` at [`Rift.list_assigned_frame_names`](../src/melder/nexus/rift/rift.py) (`line 517`).

4. **Current user/agent docs point callers toward `rift.cleanup()`:**
   - [`docs/advanced/nexus.md`](../docs/advanced/nexus.md) (`lines 30–31`): *"The Rift owns its room. Give the application ownership of the Rift's lifetime and clean it up when the inspection session ends."*
   - [`agents/MELDER_AGENT_OPERATIONS.md`](../agents/MELDER_AGENT_OPERATIONS.md) (`line 320`): `# Own this session's lifetime: rift.cleanup(), then root/book cleanup when done.`

---

## 3. Investigation Questions (What Needs to Be Decided)

Because `Nexus.remove_rift()` already contains explicit handling (`lines 1404–1406`, `1423–1424`) for Rifts cleaned outside `Nexus`, this may reflect either **unfinished contract enforcement** or **documentation drift** rather than an accidental oversight. Three questions determine whether any change is warranted:

1. **What is the intended public teardown verb for a single Rift session?**
   - **Hypothesis A (`Nexus.remove_rift` is the sole public teardown path):** `Rift` is created and registered by `Nexus`, so `nexus.remove_rift(rift.id)` is the only valid session-end call (because only `Nexus` owns gate draining, `_rifts_by_id`, `_rift_ids_by_name`, `_target_frame_ref_counts`, and orphaned Nexus-frame disposal). Under this hypothesis, `Rift.cleanup()` is internal to `Nexus` teardown, and docs/examples teaching `rift.cleanup()` are drifted.
   - **Hypothesis B (`rift.cleanup()` is an intended user-callable teardown):** Callers holding a `Rift` handle are meant to be able to call `rift.cleanup()` directly without holding a `Nexus` reference.

2. **What should `Nexus` do if a registered `Rift` *was* cleaned outside `Nexus`?**
   - Should `_refresh_rift_projection_sets_for_frames` skip `rift.is_cleaned` entries (so an out-of-band `rift.cleanup()` on `frame-a` does not break later ACL updates on `frame-b`), **or** is failing loud on ACL refresh desirable because an out-of-band `rift.cleanup()` violated the `Nexus` ownership invariant?

3. **Should a registered `Rift` refuse direct `rift.cleanup()` (or delegate to `Nexus.remove_rift`)?**
   - Note the lock-ordering constraint documented in [`Rift.cleanup`](../src/melder/nexus/rift/rift.py) (`lines 317–326`) and [`Nexus.remove_rift`](../src/melder/nexus/nexus.py) (`lines 1408–1416`): `Nexus._lock` precedes `Rift._lock`. Delegating `rift.cleanup()` upward into `self._nexus.remove_rift(self._id)` when `self._is_registered and not self._nexus.cleaned` would preserve `Nexus._lock -> Rift._lock` **provided** `Rift.cleanup()` is not called while `Rift._lock` or `Nexus.cleanup()` is already mid-teardown.

---

## 4. Next Verification Steps

1. Check existing unit/integration tests under `tests/` covering `remove_rift` ("cleaned outside Nexus" contract from GitHub `#274`) to confirm what invariant the test suite currently asserts.
2. Decide between **Hypothesis A** (doc alignment + optional guard on registered `rift.cleanup()`) vs. **Hypothesis B** (safe delegation or skipping cleaned husks during projection refresh).
