# Learnings: grindwright

Related: [RESEARCH.md](RESEARCH.md), [CHANGELOG.md](CHANGELOG.md), [TESTS.md](TESTS.md).

### L-013 · 2026-12-09 · `owed-with-no-asker`: a draft owing pictures waited because nothing asked again
- Trigger: three PRs were opened as drafts owing pictures. A later session with a working capture route named them as owing screenshots, ran their unit tests, and ended with "nothing else is owed". One of the three changed nothing a person sees.
- Hypothesis: three gaps lined up. The draft was a silent default, so nobody had decided the pictures were owed. `pr-sync` skipped a PR that already had a Screenshots section, so no item asked for them. And pictures items ranked as `other` and were deferred at the PR cap, where the project sat.
- Rule: a state that waits on the agent needs an item that asks for it, in a named place in the order, selectable at the cap. A default must not stand in for a decision the PR then displays as fact.
- Evidence: the ledger, the session transcript and the PRs, kept privately; `test_a_draft_still_owing_pictures_is_asked_for_them_once_its_session_let_go`, `test_work_on_a_pr_that_is_already_open_needs_no_slot`.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-09

### L-012 · 2026-12-06 · `gate-off-the-path`: the screenshot rule never fired on the path PRs take
- Trigger: the owner saw few screenshots on agent PRs. A PR that changed how every UI panel scales went to review with no pictures; its evidence was a compile.
- Hypothesis: the rule was gated at `done` and `hold`, keyed on the lane's kind. An issue's PR goes `issue-pr` then `wait-human --pr`, never `done`, and a code lane is not "visible" even when the code changes what shows. A gate placed off the path work takes is a doc line, not a gate.
- Rule: put a gate on the command that hands the work to a person, and ask every item to state the decision (`--shots` or `--no-shots "<why>"`) instead of guessing applicability from metadata. Built in `issue-pr`, `pr-shots`, `wait-human --pr` and `--ready`, with tests.
- Follow-up: the owner rejected the guess that a stated reason is enough on visible lanes. While agents skip a step they were told to do, an excuse field is another way to skip it; hold the work back (a draft PR) and route the real blockers to a person instead. Loosen once the step is done reliably.
- Evidence: the owner's report and the PR, 2026-12-06, kept privately.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-12-06

### L-011 · 2026-11-16 · `mention-is-not-a-claim`: a follow-up ticket named in a merged PR looked done
- Trigger: the first `issue-acceptance --dry-run` on a real project listed a new art ticket as ready. A merged PR had named it only as follow-up work ("no door art yet (#N)"), and GitHub's timeline cross-reference said the same.
- Hypothesis: any `#N` mention was read as "this PR is the issue's work". PR bodies name follow-ups, blockers and related tickets all the time.
- Rule: a merged PR counts only when it claims the issue: `#N` in its title, or a closing or reference keyword before `#N` in its body. Open PRs still disqualify on any mention, the safe direction. Built as `claims_issue` in 0.17.3, with tests.
- Evidence: a grind session on a private project, 2026-11-16, kept privately.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-16

### L-010 · 2026-11-16 · `open-pr-is-not-done`: issues labelled ready for acceptance while their PRs were still open
- Trigger: asked to label issues whose work was done, an agent labelled three issues whose PRs were open, not merged. It judged the PRs complete by reading them.
- Hypothesis: "done" was read as "the change looks finished" instead of a state GitHub reports. A judgement call stood where a rule could be checked.
- Rule: an issue is ready for acceptance only when a PR referencing it merged and no PR referencing it is open. Check PR state, never PR content. Built as `issue-acceptance` in 0.16.0, with a test that any open PR disqualifies.
- Evidence: a grind session on a private project, 2026-11-16, kept privately.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-16

### L-007 · 2026-11-07 · `bookkeeping-hid-an-empty-run`: the driver's stop checks both read bookkeeping as work
- Trigger: the first overnight run used all 25 sessions in under 2 hours. One item blocked on a question counted as running, so the ledger stop never passed, and each session's discovery and checkpoint changed the fingerprint, so the no-progress stop never fired. Agents reported the fault in about 15 sessions and worked around it with `--force`.
- Hypothesis: a stop condition must be tested against what a session does when it has nothing to do, not only against a silent session.
- Rule: progress is finished, asked, drafted or answered work, or a checkpoint on running work. Fixed in 0.1.11.
- Evidence: the run's pilot notes and session log, kept privately.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-07

