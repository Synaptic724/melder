# Issue boards

Melder keeps two board issues beside Context Compass's records in
`Synaptic724/melder`:

| Board | Issue | What it answers |
| --- | --- | --- |
| Attention Board | #375 | What is being worked now, what waits on the owner, which labels look out of date |
| Plan Board | #376 | The order of work: now, next in line, waiting on the owner, parked |

## Scope

- This file is project guidance. It changes no onboarding, re-onboarding,
  certification or approval requirement in `context_compass/AGENTS.MD`.
- The boards are not Context Compass records. Tickets, their `## Route`
  sections and the `cc-active` label stay the system of record, as
  `context_compass/agent_onboarding/default/general/skills/github/issues_backend.md`
  describes. A board summarizes and links. When a board and a ticket disagree,
  the ticket is right and the board is out of date.

## Read order

When you onboard, re-onboard or pick up new work:

1. The header issue #263.
2. The Attention Board, then the Plan Board. Their bodies are enough; you don't
   need their comment history.
3. Your assigned ticket: its body plus the comments after its promotion stamp.

## Using the boards

- Use them to find work and its order, not to take it. Don't self-assign from a
  board. Take a ticket only on the owner's assignment, with a claim as the
  backend skill describes.
- Don't change priority or order on your own. If you find something more
  urgent, a conflict with the Plan Board's order or a blocker, record it on your
  ticket and raise it with the owner.
- Never keep work state only on a board. Findings, decisions and status go on
  the ticket.

## Keeping the boards current

- Only the board's maintainer edits its body. The maintainer is named in the
  board's footer.
- Anyone else whose change should show on a board (a Route changes status, a
  ticket closes, the owner decides something) posts one comment on that board
  issue:

  ```text
  Board update: <ticket URL> - <what changed, one line> (<ISO-8601 UTC>)
  ```

- The maintainer folds those comments into the body with the same body rule as
  tickets: read the body and its last-edited time, check it again just before
  saving, and read the edit history after saving.
- Each board line names its ticket, and the footer gives the date the Routes
  were read.
- Boards carry the `documentation` label and never a `cc-*` label. Don't add one.
- The repository is public, so everything on a board is public.
