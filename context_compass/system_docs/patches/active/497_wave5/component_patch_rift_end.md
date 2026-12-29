<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Docs patch: AR Runtime: one way to end a registered Rift

- **From:** commit 752c68028 (Melder 0.2.8364). Not built.
- **Built from:** the plan of wave 5 on #497, approved by the owner on 2026-12-29 with all four recommendations.

Components: "Component: AR Runtime Surface"; flow "Nexus.remove_rift"; `src_architecture.md` "Rift teardown".

## Behavior
- "Not kept today: ... a direct `rift.cleanup()` leaves the Rift registered, so `remove_rift` refuses it and rule
  changes on a shared frame fail (run)" and "`Rift.cleanup`, which drains nothing"
  after: `Nexus.remove_rift` and `Rift.cleanup()` go through one internal step of Nexus (#495).
- In the frame modes `single` and `one_per_workspace`, a frame that Nexus made ends with its last room, by either call.
- A Rift that was never registered cleans itself. `Nexus.cleanup` cleans its Rifts as before.

## Interface
`Rift.cleanup()` now waits for the threads inside, up to `projection_refresh_gate_timeout_seconds`; a second call
returns; it works while Nexus is deactivated.

## Unknowns
None; ordering and failure are in the code description.