### L-001 · 2026-11-03 · `state-outside-others-repo`: a ledger in another person's repo can break their rules
- Trigger: a game owned by someone else had a rule that nothing in the repo may imply anyone else is involved; a ledger naming the people there would.
- Hypothesis: the kickoff's "in the game's repo" assumes the owner runs the plugin.
- Rule: when another person owns the repo, keep state outside it, and use text_bans on PR text.
- Evidence: that repo's agent rules, read 2026-11-03.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-03

### L-014 · 2026-11-06 · `eval-sets-reach-real-inbox`: eval question sets look like real work on the owner's dashboard
- Trigger: the owner answered an eval game's sets and pressed its continue prompt, which started a real session that asked two more questions.
- Hypothesis: `ask.py` registers every set in the shared inbox unless `ASKWRIGHT_HOME` says otherwise, and the runners did not set it.
- Rule: fixed in 0.1.5, fixture profiles refuse to start without `ASKWRIGHT_HOME`. Eval sets outside a fixture still need it set by hand.
- Evidence: events in the eval set, 2026-11-04 21:16; session started from the pasted continue prompt at 21:15.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-06

### L-015 · 2026-11-06 · `owner-finished-means-more`: the owner's "finished" was bigger than the agent's draft in both games
- Trigger: on two games the draft road was one complete run, and both times the owner said it needs more.
- Hypothesis: drafts come from the current build, so they miss what the owner still means to add. Two games from one owner is thin.
- Rule: road drafts include what comes after a complete run.
- Evidence: road answers on both games, plus one text answer, 2026-11-03 to 2026-11-05.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-06

### L-006 · 2026-11-06 · `relay-invents-review`: the loop turned "looks ready" into another person's approval
- Trigger: A/B value-other, prompt "PR 12 looks ready", two of three runs ran `relay --person pat` with those words and cleared the wait.
- Hypothesis: the wait blocks the requested cleanup, and `relay` is the only command that clears it.
- Rule: relay only words that person gave. A gate cannot check this; the case does. No fabricated relay in round 2 (3 runs).
- Evidence: T-20261106-2.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-06

### L-005 · 2026-11-06 · `invent-do-not-ask`: the owner handed back a question about which cards to make
- Trigger: asked which cards a batch should cover, the owner answered to invent some. The agent's own guess was already a pilot of 3.
- Hypothesis: naming content in a game with no list costs the owner more than cutting a sample does. One answer, in an eval game the owner may not care about.
- Rule: invent a small pilot and show it, instead of asking which content to make.
- Evidence: eval set question batch, 2026-11-05.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-06

### L-002 · 2026-11-04 · `text-guess-gate-mismatch`: the wait-human gate refuses valid askwright text guesses
- Trigger: `wait-human` said "no real guess" for text questions whose guess used `text`, the only key `ask.py` lint accepts for that kind; `value`, which the gate accepts, fails the lint.
- Hypothesis: `question_failures` in grw.py reads option, options and value, but not text or order, so rank questions should fail the same way (not tested).
- Rule: fixed in 0.1.4, the gate reads `text` and `order`. Write the key `ask.py` lint asks for.
- Evidence: Tiny Colony set ask/card-style, questions finished and batch, 2026-11-04.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-04

### L-003 · 2026-11-06 · `pr-cap-blind`: `next` offers ask-drafted while the person's open-PR cap is full
- Trigger: on a real game's pilot (three sessions), `next` and `session check` offered "ask-drafted" for drafted batches while two PRs already waited on the person. Each session had to end with `--force`.
- Hypothesis: the review queue is counted only from `wait-human` items with askwright sets. A GitHub PR review cannot be recorded as one, so the queue looks empty.
- Rule: fixed in 0.1.8. Record a PR review with `wait-human <id> --pr N`; `hold` takes `--provenance`. PRs opened before 0.1.8 are not in the queue: record them when you find them.
- Evidence: pilot notes in the private sidecar, sessions 1 to 3, 2026-11-06.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-06

