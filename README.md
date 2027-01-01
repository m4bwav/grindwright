# grindwright

![A grindstone throwing sparks on a night-time desk, beside a board of colored work cards and a monitor showing a pixel art game](https://raw.githubusercontent.com/m4bwav/grindwright/main/.github/images/banner.jpg)

Keeps an indie game moving the way a grinding solo dev would. It ranks work across lanes by value first, with a person's minutes as the discount. It does what needs no person, asks its questions where the project already talks (issues, pull request comments, discussions, the wiki) or, when there is no such place or the owner prefers it, on an askwright decision page, and moves to another lane instead of waiting. Every session ends with the same start command.

Status: 0.33.0. It has run on real projects, with a person at the keyboard and overnight ([the log](ai-docs/log/index.md)). It has not finished a game.

## Install

New to this? Start with [Getting started](https://github.com/m4bwav/grindwright/wiki/Getting-Started). You need [Python 3.9+](https://github.com/m4bwav/grindwright/wiki/Install-Python) and [Git](https://github.com/m4bwav/grindwright/wiki/Install-Git); the [GitHub CLI](https://github.com/m4bwav/grindwright/wiki/Install-GitHub-CLI) is optional.

In Claude Code:

    /plugin marketplace add m4bwav/grindwright
    /plugin install grindwright@grindwright

Google Antigravity: `agy plugin install https://github.com/m4bwav/grindwright`.

Then say "grind on my game" in the game's folder. Details are in the [wiki](https://github.com/m4bwav/grindwright/wiki).

## What's inside

- `skills/grindwright/SKILL.md`: the loop and its rules.
- `skills/grindwright/scripts/grw.py`: ledger, selector, gates. `grw.py --help` lists the commands.
- `skills/grindwright/scripts/grind_loop.py`: bounded unattended driver. Dry run by default. `grind_crew.py` runs several at once.
- `skills/grindwright/scripts/grind_report.py`, `grind_index.py`, `grind_decisions.py`: a page per run, a page of every run on the computer, and the owner's decisions in their own words.

What it can do beside ranking a list, each with an example in the [wiki](https://github.com/m4bwav/grindwright/wiki):

- Read issues, a todo file and a task list, and answer on GitHub: questions, green lights, acceptance tests, merged-PR lessons ([GitHub](https://github.com/m4bwav/grindwright/wiki/Working-with-GitHub)).
- Keep a pull request a draft until it shows pictures of the finished change, when the change can be seen.
- Look for work nobody listed: missing tests, outdated or vulnerable npm packages, deprecations.
- Notice when an animation's source image changed, or an approved file is no longer the approved one.

It does not promise a finished game. No game found in the survey shipped from truly unattended work, and whether a game is fun stays a person's call.

Plugs into artwright, pixelwright, musicwright, sfxwright, cinewright, game-juice, polywright, ludowright, comfyui-gen and marketwright when present, and says which lanes are closed when one is missing.

## New work off

When the pull requests, issues and questions pile up faster than you can review them, turn new work off. The grind keeps answering what you raised (review comments, answers, green lights, merge conflicts and broken picture links on its open PRs) and starts nothing new: no backlog items, no discovery, no proposals, no new questions. With nothing of yours left it stops cleanly as `no-new-work`. Turn it back on and the backlog ranks exactly as before.

```
python skills/grindwright/scripts/grw.py --state <project>/ai-docs/grind new-work off
python skills/grindwright/scripts/grw.py --state <project>/ai-docs/grind new-work on
python skills/grindwright/scripts/grw.py --state <project>/ai-docs/grind new-work show
```

The setting is stored per project. `grind_loop.py --no-new-work` and `grind_crew.py --no-new-work` (or `"no_new_work": true` in the crew file) do it for one run only. Details: [new-work.md](skills/grindwright/references/new-work.md).

## Handing work over

When two people grind one project, each session keeps to its own items and branch. Work moves between them two ways:

- **Stale takeover.** Once an item's owner has gone quiet (no commit on its branch, no claim renewal, for 12 hours by default; set `"takeover": {"stale_hours": N}` in `profile.json`), `grw.py next` offers it as `continue-stale` and `claim` takes it over, continuing on top of the owner's branch in a new worktree. A live owner is never taken over.
- **Handoff on purpose.** `grw.py handoff <id> --to sam --left "..." --next "..."` pushes the work in progress, writes the note, releases the claim and marks the item for the addressee (or `anyone`). Run from a terminal while the owning session is away, it only releases and marks.

Each computer can also keep to its own lanes: `machines.<name>.lanes` or `skip_lanes` in `profile.json` says who takes which, so the one without a graphics card is not offered the art.

Details: [references/handoff.md](skills/grindwright/references/handoff.md).

## Acceptance labels: turn off GitHub's auto-close

With `work.issues.acceptance` on, a merged PR labels its issue `ready for acceptance` and a person closes it after checking the work. `issue-pr` still links every PR to its issue, so it is listed in the issue's Development section. GitHub treats every such link as a closing reference, whatever the PR text says, and by default closes the issue when the PR merges. So in each repository that uses acceptance labels, open Settings > General > Issues and turn off **Auto-close issues with merged linked pull requests**. No API reads or changes that setting, so grindwright cannot do it for you.

GitHub's docs describe the setting for linked PRs only and do not say it stops a closing keyword (closes, fixes, resolves) in a commit message, which closes the issue when the commit reaches the default branch. So `issue-pr` still refuses a branch whose commits carry one. Details: [work-sources.md](skills/grindwright/references/work-sources.md).

## Works with

grindwright picks the work. The real making happens in other plugins, and the more of them are installed, the more lanes it can run without you.

- [askwright](https://github.com/m4bwav/askwright): every question grindwright can't answer goes on an askwright page, recorded in the ledger. It switches lanes instead of waiting, and the next session reads your answers. Ten decisions take one sitting, not ten interruptions.
- Lane plugins: [pixelwright](https://github.com/m4bwav/pixelwright) (animation), [artwright](https://github.com/m4bwav/artwright) (art), [sfxwright](https://github.com/m4bwav/sfxwright) and [musicwright](https://github.com/m4bwav/musicwright) (sound and music), [voicewright](https://github.com/m4bwav/voicewright) (voices), [cinewright](https://github.com/m4bwav/cinewright) (shots and edits), [polywright](https://github.com/m4bwav/polywright) (3D models), [ludowright](https://github.com/m4bwav/ludowright) (balance) and [editwright](https://github.com/m4bwav/editwright) (writing). A lane counts as workable only when its plugin is installed, so the selector never ranks work that nothing can do.
- [tokenwright](https://github.com/m4bwav/tokenwright): holds skill and session budgets down, which matters when grindwright runs many sessions in a row.

Details and an example run: [Works with](https://github.com/m4bwav/grindwright/wiki/Works-With).
