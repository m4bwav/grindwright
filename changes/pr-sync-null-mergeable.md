bump: patch

- `pr-sync` asks GitHub again, up to 4 times 5 s apart, for any open PR whose mergeability reads unknown, and raises its conflict in that same sync. Before, an unknown PR waited for the next sync, and in a run whose only sync is `session start` that meant never: right after the base branch moves every PR reads unknown, so a night's run raised none of eleven real conflicts. Reason: owner report 2026-12-13.
