# Lanes, scoring and the batch cycle

## How the selector scores

`score = value² × road weight × confidence × 1/(1 + human_min/30)`, then small nudges: items it unblocks, age (up to
+30%), a free machine (+10%), plainness (cost S x1.15, L x0.85). Answers already in always rank first.

**Priority tiers come before score.** Items carry a priority from 0 (urgent) to 3 (low). An item with no priority is
normal, tier 2, exactly like one tagged normal. Every P0 outranks every P1, and so on; within one tier the score
decides, so the highest-value work goes first, and among equal value the straightforward, obvious task (small, sure)
beats the large, murky one. Issues get their tier from labels at sync; set others with `add --priority N` or
`set <id> priority=N` (add `priority_pinned=true` so sync leaves a hand-set tier alone). Value is how far the item moves the game to
finished and polished, 1 to 5. Be honest: inflating value defeats the selector. Value under the profile's floor
(default 2) is never selected.

| Class | Value | Human | What happens |
|---|---|---|---|
| best | 3+ | under 30 min | done first |
| worth-the-ask | 3+ | 30+ min | done; try to shave the human part |
| filler | 1-2 | under 30 min | only after the above |
| worst | 1-2 | 30+ min | an `analyse` task before any work |

Maintenance is capped at 20% of recent claims, work on the tooling itself at 10%. Capped work returns only after a
discovery pass found nothing better.

Optional item fields `signal` (player evidence that would show the item worked) and `from` (the finding or hypothesis it came from) are stored as given and never scored; older ledgers without them read unchanged.

## Value starting points

Adjust per project in the road. 5: a gap that stops the game being finished (a missing core feature, a crash, a
broken save). 4: something a player sees in most sessions (missing card art, silent core verb). 3: polish in a common
path, a balance fault. 2: edge polish, cleanup that lowers risk. 1: nice to have.

## The batch cycle (every generative lane)

Generate a batch, make a contact sheet, form real guesses by looking at it, ask, sync answers, wire, verify, PR, merge,
next batch. While a batch waits, do another lane. Batch size follows the person's minimum in the profile. Answers to
a question kind recurring three times should be a rule, so stop asking it.
Name every preview sheet put to the owner so it reads alone: a running number, the subject, the reading order ("before, A, B, C", "old left, new right"), the agent's own first choice, and a score against earlier picks when they serve as the yardstick; the owner can then answer by letter.

Pictures in a pull request, issue or comment are uploaded as attachments with `gh --attach` (gh 2.99.0 or newer), never committed: `--shots` does it for `issue-pr` and `pr-shots`, and `gh issue comment N --attach FILE` or `gh pr comment N --attach FILE` for a comment. A link to a file that is already in a private repository uses `https://github.com/OWNER/REPO/blob/BRANCH/PATH?raw=true`; a `raw.githubusercontent.com` link there shows the reviewer a 404.

## What a reviewer gets

Every PR, issue and PR update comment is written for a person deciding whether to merge. Two rules:

**Screenshots of every visible change.** Art, animation, UI, scenes, effects, layouts, video, models, store pages:
attach pictures to the PR, the issue and every update comment that changes what shows. Before and after when a before
exists (same camera, same crop), one contact sheet for a batch. **Prefer an animated GIF** in every PR, for graphics
and gameplay alike: a looping GIF of the sprite, effect, UI or scene in motion, or a short gameplay capture of the
change in play (a few seconds, small enough to show inline, under about 10 MB). A still is the fallback only when
nothing moves or no capture route exists; say why in the PR. Capture with what the
project already has: the engine in batchmode or a scripted play-mode capture ([engine-verify](engine-verify.md)), a
browser screenshot for web pages, the contact sheet the batch cycle made. Upload them as attachments (above); do not
commit them to the branch. `grw.py done` and `hold` refuse an
item on a visible lane without `--shots <files>` or `--no-shots "<why>"`; the run report shows them per item. A lane
sets `"visible": true|false` in the profile to override its kind. Each shot file (relative to the repo; URLs are not
checked) must exist and be newer than the first claim of this round of work (a handoff or a new session claiming it
again does not age the shots; `redo` starts a new round), so an old picture or a typo cannot pass as new evidence;
`--allow-stale "<why>"` keeps them and records the reason.

**A PR with a visible change shows it; a PR with none owes no pictures.** This is the owner's rule (PR 136,
2026-12-06): a PR with a visible change "isn't ready for review (Draft) until it gets screenshots up", and "If it's a
change that is not visible, it is exempt." Visible means a person sees it on screen. Code counts when it changes what
a person sees: UI scale, layout, text, menus, a behaviour in play. A change nobody sees owes none: build
configuration, platform support, a refactor, tests, docs, CI, even when a line of text is reworded along the way. The
test is whether a picture would show the reviewer that the change works.

