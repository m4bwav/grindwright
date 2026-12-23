bump: patch

- A time limit ends the whole command: `product-scan` (npm and the project's own commands) and the token meter end everything they started and go on. Reason: only the shell or `npm.cmd` was ended before; on Windows the call then waited until the program behind it was done, however long that took.
- `product-scan` names under `problems` every command that gave no answer: npm without its registry, `npm view` for a package it cannot find, a command of the project that was not found or ended at its limit. Reason: npm reports its own failure as JSON too, and a scan without a network read as "nothing outdated, nothing vulnerable, nothing deprecated". A timed-out command with "deprecat" in its name was even listed as a deprecation warning.
