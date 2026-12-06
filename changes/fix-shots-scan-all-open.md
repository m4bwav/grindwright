bump: patch

- pr-sync now checks every open agent PR for missing pictures, not only the PRs that moved since the last sync. Before, a PR opened before the pictures rule and untouched since was never drafted or given a pictures item. The check reads only the PR list, so it costs no extra calls. Reason: owner report 2026-12-06, a ready PR with no pictures.
