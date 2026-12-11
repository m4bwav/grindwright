# Project profile and road

State folder: `ai-docs/grind` in the game's repo, unless the repo's rules forbid it. If another person owns the repo or
its rules restrict what may appear there, keep the state outside it and pass `--state`.

## Set up

Once per project, when there is no `profile.json`:

1. Read the project's own rules first; they override this skill.
2. `grw.py init`, then write the profile and road (below).
3. `grw.py doctor`, and say plainly which lanes are closed by a missing plugin.
4. `grw.py plan`, and put the road and value model to the owner once, on an askwright page.

Do not act on a road that is not confirmed, beyond work every road would include (bugs, failing tests). `next`
says so with `road_warning` until it is.

## profile.json

```json
{
 "project": "Tiny Colony", "repo": "../tiny-colony", "min_value": 2, "escalate_after": 2,
 "people": {"owner": {"review_cap": 3, "aliases": ["owner-github-login"]}},
 "lanes": {
  "cards": {"kind": "art", "host": "gpu", "person": "owner"},
  "buildings": {"kind": "animation", "needs": ["pixelwright"], "batch_min": {"owner": 5}, "stack_on_pending": false},
  "bugs": {"kind": "code"},
  "deps": {"kind": "maintenance"},
  "plugin-work": {"kind": "meta"}
 },
 "hosts": {"pc": {"url": "http://127.0.0.1:8188/queue", "tags": ["gpu"]}},
 "guards": {"merge": "allow: after checks pass", "touch_main": "deny: branch", "stack_on_pending": "deny"},
 "read_only_paths": ["tasks.md"],
 "text_bans": [],
 "discover": ["test", "balance", "gaps", "marketing"],
 "order": ["owner-note", "pr-conflicts", "pr-comments", "pr-pictures", "answers", "handoff", "tickets", "other", "acceptance-tests"]
}
```

- `review_cap`: open review sets or PRs a person may have before the plugin does other work.
- `aliases`: other names for the person (a GitHub login, a nickname). `--person` accepts the name or any alias, case ignored, and the ledger stores the name. Any other name is refused with the known names listed: ask the owner and add it here, never guess.
- `kind`: art, animation, sound, music, video, edit, voice, writing, tests, juice, balance, marketing, model, demo, code, maintenance, meta. It sets the
  default plugin and the share cap. `needs` overrides the plugin list (a nested list means any one of them; sound defaults to sfxwright or musicwright); `share_cap` overrides the cap.
- `batch_min`: smallest batch per person. `stack_on_pending`: `false` defers the lane while a review is open.
- Guard values start with `allow` or `deny: reason`. Anything unset is denied.
- `ask_py`: path to askwright's `ask.py` when askwright is not installed as a plugin or skill (a clone, say). Without it `sync` cannot read any decision page and every item waiting on one stays waiting; `sync` and `next` then carry a `warning`. `GRINDWRIGHT_ASK` overrides it.
- `answer_wait_minutes`: how long a session waits for askwright answers before it stops on human decisions alone (`grw.py wait-answers`, [crew](crew.md#saying-there-is-nothing-to-do)). Default 120 (2 hours), at most 1440 (24 hours); 0 turns the wait off. `grind_loop.py` adds it to `--session-minutes`, so a waiting session is not killed as hung.
- `ask_route`: where questions go. Default `"repo"` (issue, PR comment or discussion when the project has a repository); `"askwright"` when the owner prefers decision pages.
- `text_bans`: words PR and commit text must not use.
- `visible_paths`: globs of files whose change a person sees, added to the built-in list (pictures, UI markup and styles, scenes and the like). A pattern without a slash matches the file name. List the folders of UI built in code here, such as `"src/ui/*"`: a PR that changes one owes pictures and cannot pass `--no-shots` ([loop](loop.md#what-a-reviewer-gets)).
- `pretty`: `true` indents every command's JSON for a person reading it. Off by default: one line costs an agent about a quarter fewer tokens. `--pretty` or `--no-pretty` before the command overrides it for that command.
- `meter`: optional shell command that prints the token meter's reading (the first number it prints counts). When set, every line in `events.jsonl` carries it as `mark`, so each milestone and decision shows how far into the spend it happened. Read once per command run.
- `work`: issues, todo files, task lists and remote claims ([work-sources.md](work-sources.md)). Issue settings live in `work.issues`. Among them `acceptance`, off by default: `{"enabled": true, "label": "ready for acceptance", "comment": true}` labels open issues whose referencing PRs all merged, for a person's acceptance check. It never closes an issue. Its `test` block, off unless `how` is set, has the agent test those issues first, at the lowest priority: `{"how": "<where and how this project tests, e.g. which machine, editor and doc>", "label": "tested in editor"}` ([work sources](work-sources.md)). PRs are still linked in the issue's Development section, so turn off the repository's *Auto-close issues with merged linked pull requests* with it. `verification` says where a PR's verification steps are written: `"issue"` (default), `"pr"`, `"both"`, or `"none"` to turn them off. A project with no `work.issues` sets it in `work.prs`.
- `demo`: off unless `{"enabled": true, "scope": ..., "build": ...}`; then `discover` raises the demo lane ([demo.md](demo.md)).
- `order`: which kind of work `next` picks first. The example is the default: what the owner said at session start,
  merge conflicts on the agent's open PRs, owner comments on them, pictures those PRs still owe (`pr-pictures`: a
  draft waiting for screenshots, or image links that no longer load), askwright answers, another session's handoff,
  issue tickets (green-lit when `require_greenlight` is on), everything else, and last of all acceptance tests of
  merged work (`acceptance-tests`, when `work.issues.acceptance.test` is set). Inside a category, priority and
  value rank as before. Categories left out follow the listed ones in default order; an unknown name is a `doctor`
  conflict. `owner-note` is fixed in first place: whatever the owner asks for at session start or mid-session
  (`add --owner-note`) overrides the order, and listing it lower is a `doctor` conflict that changes nothing. When nothing is selectable, the `stop` step names its `ticket_sources` to file proposals from:
  `work.tasks` and `work.todo` paths, `work.plans` (a list of design docs or folders, default "unbuilt design-doc
  sections"), and open issues.

Project specifics (snapshot suites, slots, required skills) stay here or in the project's own docs, never in the plugin.

## road.json

```json
{
 "finished_means": "One sentence a player would agree with.",
 "confirmed": false,
 "milestones": [{"id": "core", "title": "Full run playable start to end", "weight": 3, "status": "works; no ending"}]
}
```

Derive it from design docs, code and gaps. Weight 3 means the game cannot ship without it, 1 means polish. The owner
corrects it once on an askwright page. A complete run is rarely the whole game: draft what comes after it too (extra
modes, side systems, features), so the owner cuts milestones rather than has to think of them. On that page, set `confirmed` to true only after that.
