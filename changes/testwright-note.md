bump: patch

- `discover` and `stop` now point at testwright: a periodic bug hunt scoped to changes since the last hunt, and adding test kinds the project lacks (coverage, integration, end-to-end, golden, snapshot), offered to the user when there is little to grind or stability is suffering. Before, grind sessions never considered either. Reason: owner request 2026-12-12.
