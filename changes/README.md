# Change files

A pull request that changes the plugin adds one file here instead of editing the version or the top of
CHANGELOG.md. Name it after the branch (`changes/answer-wait.md`). The first line is the size of the change, then a
blank line, then the CHANGELOG entry as one or more `- ` bullets, each with its reason:

```
bump: minor

- What changed, in a sentence or two, and what it was before. Reason: owner request 2026-12-06.
```

- `patch`: a fix, or docs and tooling only.
- `minor`: something new a person or agent can see or use.
- `major`: something that stops working the old way.

On every push to main that brings change files, the `version` workflow runs `python scripts/bump.py --release`. That
takes the largest bump waiting here, sets the next version in `.claude-plugin/plugin.json`, `plugin.json`, `VERSION` in
`grw.py` and `metadata.version` in SKILL.md, puts every entry under the new heading in CHANGELOG.md, deletes the
files and pushes one commit to main. It then tags that commit `vX.Y.Z` and publishes the GitHub release with that
section as its notes. Each pull request writes its own file, so two of them never edit the same lines.

`python scripts/bump.py` (no argument) checks that every copy of the version agrees, every file here is well formed,
and nothing was written under `## Unreleased` in CHANGELOG.md; CI runs it on every pull request.