Two things settle it without asking, and only towards pictures: a visible lane, and a changed file that is plainly
visible. The built-in list covers pictures, fonts, video, UI markup and styles, web components, scenes, prefabs,
animations, materials and shaders; the profile's `visible_paths` adds to it, such as the folders of UI built in
code. No list can say that a code change shows nothing, so for every other PR the agent says which it is, and the
PR shows the answer. Nothing is decided for it in either direction: a default of "owed" once drafted build
configuration for pictures, and a default of "none" would send menu code to review without any.

For a visible PR the pictures are taken last: once the work is finished and the PR is ready for review, after the last
change, so they show what the reviewer is asked to merge. Capture it (a route in
[engine-verify](engine-verify.md), a browser screenshot, a scripted capture), keep the files outside the commit, push
the work, then:

- `issue-pr ... --shots <files>` uploads them with `gh --attach` into a `Screenshots` section of the PR body, inline.
  Paths are relative to the repository or absolute; a URL is linked as given. It refuses a file that is not there, a
  file older than the branch's last commit (it shows an earlier state; `--allow-stale "<why>"` keeps it), and a gh
  older than 2.99.0, which cannot upload (upgrade it).
- Any other PR, or new pictures after a review fix: `pr-shots <id> --pr N --shots <files>` replaces that section in place.
- Visible, no pictures yet: `--shots-later` opens the PR as a **draft** with a `Screenshots: owed` section (a plainly
  visible PR opens that way with no flag at all). The item stays with the agent, no person is asked to look, and the
  verification steps are held. `pr-shots --shots` then marks the PR ready for review, writes the held steps, and names
  the `wait-human --pr N` that follows. A repository without draft pull requests gets an open PR that is held back
  from review the same way. `pr-shots <id> --pr N --shots-later` does the same to a PR already in review.
- Cannot capture after trying the routes above: ask the owner how on askwright (`wait-human <id> --set <set>`), with
  what was tried as background. The PR stays a draft. "The editor is not open on this worktree" is a reason to open
  one or to use another machine's, not to ask.
- Nobody sees it: `--no-shots "<why>"` opens the PR ready for review with `Screenshots: None` and the reason, where
  the reviewer reads it. It is refused on a visible lane (art, animation, UI, video, juice and the other visible
  kinds), in `done`, `hold` and `log` too, and on a PR whose changed files include a visible path (the refusal lists
  them). A change on a visible lane that truly shows nothing belongs in another lane: `grw.py set <id> lane=<lane>`.
- None of the three on a PR that is not plainly visible: `issue-pr` and `pr-shots` refuse and name them.
- A draft that owes pictures it never needed: `pr-shots <id> --pr N --no-shots "<why>"` marks it ready.
- `wait-human --pr N` and `--ready` refuse a PR whose body has no picture and no `Screenshots` reason, so a PR opened
  another way is caught before a person is asked to look.
- PRs already waiting on review: `pr-sync` files one small ready item (`shots_of`, value 3, `work.prs.shots_value`)
  for each open agent PR whose body shows neither. A plainly visible one is turned back into a draft
  (`gh pr ready --undo`) until `pr-shots` marks it ready again; a PR already a draft for another reason, such as an
  askwright hold, is left as it is. Any other PR stays in review while the item asks what it shows. A draft that
  still owes its pictures gets an item too, once the session that opened it is no longer working it, so the next
  session is handed the capture and the draft does not wait for good.
  `work.prs.shots: false` turns this off.

### Pictures that no longer load

`pr-sync` also checks every image link in an open agent PR's body and in the agent's own comments on it. A link is stale when it is a `raw.githubusercontent.com` link to a private repository (it 404s in the browser) or its file is gone at that ref (a deleted branch). Each PR with stale links becomes one small ready item (`images_of`, value 3, `work.prs.images_value`; `work.prs.images: false` turns the check off). Work it with `grw.py pr-images N --fix`: the agent's PR body is relinked in place, and for each agent comment a new comment shows the pictures again, linking the earlier one. New links are `github.com/O/R/blob/<sha>/PATH?raw=true`, pinned to a commit so a later branch delete cannot break them. Files no longer in any ref are listed, not relinked. Comments by people are never touched.

