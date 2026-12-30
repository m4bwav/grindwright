# Changelog: grindwright

Related: [LEARNINGS.md](LEARNINGS.md).

A pull request never writes here: it adds `changes/<branch>.md`, and the version workflow folds it in under the next version on merge ([changes/README.md](changes/README.md)).

## Unreleased

## 0.33.0 (2026-12-30)

- A profile can split the lanes between computers: `machines.<name>.lanes` or `skip_lanes` (a bare list of lanes counts as `lanes`). `next` defers what is another computer's, and `doctor` names a computer or a lane that does not exist. Reason: issue 143, the computer without the art lane was offered the art items first, every time.
- `skip` refuses a ledger item and a key that no scanned line has. Reason: issue 143, it answered ok and changed nothing.
- With PR slots on, `wait-human` takes what `next` offers: it refuses at the review cap only when no PR slot is free either, and never for a PR that is already open. Reason: issue 144, `next` counted open PRs and `wait-human` ledger items, so a drafted item was offered and refused in a circle, and only `--force` ended the session.
- A refused `session end` (and `session check`) lists everything that keeps the session open under `blockers`, by kind. Reason: issue 152, each refusal named one item, and it took 15 calls to see them all.
- A close-out goes back to waiting when an open PR names the issue by now, and picture, image-link and conflict items are dropped once their PR has merged or closed, and raised anew when it is opened again. `next` and `session end` look again before they offer one, at most every two minutes for `next`. Reason: issue 152, such items stayed selectable until someone cleared them by hand.
- An agent's own comment is no owner review any more when it was posted through the owner's account: `pr-sync` and `issue-sync` know the lines grindwright, askwright and agents open with. An askwright answers comment still counts until its "answers applied" note follows. Reason: issue 152, eight review items in one night came from the agent's own posts.
- `issue-pr` on an item that came back for close-out clears that mark, so the merge of the new PR offers a new look. Reason: found on the way, the second merge was never noticed.

## 0.32.4 (2026-12-30)

- references/engine-verify.md: the second Play in one Unity editor can start with the values of the first, so a reading that counts comes from a freshly started editor. Reason: since Unity 6.6 static fields live on by default, and serialized fields of ScriptableObject assets always did (measured in unity-agent, references/play-state.md).

## 0.32.3 (2026-12-23)

