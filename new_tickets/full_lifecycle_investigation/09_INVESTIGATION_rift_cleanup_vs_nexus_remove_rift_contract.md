# Investigation 09: `Rift.cleanup()` vs. `Nexus.remove_rift()` Lifecycle, GitHub `#274` Lock Hierarchy, & ACL Projection Refresh Contract

- **Parent Epic:** [`00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md`](./00_EPIC_full_runtime_evolution_workspace_and_bytecode_investigation.md)
- **Verification Step:** Step 2 (Behavior & Contract Boundary Question — Verify Against `nexus.py`, `rift.py`, & `tests/`, Then RAISE to Mark)
- **Status:** Open for Owner Design Decision — **Framed Strictly as an Investigation Question, NOT Pre-Judged as a Bug**

---

## 1. Epistemic Framing

> [!IMPORTANT]
> Parts of [`Nexus.remove_rift`](../../src/melder/nexus/nexus.py) (`lines 1404–1406`, `1423–1424`) **explicitly check for and refuse** a `Rift` that was cleaned outside `Nexus`. That proves the kernel author intentionally reasoned about out-of-band `rift.cleanup()` calls! Therefore, the tension documented below must be investigated as an **ownership & documentation boundary question** for Mark to rule on—never assumed to be an accidental bug.

---

## 2. Minimal Empirical Reproduction (`Python 3.14.7t` · `melder 0.2.8316`)

When a caller ends a session on `"frame-a"` by calling `rift_a.cleanup()` (following current documentation examples) and a later session commits an ACL change on **any** frame (even a completely unrelated `"frame-b"`), `acl_b.commit_change()` raises `RuntimeError: Rift has already been cleaned.`:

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

# Caller cleans the Rift handle directly (as shown in current docs/ops guides):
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

## 3. Exact Four-Part Source Trace

1. **`Rift.cleanup()` cleans local state without unregistering from `Nexus`:**
   - [`Rift.cleanup()`](../../src/melder/nexus/rift/rift.py) (`lines 297–331`) sets `self._cleaned = True` and calls `_clean_owned_state()`, deliberately touching no `Nexus` registry state (*"Does not attempt to clean Nexus or Aether-owned global state"* — `line 309`) to preserve the `Nexus._lock -> Rift._lock` lock hierarchy established in GitHub `#274`.
   - Consequently, `rift_a` remains inside `Nexus._rifts_by_id`, `_rift_ids_by_name`, and `_target_frame_ref_counts`.
2. **`Nexus.remove_rift()` intentionally refuses an already-cleaned `Rift`:**
   - [`Nexus.remove_rift()`](../../src/melder/nexus/nexus.py) (`lines 1404–1406`, `1423–1424`) runs `rift_to_drain.check_cleaned()` with explicit comment:
     `# A Rift cleaned outside Nexus took its gate with it: refuse before draining or popping anything.`
   - Once `rift_a.cleanup()` has run, calling `nexus.remove_rift(rift_a.id)` *also* raises `RuntimeError`, leaving the cleaned husk in `Nexus._rifts_by_id` until `nexus.cleanup()` tears down the entire singleton.
3. **ACL fan-out iterates all `_rifts_by_id` entries unconditionally:**
   - When `acl_b.commit_change()` installs a head configuration on `"frame-b"`, `_on_frame_acl_changed("frame-b")` calls [`Nexus._refresh_rift_projection_sets_for_frames`](../../src/melder/nexus/nexus.py) (`lines 2961–2973`), snapshots `list(self._rifts_by_id.values())`, and calls `rift.list_assigned_frame_names()` on every entry—raising `RuntimeError: Rift has already been cleaned.` at `rift.py:517`.
4. **Current user & agent docs teach `rift.cleanup()`:**
   - [`docs/advanced/nexus.md`](../../docs/advanced/nexus.md) (`lines 30–31`): *"The Rift owns its room. Give the application ownership of the Rift's lifetime and clean it up when the inspection session ends."*
   - [`agents/MELDER_AGENT_OPERATIONS.md`](../../agents/MELDER_AGENT_OPERATIONS.md) (`line 320`): `# Own this session's lifetime: rift.cleanup(), then root/book cleanup when done.`

---

## 4. Competing Hypotheses & Step 2 Escalation Checklist (RAISE to Mark)

1. **First, inspect `tests/`:** Search `tests/` for `remove_rift`, `cleaned outside Nexus`, and `#274` to see what exact behavioral contract existing regression tests enforce!
2. **Present the verified test evidence and ask Mark to rule between:**
   - **Hypothesis A (`Nexus.remove_rift(rift.id)` is the SOLE public Rift retirement verb):**
     Only `Nexus` owns gate draining, `_rifts_by_id`, `_rift_ids_by_name`, `_target_frame_ref_counts`, and orphaned Nexus-frame cleanup (`nexus.py:1450-1460`). Under this ruling: update `docs/advanced/nexus.md` and `agents/MELDER_AGENT_OPERATIONS.md` to teach `nexus.remove_rift(rift.id)`, and optionally have direct `rift.cleanup()` on a still-registered `Rift` either raise a teach-grade error pointing callers to `nexus.remove_rift(rift.id)` or stay internal.
   - **Hypothesis B (`rift.cleanup()` is meant to be user-callable):**
     Either delegate `rift.cleanup()` safely to `self._nexus.remove_rift(self._id)` when registered (respecting `Nexus._lock -> Rift._lock` by calling before acquiring `Rift._lock`!), or skip `rift.is_cleaned` entries inside `_refresh_rift_projection_sets_for_frames`.
3. **STOP & RAISE Step 2 to Mark** before modifying any doc or code.
