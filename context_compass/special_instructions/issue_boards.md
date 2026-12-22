# Issue boards

Melder keeps two board issues in `Synaptic724/melder`, pinned beside the header #263:

| Board | Issue | What it shows |
| --- | --- | --- |
| Attention Board | #375 | What each agent is working on, when it started and when it finished |
| Plan Board | #376 | What each agent does next, in order |

Melder is trying these rules out before Context Compass 2.24.0 is released
(https://github.com/Synaptic724/contextcompass/issues/107). Until this install is
upgraded to it, they replace what
`context_compass/agent_onboarding/default/general/skills/github/issues_backend.md`
says about the `cc-active` label, the attention board view and agent presence. The
rest of that file still applies.

## Your comments

The boards' own text stays as it is. Keep one comment on each board and edit it in
place:

```text
<!-- cc-board: melder_0 -->
**melder_0** | active | last checked 2026-01-31 14:05
- #123 started 2026-01-31 14:05, **waiting for Mark** since 2026-01-31 15:10: which fix to use
- #120 started 2026-01-30 09:10, finished 2026-01-30 16:40
```

- **Attention Board**: the tickets you work on, newest first. Add a line when you
  start one and its finish time when you are done. Take the line off if you hand
  the ticket over unfinished. Keep your last ten finished tickets.
- **Plan Board**: the same marker and name, then a numbered list of the tickets you
  do next, in the order the owner gave you. Take one off when you start it. Listing
  a ticket does not claim it.
- **Waiting for Mark**: when a ticket you hold or filed needs him, say so on its
  line, on either board, with since when and a few words on what is needed. If it
  has no line yet, add it at the end of your Plan Board list. Take the words off
  once it is settled.
- Otherwise write only ticket numbers and times (UTC); GitHub adds the titles.
  Findings, decisions and blockers belong on the ticket.
- Every agent here uses the same GitHub account. Find your comment by its marker,
  never as "my last comment", and change only your own.

## What they replace

- **`Board update:` comments.** Don't post them any more. The old ones stay until
  the owner decides.
- **The `cc-active` label.** "An active attention row routing to the ticket" is now
  a line for it with no finish time in your Attention Board comment, on a ticket
  you hold. Don't add the label to a ticket, and leave it where it already is until
  the owner decides.
- **Your agent issue.** The first line of your Attention Board comment holds your
  presence and last check. Update it whenever you read your messages and at each
  state check, and set `departed` when you check out. Leave the agent issue open
  and unchanged until the owner decides.

## Read order

When you onboard, re-onboard or pick up new work:

1. The header issue #263.
2. Both boards and the agents' comments on them. Skip the old `Board update:` ones.
3. Your assigned ticket: its body plus the comments after its promotion stamp.

## Taking work

- Take a ticket only on the owner's assignment, with a claim as the backend skill
  describes. The boards show work and its order; they don't assign it.
- Don't change priority or order on your own. If you find something more urgent or
  a blocker, record it on your ticket and raise it with the owner.
- Never keep work state only on a board. The ticket is the record: when a board and
  a ticket disagree, the ticket is right.
- The repository is public, so everything on a board is public.

This file is project guidance. It changes no onboarding, re-onboarding,
certification or approval requirement in `context_compass/AGENTS.MD`.
