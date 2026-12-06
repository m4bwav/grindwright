# What to ask, and when

Back to [SKILL.md](../SKILL.md).

- Ask as soon as a person is clearly needed: taste, money or machine time beyond the agreed budget, scope, anything
  hard to undo. Decide reversible small calls yourself and flag them in one line. Never stop to wait for an answer while other work is selectable; the one wait is `wait-answers` before a stop ([crew](crew.md#saying-there-is-nothing-to-do)).
- Every question has a real guess, made after looking at the media, in a plain reply as well as on a page. Its `confidence` is `high` or `low`. The gate refuses placeholders. A guess never
  licenses skipping the question.
- Worth asking: picks with room for a free note, and direction before a batch. Not worth asking: technical calls,
  go-aheads, naming, housekeeping, "start now?", or content you can invent and the owner can cut (which cards, which
  names). Decide those; for content, make a small pilot and show it.
- One item per screen, at most 12 per set. New lanes start with a small direction-first pilot.
- Before review, check physical sense yourself, which automatic gates miss: does the material fit (no wooden roof on a
  stone smelter), is scaffolding in front, is it lit when idle?
- `grw.py queue` orders proposed questions by how much they unblock. Past a person's review cap, ask nothing more: draft (at most as many as the cap, never in a no-stacking lane) or do different work.
- Ask where the project already talks. On a repository, a question about an issue goes on that issue
  (`issue-question`), one about a PR in a PR comment, open design questions in a discussion or a `proposal` issue;
  `issue-sync` and `pr-sync` bring the answer back. Use an askwright page instead when the profile says `"ask_route": "askwright"`, for picks that need side-by-side media, for private or money questions, and for projects with
  no repository. Both can run together: link an askwright page from the issue or PR when a pick
  needs it, and record the answer back on the issue.
- Use askwright sets by project and by person. Missing askwright: write the questions to `ai-docs/grind/questions.md`
  with guesses and say so.
- After any redo, rebuild every derived review artifact (contact sheet, GIF, PR media) and look at it. Declare them
  with `grw.py derived`, record the look with `grw.py look`.
- Automated judges (artwright-judge, pixelwright checks) screen work before a person sees it; they never replace the person.