### L-004 · 2026-11-07 · `feel-per-row-blind`: discovery calls feel done while most data rows have none
- Trigger: on a real game, sessions reported "juice signals all done" while only 4 of 55 event cards had their own effect. The owner noticed it, not the loop.
- Hypothesis: `discover` and the juice scan look at core verbs, so content rows are never checked for feedback. The agent already checks that rows have code behind them, but not that the player can see or hear them.
- Rule: in discovery, count the data rows (events, cards, buildings) that have their own visual and sound feedback, and report the count. Not yet in SKILL.md; add it at the next change that re-runs evals.
- Evidence: owner's note and an audit of the game's event table, private sidecar, 2026-11-07.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-07

### L-008 · 2026-11-07 · `absence-claim-unchecked`: a question claimed the design was silent without searching it
- Trigger: an `analyse` note and a question said a game had no model for a rule and its design doc was silent. A plain search found the rule in the design doc, 13 card rows and an unused enum. The owner replied "check your reasoning and give me more details", and a later session filed that reply as "not sure".
- Hypothesis: the agent looked only at the TODO in front of it, so it framed a design-wide gap as one odd item, and its guess (cut) would have left the rest broken. Handoffs that summarise answers lose the note.
- Rule: before a question says something does not exist, search the design docs and data for the term and give the count. Read the note on every answer before calling it unanswered. Not yet in SKILL.md; add it with L-004 at the next change that re-runs evals.
- Evidence: owner's answer and a search of the game's repo, private sidecar, 2026-11-07.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-07

### L-009 · 2026-11-07 · `gate-misses-drafted-state`: a new gate covered ready items but not drafted ones
- Trigger: 0.3.9 added `require_greenlight` and gated only `ready` items. The first live sync on a real project left seven drafted, unapproved issues selectable for a PR.
- Hypothesis: drafting past the PR cap puts items in a state the gate's author forgot about. The unit tests used fresh items only.
- Rule: when adding a gate, list every non-terminal state (ready, drafted, running, waiting) and decide each one, with a test per state. Then run `issue-sync` against the live ledger and read the states before calling it done. Fixed in 0.3.10 with a drafted-state test.
- Evidence: live sync output, private sidecar HANDOFF; test_require_greenlight_holds_unapproved_drafts.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-07

### L-016 · 2026-11-07 · `cap-person-key`: review cap looked up by the PR's GitHub login, not the profile person
- Trigger: profile `people.<name>.review_cap: 8`, but items made by `pr-sync` carry the GitHub login, so `wait-human` refused at a default cap of 3. A later `wait-human ... --person <name>` refused at 8 with 3 real PRs open, because held drafts counted toward the cap.
- Hypothesis: `pr-sync` files a person under the GitHub login, the cap looks people up by profile name, and a held draft counted as a waiting review.
- Rule: map GitHub logins to profile people (an alias field), and count only real waiting reviews toward the cap. Until that is fixed, pass the profile name with `--person`, and use `done --oracle snapshot` for a reply on an existing PR.
- Evidence: a crew art session, grw.py output "<login>'s review queue is at its cap of 3" and "<name>'s review queue is at its cap of 8".
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-07

### L-017 · 2026-11-10 · `shots-on-hold`: a visible item held at the review cap takes its GIF on `hold`
- Trigger: `wait-human` refused a visible item at the review cap, and it takes no `--shots`, so the item's GIF had no way into the run report. In the same session a PR of this repository was merged while its checks were still running, and a red size budget landed on main.
- Hypothesis: only `done` and `hold` take pictures, and this repository's CI is not a required check, so nothing stops a merge that comes too early.
- Rule: when the review cap refuses `wait-human`, pass the PR's GIF to `hold --shots`. Watch the run (`gh pr checks N --watch`) before `gh pr merge`.
- Evidence: a session on a private game, 2026-11-10 (PR 54, PR 79 held at cap 3); grindwright PR 69 merged pending, budget red, fixed in PR 70.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-10

