bump: minor

- `issue-tested --failed` can take the acceptance label off: set `"on_failure": "remove-label"` in `work.issues.acceptance.test`, and a failed acceptance test comments, removes the label so the issue goes back to triage, and drops the test item. The default, `comment`, keeps the old behaviour (comment only, label left on). Reason: owner decision 2026-12-18 on how a failed acceptance test should be handled.
