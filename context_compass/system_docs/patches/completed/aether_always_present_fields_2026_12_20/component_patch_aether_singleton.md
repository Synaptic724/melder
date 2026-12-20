# Component patch: Aether Singleton - aether_always_present_fields_2026_12_20

## Before
- `_frame_creation_is_already_admitted` read the plane through `getattr(self, "_aetheric_mediator", None)` and
  answered True for a None plane; it read the LoadGate behind `self._load_gate is not None`.
- `_ensure_frame`, `_ensure_frame_locked`, `_create_frame` and `_create_frame_locked` raised RuntimeError
  "Aether frame registry is unavailable." when `_aetheric_frames` was None, twice in each outer door.
- `acquire_load_authority`, `release_load_authority`, `enroll_load_worker` and `withdraw_load_worker` raised
  RuntimeError "Aether LoadGate is unavailable." when `_load_gate` was None; `acquire_load_authority` snapshotted
  the frames only when `_aetheric_frames` was not None.
- `cleanup` cleaned the LoadGate, the plane, the frames, the Crystallizer, Nexus and the utility system each behind an
  `is not None` test; `cleanup_aetheric_frames` and `_detach_cleaned_frame` returned early for a None registry, and
  `_detach_cleaned_frame` notified Nexus behind `self._nexus is not None`. `cleanup` cleaned its logger last
  behind `self._logger is not None` and `hasattr(self._logger, "cleanup")`, though the logger is always a
  `SafeLogger`, which is `Cleanable`.

## After
- Each of those fields is read directly. `_frame_creation_is_already_admitted` binds the plane with
  `mediator = self._aetheric_mediator`, answers True only for a cleaned plane, False for an open plane session on the
  thread, and otherwise the LoadGate's answer.
- The two RuntimeErrors are gone; the Raises sections no longer list them.
- `_detach_cleaned_frame`'s docstring states its best-effort Nexus notification: a failure is logged and the registry
  entry is still removed.

## State and failure deltas
- None reachable. Every guard tested a state no live Aether is in. After `cleanup` the fields are deleted, so a call
  that reaches one raises AttributeError, with or without the guard.

## Dependency and ordering
- None. `cleanup`'s teardown order is unchanged: the gate, the plane, the frames, the release and spell-id
  registries, the Crystallizer, MutationResearch, the configuration, Nexus, the utility system.

## Validation expectations
- `test_aether.py` loses the three tests that set `_aetheric_frames = None` on a live Aether.
- The frame-door, plane, LoadGate and crystallizer load suites pass unchanged, and so does the full suite.
