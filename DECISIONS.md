# Decisions

Policy choices and their reasons. Change one only with a reason that beats the one written here, and
update the entry.

| # | Decision | Reason |
|---|---|---|
| 1 | The official Roblox Studio MCP owns everything that touches the live DataModel; the forge never re-implements it. `rbforge push/exec/servertest/capture/save/probe --run` call that server | One engine interface, maintained by Roblox. The forge adds planning, gating, probes and evidence around it |
| 2 | The CLI is the interface; the forge's own MCP server is optional, wired disabled, and gets no new `rb_*` tool for a feature the CLI already has | Every tool schema rides along in every session that enables the server. A forge that needs a running server to answer `doctor` is unusable in a fresh session |
| 3 | Exit codes: 0 ok, 1 generic, 2 bad input or a proven defect, 3 not found, 4 a dependency is missing so nothing was proven, 5 refused. `runs --job --wait` returns 124 while the job still runs; a suite returns its failed-suite count | Agents branch on them. `incomplete` (4) is never folded into pass or fail |
| 4 | stdout is JSON (or the requested text report); progress and notes go to stderr; a bad command line and an internal error are the same JSON error object as any other failure | A caller that parses stdout must never get an empty string or a traceback |
| 5 | `doctor` exits non-zero only when the forge's own files are incomplete. An absent Studio, a closed Studio or a missing optional tool is a reported state with its fix | Install scripts and CI run `doctor` on machines with no Studio; health of the install and discovery of the game fail for different reasons |
| 6 | A gate may require evidence; it never forbids a method. `rbforge save` refuses while test state is in the place and saves with `--override REASON` | A newer tool or route the author did not foresee must still be able to finish the job |
| 7 | Skills are installed as copies with a manifest of file hashes. An install whose files all match its manifest is the forge's and is replaced in place; anything else is moved to `RBFORGE_HOME/backups` first; a foreign directory blocks the batch | Never delete user work, and never call the forge's own old copy a user copy (that kept one backup per skill per root per release) |
| 8 | Tool versions live in `rokit.toml`; `scripts/ci-tools.lock.json` adds the sha256 of each release asset CI downloads. A pin moves on purpose, with the suite re-run on the new binaries | A CI download is code execution; an unpinned or unverified one is a supply-chain hole. Newer is not a reason |
| 9 | The release archive is `git archive` of an allowlist (`scripts/build_release.py`), built twice with identical bytes, shipped with a sha256 and a receipt, and compared with the published asset after upload | Tracked files only, so a private file cannot ship; anyone can rebuild and compare |
| 10 | Runtime code is Python standard library only, 3.11+ | Nothing to install, no dependency alerts, runs from the checkout |
| 11 | Machine state (docs cache, receipts, run ledger, backups) lives in `RBFORGE_HOME`, outside the checkout | `git pull` and uninstall never destroy it; the checkout stays clean |
| 12 | No multi-client tests, one Studio window, the owner plays at gates; automation never closes a gate (0.24.0) | Multi-client automation cost more than it proved on the project that prompted the rule |
| 13 | Agent status is read from the agents' config files; their CLIs are asked only when no config can be read | `claude mcp list` health-checks every server (5-32 s measured), `hermes mcp list` took 8 s; the file is what `connect` wrote |
| 14 | 1.0.0 waits for the weak-model end-to-end benchmark (`tests/agent-benchmarks`) | The claim "a weak model ships a slice with the forge" is unproven until that run exists |