Art lane: before generating or buying an asset, search the packs the project already owns with [AssetCat](https://github.com/digitalhobbit/assetcat) (MIT, local; `assetcat search --meaning "wooden door" --json`): 17 of 25 right hits in the top 5 on 16 px tiles, weak on characters, so look at the top 10.

An art PR with no art on its page is not reviewable. The pictures go **in the PR body itself**, inline, not only
in a later comment or a contact sheet the agent "looked at": at least one GIF or contact sheet per asset group
(per building, per sprite set), so the reviewer sees every piece without checking out the branch. This holds for
ports, cherry-picks and carry-overs of art that was shown on an older PR too: link the old pictures again or make
new ones. Before `gh pr create` on an art lane, check the body has image links; if it has none, it is not ready.

**Explanation grows with risk.** Large PRs test a merger's nerve, so the bigger and riskier the change, the more the
body must explain. Start every PR body from `grw.py pr-brief --base <base> --head <branch> --markdown`: it groups the
changed files by area and kind (code, tests, art and media, docs, settings, CI and build, generated), scores the risk
(files, code lines, risky paths such as settings, workflows and save formats, code without tests, mass deletions) and
gives a tier with what the body must hold:

| Tier | Must explain |
|---|---|
| small | what changed and why; how it was verified |
| medium | plus a breakdown by area, verification commands and results, screenshots |
| large | plus the reason for each group, risks and how each was checked, a reading order (what to skip as generated or moved), how to roll back |
| very large | plus why it is one PR or a split plan, a reviewer's checklist, a few-minute play or test script for the merger |

Fill every TODO; replace the table's "Why" column with real reasons. A change that scores very large and is not one
idea should be split before it is opened.

## Lanes and what to do in them

| Lane | Tool when installed | Verify with |
|---|---|---|
| Card and placeholder graphics | artwright, comfyui-gen, the project's card tool | wired-art check, snapshots, human pick |
| Animation | pixelwright; `grw.py track record` each render's start and end images, `track check --add` files redos when one changes | its gates, snapshots, human pick |
| Models and blockouts | polywright | render sheet |
| Sound effects and music | sfxwright for effects when installed, else musicwright; musicwright for music | sfx.py check, mw.py measure, loop seam check, human listen |
| Intro video, trailers | cinewright, marketwright | human watch; drafts only |
| Writing: dialogue, lore, card text, scripts, narration | everwrite, editwright | everwrite check, a person reads it |
| Voices | voicewright | its checks, human listen |
| Feel | game-juice (juice-scan, juice-apply) | toggle works, snapshots |
| Balance | ludowright, ldw.py simulations | seeded Monte Carlo, findings file |
| Tests: add unit, integration, end-to-end, snapshot, property or regression tests, or invent a check the project lacks | the project's test tools, unity-agent, roblox-agent | the new test fails on a planted fault, then passes; never weakened to pass |
| Testing and bugs | unity-agent, roblox-agent, the project's tests | tests, headless boot, scripted play; for game state, the state-dump and replay-fixture recipe in unity-agent-workflow's test ladder (text rows at a timestamp diffed against a saved expected file). Every build handed to a person carries short notes: what to test, what is out of scope, known issues. Discovery asks: has anyone outside the team played the long modes and the top difficulty? Makers tune for their own skill. Route bots: a scripted bot plays each character's route every session as a test, and after each change the agent probes the running page (JS probes, clicks, screenshots) to check its own work ([Don't Touch the Dirt, r/aigamedev](https://www.reddit.com/r/aigamedev/comments/1xs7pj3/)). Level data: validate every level at load and fail with a message that names the level, the rule broken and the bad value; give each level its solution steps, and a test replays them and asserts the level completes, so the steps double as a solvability check. All three are unattended work: add the validator, add steps and the replay test, and file a level with no solution steps as a test gap |
| Pre-launch checks (before any public build, store page or server goes live) | the project's build and server tests, everkeep | grep the shipped build for keys and tokens; the server, not the client, decides score, currency and purchases; one account cannot read or change another's data; crashes reach a log someone reads; one backup restored for real. Source: a contractor's list of what breaks in AI-built games after launch, r/aigamedev 2026-07 |
| Unfinished features | the road, open issues, TODOs | tests, then scripted play |
| Maintenance | everkeep if present, the package manager; walk each target platform's or store's compliance list early, not in the last week | tests, build |
| Marketing plan and stats | marketwright | drafts only; numbers cite their source |

Build notes, outside players and early compliance: Hill-Whittall, Indie Game Developer Handbook (2015), chs. 2-3; book rules, unverified.

Film and video projects use other lanes and another ladder: [projects.md](projects.md).

## Discover, survey, stop and PR slots

Moved to [actions.md](actions.md), with the rest of what to do for each action `next` names.

## Approved files

When the owner approves a spec, design doc or asset, record it: `grw.py approve <files>` stores each file's sha256 in `approved.lock` in the state folder. An approved file changes only after a new approval. `grw.py approved --check [files]` exits 1 and names every approved file that changed or vanished, and any named file never approved; run it before a session claims work done, and ask again for anything it names.

## Appetite and shaping

From Singer, Shape Up (ch. 3, 8, 13). An appetite (`add --appetite N`) is a session budget set before design. A `redo` once
the sessions spent reach it sets `appetite_blown`; `claim` then refuses with code `appetite-blown` until `analyse` reshapes it
or `--new-route` names another way. Never just extend. `add` flags grab-bag titles ("redesign X", "polish", "2.0") without
`--problem` (the moment the current way breaks); `claim` flags an L item with no problem and appetite. Three
`checkpoint --hill up` in a row return `stuck_uphill`: spike the unknown in code, split it, or ask. Push the riskiest unknown first.

## Oracle ladder

Compile, tests, headless boot, scripted play, screenshot diff, human taste. Engine projects: one worktree per session with its own editor, a warm worktree pool, batchmode tests ([engine-verify](engine-verify.md)). Climb as far as the lane allows at the
cheapest rung that can catch the mistake. A game can run and still be wrong: a green rung proves only what it checks.
Script play past the opening: agents rebuilding games they could play scored 69.9% on the opening and 45.7% on what comes later
(GameRecreationBench, arXiv 2611.41733). Cover a mid-game and an end state, from a seed or a save.
Agents dodge checks, so never weaken a test or a gate to pass, and treat a written excuse as a failure.

## Learn from the work

A grind is only as good as the plugins it drives, so every session leaves them better. Lessons come from the work and from people: a render the owner rejected and why, a reviewer's PR comment, a redo, a command that failed or needed a workaround, a step that cost many turns, an estimate far off its timing row.

- **A plugin you used** (pixelwright, artwright, comfyui-gen, sfxwright, musicwright, voicewright, cinewright, polywright, ludowright, game-juice, marketwright, askwright, chainwright, grindwright itself): write the lesson to that plugin's `LEARNINGS.md` through evergreen-learn, or fix the plugin when the fix is small and clear (its own branch and PR, under its repository's rules). Never put the game's private details in a public plugin; keep the lesson general.
- **The project**: its own docs, skills or HANDOFF.
- **Bigger plugin work** (a missing feature, a broken script): `grw.py add` an item in a `meta` lane, so it competes for time under the meta share cap instead of being forgotten.

