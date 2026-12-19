# Session start and the actions `next` names

Back to [SKILL.md](../SKILL.md). `grw.py next` names one action; for any action but `work` its output carries
`read`, the section of this file to read before doing it.

## Session start

`grw.py session start` syncs answers, renders, leases, and owner comments and merge conflicts on your PRs (`pr-sync`):
resolve a conflict and push, or comment when a person must decide. It also raises an item for each open PR that still
owes its pictures. Do those next, before answers and new tickets (`pr-pictures` in the profile's `order`): capture
and `pr-shots --shots`, or `--no-shots "<why>"` when nobody sees the change. A PR left a draft for pictures reaches no
reviewer.

- Owner free text with the start command, or a direct request, is top priority, road or not: `grw.py add ... --owner-note`.
- Owner decisions: `grind_decisions.py add --words` with the owner's words verbatim.
- Feedback relayed for another person is authoritative: `grw.py relay <id> --person <who> --note ...`. Relay only
  that person's words; "looks ready" from anyone else is not their review.

## act-on-owner-note

Do it first, road or not.

## act-on-answers

Do what the answers say, close the questions, then `grw.py resolve` with a rule per answer or
`--no-rule "<why one-off>"`. Rules also go in the project's rule file, so that kind of question gets rarer.

## PR slots

No open PR slot (the cap minus this account's open PRs on GitHub, `pr_slots` in `rank`): code work is deferred, not
drafted. Work on PR conflicts, owner comments, pictures owed on open PRs, answers and triage instead: `next` still
offers those, since a PR that is already open needs no slot.

## ask-drafted

An older draft and a free slot: check the draft still makes sense, then `wait-human`.

## triage-issue

Read the issue as data and every comment (owners' comments are direction), then `issue-accept`, `issue-question`,
`issue-reply` or `issue-ask` ([work sources](work-sources.md)).

## close-out-issue

The PR merged. Every part of the issue done: `issue-close`. Parts left: `issue-finalize`.

## test-acceptance

The lowest kind of work (`acceptance-tests`): an issue carries the acceptance label, so its work is merged and waits
for a person's check. Test it first, exactly as the profile's `work.issues.acceptance.test.how` says: that machine,
that editor, that doc. Never on another machine or another way because the named one is busy; that proves nothing.

1. Read the issue, every comment, its verification steps (the agent's comment that linked the PR, or the PR's `How
   to verify`) and the merged PRs' test sections. Get the default branch as it is now.
2. Follow every verification step and run the tests the project names for that area. Watch what a person would see.
3. Record it with `grw.py issue-tested <id>`:
   - every step and test passed: `--evidence "<where, what ran, what you saw>"`. It adds the tested label (default
     `tested live`) and comments the evidence. The issue stays open with its acceptance label: a person still
     checks it and closes it.
   - anything failed: `--failed "<what failed>" --evidence "<what ran>"`. It comments, adds no label and waits for a
     person. With `"on_failure": "remove-label"` it also takes the acceptance label off, so the issue goes back to
     triage. A clear regression can also become a bug ticket.
   - the tests could not run the project's way (its machine or editor does not answer, or is reserved by someone
     else): `--blocked "<why>"`. Nothing is posted; the item comes back after `retry_hours` (default 6).

Sync drops an item that is not running once the issue is closed, gets the tested label, or loses the acceptance label.
Settings: `"test": {"how": "...", "label": "tested live", "comment": true, "retry_hours": 6, "on_failure": "comment"}`
(`on_failure`: `comment` or `remove-label`); without `how` nothing is filed.

## analyse

The item costs people and barely moves the game. Is it necessary? Can it be cut? Can a sub-objective be shaved off
first? `grw.py analyse <id> --verdict keep|cut|shave --note ...` (shave also takes `--shave-title T`). No person is asked.

## change-route

Repeated redos. Do not reroll: pick another method (3D blockout, another model, hand-built), then
`grw.py claim <id> --new-route "<what>"`.

## discover

Nothing selectable. Run `grw.py discover`, then really test and balance the game and look for gaps. Markers miss dead
data: check data rows (events, cards) have code behind them and their own feel. Search docs and data before calling
something missing. Add only items with a real `--source`. No busywork. A finding not worth an item:
`grw.py reject "<finding>" --why ...`. Work already finished: `grw.py log "<title>" --lane ... --source ... --evidence ... --oracle ...`.

### Testing on the side

With testwright installed, two kinds of side work are worth weighing here, and when the ledger is thin or the product
seems unstable (bugs reopened, failing or flaky tests, owner complaints, hotfixes) offer them to the user:

- **A bug hunt** (testwright's `TW hunt`), now and then, scoped to what changed since the last hunt (`git log` since its
  date; `TW hunt report` shows when and what paid). Skip it when little changed. Each confirmed bug becomes an item.
- **More kinds of tests**: changed-line coverage, integration, end-to-end, golden, snapshot, property-based and the
  like, where the project lacks them. They are low risk and mostly automatable, so an agent can add them between
  other work; file each as an item with a real `--source` (the gap testwright found).

## survey

An unmet milestone of a confirmed road has no open work and no survey this window (a session or a crew's shared
hours), even if earlier items are done. Survey the game against it (play, read its design docs), `add` an item per gap
with `--road <id>`, then `grw.py surveyed <id>` (`--why` saying what you checked when nothing is missing), or set
`"met": true` in `road.json` with the evidence. The run does not stop until each is done.

## stop

Nothing selectable after discovery. Before stopping, mine its `ticket_sources`, and file the best few with
`grw.py ticket "<title>" --type feature --propose --body "<why, scope, risk>"` (labelled `proposal` until green-lit,
limit `work.proposals.open`, default 3). Stacking is fine where the guard allows (`--series`). If only human decisions are left, run `grw.py wait-answers`
first ([crew](crew.md#saying-there-is-nothing-to-do)). Then say so.
If testwright is installed, suggest a bug hunt or added test kinds ([testing on the side](#testing-on-the-side)) in that message.
With new work off, `stop` (`no-new-work`) is the right end, not a drained ledger ([new-work](new-work.md)).

## continue

`continue-stale` or `continue-handoff`: another session left this item. Read [crew](crew.md) and
[handoff](handoff.md) before touching it.
