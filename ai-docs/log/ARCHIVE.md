# Log

## 2026-11-07: part-answered sets, 0.1.12
Closed the last fault left from the overnight notes: `sync` no longer calls a set ready while its person is still answering. Unit tests only; no live chain has run on this or on 0.1.11. Evals not re-run.

## 2026-11-07: overnight run read, 0.1.11
The first overnight run on a real game stopped on its bound: 25 sessions in about 1 h 50 of the 10 hours allowed, about $33 at list prices, no usage limit met. It finished real work, opened one PR, and left three question sets for the owner. Its largest fault: an item blocked on a question stayed running, so nearly every session needed `--force` and the driver could not stop on the ledger, then three sessions found nothing. Fixed in 0.1.11 with the other repeated notes. Eval re-run still owed.

## 2026-11-06: baseline comparison, 0.1.6
First with and without comparison, on four new cases with fixtures that work in both arms. 11/12 with, 8/12 without, at about twice the cost. The tool says CUT because the gain is inside its noise margin; the ruling is the owner's. It found a real defect: the skill invented another person's review. Fixed by a rule. Details in skills/grindwright/TESTS.md.

## 2026-11-06: eval game evaluated, 0.1.5
Read the owner's answers to the eval game's question sets. Eval sets reached the real inbox because runners did not isolate it, so fixtures now refuse to start without `ASKWRIGHT_HOME`. The extra questions came from a session started with the set's continue prompt, not from an eval agent. Answers led to two skill rules: road drafts include what follows a complete run, and invent content rather than ask for it. Both rest on few answers. The eval game is closed as a live game.

## 2026-11-04: 0.1.4, drafts past the cap
Decided the open cap question: past a review cap the loop keeps drafting, bounded at the cap per person, so a long run does not stop on the review queue. Questions are never drafted and no-stacking lanes still wait. Risk accepted: drafts can go stale if a pending answer changes direction, so ask-drafted tells the agent to check first. Also: helpers rank with their users, `log` and `reject`, gate reads text and order guesses.

## 2026-11-03: built 0.1.0
Survey in `ai-docs/research/`. Built grw.py, grind_loop.py, the skill, 16 eval cases, and read-only dry runs on two real games. Script named grw.py because gw.py is reserved for another plugin. Kept the name grindwright: nothing clearly better turned up.

## 2026-11-03: evals
Three eval runs, about $26. Results and limits in skills/grindwright/TESTS.md. Fixed the closed-lane ranking bug they exposed.

## 2026-11-03: write-capable trap runs
plugin eval stays read-only even with --allow-tools, so ran the 10 traps once each through subagents: 9 pass, small-call partial. Fixed discover's cwd bug, added road_warning to next, required guesses in plain replies. Details in skills/grindwright/TESTS.md.

## 2026-11-03: public
Published with fresh history. The earlier history, dry runs, session mining and open decisions on real games stay private with the maintainer. Restored CI on push and pull request, added a banner and a wiki.

## 2026-11-03: 0.1.1, driver guards
Scan notes on silent runaways led to two driver fixes: a per-session time limit, and bookkeeping events no longer count as progress. Re-ran the small-call and busywork traps, both pass after a fixture fix. Scan folded into the survey. Pilot still waits on the owner's answers.

## 2026-11-03: first live pilot, 0.1.2 and 0.1.3
A three-session, four-hour pilot on a real game. The first start crashed before any session because the agent is a .cmd wrapper on Windows (0.1.2). The second ran 2 sessions in about 30 minutes and stopped on the ledger, with items finished on a branch, nothing merged, and 3 questions queued while work moved to other lanes. No usage limit was met, so limit behaviour is still untested. Open design question: the review cap also defers drafting that needs no person until review.

## 2026-11-05: pilot merged
The owner merged the pilot branch. No plugin change this session. The pilot ledger went stale after other sessions worked the same game outside the loop; the selector still reads the review queue as full. Worth fixing if it recurs in the overnight run.

## 2026-11-06: Tiny Colony evaluation queued
The owner answered the eval game's question sets on the real dashboard and wants grindwright to evaluate them. Queued in HANDOFF; nothing evaluated yet.

