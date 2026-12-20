# Component patch: Crystallizer Root - aether_always_present_fields_2026_12_20

## Before
- `RestoreEngine._posture_frame` typed its `posture` parameter `Any`, its docstring explaining that the engine
  lazy-imports runtime surfaces.
- `CrystalLoaderSystem.__init__` annotated its Aether host as `Optional["Aether"]`, quoted, in its signature and its
  field.

## After
- `_posture_frame` takes `posture: AethericFrameConfiguration`, imported under the module's `TYPE_CHECKING` block:
  the runtime import stays lazy, and the annotation is the truthful type.
- `CrystalLoaderSystem` annotates `Optional[Aether]`, unquoted; `Aether` is already imported under `TYPE_CHECKING`
  and Python 3.14 defers annotations.

## State and failure deltas
- None.

## Dependency and ordering
- None.

## Validation expectations
- The crystallizer suites and the full suite pass unchanged.
