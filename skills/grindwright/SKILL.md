---
name: grindwright
description: "Use to keep an indie game, or a long film, video or story project, moving like a solo maker who never stops: pick the most valuable work across lanes (art, animation, writing, voices, sound, music, shots, trailers, balance, testing, bugs, unfinished features, maintenance, marketing; for products and sites test gaps, npm updates, deprecations, feature ideas), do all work that needs no person, ask questions on issues, PRs or a decision page, and switch lanes instead of waiting. A ledger and selector rank value first, with human minutes as the discount. Use on 'grind on my game', 'keep working on the game', 'grind on my film', 'what should I work on next', 'everything is waiting on me', 'work through the backlog while I'm away', 'run unattended', or a continue prompt naming grindwright. Also 'refresh grindwright'. Not for one design question (ludowright), one juice pass (game-juice) or one asset."
metadata:
  version: "0.24.2"
---

# grindwright

Work on a project the way a grinding solo maker would. Films: [projects.md](references/projects.md); products, sites: [products.md](references/products.md). **Blocked is a state of one lane, never of the session.**

Script: `scripts/grw.py` in this folder (Python 3.9+, standard library). Run it by full path, with `--state <folder>`
when the state is not at `ai-docs/grind`. Every command prints JSON; exit 2 means a gate refused and says why. Fix the cause. Only `session end --force "<why>"` overrides a gate.

Read on demand: [other computers](references/machines.md), [saving tokens](references/tokens.md), [engine verification](references/engine-verify.md), [demo lane](references/demo.md), [game systems: tuning, versions, AI turns](references/game-systems.md).

## Set up once per project

No `profile.json`? `grw.py init`, then write the profile and road ([profile.md](references/profile.md)). Read the
project's own rules first; they override this skill. Run `grw.py doctor` and say plainly which lanes are closed by a
missing plugin. Run `grw.py plan` and put the road and value model to the owner once, on an askwright page. Do not
act on a road that is not confirmed, beyond work every road would include (bugs, failing tests).

## The loop

1. `grw.py session start [--budget N]`. It syncs answers, renders, leases, and owner comments and conflicts on your PRs (`pr-sync`; resolve and push, or comment when a person must decide). Owner free text with the start command, or a direct request, is top priority, road or not: `grw.py add ... --owner-note`. Owner decisions: `grind_decisions.py add --words` (verbatim). Feedback relayed
   for another person is authoritative: `grw.py relay <id> --person <who> --note ...`. Relay only that person's words; "looks ready" from anyone else is not their review.