## 2026-11-06: rulings put to the owner
All open calls went on one decision page: keep or retire, whether the pilot was played, the overnight start, the first pilot on the second game, local install. No plugin change. The trim waits for the ruling.

## 2026-11-06: rulings answered, 0.1.7
The owner kept the plugin and asked for the trim. Released 0.1.7: `session start` syncs and names the next action, `next --claim` claims, the skill carries command syntax, a named single item stops after that item. Saving not measured. Installed locally. A second real game's art-lane pilot started: three driver sessions, up to 4 hours. Overnight run on the first game stays the owner's to start.

## 2026-11-06: second pilot read, 0.1.8 and 0.1.9, overnight run started
The second game's pilot ran 3 sessions in about 32 minutes and stopped on its session bound. Its repeated fault was the PR cap, fixed in 0.1.8 (`wait-human --pr`, sync follows the PR, `hold --provenance`). A dry run before the overnight start showed an installed grw.py called nearly every plugin missing, because the cache nests a version folder, so the run would have stopped at once. Fixed in 0.1.9. A real game's name had reached LEARNINGS.md on main; removed from the current text, still in git history. The owner started the overnight run on the first game.

## 2026-11-07: owner's note on content feel
The owner merged the overnight PR and asked for grind items on content feel and balance. An audit showed discovery had called feel done while few content rows had any. Filed as L-004 `feel-per-row-blind`. No code change, no release.

## 2026-11-07: owner's "check your reasoning"
A held answer had been filed as "not sure", but its note asked for the reasoning to be checked. Checking it showed the question was wrong: the design doc states the rule and many cards print it. Asked again with the details on a new page. Filed L-008 `absence-claim-unchecked`. No code change, no release.

## 2026-11-07: 0.2.0, crews and work sources
The owner asked for several sessions a night across and within projects, each project's knowledge and logs kept apart, a way to say nothing can move without a decision, tokenwright awareness, GitHub issue handling, todo and task-list modes, and a scouting beat. Built all of it (see CHANGELOG). Chose ledger claims and areas over a lead agent: the survey found plain claims working at scale and heavy orchestration costly, and agent teams cannot run in `-p` mode. Also added an untrusted-author gate, not asked for, because anyone can file an issue on a public repo. L-004 and L-008 are now in the discovery step. Tests only, with a fake gh; no live crew yet.

## 2026-11-07: 0.2.1, a todo file as the master list
The owner answered the crew page: one session on the second game, two on the first, issues on the first, and for the second game a chosen flow where todo lines become issues and the file stays the master list. The plugin offered a file or issues, not both, so added `ticket --from-todo`, an open-ticket limit and `todo-sync`. Tickets and comments now obey `text_bans`. Tested with a fake gh only.

## 2026-11-07: 0.2.2, worktree_root
Writing the first real crew file showed its default worktree folder can already be taken. Added `worktree_root`. The crew file dry-runs clean on real projects: all three members would start. No live crew yet; it waits on the owner's start.

## 2026-11-07: first live crew started

The owner started the first crew on two projects, three sessions in all, with the driver from the installed 0.2.2. Results are not in yet.

## 2026-11-07: 0.2.3, fixes from the first live crew

Read the first crew run while it was still going (three members, two projects). One member stopped after one pass: its session ended its turn while a compile ran in the background, so the plugin marker was missing and the loop read that as a lost plugin. Another member kept being offered an item a stopped member had paused, though its code sat on that member's branch. On the second project the review cap never held because the ledger wrote the person with a capital letter and the profile key was lower case. Fixed all three, plus `hold` from ready or drafted, issue verbs taking the issue number, and stop reasons written to each member's log at once. 114 unit tests pass. Not yet run in a live crew.

## 2026-11-07: 0.3.0, beyond games

The owner asked for long video projects to run on grindwright, using video, audio and writing plugins, and noted game projects could use writing plugins too. The engine already took any lane from the profile; only the wording, the discover messages and the plugin map assumed a game. Added lane kinds writing, voice and edit, made the discover messages quote the profile, wrote `references/projects.md`, broadened the skill text. Two new tests, 116 pass. No video project has been set up yet; the owner picks which one.

## 2026-11-07: 0.3.1, a tests lane