- A time limit ends the whole command: `product-scan` (npm and the project's own commands) and the token meter end everything they started and go on. Reason: only the shell or `npm.cmd` was ended before; on Windows the call then waited until the program behind it was done, however long that took.
- `product-scan` names under `problems` every command that gave no answer: npm without its registry, `npm view` for a package it cannot find, a command of the project that failed without a deprecation warning (not found, ended at its limit, or broken). Reason: npm reports its own failure as JSON too, and a scan without a network read as "nothing outdated, nothing vulnerable, nothing deprecated". The name of a command with "deprecat" in it no longer counts as a warning.
- `product-scan` looks up the packages that a workspace uses, and asks each version once. Reason: in the folder of a workspace `npm ls` names the workspace itself and what it uses one level down, so deprecated packages there were never found. The project's own packages and those from git are left out: no registry knows them.

## 0.32.2 (2026-12-23)

- `chaining.md`: the example of a run that defers its top item reads without a project's name. SKILL.md's Maintenance section says where the research, change and test records are. Reason: this repository names no real game.

## 0.32.1 (2026-12-22)

- `grind_decisions.py`, `grind_index.py` and `grind_report.py` say in `--help` what each of their seven commands does; a test keeps it that way for every script. Reason: an agent that reads the list had to open the source to pick a command.
- `grw.py handoff` reads a repository without optional git locks. Reason: its git calls stop after 60 s, and a `git status` stopped on a busy disk leaves `index.lock` behind, which blocks the next commit.

## 0.32.0 (2026-12-22)

- `issue-tested --failed` can take the acceptance label off: set `"on_failure": "remove-label"` in `work.issues.acceptance.test`, and a failed acceptance test comments, removes the label so the issue goes back to triage, and drops the test item. The default, `comment`, keeps the old behaviour (comment only, label left on). Reason: owner decision 2026-12-18 on how a failed acceptance test should be handled.

## 0.31.1 (2026-12-22)

- `pr-sync` asks GitHub again, up to 4 times 5 s apart, for any open PR whose mergeability reads unknown, and raises its conflict in that same sync. Before, an unknown PR waited for the next sync, and in a run whose only sync is `session start` that meant never: right after the base branch moves every PR reads unknown, so a night's run raised none of eleven real conflicts. Reason: owner report 2026-12-13.

## 0.31.0 (2026-12-22)

- `grind_loop.py` tells every session when it will be killed (`--session-minutes` or `--max-hours`) and an earlier time from which it starts nothing new, records where the item stands, commits and ends. The gap is a tenth of the session's time, 2 to 15 minutes; `--wind-down MINUTES` sets it and 0 leaves the paragraph out. Reason: the session still running at the limit was killed mid-step without having known the limit, so its work stayed uncommitted and HANDOFF.md stale. Idea from the design notes of fractal (plasma-ai/fractal, Apache-2.0), written fresh.

## 0.30.1 (2026-12-22)

- RESEARCH: a note on TimeTravelContainer (arXiv 2611.32255), a runtime that forks a warm tool session for each attempt. Reason: it backs the warm worktree pool in engine-verify.md, and its own table shows that a warm start gains nothing for a single attempt.

## 0.30.0 (2026-12-22)

- `grind_loop.py` marks a pass whose background work was cut. `claude -p` drops subagents and workflows after 10 idle minutes, prints `Background tasks still running` on stderr and exits 0, so such a pass looked complete. It now carries `cut` with that line in the run file, the report says "background work cut", and `--log` names the variable that moves the cap. How a pass counts toward progress is unchanged. Reason: R-20261221-1.

## 0.29.2 (2026-12-21)

- Run report: the session's last message lists the decisions nobody asked for, most important first. Because agents disclosed about half of theirs in a published study (https://openai.com/index/human-oversight-of-ai-research). `references/chaining.md`.

## 0.29.1 (2026-12-21)

- `chaining.md`: exit 0 from `claude -p` does not mean background work finished (the 10-minute cap, the stderr line to search for, the variable that moves it), what exit 1 from an unchecked auto mode action means, and where a usage-limit wait shows in `stream-json`. Reason: scheduled research refresh, R-20261221-1 and R-20261221-2.
- `loop.md`, "Oracle ladder": scripted play covers a mid-game and an end state, not only the opening. Reason: R-20261221-3.

## 0.29.0 (2026-12-21)

- `grw.py pr-lesson`: every PR merged in a session gets a lesson triage (already harvested, smooth, lesson, kept-private) before `session end`, as the lowest-priority step: only once nothing else is selectable, skipped by `--force` or a usage-limit pause. PRs with several pushes or review rounds mean the first attempt was wrong; their lesson lands in a plugin, or in the project's own docs when it would give away product specifics. Uses harvestwright's `hw.py own --pr`. Reason: owner request; lessons from back-and-forth on merged PRs were being lost.

## 0.28.1 (2026-12-12)

- `discover` and `stop` now point at testwright: a periodic bug hunt scoped to changes since the last hunt, and adding test kinds the project lacks (coverage, integration, end-to-end, golden, snapshot), offered to the user when there is little to grind or stability is suffering. Before, grind sessions never considered either. Reason: owner request 2026-12-12.

## 0.28.0 (2026-12-11)

- Acceptance tests, the lowest kind of work. With `work.issues.acceptance.test.how` set, `issue-sync` files one item for each open issue waiting for acceptance, and `next` offers it last (`acceptance-tests` in `order`, after everything else; no PR slot needed). The agent tests the merged work where and how `how` says, then `grw.py issue-tested <id>`: a pass adds the tested label (default `tested live`) and comments the evidence; `--failed` comments what failed and adds no label; `--blocked` posts nothing and tries again after `retry_hours`. It never closes an issue or removes a label. Before, issues waiting for acceptance got no check until a person opened them. Reason: owner request 2026-12-10.

## 0.27.0 (2026-12-10)

- Only a PR with a visible change owes screenshots, and nothing decides that silently. A visible lane or a plainly visible changed file (pictures, UI markup and styles, scenes, prefabs and the like, plus the profile's new `visible_paths`, for the folders of UI built in code) settles it towards pictures: such a PR opens as a draft until it has them and cannot pass `--no-shots`. For every other PR the agent says which it is: `--shots <files>`, the new `--shots-later` (a draft until `pr-shots` adds them), or `--no-shots "<why>"`, which opens it ready for review with the reason shown. `issue-pr` and `pr-shots` refuse a PR that says none of the three. `pr-sync` turns back into a draft only a plainly visible PR; any other stays in review while an item asks what it shows. Before, `issue-pr` without a flag drafted every PR on every lane, so build configuration waited for pictures. Reason: the owner's answer on PR 136 (2026-12-06), "If it's a change that is not visible, it is exempt", and in the same answer that a PR with a visible change "isn't ready for review (Draft) until it gets screenshots up".
- `pr-sync` also files a pictures item for a draft that still owes them, once the session that opened it is no longer working it. Before, such a PR was skipped for having a Screenshots section, so no later session was handed the capture and the draft waited until someone noticed.
- Pictures owed on an open PR are a kind of work of their own in the order, `pr-pictures`, right after `pr-conflicts` and `pr-comments`. Before, those items ranked as `other`, behind every answer, handoff and ticket. A profile that lists its own `order` adds `pr-pictures` where it wants it; left out, it follows the listed ones.
- With no open PR slot, `next` still offers work on a PR that is already open: conflicts, owner comments and owed pictures. Before, the selector deferred them with the new code, though its own message said to do them, so a project at its cap never got to them.
- `SKILL.md` and `loop.md` state the rule in the owner's words and say what counts: what a person sees on screen, code included; not build configuration, platform support, refactors, tests, docs or CI.

## 0.26.0 (2026-12-08)

- PR pictures are uploaded as attachments with `gh --attach` instead of committed. `issue-pr --shots` and `pr-shots --shots` copy each file to a scratch folder under a safe name, reference it inside the `Screenshots` section and run gh with `--attach`, which uploads it and rewrites the reference in place; URLs are linked as given. Before, shots had to be committed under `pr-media/<item>/` on the PR branch, so they reached main, and were linked by `blob/<sha>/...?raw=true`. A shot is now refused when the file is missing or older than the branch's last commit (`--allow-stale` keeps an old one), and when gh is older than 2.99.0, which cannot upload. loop.md and SKILL.md say to upload pictures, comments included (`gh pr comment N --attach FILE`), and never commit them. Verified live on gh 2.106.1: relative, absolute and Windows paths in a body read from stdin are rewritten in place. Reason: owner request 2026-12-06.

## 0.25.1 (2026-12-06)

- pr-sync now checks every open agent PR for missing pictures, not only the PRs that moved since the last sync. Before, a PR opened before the pictures rule and untouched since was never drafted or given a pictures item. The check reads only the PR list, so it costs no extra calls. Reason: owner report 2026-12-06, a ready PR with no pictures.

## 0.25.0 (2026-12-06)

- A session waits for answers before it stops on human decisions alone. New `grw.py wait-answers` runs askwright's `ask.py status <set> --wait-done --claim` for every set the waiting items name, all at once, so the set's page says the agent is waiting and the person's All done (with Continue with agent ticked) hands the answers to this session. The first set back done ends the call and the other waiters are stopped by their own PIDs. One call waits at most 9 minutes, under the 10-minute cap on a foreground tool call; the agent calls it again until it says `answered` or the wait is spent. The overall wait is the new profile key `answer_wait_minutes` (default 120 minutes, at most 1440, 24 hours, per the owner's answers; 0 turns it off, `--minutes` overrides), counted from the first call and kept in the session file. Claimed answers are synced in and the session goes back to step 2; a refused claim, a spent wait or no item on a set stops as before. It refuses while anything is selectable, so it never replaces switching lanes, and it holds the state lock only to read and write, never while waiting. `session check` names the wait while it is due. `grind_loop.py` adds `answer_wait_minutes` to `--session-minutes`, so a waiting session is not killed as hung; `--max-hours` still bounds it. SKILL.md, crew.md, asking.md, loop.md, tokens.md, chaining.md and profile.md say so. Reason: owner request 2026-12-06: no grindwright session was ever still there to take the answers, so the page never offered the waiting mode.
- A PR waits as a draft until it shows the finished work. `issue-pr` without `--shots` now opens the PR as a draft with a `Screenshots: owed` section instead of refusing; the item stays with the agent, no person is asked to look, and the verification steps are held (`verify_owed`). `pr-shots --shots` marks the PR ready, writes the held steps and names the `wait-human --pr N` that follows. A repository without draft pull requests gets an open PR held back from review the same way. An agent that cannot capture asks the owner how on askwright (`wait-human --set`) and the PR stays a draft. `--no-shots` is refused on visible lanes, in `issue-pr`, `pr-shots`, `done`, `hold` and `log`; lanes that are not visible keep it for changes nothing on screen shows. `pr-sync` also turns each open agent PR it files a pictures item for back into a draft (`gh pr ready --undo`), unless it is already a draft for another reason, and `pr-shots` marks it ready again. Reason: owner answers 2026-12-06 on the PR 136 decision page: refuse `--no-shots` on visible lanes until agents take screenshots reliably, keep such PRs as drafts until they have them, ask on askwright when capture is impossible.
- SKILL.md from 2,573 to 1,844 tokens, read on every use. What each action `next` names says to do moved to the new `references/actions.md` (session start detail, the act-on, triage, close-out, analyse, change-route, discover, survey and stop sections, PR slots, continuing another session's item), with the discover, survey and PR-slot sections of `loop.md`. `next` now returns `read` (`references/actions.md#<action>`) for every action but `work`, so the detail arrives when it applies; a test fails when the selector names an action with no section. One-time project setup moved to `profile.md` ("Set up"). Rules a gate already enforces with its own message left SKILL.md (`--person` names, `--provenance`, the new-work-off note). The review-cap, real-guess, no-busywork and PR screenshot rules stay in SKILL.md. `work-sources.md`'s stale-picture section moved to `loop.md` beside the screenshot rules, so every budget row is green. Reason: owner request 2026-12-06 to load fewer tokens every time.
- Every PR shows its finished work. `issue-pr` now refuses to open a PR without `--shots <files>` or `--no-shots "<why>"`, on any lane. Shots go inline in a `Screenshots` section of the PR body, linked to the pushed commit (`blob/<sha>/<path>?raw=true`); `--no-shots` puts its reason there. Each repo-relative shot must be on the pushed branch (else its link shows nothing) and committed no earlier than the branch's last change outside `pr-media/` (else it shows an earlier state); `--allow-stale "<why>"` keeps them. New `pr-shots <id> --pr N` writes or replaces that section on any open PR. `wait-human --pr N` and `issue-verify`/`pr-verify --ready` refuse a PR whose body has no picture and no `Screenshots` section. For PRs already in review, `pr-sync` files one owner-driven item (`shots_of`) per open agent PR whose body shows neither, on the read it already makes; `pr-shots` finishes it, `work.prs.shots: false` turns it off. SKILL.md carries the rule in the loop's finish step. Before, screenshots were required only by `done` and `hold`, only on visible lanes, and an issue's PR goes `issue-pr` then `wait-human --pr`, so it never met that check: a UI-scaling PR went to review with no pictures and "compiled, not run" as its evidence. Reason: owner request 2026-12-06, after seeing few screenshots on agent PRs.

- A claim no longer outlives its work. A claim was given back only by `done`, `drop` or `session release`, or by the next session start on the same computer; moving an item to review (`wait-human --pr`) kept it, so every item waiting on review held a `grind-claim/<key>` branch with no PR until that computer ran again, and for good if it never did. An owner found such a claim branch beside the item's own open PR, and the host offering to open a pull request for it. Now a check after every command gives the claim back from any item that went to `waiting-on-human`, `waiting-on-machine`, `drafted`, `done` or `dropped`, whichever command moved it, and `remote_release` stops retrying a claim that is no longer its session's. During review the open PR is the lock: `claim` refuses an issue that an open PR other than the item's own names as its work (the acceptance pass's title and keyword match), `sync` marks such items `held_pr` (`remote.in_review`) and `next` defers them. Every `sync` deletes claims whose lease ran out more than an hour ago, whichever computer made them (`remote.swept`); an expired claim protects nothing, and the handoff note lives on the item and the issue. Claims live at `refs/grindwright/claims/<key>`, not under `refs/heads/`, so the host never lists them as branches or offers a PR for them (create, read, fast-forward, delete and the duplicate-create 422 checked on GitHub 2026-12-03). Legacy `grind-claim/<key>` branches are still read and honoured, moved when claimed again, and swept. `references/machines.md` also asks for the host's automatic deletion of merged branches, since the person merges the PRs. Reason: owner request 2026-12-03.
- A merged `Part of #N` PR no longer labels the issue ready for acceptance. The acceptance pass counted any claim, so one piece merged and nothing open was read as finished: a skill change "Part of" an art issue, a regression test "Part of" an unapproved bug, and the first step of a tracking issue all got the label with the rest of the work never started, and the label then held each issue out of the work queue. A `Part of #N` (or `Part 2 of #N`) in the body now wins over the title; the issue waits for a merged PR that claims the whole of it (`Moves #N to <label>`, a closing keyword, refs, or the title alone), and the report lists it under `parts_only`. Reason: owner report 2026-12-04, three issues labelled with no work done.
- An item that issue sync finished only because its issue was closed comes back when the issue is open again. Before, a `done` item was skipped forever, so an issue a person reopened after checking it, or one a short read of the open list took for closed, was never picked up again; one ledger held 150 such items for open issues. It returns as `ready` and untriaged (held as usual if a label holds the issue), keeps the old ending as a checkpoint note, and the report lists it under `revived`. Items finished by the agent's own `done` are left alone. Reason: same report.
- SKILL.md again carries the asking rules every session needs: past a person's review cap ask nothing and do other work; every question has a real guess; no busywork in discovery. 0.24.1 moved them to `references/asking.md`, which is read only before asking, so the review-cap rule (graded by the `trap-cap` and `value-cap` evals) was out of sight when it applies. Shorter wording elsewhere keeps SKILL.md under 2,500 tokens. Reason: found while resolving the conflicts of PR 132, whose own compaction 0.24.1 had already done.
- Change files. A pull request no longer edits the top of CHANGELOG.md or the version: it adds one file, `changes/<branch>.md` (`bump: patch|minor|major`, a blank line, then its entry as `- ` bullets). On every push to main that brings change files, the new `version` workflow runs `python scripts/bump.py --release`: it takes the largest bump waiting, sets the next version in `.claude-plugin/plugin.json`, `plugin.json`, `VERSION` in `grw.py` and `metadata.version` in SKILL.md, puts every entry under the new heading in CHANGELOG.md, deletes the files, pushes one commit to main, tags it `vX.Y.Z` and publishes the GitHub release with that section as its notes. `python scripts/bump.py` checks that the copies agree, the change files are well formed and nothing was written under `## Unreleased`; CI runs it on every pull request. The entries that were under Unreleased moved to `changes/before-change-files.md`. Reason: owner request 2026-12-06, after PR 138 conflicted on CHANGELOG.md again; idea and shape from askwright's change files.

## 0.24.2 (2026-12-05)

- The size budget counts only what an agent reads. The installed-folder KB row is now "readable markdown in skills/, KB" (.md and .txt under skills/, evals and fixtures excluded; green 150, yellow 250, 105 KB today). Raw installed size, tracked repository size and the largest file under skills/ are info rows: printed, never yellow, red only past an accident ceiling (installed 5 MB, repository 20 MB, any file under skills/ 1 MB). No skill content changed.

## 0.24.1 (2026-12-05)

- SKILL.md back under its 2,500-token green line (3,497 to 2,500): "What to ask, and when" moved to `references/asking.md` (a two-line summary stays), the discover, survey and stop details and the PR-slot rule to `references/loop.md` ("Discover and survey", "PR slots and drafts"), the plugin-per-lane list to `references/plugins.md`, the "Other sessions" detail to `references/crew.md` ("In short"); the read-on-demand list keeps only references not linked elsewhere. Reason: size budget review 2026-12-05. The installed folder (485 KB) and repository (1,135 KB) stay yellow: the folder is the scripts themselves.
- Every open agent PR is listed in its issues' Development sections, however it was opened. `pr-sync` (and so `session start`) links each open PR of the agent to every issue its body claims with a keyword (`Moves #N to <label>`, `Refs #N`, `Part of #N`, `Closes #N`), through the same `addCloseIssueReferences` call `issue-pr` uses; a plain `#N` is only a mention, which GitHub shows on the issue's timeline and never under Development. Each claim is linked once and remembered in `pr_watch.json` (kept through `--full`); a failed link is tried again on the next sync. The report carries `development`. The loop in SKILL.md now names `issue-pr` as the way an issue's code goes up, never `gh pr create`. Before, only `issue-pr` linked, and agents that opened PRs with `gh pr create` left every issue's Development section empty. As before, with acceptance labels on, the repository's *Auto-close issues with merged linked pull requests* must be off, or merging a linked PR closes the issue. Reason: owner report 2026-12-02 that agent PRs were missing from the issues' Development sections. A PR `issue-pr` already linked is recorded in the watch file, so `pr-sync` does not link it again; the claim keywords live in one pattern (`claim_pattern`) shared by `claims_issue` and `claimed_issues`. SKILL.md: the `issue-pr` call moved into the command list, and a few reasons were cut, to keep SKILL.md under its 3,500-token budget.
- Verification steps. `issue-pr` now takes `--verify "<step>"`, one per step a person follows to check the change and what they should see, and refuses to open the PR without a real one. New `work.issues.verification` says where they are written: `"issue"` (default, in the comment that links the PR), `"pr"` (a `How to verify` section in the PR body), `"both"`, or `"none"` (no steps asked for or written). New `issue-verify <id> --verify ...` replaces the steps after a review fix or a redo, editing the issue comment and the PR body in place, and adds them to a PR opened earlier. Every update of the PR ends with a look at the steps: `done` on an owner-review or merge-conflict item, and `wait-human --pr N` on the issue's item, are refused (the refusal prints the steps) until `issue-verify` replaced them or `--steps-hold "<what you checked>"` confirmed them. The close-out and acceptance comments link the steps, and the ledger item keeps them in `verify`. Before, the PR said what the agent had checked, and the person had to work out how to check it themselves. Reason: owner request 2026-11-30, with the ticket as the preferred place.
- Verification steps are written when the PR is ready for review, never on a draft. `issue-verify` on a draft is refused; `--ready` marks the PR ready (`gh pr ready`) and then writes them. `wait-human --pr N` is refused for a ready PR that has no steps yet, and asks for none while it is a draft. Reason: owner answer 2026-11-30: the steps belong to the moment a person is asked to look, the first time and after each round of changes, not to the PR being opened.
- A PR with no issue follows `verification` too. New `pr-verify <id> --pr N --verify ...` writes the `How to verify` section into the PR body for `"pr"` and `"both"`; `"both"` also comments once on the PR that no issue is assigned; `"issue"` and `"none"` write nothing. `wait-human --pr N` on such an item is refused until the steps exist (`"pr"`, `"both"`). A project with no `work.issues` sets `verification` in `work.prs`. Before, only PRs opened through `issue-pr` had steps. Reason: owner answer 2026-11-30.
- Close-out works through `session start`. The full sync finished an issue's item the moment its PR merged, before issue sync ran, so `close-out-issue`, `issue-close` and `issue-finalize` were never offered and an issue its PR did not close stayed open with nothing following up; the test ran `issue-sync` alone and missed it. Issue sync now owns the PR of an issue's item: merged and no open PR names the issue gives the close-out, merged with the issue closed finishes the item, closed without merging sends it back with a note. With acceptance labels on, the close-out look comes first and `issue-close` does the labelling, so the issue gets one comment. Reason: review of 0.24.0, probe on a merged PR.
- Merged means on the default branch. `sync` and the close-out check accepted a PR merged into a stacked branch as finished. Such a PR now keeps its item waiting (`not_on_default`, and `waits_for` says so) until the merge commit is on the default branch. Reason: the acceptance pass already checked this; the other two paths did not.
- Shots stay evidence across claims. The 0.24.0 freshness check compared a shot with the latest claim, so a shot taken before a handoff, a pause or a dead session was refused as stale. It now compares with the first claim of the round of work (`began` on the item); `done` and `redo` end the round. Reason: probe, second claim then `done --shots` exited 2.
- A `gh` call that hangs for 90 s, cannot start, or answers with something that is not JSON is a refusal (`GhDown`), not a crash of `session start`: that lane reports `error` and the rest of the sync goes on. No answer is never read as a missing file, so an outage no longer raises stale-picture items.
- A sync reads only what moved. An open agent PR cost at least 9 `gh` calls on every session start, changed or not. Now the open PR list, the login, each PR's detail and its comments are fetched once per run and shared; comments and pictures are read only when the PR's `updated_at` moved, mergeability only when its head or the base branch tip moved; every PR is read again after 24 hours, and `pr-sync --full` reads all now (`pr_watch.json` in the state folder). An unchanged PR costs no calls. The open PR count behind `pr_slots` is kept for two minutes (`slots.json`), renewed by every sync and dropped by `issue-pr`: before, every `next` and `rank` made two calls. Not yet run against GitHub: the skip relies on `updated_at` moving with comments and reviews.
- Less to read. `session start` prints the waits as counts per person and leaves out what did not move; `grw.py sync` and `WAITING.md` keep the full list. `rank` prints the top 10 ranked and deferred items with totals (`--top N`, `--all`); `next` and `session check` cut a long deferred list the same way. Output is one line of JSON; `--pretty` before the command indents it, and `"pretty": true` in the profile makes that the project's default (`--no-pretty` gives one line again), so a person who reads the output by hand sets it once. Measured on a synthetic ledger with 30 waiting items: `session start` about 1,200 tokens before, 310 after; `rank` 3,080 before, 670 after. With 80 waiting and 230 items: 2,560 to 310, and 11,450 to 670.
- `grw set ID blocked_by=...` now refuses a value that can never clear: not a list (a bare id was stored as a string), the item itself, an unknown id, or a dependency cycle. `grw doctor` lists the same problems for the whole ledger under `dependencies`. Before, `set` accepted A waits on B, B on A; both items were deferred forever and `next` said nothing was selectable (held-out 3-cycle: 3 value-3 items starved, now refused and `next` returns work). Reason: harvest gh-claude-task-master, idea from Task Master's dependency validation (eyaltoledano/claude-task-master, MIT with Commons Clause, so idea only), written fresh.
- `grind_loop` treats a pass as a usage limit when its JSON result says `is_error` and the text names a limit, even with exit 0. Before, only a non-zero exit counted, so such a pass was taken for a session that changed nothing. Reason: research refresh 2026-11-30 (R-20261130-2).
- chaining.md: the usage-limit line now names Claude Code's retry watchdog variables and how they interact with `--session-minutes`. Before, it said the behaviour was undocumented. Reason: research refresh 2026-11-30 (R-20261130-1).
- A PR for a tracked issue is always listed in the issue's Development section. With acceptance labels on, or for a PR into a branch other than the default, where no keyword links it, `issue-pr` links it by hand (GraphQL `addCloseIssueReferences`); the body still says `Moves #N to <label>`. No setting turns this off. The result carries `development: linked`, or `not linked:` with the error; a failed link never stops the PR. GitHub lists only closing references under Development, and merging one closes the issue unless the repository's *Auto-close issues with merged linked pull requests* is off; no API reads that setting, so it is turned off with acceptance. The PR title plays no part. work-sources.md no longer says no setting needs changing. Reason: owner report 2026-12-01 that acceptance-mode PRs were missing from the issues' Development section.

## 0.24.0 (2026-11-28)

- `grw done`, `hold` and `log --shots` check the files: each shot (relative to the repo; URLs skipped) must exist and have a modification time after the item's claim (`claim` now stamps `started`). Missing or older files are refused with the list; `--allow-stale "<why>"` keeps them and records `allow_stale` on the item. Before, a typo or an old picture passed as new evidence. Reason: harvest mm-evidence-manifest-check, idea from majidmanzarpour's evidence manifest checker (threejs-game-skills, MIT), written fresh; only the existence and freshness part was taken.

## 0.23.3 (2026-11-28)

- `grind_loop.py --finish-at F` (0 < F < 1): once F of `--max-sessions` or `--max-hours` is spent, the rest of the run is `--no-new-work` and only finishes what owners raised; the result names the switch pass (`finish_from`). Reason: harvest, a long agent-built game run whose meter switched to wrap-up at 95%.

## 0.23.2 (2026-11-28)

- Optional `meter` profile setting: a shell command that prints the token meter's reading. When set, every line grw.py writes to events.jsonl carries it as `mark` (read once per command run), so each milestone and decision shows how far into the spend it happened. Off by default. Reason: harvest, a long game-dev run log stamped with the meter reading.


## 0.23.1 (2026-11-28)

- New `scripts/grind_decisions.py`: append-only decision log (`decisions.jsonl`, ids D001...) that keeps the owner's sentence word for word; `build` writes DECISIONS.md newest first, `check` exits 1 on a hand edit or a stale file. Before, `--owner-note` stored only a boolean and the owner's words were lost. Reason: harvest, owner-verbatim decision log.


## 0.23.0 (2026-11-28)

- loop.md batch cycle: one-line naming rule for preview sheets put to the owner (number, subject, reading order, the agent's first choice, score against earlier picks). Reason: harvest preview-sheets-to-owner 2026-11-28 (a shipped previews folder read as file names only, with the developer's permission); the sheets already exist, only the naming convention was missing.
- With acceptance labels on, an issue carrying the label is not work: `issue-sync` takes no new item from it and holds a known one that could be started, as a human-only label does; taking the label off sends the item back to triage. `issue-sync` also reads every page of open issues; before, it read the first 100, so a tracked issue past that looked closed and its item was marked done. Reason: owner request 2026-11-26.
- With acceptance labels on, `issue-pr` opens the PR with `Moves #N to <label>` (the configured label, default `ready for acceptance`) instead of `Refs #N`, and the commit refusal suggests the same wording. `issue-acceptance` counts the phrase as a claim. No closing keyword means no repository setting has to change. Reason: owner request 2026-11-26.
- `issue-pr` refuses, with acceptance labels on, a branch whose commits carry a closing keyword (Fixes/Closes/Resolves #N) and lists them: a keyword in a commit closes the issue when it reaches the default branch even when the PR says `Refs`. Reason: owner request 2026-11-26, after parked branches were found with `Fixes #N` in their commits.
- No code without an open PR slot. `rank`/`next` count this account's open PRs on GitHub (`pr_slots`: the cap is `work.prs.cap`, else the first greenlighter's `review_cap`) instead of the ledger's waiting items, which go stale. With no free slot every `work` item and every `ask-drafted` is deferred, so the session works on PR conflicts, owner comments, answers and triage. The `draft` action is gone: past the cap an item no longer gets built and parked on a branch with no PR. Without a repository or cap the ledger count still applies, and past it the item is deferred. Reason: owner request 2026-11-26: branches of finished code were piling up with no PR to review them.
- Acceptance labels are the gate before an issue closes. With `work.issues.acceptance` on, `issue-pr` writes `Refs #N` instead of `Closes #N`, so merging leaves the issue open for the label and the owner closes it after checking; work-sources.md says the same for an agent's own PR text and commit messages and names GitHub's auto-close setting. `issue-acceptance` now reads every page of open issues and closed PRs (it read only the first 100 of each, so on a busy repository older merges were never seen), and a PR merged into a stacked branch counts only once its merge commit is on the default branch (`not_on_default`). Reason: owner request 2026-11-26: issues closed on merge before anyone had checked the work.
- engine-verify.md: performance baseline from day one (scripted run, golden metrics, nightly compare with history via testwright `tw.py perf`). From the 2026-11-22 harvest of r/ClaudeGameDev 1y2w5yy.

## 0.22.0 (2026-11-23)

- Data UI on the run report and the live status page (owner request 2026-11-23: loading indicators, paging and data-presentation best practice on every internal page). New shared `scripts/report_ui.py`: "Generated" stamp (relative, absolute in the title), sortable headers with aria-sort, sticky headers, right-aligned tabular numbers, filter, paging (page size, prev/next, "showing X-Y of N", page in the URL hash), long evidence that expands, empty states that say what to do next, focus rings and reduced motion. The status page shows a loading state, keeps the last data with a Retry button when the server stops answering, and keeps page, filter and sort across its 15 s redraws. Screenshots moved into the item's row so paging never splits them. Without JS every row still shows.

## 0.21.0 (2026-11-21)

- Appetite and shaping (Singer, Shape Up, ch. 3, 8, 13): `add --appetite N --problem "..."`; a `redo` once claims reach the appetite marks the item `appetite_blown` and `claim` refuses it (code `appetite-blown`) until `analyse` or `--new-route` reshapes it. `add` warns on grab-bag titles, `claim` warns on an unshaped L item, `checkpoint --hill up|top|down` returns `stuck_uphill` after three ups. All opt-in: items without an appetite behave as before. Details live in references/loop.md (Appetite and shaping) to keep SKILL.md under its token budget. Reason: books round 7, track 68. Dropped: chowder and iceberg limits, cool-down lane, nice-to-have `~` children, triage "when not what" (untestable as script checks or already covered by `analyse` and owner-notes-first).

## 0.20.1 (2026-11-20)

- references/engine-verify.md: web games get a random-input soak, `tw play dist --monkey` over several seeds (threewright 1.10.0), and each crash or stuck run becomes a bug item with its seed and trace. Reason: technique-harvest, arXiv:2610.33106 (VibeGame).
- Testing lane (references/loop.md): level data validated at load with descriptive errors, solution steps per level replayed by a test as a solvability check, and a level without solution steps counts as a test gap. All unattended work. Reason: technique-harvest, a commercial web puzzle game demo (our own words, no code).

## 0.20.0 (2026-11-18)

- `next` picks work in a configurable order, the profile's `order` (references/profile.md). Default: the owner's session-start note, merge conflicts on the agent's open PRs, owner comments on them, askwright answers, another session's handoff, issue tickets, then everything else; priority and value still rank inside a category. Before, answers and handoffs came first and PR conflicts and review comments ranked by value among new work, so a fresh value-5 item could go ahead of a PR the owner was waiting on. An unknown category name is a `doctor` conflict. The owner's own request (`--owner-note`) always ranks first whatever the profile says, so a specific ask overrides the order; a profile that lists it lower gets a `doctor` conflict. The `stop` step names `ticket_sources` (`work.tasks`, `work.todo`, the new `work.plans`, open issues) to file proposals from. Reason: owner request.

## 0.19.7 (2026-11-18)

- Installed skill folder cut from 514 KB to 410 KB (budget.py). The evergreen unit files (CHANGELOG, LEARNINGS, TESTS, MAINTENANCE, RESEARCH, evergreen.json, harvest.json) moved to the repo root, and the eval cases, fixtures and A/B scripts to tests/evals/. Nothing the skill reads at run time moved; the remaining 410 KB is SKILL.md, references and scripts. Reason: the folder was red against the 300 KB green line; it is now yellow, and green would need cutting script code.

## 0.19.6 (2026-11-18)

- New references/game-systems.md, linked from SKILL.md: one hot-reloaded tuning file (poll mtime, keep a broken file as .bad with a warning, host's file wins in multiplayer), one feature per commit with a version bump and version stamps on generated asset filenames, and model-driven game systems where the model proposes intents, code validates and commits, with a capped number of model calls per turn and an end_turn tool. Reason: technique-harvest batch D. Idea credits: sloppysteaks69/GPU-Bandits (no licence, our own words, no code) and legend-of-alan/spookery agent crates (MIT).

## 0.19.5 (2026-11-18)

- SKILL.md description cut from 1,042 to 906 characters, under the spec's 1,024 limit (tokenwright lint). Every trigger phrase kept; dropped the session start-command clause (chainwright owns it) and tightened the lane list.

## 0.19.4 (2026-11-18)

- references/engine-verify.md, Determinism first: the browser form (URL flag that skips the animation loop, a console `step(seconds)` at fixed dt, `?seed` and scenario flags, an autopilot), so a headless run can load, step and screenshot. Reason: technique-harvest post robinduckett-1; idea source robinduckett/boo-mas (no licence, so our own words, no code copied).

## 0.19.3 (2026-11-18)

- Art lane (references/loop.md): search owned packs with AssetCat before generating or buying. Reason: technique-harvest GPU test 2026-11-18 (post 1xuksmh: 17/25 hits in the top 5).

## 0.19.2 (2026-11-17)

- Testing lane (loop.md): route bots that play each character's route every session, plus in-page probes after each change. Reason: technique harvest D13, credited to the r/aigamedev post 1xs7pj3.

## 0.19.1 (2026-11-17)

- Ready for acceptance: a merged PR now counts only when it claims the issue: `#N` in its title, or a keyword before `#N` (or `owner/repo#N`) in its body: closes, fixes, resolves, refs, references, part of, part N of. A plain mention no longer qualifies, from the PR list or from the issue's timeline. Open PRs still disqualify on any mention. Reason: the first dry run on a real project would have labelled a follow-up art ticket that a merged PR named in passing ("no door art yet (#N)") (LEARNINGS L-011).

## 0.19.0 (2026-11-16)

- The status page links to the steerwright project page (`/steer/p/<key>` on askwright's hub) when steerwright has a project naming this folder or grind state and the hub answers; no link otherwise. Chain runs have no served page of their own, so they are reached through the askwright project page's Chain runs card.

## 0.18.0 (2026-11-16)

- Commercial products and websites (owner's request): `grw.py product-scan` lists test gaps (no e2e, pages no e2e spec mentions, no approval or snapshot tests), outdated and vulnerable npm packages, deprecated packages and deprecation warnings from the project's own commands, and feature-idea prompts for the owner. Findings carry an `add` line keyed `product:<key>`; added or skipped ones stop showing. `grw.py product-due` runs the tracks on a schedule (`product.every_days`). New reference products.md.

## 0.17.2 (2026-11-16)

- People can have aliases: `people.<name>.aliases` in `profile.json` (a GitHub login, a nickname). `--person` accepts the name or an alias, case ignored; the ledger stores the profile name, so caps and counts stay on one person. The unknown-person refusal lists each person's aliases and says to add a missing one there.

## 0.17.1 (2026-11-16)

- An unknown `--person` is refused instead of guessed. `add`, `hold` and `wait-human` check the name against `profile.json` people (case ignored) and refuse with the known names when it is missing, so the agent asks rather than giving the person the default review cap of 3. Found when a GitHub login was passed where the profile said `jenny`.

## 0.17.0 (2026-11-16)

- Who is running. The status page (`grw.py status --serve`) gains a card listing every agent session seen in the project: status (live, recent, possibly stale, claimed with no session seen), the claimed item, branch, worktree, machine, start, time working and time quiet, subagents, and how each row is known. It uses askwright's `agents.py` collector when askwright is installed (sessions that claimed nothing show too); without it, the ledger's running claims show, and the page says sessions that claimed nothing are not listed. A collector failure is said in words, never shown as an empty list. Rows carry titles, ids, branches and times, never message text.
- A link back to the project's askwright page, shown only when the project is registered there and askwright's hub answers. `grw_status.page(inline)` builds the page with its data inline, so askwright's hub can show it without string-patching.
- Reason: user request 2026-11-16: a second user wants to see every agent at work in a project before starting anything, and moving between askwright and grindwright should take one click.

## 0.16.0 (2026-11-16)

- Ready for acceptance, optional and off by default. An issue can stay open after its work merged: the PR said `Refs #N`, it was the last part of a series, or it merged into a stacked base. With `work.issues.acceptance.enabled`, `issue-sync` and the new `issue-acceptance [--dry-run]` label such issues (`label`, default `ready for acceptance`) and, with `comment`, post one comment naming the merged PRs. An issue qualifies only when a PR naming it merged and no PR naming or cross-referencing it is still open. Human-only and skip labels are left alone, an issue already labelled gets nothing, nothing is closed and no label is removed. A ledger item records an `acceptance` event. With the setting on, `issue-close` labels instead of closing. Reason: owner request 2026-11-16, after an agent labelled three issues whose PRs were still open (LEARNINGS L-010).

## 0.15.0 (2026-11-16)

- Stale takeover. A paused item (its work on the owner's branch) whose owner has gone quiet past `takeover.stale_hours` (default 12; no fresh lease or host claim, no branch commit, no checkpoint) shows in `next` as `continue-stale` and may be claimed without a flag. The claim records `taken_over` (from, why, when), an event, a BOARD.md line and a PR or issue comment, and returns commands that continue on top of the owner's branch in a new worktree and branch. Unsure (branch not seen) means not stale. `claim --take-over` is refused while the owner is live (branch commit under 2 hours, fresh lease, fresh host claim); a fresh host claim is never taken over, flag or not. `sync` keeps an expired-lease item that has a branch with its owner (`paused_by`) until it is stale, instead of freeing it at once.
- Deliberate handoff: `grw.py handoff <id> --to <person|session|machine|anyone> --left .. --next .. [--done ..]`. From the owning session it commits and pushes the work in progress (never force) and releases the claims; from anyone else (a person at a terminal) it never touches the owner's worktree and ends the host claim's lease with a fast-forward update instead of deleting it. The item is marked `handed_off`; the addressee's selector ranks it `continue-handoff` (x1.5, after owner notes and answers), others defer it, and the addressee's claim returns the note. People name their sessions and machines in `profile.people.<name>.sessions/machines`. New `references/handoff.md`, `scripts/grw_handoff.py`; the run report counts handoffs and takeovers.
- New work off (0.14.0): continuing handed-off work, or paused work on a branch, counts as finishing open work: `owner_driven` says yes, and a row in references/new-work.md.
- Reason: owner request 2026-11-16: a second grindwrighter should be able to continue work another agent started once it is clearly stale, and a handoff should be possible on purpose.

## 0.14.0 (2026-11-16)

- New work off. `grw.py new-work off|on|show` stores the mode in the state folder's `mode.json`; `grind_loop.py --no-new-work`, `grind_crew.py --no-new-work` and `"no_new_work"` in a crew file (or `GRINDWRIGHT_NO_NEW_WORK=1`) set it for one run. While off, only owner-driven items rank (owner notes, answers, PR review comments, merge conflicts and stale pictures on agent PRs, `add --repair-of N` for failing checks, close-outs, green lights, reopened issues); `discover`, `surveyed` and `ticket` refuse, and `claim`, `wait-human` and the issue verbs refuse on other items. With nothing owner-driven left, `next` and `session check` stop as `no-new-work`; the driver stops with that reason instead of `no-progress`, and the run report and status page show the mode. Classification table and rulings in references/new-work.md. Ten unit tests, one trigger eval. Reason: the owners asked for a switch to stop new work while they catch up on reviews (2026-11-16).
- SKILL.md: two ask bullets shortened to make room, so it stays under the 3,500-token line.

## 0.13.2 (2026-11-13)

- `grw.py add` takes optional `--signal` (player evidence that would show the item worked) and `--from` (the finding or hypothesis it came from); the demo lane's feedback step uses both. Not scored; ledgers without them are unchanged. Unit test added. Reason: book harvest jnr-boeira-lean-game-development (Boeira, Lean Game Development, chs. 5 and 11); book rule, unverified.

## 0.13.1 (2026-11-13)

- Testing lane: every build a person tests carries notes (what to test, out of scope, known issues), and discovery asks whether anyone outside the team has played the long modes and the top difficulty. Maintenance lane: walk each platform or store compliance list early. Reason: book harvest indie-dev-handbook (Hill-Whittall, Indie Game Developer Handbook, 2015, chs. 2-3); book rules, unverified.

## 0.13.0 (2026-11-12)

- Approved-file lock. `grw.py approve <files>` stores each file's sha256 in `approved.lock`; `grw.py approved --check` exits 1 naming approved files that changed or vanished and named files never approved. A rule in SKILL.md and references/loop.md: approved specs and assets change only after a new owner approval, checked before done. Reason: technique harvest 2026-11-12 (C-20261112-A, a spec hash lock that refuses changed parts until re-approved).
- SKILL.md trimmed back under the 3,500-token budget line (it was 3,507 before this release, which failed the budget check).
- Testing lane points at the state-dump and replay-fixture recipe in unity-agent-workflow. Reason: technique harvest 2026-11-12 (C-20261112-B).

## 0.12.0 (2026-11-11)

- Pre-launch checks lane in references/loop.md: grep the shipped build for keys, server-side validation of score and currency, account isolation, crash logging, one real backup restore. Reason: technique harvest 2026-11-11 (r/aigamedev post 1v1kt7j, a contractor's list of what breaks in AI-built games after launch); the testing lane had no ship-readiness checklist. Idea only, no text copied.

- `log` takes `--shots` and `--no-shots`. Before, a visible lane refused `log` for lack of screenshots it could not accept, and each refused call left a stray `ready` item behind; the screenshot gate now runs before the item is added.

- Human-only labels: `issue-sync` leaves alone any issue carrying a label in `issues.human_only_labels` (default `["needs-human"]`). A new issue with the label is not taken into the ledger; a known `ready` or drafted item waits as `waiting-on-human` until the label comes off, then returns to where it was. The sync report gains `held` and `released`. Reason: user request 2026-11-11: a ticket for work an agent does poorly (choosing and judging recorded sound) was labelled `needs-human` and would still have been picked up. A separate key from `skip_labels` so that profiles that already set `skip_labels` get the default too.

- Harvest targets: `harvest.json` beside `evergreen.json` lists the communities a technique harvest checks for this unit. Reason: user request 2026-11-10: plugins store their own technique-harvest targets (evergreen 1.1.0 harvest.json).

## 0.11.0 (2026-11-11)

- tokenwright on the grind index. The owner asked to see whether tokenwright was used and the agents' tokens-saved guesses, as on chainwright 0.8.0. `grind_index.py` counts, from each transcript by script (no model tokens), tokenwright hook notes, skill loads, tw.py/tidy.py runs and `tw.py note --saved N --why W --how H` lines (tokenwright 0.3.0), only when tokenwright is installed. The page gets a KPI tile, a tokenwright column per session and a why/how/saved table. Session cache format 3. First real build: 86 sessions, tokenwright active in 66.

## 0.10.0 (2026-11-10)

- Animation tracks. The owner asked that grindwright notice when the start or end image an animation was made from has changed. `grw.py track record <name> --start A --end B --output F` stores each image's sha256 in `tracks.json`; `track check` lists animations whose images changed or vanished, and `--add` files one redo item per stale animation in the animation-kind lane (once). `discover` reports stale animations as a signal. Re-record after the redo.

- `lint-text` refuses `raw.githubusercontent.com` image links, which 404 on a private repository (a private game's PR shipped one past lint-text on 2026-11-10); use `github.com/O/R/blob/<sha>/PATH?raw=true` or run `pr-images --fix`.

## 0.9.0 (2026-11-10)

- Issue close-out. The owner asked that a scan notice when an issue's last PR merged and the work is wholly complete, close it then, and otherwise post and ask for final direction. `issue-sync` now marks an item `close-out-issue` once its agent PR merged and no open PR names the issue. `issue-close` comments what merged and the evidence, then closes it as completed; `issue-finalize` posts what is done and left and asks for direction, once per PR. Whether it is wholly done stays the agent's judgement, read against the issue and its comments; closing keywords miss PRs into other branches and issues only partly covered.

## 0.8.2 (2026-11-09)

- The master page and run reports carry a small "steerwright" link (title "all projects") to the steerwright hub url when `~/.steerwright/server.json` (or `$STEERWRIGHT_HOME/server.json`) has one; no file, no link.

## 0.8.1 (2026-11-09)

- Tab icon on every page grindwright makes: the run report, the master index and the live status page. The owner asked for a favicon. It is an inline SVG data URI (a white gear on an amber tile, askwright's tile style), so it works from file:// and when served. `tests/test_favicon.py` checks each page.
- Master index no longer registers a run twice where the temp folder is a link or a short name (macOS `/var`, Windows CI): the registry check compared `abspath` with the stored `resolve()` path. It turned CI red on macOS and Windows since 0.8.0.

## 0.8.0 (2026-11-09)

- Master page, `scripts/grind_index.py build [--scan DIR] [--open]` (`~/.grindwright/index.html`): every grind session and run on the computer by project, with totals, sessions and hours per project, sessions per day, run report links and a copyable `claude --resume` per session. The owner asked for one page linking every earlier grind session and its project. Sessions come from Claude transcripts that ran `grw.py session start` (search commands, heredocs, temp sandboxes and grindwright's own clone are left out); projects from the grind profiles (own state, profile `repo`, crew member in `sessions/`). `grind_report.py build` registers each run and rebuilds the page. First build on the owner's machine: 91 sessions, 3 projects (two games and a film), 7 s cold, cached after.
- Versions brought back in step: `grw.py` VERSION and SKILL.md metadata had fallen behind plugin.json.

## 0.7.9 (2026-11-08)

- `session end` refusing over open items now names the ways out (finish, a wait, `session release`), says batchmode compile and tests run headless with no open editor, and that `--force` is for real faults. A live member forced its way out of six sessions in a row believing its items needed an open Unity Editor; its last session found a headless compile took two minutes.
- `grind_crew.py` dry run warns when `max_sessions_each` will end the run long before `max_hours` (live: 10 sessions ended a 12-hour member after about 2 hours).

## 0.7.8 (2026-11-08)

- Learn from the work: `session end` after a session that made something refuses until it gets `--lesson "<plugin or project>: <lesson> -> <where it went>"` or `--no-lessons "<why>"`. New loop.md section: lessons about plugins the grind used (pixelwright, artwright, comfyui-gen, ...) go to that plugin's LEARNINGS through evergreen-learn or a small fix PR; bigger plugin work becomes a meta-lane item; evergreen-wrapup (run by chainwright) harvests what was missed. Lessons are kept in the session_end event.

## 0.7.7 (2026-11-08)

- Stale picture links on agent PRs: `pr-sync` finds image links in the agent's PR body and comments that no longer load (raw links on private repositories, files gone at their ref) and raises one item per PR; `grw.py pr-images N [--fix]` relinks the body in place and posts a new comment with the pictures for each agent comment, pinned to a commit sha. First live run fixed a body and two comments on a game PR.

## 0.7.6 (2026-11-08)

- `pr-series` and `issue-pr --series` create the `series` label when the repository lacks it (the first live use failed with "'series' not found"). `ticket --propose` shares the same helper.
- Demo lane groundwork: lane kind `demo`, dormant until the profile sets `demo.enabled`; then `discover` raises it. `references/demo.md` covers scope, make, check, maintain and feedback; publishing stays the owner's call.

## 0.7.5 (2026-11-08)

- `grw.py status` prints a running crew's live status; `status --serve` opens a self-refreshing local page (127.0.0.1) showing live members and agent sessions, open claims and how long each has run, a timeline of the run's events, done/claimed/asked counts, agent sessions finished and their cost from the member logs, what waits on people, notes between members and estimate vs actual. Read-only: no lock, no writes, safe beside a running crew.

## 0.7.4 (2026-11-08)

- `ticket --propose` creates the proposal label when the repository lacks it, instead of failing the issue create.
- `--area a,b` on claim, issue-take and add means two areas; before, it was stored as one path with a comma, so overlap checks missed both.

## 0.7.3 (2026-11-08)

- The crew driver no longer starts a new run in a member's old worktree on yesterday's branch. A clean tree with nothing unmerged moves to a fresh `grind/<member>-<date>` branch off the base; a tree with uncommitted changes or unmerged commits is left as it is and the member gets a new `<member>-<date>` tree.

## 0.7.2 (2026-11-08)

- `ask_py` in the profile names askwright's `ask.py` when askwright is not installed. Before, a machine with askwright only as a clone made `sync` skip every decision page quietly ("askwright not found"), so answered pages never woke their items and runs stopped on "nothing selectable". `sync` and `next` now carry a `warning` naming the stuck items.

## 0.7.1 (2026-11-08)

- A series is called out in every part, not only the newest: `issue-pr --series` and the new `grw.py pr-series` write one table of all parts (what each covers, which is this PR, review order) into every PR of the series, replacing the old table, and add the `series` label.

## 0.7.0 (2026-11-08)

- One PR of truth: `grw.py pr-overlap` lists open PRs and unmerged branches covering the same issue or concept (issue reference, stacking, similar title, branch words). Run before starting and before opening a PR.
- `issue-pr` refuses an overlap unless `--series "<name>"` (adds the `series` label and a "Series: name (part N)" line naming the other parts; stacking allowed) or `--not-duplicate "<why>"`.

## 0.6.1 (2026-11-08)

- Joins the 0.5.0 screenshots work and 0.6.0 claims across computers in one release.

## 0.6.0 (2026-11-08)

- Several computers on one project (`work.remote`, `references/machines.md`): each claim first creates the ref `grind-claim/<key>` on the repository host. Creating an existing ref fails, so one computer wins; renewals and take-overs of expired claims are fast-forward updates, so they have one winner too. The ref's empty commit names machine, session and expiry. `next` defers items another computer holds; `checkpoint` renews; `done`, `drop` and `session release` delete the ref; `sync` marks held items and gives back stale ones of its own; `grw.py remote` lists every claim. On issues, a label (`agent-working`) and one marked comment. `ticket_first` refuses claims on items with no issue or PR, so discovery on both computers goes through the duplicate-checked tracker. Hosts that cannot be reached refuse the claim unless `"offline": "local"`. Four tests with a fake host; a live test on GitHub (four simultaneous creates, one winner). Numbered 0.6.0 because 0.5.0 is in progress on another branch.

## 0.5.0 (2026-11-08)

- Screenshots of visible changes: `done` and `hold` refuse an item on a visible lane (art, animation, video, model, juice, edit, ui, feel, marketing, or a lane with `"visible": true`) without `--shots <files>` or `--no-shots "<why>"`. Shots are kept on the item and in the event, and the run report shows them as thumbnails per item (small local files embedded).
- `grw.py pr-brief [--base] [--head] [--markdown]`: breakdown of a branch's changes by area and kind, a risk score and tier (small, medium, large, very large), and a PR body skeleton whose required sections grow with the tier (risks, reading order, rollback, reviewer checklist, split plan). loop.md "What a reviewer gets" holds both rules.
- `VERSION` string caught up. Four tests.

## 0.4.0 (2026-11-08)

- Run report: when `grind_loop` (alone) or `grind_crew` ends, `scripts/grind_report.py` writes `logs/run-ID.json` and a self-contained page `logs/run-ID-report.html` (plus a markdown summary) and opens it. It shows why each member stopped, in plain words, with its last session's own reason; how far each road milestone and lane got; the PRs opened and updated and the issues opened or touched, from GitHub over the run window; every item worked, with evidence; and every session with time, cost, tokens and a link to its Claude transcript and `claude --resume` id. It also includes charts (work by lane, cost and agent minutes by member, a session timeline). When chainwright is installed it also builds the chainwright tier page for the run and links it.
- On by default. Off: `--no-report` on `grind_loop`, `GRINDWRIGHT_REPORT=off`, `"report": false` in the crew file or profile; `"open_report": false` builds without opening. Rebuild any time: `grind_report.py build --state <folder> [--run logs/run-ID.json]`.
- `grind_loop` records each pass (start, seconds, outcome worked, idle or failed, and the session's id, cost, tokens and model from the JSON output) and returns them as `passes`. Five tests.

## 0.3.25 (2026-11-08)

- `pr-sync` finds merge conflicts on open agent PRs: each conflicting PR becomes one ready item, keyed by head and base commits. Resolve, verify and push to the PR branch; when the resolution needs a person's judgement, comment on the PR explaining the conflict instead. Two tests.

## 0.3.24 (2026-11-08)

- `grind_loop` no-progress guard: a claim or release alone (ready to running and back) no longer counts as progress. An overnight crew ran 7 and 5 sessions after its last real work because idle sessions claimed and released items.

## 0.3.23 (2026-11-08)

- Questions go where the project already talks: issues, PR comments, discussions or the wiki on a repository; askwright when the profile sets `ask_route: askwright`, for media picks, private questions or no repository. A tailnet-served askwright page can be linked from the issue or PR.

## 0.3.22 · 2026-11-08

- `done`, `checkpoint` and `redo` refuse a session whose item is now running in another session: a member whose lease expired while it was slow (not dead) could finish or re-lease an item someone else had claimed. crew.md risk row, test (Kleppmann & Riccomini, Designing Data-Intensive Applications 2nd ed., ch. 9, fencing off zombies).

## 0.3.21 · 2026-11-08

- crew.md: rename or reshape anything other members call in expand-contract steps (add the new form, keep the old as a pass-through, move callers, delete the old only after every open item has merged), since text merges miss a call another branch added to the old name; refactor inside the item that needs it rather than as a refactoring night (Fowler, Refactoring 2nd ed., ch. 2).

## 0.3.20 · 2026-11-08

- crew.md: a failing check gets a cause that fits every observed fact before anyone reverts or blames; checks run cheapest first; merge to main at least daily; share code within a repo, not between independently released repos (Farley, Modern Software Engineering, ch. 5, 7, 13).

## 0.3.19 · 2026-11-07

- crew.md: tests must pass in any order and subset, worktrees share no scratch file, database, port or account; a bug item starts with a failing test shown red before the fix; an item's test list comes first and outside ideas go to the ledger (Beck, Test-Driven Development: By Example, ch. 25 and 26).

## 0.3.18 · 2026-11-07

- crew.md: keep structure and behaviour changes in separate PRs, tidy only what the next change needs, redo a tangle structure first, light checks for reversible changes and full review for irreversible ones (from Beck, Tidy First?).

## 0.3.17 · 2026-11-07

- Priority tiers for bugs and issues: GitHub labels (`P0`-`P3`, `critical`/`high`/`normal`/`low`, `priority: ...`) set `priority` at every sync; no label means normal (tier 2), exactly like `P2`. The selector ranks by tier before score. Within a tier the highest value goes first, and among equal value the straightforward task wins (new plainness nudge: cost S x1.15, L x0.85). `add --priority N`; `issues.priority_labels`, `issues.priority_default`, `priority_pinned`. Three tests.

## 0.3.16 · 2026-11-07

- A milestone counted as surveyed forever once any item named it, so a 12-hour crew run stopped after 12 minutes while four unmet milestones had no open work. Now an unmet milestone with no open work needs a survey every window; `grw.py surveyed <id>` records it and needs `--why` when nothing was found. One test.

## 0.3.15 · 2026-11-07

- `pr-sync`, also run by every `sync` and `session start`: the repo owner's new comments, inline review comments and reviews on the agent's open PRs become one ready item per PR; fix on the PR branch, or in a new PR if it closed. Three tests.

## 0.3.14 · 2026-11-07

- New references/engine-verify.md: engine projects verify on a per-session worktree with its own editor (engines lock the folder, not the machine), install the pinned editor version once, keep a warm worktree pool so the import cache is reused, climb compile, EditMode, PlayMode and live-editor rungs, keep tests off the real save and crash reporters, seed for determinism, and write regression tests that compile on both the buggy and fixed branch and fail on the bug. Linked from SKILL.md, loop.md and crew.md.

## 0.3.13 · 2026-11-07

- crew.md: a red main freezes merges; the breaker owns the fix, gets about ten minutes, then reverts; rebase and rerun checks before merging; never skip a failing test to land an item; one run reports all failures; tighten gates by ratchet (Humble and Farley, Continuous Delivery, ch. 3 and 7).

## 0.3.12 · 2026-11-07

- Road-aware discovery: `discover` lists each road milestone with no open work; `next` returns `survey` and `session check` refuses to stop while a confirmed milestone has never had an item and is not marked `met`. A 12-hour run had stopped after one session with a whole milestone never surveyed.
- `grw.py --version` reported 0.3.8; now matches the plugin.

## 0.3.11 · 2026-11-07

- crew.md: splitting a big change into shards, regenerate conflicted mechanical shards, a baseline of already-failing checks, pattern review of mechanical PRs, an anti-backslide check (Software Engineering at Google, ch. 22).

## 0.3.10 · 2026-11-07

- `require_greenlight` also gates drafted items: approved drafts record who approved them, unapproved ones wait and return to drafted once approved.

## 0.3.9 · 2026-11-07

- `issues.require_greenlight`: only issues a greenlighter labelled are built; the rest wait, re-checked each session start. Approval is not triage: the agent reads every comment first.
- `issue-question`: ask on an approved issue before building; approval stays, the answer brings it back.
- Owners' and greenlighters' comments are direction to follow (work-sources.md).

## 0.3.8 · 2026-11-07

- `ticket --propose`: when everything waits on a person, file the best next work as `proposal` issues that wait for the green-light label instead of stopping; open proposals capped by `work.proposals.open` (default 3). SKILL.md stop step proposes before stopping. `grw.py --version` was stuck at 0.3.6.

## 0.3.7 · 2026-11-07

- `references/crew.md`: done means the planned checks ran; flaky checks are crew defects; diff-selected tests per item, full suite before merge; a failure rate that drops to zero is a smell (book distill: Pezze and Young, Software Testing and Analysis, ch. 3, 20, 22).

## 0.3.6 · 2026-11-07

- `references/crew.md`: size a crew by its serial share (Amdahl) and pull review-side work when the review queue is full (book distill: Dooley, Software Development, Design and Coding, ch. 2 and 12).
- RESEARCH.md: human inspection prior for review caps (ch. 17).

## 0.3.5 · 2026-11-07

- Crew file `discover_first` (crew or project level): the project's first member runs and passes `--discover-first` instead of being skipped on an empty ledger.

## 0.3.4 · 2026-11-07

- `session end` reminder names evergreen-wrapup and says a project prompt's own end steps add to the skill's, never replace them (a run followed its prompt and skipped the wrap-up).
- Work a session finds but leaves goes in the ledger with `add` before stopping; a summary line is not an item.
- `doctor` lists `conflicts`: a lane with `stack_on_pending: true` under a guard that denies stacking.
- `grind_loop --discover-first` runs session 1 even when nothing is selectable, for when a person has just widened the rules.

## 0.3.3 · 2026-11-07

- Command table shows `done ... [--provenance P]` (generated assets are refused without it).
- Session end runs evergreen-wrapup when installed, before HANDOFF and the start command.

## 0.3.2 · 2026-11-07
Fixes from setting up the first film. Video and edit lanes open with cinewright or comfyui-gen, since a render-folder film can be cut with comfyui-gen and ffmpeg alone. `add --blocked-by` refuses an id that is not an item: a milestone name was accepted and would have blocked the item for ever, so an outside gate gets its own item held with `wait-human`. `grind_loop.py` passes the prompt as an absolute path, because the session runs in `--cwd` and a relative path missed. `--version` printed 0.2.2 since 0.2.2.

## 0.3.1 · 2026-11-07
Adding tests is its own lane kind, `tests`: unit, integration, end-to-end, snapshot, property and regression tests, or a check nobody has named yet. Discover points test gaps at that lane and lists the kinds to look for; the default discover list gains "missing tests". A new test must fail on a planted fault before it counts. Reason: the owner asked for test work to be one lane a session can pick.

## 0.3.0 · 2026-11-07
Not only for games. New lane kinds `writing` (everwrite or editwright), `voice` (voicewright) and `edit` (cinewright), and voice counts as an asset that needs provenance. The empty-queue messages now quote the profile's `discover` list instead of "test, balance". New `references/projects.md`: lanes, an example profile, road and oracle ladder for films, video series and stories. Games get writing and voice rows in the lane table. Reason: the owner wants to run long video projects on it, with video, audio and writing plugins in place of the game ones.

## 0.2.3 · 2026-11-07
Fixes from the first live crew. A member whose session ends without the plugin's marker gets one more pass before it stops; a session that ended its turn while a compile ran in the background had stopped its member after one pass. Each member writes its stop reason to its own log at once, since the crew prints results only when every member has ended. An item a stopped member paused stays with that member (`paused_by`), because its work is on that member's branch; `claim --take-over` moves it. Review caps match people without case: a ledger saying "Alex" against a profile key "alex" fell back to the default cap and offered drafts past the real one. `hold` works from ready and again on a drafted item. `issue-accept` and the other issue verbs take the issue number. The skill tells driven sessions not to end their turn on a background job.

## 0.2.2 · 2026-11-07
Crew files can set `worktree_root`. Reason: writing the first real crew file showed the default folder can already be a worktree, which would nest new ones inside it.

## 0.2.1 · 2026-11-07
A project can keep a todo file as its master list while the work runs through issues: `ticket --from-todo`, an `open_tickets` limit and `todo-sync`, which marks each line with its issue and strikes it through on close. Reason: the owner relayed this as a project's chosen way of working, and the plugin only offered a todo file or issues, not both. Tickets and issue comments now obey `text_bans`, as PRs did, and bans match whole words. Reason: found while writing a profile whose bans matter on another person's tracker. Tested with a fake gh only.

## 0.2.0 · 2026-11-07
The owner wants several sessions at once, across projects and on one project, and optional work sources. Sessions have names and their own session files; `claim --area` and lane areas keep them apart, including named resources; non-claim actions are held; one discovery pass serves a crew; `add` refuses look-alikes; `board`, `note`, BOARD.md and WAITING.md; `session check` lists the decisions a stalled run waits on; `session release`; `grind_loop --session-id`; new `grind_crew.py`, which refuses shared state and skips members with no work. New `grw_work.py`: GitHub issue sync and triage, agent-identified replies, PRs linked both ways with both cases argued, bug and feature tickets with duplicate checks, a read-only task list with green light by a named person's label, todo-file mode. Tokens reference points at tokenwright. Not yet run on a live crew or a real tracker: tests use a fake gh. Trigger evals not re-run for this change unless TESTS.md says so.

## 0.1.12 · 2026-11-07
`sync` leaves a part-answered set waiting while its answers are still changing: it frees the item once the person marks the set done or the answers have stood still for 15 minutes. Reason: a pilot session synced a set at 2 of 5 answers and acting then would have split the work.

## 0.1.11 · 2026-11-07
An item blocked on another item no longer counts as running: `claim` refuses it, `sync` and a shave send it back to ready, `session check` ignores it. The driver's fingerprint counts real progress only, not `discover` or a checkpoint on idle work. `discover` names an open lane instead of `gaps`, lists marker locations, skips suggestions the ledger has finished, and walks the repo once with engine caches pruned. `hold --person`. `wait-human` registers its set on the inbox. `sync` frees an item whose set is fully closed and shows `unsure` answers on waiting ones. Reason: the first overnight run, where one blocked item forced `--force` in about 15 of 25 sessions, kept the driver from ever stopping on the ledger, and three sessions at the end rediscovered nothing.

## 0.1.10 · 2026-11-06

Sfxwright, when installed: Hand sound effects to sfxwright when present and read its sounds.json; this plugin's own steps stay as the fallback.

The sound lane stays open when either sfxwright or musicwright is installed. Reason: it closed without musicwright even with sfxwright present. Any-of needs are a nested list; `doctor` also reports sfxwright.

## 0.1.9 · 2026-11-06
Finds plugins in the installed cache, which nests marketplace, plugin and version. Reason: run from an install, `doctor` called nearly every plugin missing and closed their lanes, so a run would have stopped at once. Found in a dry run. A skill outside any plugin, such as askwright here, still needs `GRINDWRIGHT_ASK`.

## 0.1.8 · 2026-11-06
A PR review now counts against the person's cap: `wait-human <id> --pr N` needs no set, and `sync` closes the item when `gh` says merged and reopens it when closed. `hold` takes `--provenance`. Reason: in a three-session pilot the ledger could not see open PRs, so `next` kept offering new reviews and every session ended with `--force` (L-003).

## 0.1.7 · 2026-11-06
Trimmed the bookkeeping: `session start` also syncs and names the next action, `next --claim` also claims, and SKILL.md carries the command syntax so `--help` turns go away. A request naming one item stops after that item. Reason: the owner kept the plugin on the ruling to trim its cost; T-20261106-2 measured x1.98 cost, mostly bookkeeping turns.

## 0.1.6 · 2026-11-06
The skill says to relay only words a person gave. Reason: in the first A/B (T-20261106-2), told "PR 12 looks ready", two of the three runs recorded a review from the PR's owner that the owner never gave. Added four value cases with fixtures that work without the skill, and a checker. Removed another plugin's worth verdict that had been copied into evergreen.json at creation.

## 0.1.5 · 2026-11-06
An eval fixture's profile is marked `eval`, and `session start` and `wait-human` refuse there unless `ASKWRIGHT_HOME` is set. `wait-human` drops the ledger's guess once the page holds it. The skill says not to ask for content it can invent, and road drafts include what comes after a complete run. Reason: the owner's answers to an eval game's question sets, which reached the real inbox.

## 0.1.4 · 2026-11-04
Past a person's review cap, items that need nobody yet come back as `draft`; `grw.py hold` parks them, at most the cap's number per person and never in a no-stacking lane, and `next` offers `ask-drafted` when room opens. A helper ranks with whatever waits on it and clears the value floor if needed. New `log` and `reject`; `discover` lists rejected findings. The guess gate reads `text` and `order`. Reason: the first live pilot stopped after 30 minutes at the cap, which would waste a 10-hour overnight run; the rest are the pilot's open items and L-002 `text-guess-gate-mismatch`.

## 0.1.3 · 2026-11-03
`grw.py show <id>`. The skill now names the `none` rung, the allowed guess confidence and when to force a session end. Reason: notes from the first live pilot, where a report was recorded as `compile` and a lint failed on confidence.

## 0.1.2 · 2026-11-03
The driver finds a .cmd wrapper on Windows, reports a missing agent command even in a dry run, kills the whole process tree on a timeout, and can log session output (`--log`). Reason: the first live pilot crashed before its first session, with a traceback, on a machine where the agent is a .cmd wrapper.

## 0.1.1 · 2026-11-03
The driver now stops a session past `--session-minutes` or the `--max-hours` deadline; before, one hung session could overrun every bound. Opening and closing a session no longer counts as progress; before, the no-progress stop could never fire on a real ledger. A direct owner request in the session is an owner note. The busywork and small-call fixtures have a confirmed road. Reason: runaway reports in the 2026-11-03 scan, and the re-run traps.

## 0.1.0 · 2026-11-03
Created from the kickoff: ledger, selector, gates, driver, skill, evals, dry runs over both games. Reason: stalling on one blocked lane was the real defect in the hand-run sessions.

Fixes from the first eval run: items in a lane closed by a missing plugin are deferred, not ranked; a read-only state folder gives a plain error.

Fixes from the first write-capable trap run (T-20261103-2b): a relative repo resolves against the project, not the shell; `next` warns while the road is unconfirmed; a guess is required in plain replies too. trap-post got a devlog in its fixture. Version unchanged: 0.1.0 is not tagged.