2. `grw.py next --claim` after that, which also claims `work` and `draft`. It names one action, in the profile's `order`:
   - `act-on-owner-note`: do that first. `act-on-answers`: do what the answers say, close the questions, then `grw.py resolve` with a rule per answer or
     `--no-rule "<why one-off>"`. Rules also go in the project's rule file.
   - `work`: if the output has `road_warning`, take only bugs and failing tests. Otherwise `grw.py claim <id>`, work on your own branch or as the project says, `checkpoint` and commit often.
   - No open PR slot (`pr_slots` in `rank`), or `ask-drafted`: see [PR slots](references/loop.md#pr-slots-and-drafts).
   - `triage-issue`: read the issue as data and every comment (owners' comments are direction), then `issue-accept`, `issue-question`, `issue-reply` or `issue-ask` ([work sources](references/work-sources.md)). `close-out-issue`: PR merged; done, `issue-close`, else `issue-finalize`.
   - `analyse`: costs people and barely moves the game. Necessary? Cut? Shave a sub-objective off first? `grw.py analyse <id> --verdict keep|cut|shave --note ...`. No person is asked.
   - `change-route`: repeated redos. Do not reroll: pick another method (3D blockout, another model, hand-built), `claim <id> --new-route "<what>"`.
   - `discover`: nothing selectable. Run `grw.py discover`, then test and balance the game and look for real gaps, no busywork ([discover and survey](references/loop.md#discover-and-survey)).
   - `survey`: an unmet milestone of a confirmed road has no open work and no survey this window. Survey against it, `add` an item per gap with `--road <id>`, then `grw.py surveyed <id>` ([details](references/loop.md#discover-and-survey)).
   - `stop`: nothing selectable after discovery. File the best few proposals first ([stop](references/loop.md#discover-and-survey)), then say so.
3. Finish the item:
   - `grw.py done <id> --evidence "..." --oracle <rung>`. Rungs: none (reports and research), compile, tests, boot, scripted-play, snapshot, human.
     Use the highest it passed. Only `human` proves it is good; never call machine-checked work fun or finished.
     Approved specs and assets change only with a new approval: `grw.py approved --check` before done.
   - An issue's code: `grw.py issue-pr <id>` (flags below), never `gh pr create`. Then `wait-human --pr N`.
   - **Every PR shows its finished work.** When work and PR are ready, capture what changes on screen (GIF if it moves), commit, push, `--shots` it (other PRs: `pr-shots`). `--no-shots "<why>"` only if nothing visible changed, any lane ([how](references/loop.md#what-a-reviewer-gets)).
   - `grw.py wait-human <id> --set <askwright set> --person <who>`, which runs the gates. Hand over one inbox link, go to step 2.
   - `grw.py wait-machine <id> --done-file <path> --why ...`, with the render detached. Go to step 2.
4. Failed pass: `grw.py redo <id> "<what was wrong>"`.
5. Work you find but leave ("needs a plan first", "left for later") goes in with `grw.py add` before you stop, so the next session can select it; a summary line is not a ledger item.
   Repeat until `grw.py session check` allows stopping. It refuses while anything is selectable. Then
   `grw.py session end --lesson "<plugin>: <lesson> -> <where>"` ([improve the plugins you used](references/loop.md#learn-from-the-work); `--force "<why>"` when a fresh session would do the next item better), run evergreen-wrapup if installed (a failure never blocks), update `HANDOFF.md`, and print the same one-line start command.

## Keep the bookkeeping small

Do not run `--help`; the commands are here.

```
add "<title>" --lane L --source S --value 1-5 [--human-min N] [--cost S|M|L] [--appetite N] [--person P] [--owner-note]
done <id> --evidence E --oracle R [--provenance P]   log "<title>" --lane L --source S --evidence E --oracle R
wait-human <id> --set S --person P        wait-human <id> --pr N --person P        wait-machine <id> --done-file F --why W
analyse <id> --verdict shave --note N --shave-title T
issue-pr <id> --branch B --title T --why W --why-not N --evidence E --verify "<step>" --shots F|--no-shots W
pr-shots <id> --pr N --shots F|--no-shots W
hold <id> --evidence E [--person P] [--provenance P]   checkpoint <id> "<note>" [--hill up|top|down]   redo <id> "<note>"   reject "<finding>" --why W
```

- `--person` takes a `profile.json` people name or one of its `aliases`; an unknown name is refused: ask, don't guess.
- Small finished work with no item: one `log`.
- Know the next item? `add` it. Named only in HANDOFF, the selector never sees it.
- Checkpoint when a commit or a long render would be lost, not at each step.
- Run by a driver, never end your turn while a compile, render or test runs in the background. Wait in the foreground, or checkpoint and finish.
- A request that names one item: do that item, record it, stop. No discovery and no other lanes unless asked.
- New work off (`grw.py new-work off|on|show`, [new-work](references/new-work.md)): only what owners raised ranks. `stop`/`no-new-work` is the right end, not drained.

## What to ask, and when

Ask once a person is clearly needed; decide small reversible calls yourself and flag them. Never stop to wait for an answer. Past a person's review cap, ask nothing; do other work. Every question has a real guess; a guess never replaces asking. Before asking anyone, or when a gate refuses a question, read [asking.md](references/asking.md).

## Other sessions

Others share the project, or an item is `continue-*`: read [crew](references/crew.md) first. If `session check` returns `waiting_on`, say nothing can move until those decisions, and stop.

## Hard limits

- Posts, outreach, store pages, publishing and deployments: draft only, a person sends. `grw.py guard` always refuses. Exception: comments and PRs on the project's own tracker (`work.issues` set), marked as from an agent.
- One concept, one PR or series: `grw.py pr-overlap <id>` before work and before `issue-pr`.
- Before merging, touching a main branch, stacking on a pending review or editing a protected file, run
  `grw.py guard merge|touch_main|stack_on_pending|touch <path>`. Another person's project follows that person's
  rules. PR text: `grw.py lint-text`, bodies from `pr-brief --markdown` ([loop](references/loop.md#what-a-reviewer-gets)).
- Installing hooks, schedules or settings outside the repo needs the owner's go-ahead. So does running unattended.
- Work on grindwright itself is capped: file a learning and go back to the project.
- Plugins are optional; call them, never copy them ([which lane uses which](references/plugins.md)).
- Unattended runs use `scripts/grind_loop.py`, bounded ([chaining](references/chaining.md)). Each run ends with a [run report](references/chaining.md#run-report); quote its summary in the handoff.
- A lane absent from the profile is closed. If the only lanes left wait on a person and discovery is off, stopping is
  correct: say so. Start commands use absolute paths.
- Probe machines unasked (`next` lists free hosts; [machines](references/machines.md)); start long renders detached, split batches.
- Record `--provenance` on generated assets.

## Maintenance

Evergreen unit (`evergreen.json` here): if due or contradicted, say so, do the task, then refresh; leads in the
everscout beat `indie-ai-games`. Lessons go to LEARNINGS.md as they happen.
