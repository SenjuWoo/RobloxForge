# Decisions

Policy choices and their reasons. Change one only with a reason that beats the one written here, and
update the entry.

| # | Decision | Reason |
|---|---|---|
| 1 | The official Roblox Studio MCP owns everything that touches the live DataModel; the forge never re-implements it. `rbforge push/exec/servertest/capture/save/probe --run` call that server | One engine interface, maintained by Roblox. The forge adds planning, gating, probes and evidence around it |
| 2 | The CLI is the interface; the forge's own MCP server is optional, wired disabled, and gets no new `rb_*` tool for a feature the CLI already has. Every `rb_*` tool has a CLI command (tested) | Every tool schema rides along in every session that enables the server. A forge that needs a running server to answer `doctor` is unusable in a fresh session |
| 3 | Exit codes: 0 ok, 1 generic, 2 bad input or a proven defect, 3 not found, 4 a dependency is missing so nothing was proven, 5 refused. `runs --job --wait` returns 124 while the job still runs; a suite returns its failed-suite count; `receipt` returns 0 for `verified_playtest`, 2 for a run with errors, 4 otherwise; `agent connect` returns 1 when any agent failed; a skill install blocked by a foreign folder returns 5 | Agents branch on them. `incomplete` (4) is never folded into pass or fail |
| 4 | stdout is JSON (or the requested text report); progress and notes go to stderr; a bad command line and an internal error are the same JSON error object as any other failure | A caller that parses stdout must never get an empty string or a traceback |
| 5 | `doctor` exits non-zero only when the forge's own files are incomplete. An absent Studio, a closed Studio or a missing optional tool is a reported state with its fix | Install scripts and CI run `doctor` on machines with no Studio; health of the install and discovery of the game fail for different reasons |
| 6 | A gate may require evidence; it never forbids a method. `rbforge save` refuses while test state is in the place and saves with `--override REASON` | A newer tool or route the author did not foresee must still be able to finish the job |
| 7 | Skills are installed as copies with a manifest of file hashes. An install whose files all match its manifest is the forge's and is replaced in place; anything else is moved to `RBFORGE_HOME/backups` first; a foreign directory blocks the batch | Never delete user work, and never call the forge's own old copy a user copy (that kept one backup per skill per root per release) |
| 8 | Tool versions live in `rokit.toml`; `scripts/ci-tools.lock.json` adds the sha256 of each release asset CI downloads. A pin moves on purpose, with the suite re-run on the new binaries. The rokit release `tools/install-toolchain.ps1` bootstraps from is pinned there by version and sha256 | A CI download is code execution; an unpinned or unverified one is a supply-chain hole. Newer is not a reason |
| 9 | The release archive is `git archive` of an allowlist (`scripts/build_release.py`), built twice with identical bytes, shipped with a sha256 and a receipt, and compared with the published asset after upload | Tracked files only, so a private file cannot ship; anyone can rebuild and compare |
| 10 | Runtime code is Python standard library only, 3.11+ | Nothing to install, no dependency alerts, runs from the checkout |
| 11 | Machine state (docs cache, receipts, run ledger, backups) lives in `RBFORGE_HOME`, outside the checkout | `git pull` and uninstall never destroy it; the checkout stays clean |
| 12 | No multi-client tests, one Studio window. The owner's play is the final acceptance and no automated run is reported as that; an agent does not stop between phases to wait for it | Extra clients open windows on the user's screen and cost more than they prove; puppets, QA slots and a client pilot prove multi-party behaviour in one session. Waiting after each phase would contradict a request for a whole game |
| 13 | Agent status is read from the agents' config files; their CLIs are asked only when no config can be read | `claude mcp list` health-checks every server (5-32 s measured), `hermes mcp list` took 8 s; the file is what `connect` wrote |
| 14 | 1.0.0 waits for the end-to-end benchmark (`tests/agent-benchmarks/01`): the same request with and without the forge, with the model in real use, scored on the finished game | "The forge makes the game better" is unproven until that run exists. It scores results and never steps: a checklist of steps written for one model penalises a better one |
| 15 | By default each agent gets ONE skill, the router `roblox-game-development`, which carries the 24 specialists as `specialists/<name>/SPECIALIST.md` files it loads on demand (not `SKILL.md`: Hermes and Codex scan skill roots recursively). `--full-set` also installs them as separate skills. A router install takes back separate specialist copies only when the forge's own manifest proves them untouched; edited copies stay where they are and are reported. Specialist bytes stay identical to the source | Every listed skill costs its name and description in every turn of every chat of every agent, Roblox or not: 25 skills were 9,964 bytes per agent root, the router alone about 400. Source layout is unchanged, so the release and the tests that read `skills/<name>/` stay as they were |
| 16 | An installed skill is `current` when its recorded file hashes equal what this checkout would install, whatever release stamped it; `stale` means the content really differs. `doctor` reports this per agent with its fix, never as a forge failure | A patch release that changed no skill called 290 byte-identical copies stale and asked to rewrite them all |
| 17 | The look at a screenshot is attested on the receipt (the image's sha256 in the CLI, `screenshot_inspected` in MCP), never while collecting it. A blank frame is not an image | Nobody can vouch for a picture before it exists. The old single step stopped an honest agent at `playtest_observed_partial` and let a careless one certify an image it never saw |
| 18 | The genre plans live only in `templates/genre/<genre>.md`; `rbforge plan` and `rbforge new` read them from there | The same plans were kept in Python and in Markdown, had drifted apart, and no command showed the Markdown |
| 19 | Push maps files with `rojo sourcemap` when Rojo is installed; the built-in reader is the fallback and must give the same table (tested) | Rojo decides where a file belongs, not the forge |
| 20 | Guides state engine facts, options and traps with their evidence. They set no step order, count or style without an engine or protocol reason | Models improve faster than guides. A rule written to steer one model caps the next, and taste copied from one game is wrong for the others |
| 21 | `docs/roblox-briefs/` is generated from `skills/` by `scripts/build_briefs.py`, and a test compares them | Kept by hand, five of 23 had drifted |

## Kept on purpose

- The `mismatched` key in `push` output is never filled (Studio reports `rolled_back` instead); removing it
  changes the output format.
- `verification.classify_console` and `live._CONSOLE_ERROR` judge a stack-less error line differently; no
  captured real console sample shows which is right yet.
- No `CREATE_BREAKAWAY_FROM_JOB` for detached jobs: not provable offline, and the flag fails inside a job
  that forbids breakaway.
- MCP arguments are type-checked strictly (`"limit": "5"` is refused with the working call in the hint).