A refused `session end` lists everything that keeps the session open under `blockers`, by kind with a count, so work through that list before the next try. It also refuses after a session that made something until it gets `--lesson "<plugin or project>: <lesson> -> <where it went>"` (repeatable) or `--no-lessons "<why>"`. Then evergreen-wrapup (chainwright runs it as every chained session's last step) harvests the transcript for anything missed and sends it to the same homes. The lessons are kept in the session_end event for the run report.

## Learn from merged PRs

Lowest priority of all grind work: it comes up only when nothing else is selectable, just before the session ends, and a usage-limit pause or `session end --force` skips it (the next session's end picks it up). A PR that merged this session and has no lesson verdict holds `session end` until triaged. `grw.py pr-lesson` lists them.

Per PR, `hw.py own OWNER/REPO --pr N` (harvestwright) counts pushes, comments and change requests:

- **Already harvested** (a lesson was taken before it closed): `grw.py pr-lesson <id> --verdict already`.
- **Smooth** (one push, no discussion): nothing to learn. `--verdict smooth`.
- **Rework** (several pushes, review rounds, change requests): the first attempt was wrong, so there is a lesson. Read the PR with its comments, name what was tried first and what worked, land it as in [Learn from the work](#learn-from-the-work), then `--verdict lesson --note "<where it went>"`. When the lesson only makes sense with the product's specifics (its mechanics, names, tuning, plans), keep it in the project's own docs: `--verdict kept-private --note ...`. A public plugin gets only the general half, never anything a competitor could learn the product from.

Without harvestwright, judge the same three cases from `gh pr view N --comments` and the commit count.

## Session end and limits

Only files and commits survive. Commit at each checkpoint. On a usage-limit warning: `grw.py checkpoint`, commit,
`grw.py session pause --reason "usage limit"`, update HANDOFF.md, print the start command. A session that dies leaves
a lease that expires after 6 hours; `sync` returns the item with a note to inspect the partial work.
