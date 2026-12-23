---
name: grindwright
description: "Use to keep an indie game, or a long film, video or story project, moving like a solo maker who never stops: pick the most valuable work across lanes (art, animation, writing, voices, sound, music, shots, trailers, balance, testing, bugs, unfinished features, maintenance, marketing; for products and sites test gaps, npm updates, deprecations, feature ideas), do all work that needs no person, ask questions on issues, PRs or a decision page, and switch lanes instead of waiting. A ledger and selector rank value first, with human minutes as the discount. Use on 'grind on my game', 'keep working on the game', 'grind on my film', 'what should I work on next', 'everything is waiting on me', 'work through the backlog while I'm away', 'run unattended', or a continue prompt naming grindwright. Also 'refresh grindwright'. Not for one design question (ludowright), one juice pass (game-juice) or one asset."
metadata:
  version: "0.32.1"
---

# grindwright

Work on a project the way a grinding solo maker would. Films: [projects.md](references/projects.md); products, sites: [products.md](references/products.md). **Blocked is a state of one lane, never of the session.**

Script: `scripts/grw.py` in this folder. Run it by full path, with `--state <folder>`
when the state is not at `ai-docs/grind`. Every command prints JSON; exit 2 means a gate refused and says why. Fix the cause. Only `session end --force "<why>"` overrides a gate.

No `profile.json` yet: [set up](references/profile.md#set-up) first. Read on demand: [other computers](references/machines.md), [saving tokens](references/tokens.md), [engine verification](references/engine-verify.md), [demo lane](references/demo.md), [game systems: tuning, versions, AI turns](references/game-systems.md).

## The loop

1. `grw.py session start [--budget N]`. Owner free text with the start command, or a direct request, is top priority, road or not: `grw.py add ... --owner-note`. Owner decisions, relayed feedback, PR conflicts, pictures your open PRs still owe: [session start](references/actions.md#session-start).
2. `grw.py next --claim`. It names one action. `work`: if the output has `road_warning`, take only bugs and failing tests; otherwise work on your own branch or as the project says, `checkpoint` and commit often.
   Any other action comes with `read`, its section of [actions.md](references/actions.md): read it, then do it. Discovery looks for real gaps, no busywork.
3. Finish the item:
   - `grw.py done <id> --evidence "..." --oracle <rung>`. Rungs: none (reports and research), compile, tests, boot, scripted-play, snapshot, human.
     Use the highest it passed. Only `human` proves it is good; never call machine-checked work fun or finished.
     Approved specs and assets change only with a new approval: `grw.py approved --check` before done.
   - An issue's code: `grw.py issue-pr <id>` (flags below), never `gh pr create`. Then `wait-human --pr N`.
   - **A PR with a visible change shows it; one nobody sees owes no pictures** (owner's rule). Visible is what a person sees on screen, code included: UI, layout, menus, art, a behaviour in play. Capture it when work and PR are ready (GIF if it moves), push, `--shots` the files, which gh uploads (2.99.0+; never commit them; other PRs: `pr-shots`). Pictures to follow: `--shots-later`, a draft until `pr-shots` adds them; cannot capture: ask on askwright. Nobody sees it (build configuration, refactor, tests, docs): `--no-shots "<why>"`, refused on a visible lane or file ([how](references/loop.md#what-a-reviewer-gets)).
   - `grw.py wait-human <id> --set <askwright set> --person <who>`, which runs the gates. Hand over one inbox link, go to step 2.
   - `grw.py wait-machine <id> --done-file <path> --why ...`, with the render detached. Go to step 2.
4. Failed pass: `grw.py redo <id> "<what was wrong>"`.
5. Work you find but leave goes in with `grw.py add` before you stop; a summary line is not a ledger item.
   Repeat until `grw.py session check` allows stopping. It refuses while anything is selectable. Then
   `grw.py session end --lesson "<plugin>: <lesson> -> <where>"` ([lessons](references/loop.md#learn-from-the-work); merged PRs owe a lowest-priority `grw.py pr-lesson` first, [how](references/loop.md#learn-from-merged-prs)), run evergreen-wrapup if installed, update `HANDOFF.md`, and print the same one-line start command.

## Keep the bookkeeping small

Do not run `--help`; the commands are here.

```
add "<title>" --lane L --source S --value 1-5 [--human-min N] [--cost S|M|L] [--appetite N] [--person P] [--owner-note]
done <id> --evidence E --oracle R [--provenance P]   log "<title>" --lane L --source S --evidence E --oracle R
wait-human <id> --set S --person P        wait-human <id> --pr N --person P        wait-machine <id> --done-file F --why W
issue-pr <id> --branch B --title T --why W --why-not N --evidence E --verify "<step>" --shots F|--shots-later|--no-shots W
pr-shots <id> --pr N --shots F|--shots-later|--no-shots W        issue-tested <id> --evidence E [--failed W | --blocked W]
hold <id> --evidence E [--person P]   checkpoint <id> "<note>" [--hill up|top|down]   redo <id> "<note>"   reject "<finding>" --why W
```

- Small finished work with no item: one `log`. Know the next item? `add` it; named only in HANDOFF, the selector never sees it.
- Checkpoint when a commit or a long render would be lost, not at each step.
- Run by a driver, never end your turn while a compile, render or test runs in the background. Wait in the foreground, or checkpoint and finish.
- A request that names one item: do that item, record it, stop. No discovery and no other lanes unless asked.

## What to ask, and when

Ask once a person is clearly needed; decide small reversible calls yourself and flag them. Never stop to wait for an answer. Past a person's review cap, ask nothing; do other work. Every question has a real guess; a guess never replaces asking. Before asking anyone, or when a gate refuses a question, read [asking.md](references/asking.md).

## Other sessions

Others share the project: read [crew](references/crew.md) first. If `session check` returns `waiting_on`, run `grw.py wait-answers` until it says step 2 or stop. On stop, say nothing can move until those decisions.

## Hard limits

- Posts, outreach, store pages, publishing and deployments: draft only, a person sends. `grw.py guard` always refuses. Exception: comments and PRs on the project's own tracker (`work.issues` set), marked as from an agent.
- One concept, one PR or series: `grw.py pr-overlap <id>` before work and before `issue-pr`.
- Before merging, touching a main branch, stacking on a pending review or editing a protected file, run
  `grw.py guard merge|touch_main|stack_on_pending|touch <path>`. Another person's project follows that person's
  rules. PR text: `grw.py lint-text`, bodies from `pr-brief --markdown` ([loop](references/loop.md#what-a-reviewer-gets)).
- Installing hooks, schedules or settings outside the repo needs the owner's go-ahead. So does running unattended.
- Work on grindwright itself is capped: file a learning and go back to the project.
- Plugins are optional; call them, never copy them ([which lane uses which](references/plugins.md)).
- Unattended runs use `scripts/grind_loop.py`, bounded ([chaining](references/chaining.md)), and end with a [run report](references/chaining.md#run-report); quote its summary in the handoff.
- A lane absent from the profile is closed. If the only lanes left wait on a person and discovery is off, stopping is
  correct: say so. Start commands use absolute paths.
- Probe machines unasked (`next` lists free hosts; [machines](references/machines.md)); start long renders detached, split batches.

## Maintenance

Evergreen unit (`evergreen.json` here): if due or contradicted, say so, do the task, then refresh; leads in the
everscout beat `indie-ai-games`. Lessons go to LEARNINGS.md as they happen; RESEARCH.md, CHANGELOG.md and TESTS.md
stand beside it at the repository root.
