<!-- Structure only: no hostnames, passwords or other private details. Use the name of a private detail, never its
     value. -->

# Design patch: Nexus, a live room

- **Signed off:** The two lines under "Promises" below, by the owner in the chat on 2026-12-30 (#428): a room is
  live, static rooms too, and nothing is shown or used unjudged. The rest is the architect's draft. The same day the
  owner gave the go-ahead for a developer to make the change. The developer's plan and code still go to the owner.
- **Worked in:** nothing yet.
- **Comes from:** #428 and the owner's answers of 2026-12-30. Background in `sdd_nexus.md`, "Where this comes from".
- **Builds on:** `466_sort_the_design_docs` (the Nexus entry) and `419_room_access_rules`.

## What changes

| Line | It says today | It will say |
| --- | --- | --- |
| Promises | nothing | A room is live, static rooms too: what is in a linked world shows in the room and can be used there, under its rules, with no refresh by anybody. What has gone leaves the room, and no call fails because it went. |
| Promises | nothing | Nothing is shown or used in a room before the room's rules have judged it, however new it is. |

**Stays:** every public command and view name. The rules, and how they combine. What a static room may do (D52). A
program may still call `refresh_runtime_projections()`; it just isn't needed. The meld path outside rooms.

## Its checks

| Promise | The check that fails when it's broken, with the expected results | New |
| --- | --- | --- |
| Live | A spell is bound after a room linked the world. The room's next listing has it, and a capability room can fetch it. A static room shows it once it has a live object | new |
| Live | A capability room opens a scope and takes something in it with its next call. It works | new |
| Judged | The same as the first, with the new spell hidden by a view rule: no listing shows it. With commands closed for its world or conduit: nothing fetches it. (That a hidden spell gives no live object is signed and not built, and isn't part of this change) | new |
| Gone | A spell, or a root conduit, ends after the link. Listings succeed and leave it out; asking for it says that it isn't there | new |
| Rules change | A rule is added while the room is open. The next call follows it, as today | stays |
| Threads | One thread binds and ends spells while others read in the room. No read raises, and each shows the spell or doesn't | new |
| Cost | A call on one spell or conduit takes the same time with 10 and with 1,000 spells in the world, and a listing grows only with what it lists. A warm meld outside rooms isn't slower | new |

## From which day it counts

From the change that builds it. Rooms that are open then behave the new way. The guide `docs/expert/agent-rooms.md`
and its examples tell a program to refresh; they change with the code.

## Why

- **The owner wants a room to be a live environment** (2026-12-30), for every kind of room.
- **It replaces** what the work of 2026-09-06 on named lesser conduits wrote down: new and deleted ids need an explicit
  refresh. With that, a capability room can't use a scope that it opens itself (tried on 2026-12-30).
- **How, the architect's proposal:** each thing is judged when a call touches it. Weighed against a refresh after every
  action (25 ms with 1,000 spells against 0.02 ms for a meld, and it replaces the rules under other reads) and against
  a rebuild of the lists at every publication.