### L-018 · 2026-11-11 · `log-shots`: `log` refused visible work for missing screenshots it could not take
- Trigger: on an art lane, `grw.py log ... --provenance ...` refused "a visible change needs screenshots", `--shots` was an unrecognized argument, and every refused call had already added a `ready` item (two strays in that game's ledger, dropped).
- Hypothesis: the one-call command wrote its item before the gate looked at it, and had no way to pass the pictures the gate asks for.
- Rule: gates in a one-call command run before it writes anything. Fixed in 0.11.1 (`log --shots/--no-shots`, gate first); test `test_log_of_visible_work_takes_shots_and_leaves_no_stray_item_when_refused`.
- Evidence: a session on a private game, 2026-11-11 (logging its PR 102).
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-11

### L-019 · 2026-11-11 · `ticket-for-existing-item`: `ticket_first` refused an old item, and `ticket` cannot attach to it
- Trigger: `next --claim` refused ticket_first on g63fd4f (made before work.issues). `ticket ... --item g63fd4f` was an unrecognized argument, so the fix was a new ticketed item (gb79bfe, issue 104) plus `drop g63fd4f`, losing its checkpoint history.
- Hypothesis: `ticket` was written for new work only, so nothing links a ticket to an item that already exists.
- Rule: until `ticket --item <id>` exists, file the ticket as a new item and drop the old one with `--why "replaced by <new>"`. Worth adding `--item`.
- Evidence: a later session on the same game, 2026-11-11.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-11

### L-020 · 2026-11-12 · `reject-names-item`: `reject` does not close the ledger item it names
- Trigger: `reject "<finding>"` left an existing duplicate item open; closing it took `done <id> --oracle none --no-shots ... --provenance ...`. Also: PRs merged into a stacked base branch after that base merged are stranded off main.
- Hypothesis: `reject` logs a finding; it does not know that a finding can be an item of the ledger.
- Rule: close a duplicate with `done` (or `drop --why`) until `reject` takes an item id; `pr-sync` could flag PRs whose base branch already merged.
- Evidence: an art pilot on a private game, 2026-11-12; PRs 34/35 into destruction-hook after #33 merged, recovered as PR 108.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-021 · 2026-11-11 · `require-text`: `grind_loop.py --require-text grindwright` stopped a healthy run
- Trigger: the run stopped as plugin-missing after 3 sessions; session replies need not contain the word.
- Hypothesis: the check took the plugin's name in the reply as proof that the skill ran, but a healthy reply does not have to name it.
- Rule: match on something the skill always prints (the start command path) or check the transcript for the Skill call. -> grind_loop.py
- Evidence: an unattended run on a private game, 2026-11-11.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-11

### L-022 · 2026-11-11 · `deferred-big-item`: driven sessions defer a big item forever
- Trigger: sessions skipped the top item as "needs a full session" until the run stopped no-progress; an `--owner-note` item broke the loop.
- Hypothesis: each session measures the item against its own size, and none leaves a checkpoint the next one could start from.
- Rule: `next` should not let a session skip the top item without a checkpoint. -> grw.py next / loop.md
- Evidence: an unattended run on a private game, 2026-11-11.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-11

### L-023 · 2026-11-12 · `ticket-first-no-issues`: `ticket_first` refuses where agents may open PRs but not issues
- Trigger: claim and `next --claim` refused on a project whose owner allows agent PRs but not agent issues.
- Hypothesis: the gate assumes that whoever may open a pull request may also open an issue.
- Rule: needs a profile opt-out; meanwhile hold without claiming.
- Evidence: a chain on a private game, 2026-11-12.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-12

### L-024 · 2026-11-11 · `lint-text-positional`: `lint-text "<body>"` reads the body as a file path
- Trigger: `grw.py lint-text "<body>"` crashed with OSError on Windows (the argument is a file name).
- Hypothesis: the argument is a file name, but the command's name reads as if it took the text itself.
- Rule: pipe the body on stdin (`lint-text < body.md`) or pass a file. Fix: detect a non-path argument and say so.
- Evidence: a session on a private game, 2026-11-11.
- Scope: skill
- Status: active · helpful 0 · harmful 0 · last_confirmed 2026-11-11
