<div align="center">

![RobloxForge: the cyan hexagon mark beside the tagline 'Teaches AI agents to build, test and verify Roblox games through Studio's official MCP and current docs', with chips for slice plans, the offline gate, docs search, live servertest and 25 skills](docs/presentation/hero.png)

[![CI](https://github.com/SenjuWoo/RobloxForge/actions/workflows/ci.yml/badge.svg)](https://github.com/SenjuWoo/RobloxForge/actions/workflows/ci.yml)
[![Release](https://img.shields.io/github/v/release/SenjuWoo/RobloxForge?label=release&color=3ec8e8)](https://github.com/SenjuWoo/RobloxForge/releases/latest)
[![Python](https://img.shields.io/badge/python-3.11%20%7C%203.14-7fa9b6?labelColor=0b1520)](https://github.com/SenjuWoo/RobloxForge/blob/main/.github/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-3ec8e8?labelColor=0b1520)](LICENSE)

**[Install](#install)** · **[Tour](#a-two-minute-tour)** · **[Commands](#commands)** · **[Skills](#the-skill-catalog-the-actual-product)** · **[How it works](#how-it-works)** · **[Status](#status)** · **[Changelog](CHANGELOG.md)**

</div>

RobloxForge is a free, local-first workbench that teaches general AI agents how to
build, test, debug and verify Roblox games using Roblox Studio's official MCP and
current Roblox documentation. Any model with the official Studio MCP already controls
Studio. What no model carries in its head is this month's API, which engine traps bite
silently, and whether the thing it just built really works. RobloxForge supplies those:
current docs, checks that find real defects before Studio opens, probes and live tests
that measure the running game, and receipts for what was observed. How to build is left
to the agent. **It is not another Studio MCP.** The official one,
built into Roblox Studio, owns the live engine, and RobloxForge never duplicates it.

## What you get

- **A loop that works, then the whole game.** `rbforge new` writes a working starter kit (loader, remotes, rate limiter, safe load/save, HUD, specs) plus a plan that keeps your request as the scope, says who owns what, and names what to prove first.
- **A gate before Studio boots.** `rbforge check` runs StyLua, selene, luau-lsp with Roblox definitions, Lune unit specs and a structure audit. Anything it could not run is reported as `incomplete`, never `pass`. It also warns about high-severity trap leads, requires by a custom alias, and specs that need the Roblox engine; warnings never change the exit code. Vendored packages, recovery snapshots, git-ignored folders and nested worktrees are left out and counted.
- **Current docs, not model memory.** `rbforge docs` keeps a local sparse copy of Roblox's public creator-docs and ranks results by what a page declares.
- **Proof for models that cannot see.** Reviewed probes answer visual questions with numbers: what blocks a sight line, what is off-screen or clipped, whether scale fits the avatar, where players fall through.
- **Live tests that prove something.** `rbforge servertest` runs a test as a temporary server Script in Play through the official MCP, with `--repeat N --restart` streaks, the failed run's console kept, and a per-project run ledger.
- **Pushes that never eat someone's edit.** `rbforge push` checksums every write, says when a playtest still runs the old sources, refuses to overwrite a script edited in Studio since the last push, and backs up whatever it replaces.
- **Receipts with levels.** Only a scenario whose observations RobloxForge recorded reaches `verified_playtest`; a claim stays a claim.
- **25 agent skills, listed as one.** Hermes, Claude Code, Codex, Grok and Kimi each get the router skill, which carries the 24 specialists as files it loads on demand (about 400 bytes of skill listing per turn instead of 10 KB), and a 19-tool MCP server that is wired in **disabled** so it costs no context outside Roblox work.

![Terminal: rbforge doctor --no-probe reports RobloxForge v0.28.0 with complete files, Studio running with the MCP setting on, the official MCP launcher found, tool calls that match the installed Studio, a creator-docs cache of 2244 docs, the Luau tools found and type definitions ready](docs/presentation/screenshot-doctor.png)

## Install

**Windows:** download the source zip from the [latest release](https://github.com/SenjuWoo/RobloxForge/releases/latest), extract it, and run `START-HERE.bat` (guided first run: installs the skills, runs doctor). Or from a shell:

```powershell
git clone https://github.com/SenjuWoo/RobloxForge
cd RobloxForge
.\Install.ps1                    # install the skills into your agents, then doctor
```

The scriptable lifecycle does the same work with no prompts and real exit codes:

```powershell
.\Install.ps1 -ConnectMcp -Docs  # also wire the forge's own MCP server (switched off) and fetch docs
.\Install.ps1 -Toolchain         # also install the pinned Luau toolchain (rokit, rojo, stylua, selene, ...) and type definitions
.\Install.ps1 -Agent claude      # one agent instead of all
.\Install.ps1 -FullSkillSet      # also install the 24 specialists as separate skills
.\Install.ps1 -DryRun            # show what would run, change nothing
.\Update.ps1                     # git pull, then refresh the agent-side copies (-FullSkillSet too)
.\Uninstall.ps1                  # remove the wiring RobloxForge put in your agents
.\Uninstall.ps1 -WhatIfOnly      # show what would be removed, change nothing
.\Uninstall.ps1 -RemoveState     # also delete the machine state listed below
```

Needs Python 3.11+. The code runs from this checkout; nothing is installed elsewhere.
`-Toolchain` downloads a pinned rokit release and checks its sha256; nothing else has to be installed first.
`rbforge` is `rbforge.cmd` in the checkout (PowerShell, cmd) with a POSIX `rbforge` launcher
beside it (Git Bash): run it from there, add the folder to `PATH`, or call
`python src\rbforge_cli.py` directly.

What it writes lives in one state folder outside the checkout, `%LOCALAPPDATA%\RobloxForge`
(override with `RBFORGE_HOME`): the creator-docs cache, verification receipts, the push
ledger, the run ledger, cached type definitions and backups of agent configs it edited.
`Uninstall.ps1` un-wires the agents first, while the CLI that knows what it wrote still
exists; delete the folder without it and each agent keeps a skill for a tool that is gone
and an MCP entry pointing at a path that no longer resolves. It keeps the state folder
unless you pass `-RemoveState`, and leaves the checkout for you to remove.

Nothing here costs money. Roblox Studio, the official MCP server, every recommended
library and every asset path in the skills are free; `rbforge plugins` reports what each
paid tool would change and what replaces it for $0.

## A two-minute tour

```text
rbforge doctor                      # full health report, each fact independent
rbforge new mygame --premise "an obby: dodge lasers and reach the end"
rbforge plan "add a leaderboard"     # one change to an existing game: which guides, what to decide and prove
rbforge check mygame                # offline gate: format, lint, types, unit specs, structure
rbforge docs update                 # fetch official creator-docs (git-sparse)
rbforge docs search "ProcessReceipt"
rbforge evidence --test tests/Smoke.server.luau RbforgeTest   # console, test result and a screenshot, recorded
rbforge receipt "first loop works" --observation <id> --inspected <sha256>   # after you looked at the image
rbforge push src/Server/Main.server.luau   # or ALL; checksum readback, conflict guard
rbforge servertest tests/Combat.server.luau CombatTest --ready "workspace.BootStage=players-wired"
rbforge servertest tests/Boss.client.luau --dm Client --repeat 3 --restart   # 3 passes in a row, fresh Play each
rbforge servertest --suite tests/suites.json --sessions 2 --detach  # release proof in the background
rbforge runs --job <id> --wait      # done / running (exit 124) / died, with the run's report
rbforge runs --text                 # every recorded live run: pass rate, streaks, last failure
rbforge audit .                     # existing project: what to fix first, ranked
```

![Terminal: rbforge plan for an obby returns kind game, the core loop, who owns stage and death, and what comes after the loop; rbforge plan add a leaderboard returns kind feature, the progression and data store guides and the questions to decide; rbforge docs search Part.Touched ranks BasePart first because it declares Touched](docs/presentation/screenshot-plan-docs.png)

![Terminal: rbforge new laserrun writes the client and server entry points, services, shared modules, a client pilot and a Starter server test; rbforge check laserrun passes stylua, selene, luau-lsp, four Lune specs, the project maps and coverage of 16 Luau files: 10 pass, 0 fail, Studio work may start](docs/presentation/screenshot-new-check.png)

`servertest` needs a running playtest (it refuses Edit mode with exit 4) unless `--restart`
owns Play. The test reports by setting the attribute to `"PASS ..."` or `"FAIL ..."` on
`workspace` or on its own Script. Cleanup destroys the test Script, which kills the threads
it started; use `--grace <seconds>` when the test triggers deferred game work. `--repeat N`
exits 0 only for N passes in a row; the first failure stops the streak and leaves that Play
session running for inspection. A failed run keeps the console it printed (error lines in
the report, the whole text in `console_log`), and every run lands in a per-project ledger
that `rbforge runs` reads. Details:
`skills/roblox-game-development/references/testing-debugging.md`.

## Commands

`doctor`, `check` and `audit` print a readable report (`--json` for machines); `probe <name>`
prints the Luau, `telemetry` CSV, and `runs --text` / `optimize --text` plain text. Everything
else prints JSON, and so does every error: `{"ok": false, "error": {"code", "message", "hint"}}`
on stdout with a non-zero exit code, including a mistyped command line.

| Need | Command |
|---|---|
| Health report, each fact probed on its own | `rbforge doctor [--no-probe] [--json]` |
| Honest capability matrix (probed, not assumed) | `rbforge capabilities` |
| New project: starter kit + plan + next steps, in a new folder or one that holds no game yet | `rbforge new <path> --premise "..."` (`--genre <g>` to name the genre) · `scaffold` |
| What to build first: a game's first slice, or the guides for one change | `rbforge plan "a tower defense with gacha units"` · `rbforge plan "add a leaderboard"` · `rbforge plan <genre> "<premise>"` · `rbforge plan --change "<request>"`. Words that fit both answer `unclear` with the command for each |
| Offline gate before Studio | `rbforge check [path] [--scope static unit structure] [--changed-only] [--full] [--json]` |
| Existing project: ranked fix order, every remote handler | `rbforge audit [path]` · `review` · `project` |
| Which optimization levels this project has earned | `rbforge optimize [--root] [--premise]` |
| Creator-docs cache | `rbforge docs status\|update\|search\|read` · `read <class, path or URL> [--around MEMBER] [--max-chars N] [--offset N]` |
| Roblox type definitions for luau-lsp | `rbforge types status\|fetch` |
| Luau toolchain status | `rbforge tools` |
| Push sources into Studio, checksum-verified | `rbforge push <files\|ALL> [--force]` |
| Run Luau in Studio / ready-made diagnostics | `rbforge exec <file> [--timeout N]` · `rbforge probe [name] [--run] [--dm Edit\|Client\|Server]` |
| Copyable kits | `rbforge templates [name] [--to DIR]`: `qa-minimal`, `dev-bridge`, `balance`, `scale-yard`, `movement-guard` |
| Live test in Play | `rbforge servertest <file> <attr> [--suite] [--repeat N --restart] [--dm Client]` |
| Screenshots from named views; save the place when no test state is in it | `rbforge capture --views views.json --out DIR` · `rbforge save` |
| Playtest `TELEMETRY` console lines to CSV | `rbforge telemetry console.txt` · `--live` reads the open Studio |
| Live run history | `rbforge runs [--test] [--last N] [--text]` |
| Evidence from Studio, then a receipt | `rbforge evidence [--test FILE [ATTR]] [--project] [--scenario] [--revision]` · `rbforge receipt "<task>" --observation ID --inspected SHA256` |
| Optional plugins and their free alternatives | `rbforge plugins` |
| Optional 3D route (Blender, GLB budget; never uploads) | `rbforge assets status\|check <export>` |
| Optional external map prover | `rbforge map status\|prove <spec>` |
| Agent wiring and skills | `rbforge agent status\|connect\|disconnect <agent\|all>` · `rbforge skills status\|install\|update\|remove` |

### Verification levels

A receipt says how much was actually observed, and only one level means "it works":

| Level | Means |
|---|---|
| `unverified` | nothing usable |
| `static_only` | static checks passed, no runtime evidence |
| `playtest_claimed` | the agent says it tested; RobloxForge observed nothing |
| `playtest_observed_partial` | tooling observed a run, but a test, console read or inspected screenshot is missing |
| `playtested_with_errors` | an observed run reported errors |
| `verified_playtest` | a scenario ran and its observations were recorded by RobloxForge |

`verified_playtest` takes two steps. `rbforge evidence` records the console, a test result and a screenshot, and
returns an `observation_id` with the image's path and sha256. Look at the image, then run `rbforge receipt
"<task>" --observation ID --inspected SHA256`, naming the same project, scenario and revision. A blank frame does
not count as an image, and a claim without an observation stays the caller's word. `receipt` exits 0 for
`verified_playtest`, 2 for a run with errors and 4 when nothing was proven. The MCP tools `rb_collect_evidence`
and `rb_verify_receipt` do the same, with `screenshot_inspected: true` in place of the sha256.

### Pushing scripts safely

`rbforge push src/Server/Main.server.luau` (or `ALL`) copies sources into the open place through the
official Studio MCP and reads each one back. It remembers what it wrote, so a script someone edited in
Studio since the last push is refused as a `conflict` instead of being overwritten; `--force` overwrites
it. Whenever push replaces a source it did not write itself, the Studio copy is cloned into
`ServerStorage.rbforge_backups` first and listed under `backed_up`. A push during Play lands
in the Edit place and reports `playtest_running`, because the playtest keeps the old sources until the next
Play; a Studio older than 0.751 has no Edit place during Play, and the push is refused (`RBF-PLAY-002`).

Files land where Rojo would put them: push reads the tree from `rojo sourcemap` when Rojo is installed and from a
built-in reader otherwise, and the report says which (`mapped_by`). Nested project files, `globIgnorePaths`,
`emitLegacyScripts` and script run contexts are followed; `syncRules` need Rojo. A folder that became a script
keeps its children, and every file that did not land carries a `why`.

## Connecting agents (installed OFF by default for token discipline)

There are two MCP servers. **Roblox Studio's own** gives an agent the open place: run Luau, playtest,
screenshots. Turn it on in Studio: Assistant > ... > Manage MCP Servers > Enable Studio as MCP server, then
Assistant Settings > MCP Servers > Quick connect for your agent. For an agent that list does not have (Hermes,
Grok, Kimi), use the command in `skills/roblox-studio-mcp/references/client-setup.md`. A registered server loads its
tools into every chat, Roblox or not: if your agent has a tool gateway that starts MCP servers on demand, put it there
instead. `rbforge doctor` shows per agent whether it is registered or on demand. **The forge's own** (`rb_*` tools) is optional, because the CLI does the same work.

The 19 `rb_*` MCP tools can be handy during Roblox work but waste context in every other
session. `rbforge agent connect` therefore wires the forge's MCP server **disabled** into
each agent, and `rbforge skills install` installs one router skill per agent: its description
is the only part an unrelated chat pays for, and it loads a specialist only when the task needs it.

```text
rbforge agent connect all       # or: hermes | claude | codex | grok | kimi
rbforge skills install all      # --full-set also installs the 24 specialists as separate skills
rbforge agent status
```

| Agent | Wired as | Enable for a Roblox session |
|---|---|---|
| Hermes | `robloxforge`, `enabled: false` | `hermes config set mcp_servers.robloxforge.enabled true`, restart |
| Claude Code | user-scope + per-project disable array | `/mcp` toggle in-session (no global off-switch exists; brand-new dirs start enabled) |
| Codex | `[mcp_servers.robloxforge] enabled = false` | flip the flag in `~/.codex/config.toml` |
| Grok | same TOML shape | `grok mcp enable robloxforge` |
| Kimi Code | `mcpServers.robloxforge` with `"enabled": false` in `~/.kimi-code/mcp.json` (`KIMI_CODE_HOME` honoured) | set `"enabled": true` in that entry, restart |

Disable it again when done to reclaim the tool schemas. Studio's own server is separate; `rbforge agent connect`
never adds or removes it. `agent connect` and `agent disconnect` exit 1 when an agent's config could not be
changed; a config that cannot be edited safely is left as it was.

## The skill catalog (the actual product)

- **roblox-game-development**: router skill: which guide a request needs, server/client ownership, security, proof, engine sharp edges. Installed, it carries every specialist below as `specialists/<name>/SPECIALIST.md`.
- **roblox-docs**: current-knowledge system: search and read the official `Roblox/creator-docs` corpus locally, freshness reported honestly.
- **23 topic skills** (`roblox-luau`, `roblox-networking`, `roblox-data-stores`, ...): adapted from the MIT EL4CTEO pack and maintained here; the table in `roblox-game-development/SKILL.md` routes to them. `references/assistant-skills.md` covers Roblox's own `rbx-*` skills inside Studio.

Upgrading from an install of all 25: the separate copies RobloxForge's own manifest proves untouched
are removed; an edited copy stays where it is and the install reports it. `rbforge skills status`
compares every installed copy with this checkout by content hash (`current`, `stale`, `modified`,
`partial`, `foreign`), only calls an agent `current` when every one of its profiles agrees, and prints
a short summary by default (`--full` for every skill in every root). `rbforge doctor` shows the same
per agent with the fix.
Resolution priority baked into both first-party skills: observed runtime > current official
docs > verified community practice > model memory.

## How it works

<p align="center">
  <img src="assets/hero.svg" alt="Two layers: the official Roblox Studio MCP built into Studio owns the live place, instances and scripts; RobloxForge sits on top and owns current docs, slice discipline, security rules and receipts" width="100%">
</p>

| Piece | What |
|---|---|
| `src/rbforge_cli.py` | the CLI |
| `src/rbforge/check.py` | offline verification gate (rungs 1-3 of the ladder) |
| `src/rbforge/audit.py` | health audit of an existing project: a ranked fix order and every remote handler with its guards |
| `src/rbforge/plugins.py` | optional-plugin detection, each with a free alternative |
| `src/rbforge/assets.py` | optional 3D route: Blender and Roblox add-on detection, GLB triangle budget check (never uploads) |
| `src/rbforge/mapkit.py` | optional adapter for an external map prover: discovers it, checks its deps, returns its own report (never touches Studio) |
| `templates/starter/` | the working starter kit `rbforge new` writes: loader, remotes, rate limiter, safe load/save, HUD, specs |
| `templates/genre/` | the first slice of each genre, as `rbforge plan` and `rbforge new` return it |
| `mcp_server/server.py` | 19-tool MCP server (doctor, capabilities, docs, check, audit, plugins, assets, planning, reviews, receipts, probes, traps, evidence) |
| `skills/` | 25 agent skills (2 first-party + 23 topic skills adapted from an MIT pack); installed into Hermes/Claude/Codex/Grok/Kimi as one router skill that carries the rest |
| `tests/run_tests.py`, `tests/checks_*.py` | the test suite, no Roblox required (in the repository, not in the release zip) |
| `scripts/build_release.py` | the release zip, built twice from Git and compared, with a `.sha256` and a receipt |

- **Runs from the checkout.** No daemon; machine state lives in one folder you can delete.
- **Absence is a skip, never a pass.** A missing formatter lowers coverage and the report says so.
- **Studio work goes through the official MCP.** RobloxForge reads state, pushes sources and runs tests through it; it never ships its own engine bridge.
- **Third-party tools are evaluated, not vendored.** See [docs/INTEGRATIONS.md](https://github.com/SenjuWoo/RobloxForge/blob/main/docs/INTEGRATIONS.md).

Register the MCP server manually (all agents, disabled) instead of using the installer:

```text
python src\rbforge_cli.py agent connect all
```

## Status

Only what was observed is listed as verified; the version is in the [changelog](CHANGELOG.md).

| Area | Status |
|---|---|
| Studio + official MCP detection & live handshake probe | verified on Windows 11 (44 tools, 2026-12-22); the forge's calls also match the 50 tool schemas of Studio 0.751 |
| `rbforge servertest`: Play preflight, `--ready`, Client tests, `--grace`/`--keep`, `--suite` | verified against a live Studio place (0.18.0) |
| `servertest --repeat/--restart`, failure console capture, run ledger (`rbforge runs`) | verified offline against a session double (0.22.0). Live 2026-11-26 on a disposable place: `--sessions 2` (= `--repeat 2 --restart`) started Play from Edit, restarted it and passed both runs. Failure console capture **not yet run live** |
| `servertest --detach`, `runs --job --wait`, Studio lock, source snapshots (0.23.0) | verified live on a disposable place: detached `--suite --sessions 2` PASS 2/2 in 17 s with `source_sha256` and the tested commit in the report; a second `rbforge exec` during the run refused (`RBF-STUDIO-004`); a manifest entry that could not be read failed as its own suite. With the installed `rbforge` and no Studio open, a detached run was still `running` when checked from a separate call and ended `done` with `RBF-STUDIO-001` after 46 s |
| `device-layout` probe (0.23.0) | verified live on a disposable place: three presets (phone, tablet, console) set from Luau, a fixed 900 px bar reported off-screen on the phone only, a 30 px button reported on all three, a scale-sized button never; the viewport was restored |
| `save-check` probe, `exec` no-return note, `assets check --require-uv` (0.23.0) | `save-check` live: two test attributes -> "no", cleared -> "yes"; `exec` live: Studio returns `nil` for no return and `print()` is not returned; UV check on fixtures |
| creator-docs sparse cache + ranked search | verified (2,244 docs indexed, 2026-12-24) |
| `rbforge check` offline gate (static / unit / structure) | verified; skips reported as `incomplete`, never `pass`. Vendored, snapshot, git-ignored and nested-worktree paths left out of every rung (0.22.1, reproduced on a fixture with a vendored package and a git worktree). Specs under `tests/` that need the engine (Jest, TestEZ, undeclared `game`) are listed in an `engine-specs` warning, not run in Lune |
| `rbforge new` one-command project + plan | verified; the starter kit passes its own gate, and its live server test, client remote path and HUD were run and inspected in Studio Play (0.19.0). Later changes are proven offline only (static gate, and Lune with a fake engine): the refusal reasons (`LastRefusal`), the live test that restores the tester's profile, and the Input Action System controls |
| `rbforge audit` ranked project health report | verified offline on fixtures and on a real codebase (0.19.0, 0.28.0) |
| `rbforge push`: checksum readback, rollback, class-change backup | verified against a live Studio place. The Rojo mapping, run contexts and kept children of 0.28.0 are proven against real Rojo 7.8.1 and a DataModel double, **not yet live** |
| 0.28.0 Studio changes: time limits and polled long tests, the saved-or-error answer of `save`, probes choosing the running game, the rewritten sweeps, `ui-audit`, `sound-audit` | verified on doubles and under Lune, **not yet live** |
| `capture` and `evidence` name a sleeping display as the cause of a blank frame (0.29.0) | the display state was read on Windows 11 with the screen on; the sleeping case is proven on doubles, **not yet live** |
| Kit `movement-guard` | its spec runs under Lune, including the naive version that must fail; not yet run in a game |
| `rbforge push` refuses during Play on older Studio builds (`RBF-PLAY-002`) | verified against a live Studio place (0.20.0): refused in Play with exit 4, 10/10 synced after Stop |
| `world-audit` probe (floating, inside, stray attachments) | verified against a live Studio place (0.20.0): three planted faults found, three controls quiet, skip list reported |
| Trap lint T046 (deprecated `InputAction:Fire`, `AnalyticsService:Fire*`) | verified offline on fixtures and on a real codebase: 12 hits, all real deprecated calls, no false positives (0.21.0) |
| `rbforge push` conflict guard and backup-before-overwrite | verified against a live Studio place (0.17.2): conflict, `--force` backup, ledger re-push |
| Plugin detection with a free alternative for every entry | verified (filename-based) |
| Doctor, capabilities matrix | verified |
| Skill install into every Hermes profile, Claude/Codex/Grok/Kimi | verified; manifest-backed, per-profile status by content hash, non-destructive reinstall; router install and the move from 25 separate skills run on real agent homes (0.26.0) |
| Kimi Code MCP wiring | verified on fixtures and on a copy of a real `mcp.json` (connect, status, disconnect restores the bytes); not yet used in a live Kimi session |
| Verification receipts: observed console, inspected screenshot, server test | verified live through the MCP tools (`verified_playtest` reached and refused correctly). The CLI form and the two-step image check of 0.28.0 are proven on doubles only |
| End-to-end benchmark: the same request with and without RobloxForge, scored on the finished game | **not yet run** |

v1.0.0 waits for that benchmark. See
[tests/agent-benchmarks/01-build-the-request.md](https://github.com/SenjuWoo/RobloxForge/blob/main/tests/agent-benchmarks/01-build-the-request.md).
Every release is listed in the [changelog](CHANGELOG.md).

## Trademark notice

Not affiliated with, endorsed by, or sponsored by Roblox Corporation.
"Roblox" and "Roblox Studio" are trademarks of Roblox Corporation, used
here descriptively. Roblox documentation is fetched at runtime from
Roblox's public repository (CC-BY-4.0) and never redistributed by this repo.

## License

[MIT](LICENSE)
