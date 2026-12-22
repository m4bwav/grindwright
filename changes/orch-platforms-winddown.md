bump: minor

- `grind_loop.py` tells every session when it will be killed (`--session-minutes` or `--max-hours`) and an earlier time from which it starts nothing new, records where the item stands, commits and ends. The gap is a tenth of the session's time, 2 to 15 minutes; `--wind-down MINUTES` sets it and 0 leaves the paragraph out. Reason: the session still running at the limit was killed mid-step without having known the limit, so its work stayed uncommitted and HANDOFF.md stale. Idea from the design notes of fractal (plasma-ai/fractal, Apache-2.0), written fresh.
