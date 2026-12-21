bump: minor

- `grw.py pr-lesson`: every PR merged in a session gets a lesson triage (already harvested, smooth, lesson, kept-private) before `session end`, as the lowest-priority step: only once nothing else is selectable, skipped by `--force` or a usage-limit pause. PRs with several pushes or review rounds mean the first attempt was wrong; their lesson lands in a plugin, or in the project's own docs when it would give away product specifics. Uses harvestwright's `hw.py own --pr`. Reason: owner request; lessons from back-and-forth on merged PRs were being lost.
