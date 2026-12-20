# Component patch: Aetheric Mediator Plane - aether_always_present_fields_2026_12_20

## Before
- `nested_transaction_joiner.py` imported `AdmissionOrchestrator`, `ClaimTable`, `Identity`, `StrategyBuilder`,
  `TransactionSession` and `TransactionType` at runtime, though it only annotates with them.

## After
- Those six imports sit under `if TYPE_CHECKING:`, as the synaptic typing rules default typing-only collaborators to;
  `Cleanable`, its base class, stays a runtime import. Python 3.14 defers annotations, so nothing else changes.

## State and failure deltas
- None.

## Dependency and ordering
- None.

## Validation expectations
- The plane's suites and the full suite pass unchanged.

## Left open
- `Mediator` reads its per-thread session map with `getattr(self._thread_local, "sessions", None)` in four places.
  The attribute is genuinely absent on a thread that never opened a session; whether the map gets a per-thread
  default instead is the owner's decision.