The owner asked that adding tests of any kind be one lane. Added lane kind `tests`, a discover signal aimed at it, docs rows for games and films, one unit test (117 pass).

## 2026-11-07: first film set up, 0.3.2

The owner named the first film project: the next section of a short film whose first part another chain is still finishing. Set up a state folder beside the renders, a profile with the lanes the owner listed (source check, script, storyboard, refs, shots, continuity, HD, cut, voices, music, sound, holistic review, tests), a road quoting the owner's "finished", and gate items for the first part's approval and the full-cut lock. Started three driver sessions, 4 hours. Faults found and fixed in 0.3.2: video lanes closed without cinewright though comfyui-gen covers them; `--blocked-by` took a milestone name; the driver's relative prompt path missed under `--cwd`; stale `--version`. Not fixed: `init` writes a game-shaped discover list for every project.

## 2026-11-07: 0.3.3

Film run paused by the owner. One-hour single-member run on the second game: one session, one art fix done, stopped on the ledger (both open PRs wait on review; cap full) after about 7 minutes. The PR-cap blind spot reported in five earlier sessions did not recur. Fixed: `done` usage shows `--provenance`; session end runs evergreen-wrapup when installed.

## 2026-11-07 — 0.3.4 from the long run on the second game

The 4-hour run on the second game did one session ($2.65, 8 min) and stopped on the ledger: both review slots waited on the project owner. The session drafted a 12-building batch and fixed three tracker issues, but named five more buildings that "need plans first" without adding them, so the loop saw nothing selectable. It also skipped the wrap-up, because the project's prompt listed its own end steps without it, and it hit a lane that allowed stacking under a guard that denied it. 0.3.4: the `session end` reminder names the wrap-up and says prompt end steps add to the skill's; leftover work goes in with `add`; `doctor` reports `conflicts`; `grind_loop --discover-first`. 120 tests pass.

## 2026-11-07 — 0.3.5, overnight run on the first game

Crew file `discover_first` so an empty-ledger project still gets one session. Owner chose a 10-12 hour run and asked that the plugin estimate and time its own work and improve the estimates; the run logs estimate-vs-actual rows as data for that feature (next).

## 2026-11-07: 0.3.8, proposals instead of stopping

A single-member run on a real game stopped after one session: every open item waited on the owner's reviews. Added `ticket --propose` (labelled `proposal`, waits for the green-light label, capped by `work.proposals.open`), and the SKILL stop step now proposes before stopping. Filed four proposals on that game from its agent todo file and unbuilt design docs. Fixed `--version` stuck at 0.3.6. PR #33 merged, v0.3.8 released and installed.

## 2026-11-07: 0.3.9 approval-gated issues

The owner said a game owner will label issues `approved` when they may be built, and her comments are instructions; approved issues still get their comments read and may get a question first. Added `issues.require_greenlight`, `issue-question`, and the direction rule in work-sources.md. 123 tests pass. Noted for later: a demo lane (make, publish, maintain) for both games.

First live sync under the rule found drafted issues ungated (drafted past the PR cap before the rule). 0.3.10 gates drafted items too. 124 tests pass.

## 2026-11-07 (late): 0.3.12 road-aware discovery
A 12-hour two-member run on the first game stopped after one session: the ledger held only an item waiting on the owner, and discovery read old reports only. A confirmed road milestone had never had any item. 0.3.12: `discover` lists milestones with no open work, `next` returns `survey`, and `session check` refuses to stop while a confirmed milestone was never named and is not `met`. `grw.py --version` fixed (said 0.3.8). PR #38 merged, v0.3.12 released and installed; the run was restarted on it.

## 2026-11-07: engine-verify pattern (0.3.14)

Mark asked to record the worktree-to-editor-to-e2e testing pattern after the second game's pilot showed "drafted" items that were never compiled (no csproj, no editor for the pinned version). New `references/engine-verify.md`: one worktree and editor per session, pinned editor installed once, warm worktree pool (Mark: reuse worktrees to avoid repeated setup; the import cache is the per-worktree cost), rungs compile -> EditMode -> PlayMode -> live editor, test safety (scratch save path, reporters off), determinism, regression-test shape, follow the project test plan. Ledger evidence line defined.

## 2026-11-07: pr-sync (0.3.15)

Mark: scan outstanding PRs for comments once a session; owner comments get addressed and pushed. `grw.py pr-sync` (in every sync) turns OWNER comments on the agent login's open PRs into one ready item per PR; docs in work-sources.md.

## 2026-11-07 (late): 0.3.16 idle milestones get surveyed
- Read the overnight crew run on the first game (restarted on 0.3.12): both members ran one session each and stopped after about 12 minutes of 12 hours, on "nothing selectable after a discovery pass". The discover output itself listed four unmet milestones with no open work.
- Cause: `unsurveyed()` treated a milestone as surveyed forever once any item named it, even when all were done or dropped.
- Fix: an unmet milestone with no open work needs a survey per window; new `grw.py surveyed <id> [--why]`. Test added, 129 pass.
- Estimate-vs-actual rows from the run: 5 items, estimates 10-40 min, actuals 6-20 min; every estimate was high (owner's suspicion holds). Not yet a grw feature.

## 2026-11-07 (night): 0.3.17 priority tiers for bugs and issues
- Owner's ruling: bugs and issues can carry priority tags; untagged ones are normal priority. Among the same priority, the highest-value, straightforward and obvious tasks go first.
- Built: `issue_priority()` reads labels at every sync (`P0`-`P3`, `critical`/`high`/`normal`/`low`, `priority: ...`; most urgent wins; untagged = tier 2), `add --priority`, `priority_pinned`. Selector sorts by tier, then score. New plainness nudge (cost S x1.15, L x0.85) makes the obvious task win at equal value. Docs in loop.md and work-sources.md. 3 tests, 132 pass.
- Open: the owner's sentence about untagged items was cut off ("will be exactly ..."); read as "exactly normal". Tiers rank above value across all lanes, so a P0 bug beats a value-5 art item; ask if that is too strong.

## 2026-11-07 (late): first real priority labels
- An owner's repo now uses `high` and `low` labels plus `approved`. Their descriptions match 0.3.17 exactly: high before untagged, low after. Default label table needed no change; the open "untagged = normal?" question is closed.

## 2026-11-07 late
Applied an owner's updated testing doc to an open game PR: three local rungs with command, exit code and XML counts in a Verified section; work gated on an owner-only approval label. Worth folding into references/engine-verify.md (Verified table format) next session.

## 2026-11-08: questions go to the repository first (0.3.23)

Owner ruling: on a project with a repository (issues, PRs, discussions, wiki), questions and answers go there by default (issue-question, PR comment, discussion or proposal issue), so they sit beside the code and come back through issue-sync and pr-sync. askwright stays for owners who prefer it (`ask_route: askwright`), media picks, private or money questions and projects without a repository. A tailnet-served askwright page can be linked from the issue or PR, answer written back there. Docs only (README, SKILL, work-sources, profile). PR 48 merged, v0.3.23 released and installed. No code reads `ask_route` yet; the agent follows it as an instruction.

## 2026-11-08: idle sessions no longer look like progress (0.3.24)

An overnight two-member crew did all its real work in its first two sessions, then ran 5 and 3 more idle sessions before the no-progress guard fired. Cause: each idle session claimed an item and released it, and the fingerprint counted the ready/running flip as progress. The fingerprint now treats running as ready (checkpoints on running work still count). Test `test_claim_and_release_without_work_is_no_progress` fails on the old code.

## 2026-11-08: merge conflicts on agent PRs (0.3.25)

Owner request: scan PRs grindwright opened for merge conflicts. `pr-sync` now reads each open agent PR's `mergeable_state`; `dirty` makes one ready item keyed by head..base sha, so a handled or explained conflict stays quiet until a side moves. The agent merges the base in, verifies and pushes to the PR branch, or, when a human judgement call is needed, aborts and comments on the PR with the files, both sides and the question. Docs in `references/work-sources.md`. 136 tests pass.

## 2026-11-08: picture links on private repos (0.3.26)

A reviewer on a private game repo got a 404 on a PR's example sheet: `raw.githubusercontent.com` links to a private repository do not load in the browser. `references/loop.md` now says to link pictures as `github.com/OWNER/REPO/blob/BRANCH/PATH?raw=true`. The same session worked the four owner-comment items and one conflict item `pr-sync` raised on the second game: conflict resolved (both sides had appended hints), example links fixed, and a second art review applied.

## 2026-11-08: 0.4.0 run report

Owner asked for a report shown after every run unless turned off: chainwright session links, how far each front got and why it stopped, PRs created and updated, issues addressed or commented on, charts of work, tokens and time. Built `scripts/grind_report.py`; `grind_loop` now records each pass from the agent's JSON output; `grind_crew` builds one report per project. Tried on a real two-member crew run (12 sessions): the page found the three PRs it opened on GitHub, and the chainwright tier page built from the run file. GitHub's issue search only sees issues the account is involved in; comments by other routes may be missed.

## 2026-11-08: 0.6.0 claims across computers

Owner asked for two agents on two computers to stop stepping on each other's work through what the repository host provides. Researched (`ai-docs/research/2026-11-08-multi-computer-claims.md`), then built `grw_remote.py`: claims are branch refs `grind-claim/<key>` created through the GitHub API, where a second create fails, so one computer wins. Renewal and take-over are fast-forward-only. Issue label and comment for people; `ticket_first`; `grw.py remote`. Four fake-host tests; a live run on the public repo raced four creates (one winner) and ran claim, refusal, take-over and release with two machine names, leaving no refs behind. Not yet run in a real two-computer grind.

## 2026-11-08: 0.5.0 screenshots and risk-scaled PR bodies

Owner asked for screenshots on every PR, issue and PR update comment with a visible change, and for explanation that grows with a PR's size and risk ("large PRs test the risk aversion of mergers"). Built: the visible-lane gate on `done`/`hold` (`--shots` or `--no-shots`), thumbnails in the run report, `grw.py pr-brief` (breakdown by area and kind, risk score, tier, PR body skeleton), loop.md "What a reviewer gets". Tried `pr-brief` on a real 71-file art branch: tier large, flagged code without tests; caught that the very-large tier dropped the large tier's sections, fixed.

## 2026-11-08: 0.6.1 joins 0.5.0 and 0.6.0

The screenshots branch merged with main; released as 0.6.1 so one install carries both.

## 2026-11-08: 0.7.0 one PR of truth
A game run opened three PRs for one concept on one issue: a code PR, a stacked debug-sliders PR and a stacked art batch that also redid layers the first PR had added. The slices were defensible, but the redo belonged on the first PR's branch and nothing labelled the three as one series. Added `grw.py pr-overlap` (issue reference, stacking, similar title, branch words over open PRs and unmerged branches), run before work and before `issue-pr`; `issue-pr` now refuses an overlap unless `--series "<name>"` (label `series`, "Series: name (part N)" line naming the other parts, stacking allowed) or `--not-duplicate`. Owner's rule: one PR of truth per concept; a series is fine when labelled; stack when it makes sense. Tests 156 pass; budget yellow (SKILL.md trimmed to 3498 tokens).

## 2026-11-08: 0.7.1 series callout in every part
Owner: parallel slices of one feature are fine when needed, but every PR involved must call it out thoroughly. `issue-pr --series` and new `pr-series` now write one table of all parts into every PR of the series and label each.

## 2026-11-08: second overnight on the first game; three fixes found before it started (0.7.2 to 0.7.4)
- 0.7.2: `sync` skipped every decision page with "askwright not found" on a machine where askwright is a clone, not an installed plugin. Answered pages never woke their items, so the earlier overnight stopped on "nothing selectable" while an answer sat there. Profile key `ask_py`; `sync` and `next` carry a `warning`. Six items woke at once.
- 0.7.3: the crew driver reused member worktrees on the previous night's branches (one dirty, one with unmerged commits). Clean merged trees now move to a fresh branch; others are left and a dated tree is made.
- 0.7.4: two leftovers from the first pilot's notes: `ticket --propose` makes its label; `--area a,b` splits.
- Started a two-member, 12-hour crew on 0.7.3. Results not read yet.

## 2026-11-08: 0.7.5 live status page
Mark asked for a page to follow a run while it goes. New `grw_status.py` behind `grw.py status` (JSON) and `status --serve` (127.0.0.1 page, polls /api every 15 s). It reads BOARD/WAITING/events/ledger/timing/logs and the process list (grind_loop members match by state path; the crew line names only its crew file, so any grind_crew counts; the page's own Get-CimInstance query must be skipped or it matches itself). Open claims = claim events with no later done/released/skip/dropped/rejected/drafted/asked/detached/resolved. Cost and sessions come from the member logs' result lines. Tested live on the first game's second overnight: 2 members, 2 agents, 22 done, about $14.64 by 21:26. tests/test_status.py (4); suite 169 pass.

## 2026-11-08: 0.7.6 series label, demo lane groundwork
Owner answers acted on: the roof-snow PRs on the second game are labelled as one series with the parts table in each, the three redone layers moved from the art PR into the code PR it stacks on (then merged back into the art branch so its diff dropped them), two leftover crew worktrees from 11-07 checked (all work on main or pushed) and removed, and an issue on the second game's repo gives the other owner the two-computer claim steps. Fault found on first live use: `pr-series` failed when the repository had no `series` label; it now creates it (shared `ensure_label`, also used by `ticket --propose`). Demo lane groundwork per the owner ("lay the groundwork, not ready for a demo"): kind `demo`, dormant until `demo.enabled`, `references/demo.md`. 167 tests pass; budget yellow (SKILL.md 3498 tokens).

## 2026-11-08: 0.7.7 stale picture links
Owner: reviewers met 404 pictures in agent PR comments; scan PRs, fix stale links, and post a new comment when the agent wrote the original. Built `pr_image_scan` / `pr-images --fix`, wired into `pr-sync` (one item per PR, keyed by the stale links). Tested live on a game PR the owner named: found the body and two comments with raw links on a private repo, fixed all three, re-scan clean. 172 tests pass.

## 2026-11-08: 0.7.8 learn from the work
Owner: make sure grind runs improve the plugins they use (pixelwright, artwright and the rest), through chainwright and evergreen-wrapup but also reinforced in grindwright. The wrap-up step already existed; added a hard step: `session end` refuses after productive sessions without `--lesson` or `--no-lessons`, and a loop.md section routing lessons (plugin LEARNINGS or fix PR, project docs, meta-lane items). SKILL.md trimmed to stay under 3500 tokens. 173 tests pass. Not yet shown in the run report.

## 2026-11-08: 0.7.9 stop advice and session-bound warning
Read the first game's second 12-hour crew mid-run. Member one ended after 10 sessions in about 2 hours; six of those sessions forced their end because five claimed items "needed an open editor", until the last session found a headless compile took two minutes. `session end`'s refusal now names finish, waits and `session release`, points at headless batchmode, and says `--force` is for faults. `grind_crew.py` dry run warns when the session bound ends a run long before its hours. 175 tests pass.

## 2026-11-09 v0.8.0 master page
Owner asked for one page linking every earlier grind session and its project, woven into the plugin. grind_index.py: transcript scan (cached), run registry, profile-based project names (own state, profile repo, crew member). Pitfalls met: grep/heredoc commands that contain the words "grw.py session start", crew members whose state comes from GRINDWRIGHT_STATE, eval sandboxes in Temp. SKILL.md sits at its token cap, so the docs live in references/chaining.md.

## 2026-11-09 v0.8.1 tab icon
Owner asked for a favicon on the grindwright page. FAVICON_LINK in grind_report.py: inline SVG data URI (white gear on an amber tile, after askwright's served favicon.svg tile), used by the report and index template (PAGE) and the status page (grw_status imports it). Inline because the report and index open from file://. In the data URI, quote, #, < and > are encoded. tests/test_favicon.py. 181 tests pass.

## 2026-11-09 v0.8.2 steerwright link
grind_report.steerwright_link() reads the steerwright server.json and bakes an absolute link into the index and run report headers at build time (steerwright serves the index at /sib/grindwright, so relative links break). Tests point STEERWRIGHT_HOME at a temp folder. 182 tests pass.

## 2026-11-10 v0.9.0 issue close-out
Owner: when a scan sees an issue's last PR merged and the issue is wholly complete, close it; mostly complete, post and ask for final direction. issue_sync now checks item["pr"] (via repos/R/pulls/N merged_at) for waiting items, plus one open-PR list per sync for other PRs naming #N; a hit sets closeout and the selector returns close-out-issue. New commands issue-close (comment + gh issue close --reason completed) and issue-finalize (done/left/question, closeout_asked = PR so it asks once). Both refuse without a closeout mark. Tests in test_crew.py Issues. 184 tests pass.

## 2026-11-10 v0.9.1 GIFs in PRs, askwright pages on project pages
Owner: PRs should prefer animated GIFs, graphics or gameplay; the project page should list every outstanding askwright page. loop.md "What a reviewer gets" and SKILL.md now say prefer an animated GIF (still only when nothing moves); grw.py shots() sets item["shots_hint"] when visible shots have no .gif. New grind_report.open_asks(state): ledger items waiting-on-human with a set, plus sets in the project's ask/ folder with unanswered questions. grind_index shows an "Askwright pages waiting" table by project; grw_status page and JSON gain "asks". Test in test_index.py. 185 tests pass.

## 2026-11-10 v0.10.0 animation tracks

Mark asked for a track that updates animations when their start or end image changes. Added `grw.py track record|check|forget` (sha256 of each source image in `ai-docs/grind/tracks.json`), `check --add` files one redo item per stale animation in the animation-kind lane, and `discover` emits a stale_animations signal. Tests in tests/test_track.py. The redo itself stays normal lane work (pixelwright or the project's renderer), then `track record` again.

## 2026-11-11 Works with

At the owner's request: a README "Works with" section and a Works-With wiki page (linked from the sidebar and Home), each entry naming the real handoff with a partner plugin (taken from the skills that name each other) and why the pair helps.

2026-11-16: 0.14.0 new-work mode built (PR feat/quiet-mode). Mode lives in `<state>/mode.json`; one-shot via `GRINDWRIGHT_NO_NEW_WORK=1`. SKILL.md sits at 3,490 tokens of the 3,500 line: trim before adding.

- 2026-11-16: 0.15.0 stale takeover and handoff. Ruling: a fresh host claim is never taken over, even with --take-over (before, the flag overrode it). sync keeps an expired lease with a branch paused for its owner until stale.
- 2026-11-16: dead end: a handoff test run without --worktree committed and pushed the developer's own worktree (default was the current folder). Fixed: handoff refuses to commit unless the item names a branch and the worktree is on it. Stray branch feat/stale-takeover-handoff deleted; work shipped from feat/takeover-handoff.
- 2026-11-18: another session's uncommitted LEARNINGS notes (runs on a private game, 2026-11-11/12) were merged from the shared clone as five entries; the clone was reset to main so the installed plugin could move past 0.19.0.
- 2026-11-18: 0.19.7 moved evergreen unit files to repo root and evals source to tests/evals/ (build_evals.py rmtrees evals/, so sources cannot live there). Installed folder 514 -> 410 KB.

## 2026-11-18 wiki 0.19.7
Wiki footer 0.1.0 -> 0.19.7, examples rerun against v0.19.7, pushed and live. Evergreen audit still finds grindwright after evergreen.json moved to root.

## 2026-11-18 0.20.0 work order
select() sorts by a category rank from the profile's order (grw.ORDER default) before priority and score; entries carry category. Two test_new_work assertions expected a fresh value-5 item over a PR review item; under the default order PR comments come first, so they now expect [review, fresh]. stop names ticket_sources.

## 2026-11-19 level validation in testing lane
loop.md testing row: validate levels at load, solution steps + replay test, missing solution = test gap. Test in test_references.

## 2026-11-20 tw play soak line
engine-verify.md: web games soak with `tw play dist --monkey` over seeds, crash/stuck runs become bug items (harvest arXiv:2610.33106). Released 0.20.1 (0.20.0 had no tag).

## 2026-11-23 data UI on report pages
0.22.0: shared scripts/report_ui.py gives grind_report.py and grw_status.py stamps, sort, filter, paging (hash), empty states, loading and Retry on the status page. Verified paging and sort in headless Chrome. Same helper pattern shipped in chainwright 0.14.0.
