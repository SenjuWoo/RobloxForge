# Changelog

## 0.29.0 - 2026-12-25

### Added
- A blank screenshot says when the display was asleep. Studio draws nothing while Windows has the screen switched
  off, and `rbforge capture` and `rbforge evidence` blamed a covered or minimized window. They now ask Windows for
  the state of the display when a frame is blank and name the real cause.
- Guides: own terrain material slots (which numbers are free, how to paint them, why a ray or `ReadVoxels` does not
  tell the slot), the colour of terrain grass blades, foliage from alpha cards by script, wind and trample systems
  that must leave steps and boulders alone, keeping the screen awake for an unattended run.

### Fixed
- The world-building guide said custom terrain materials need Expanded Terrain. Scripts can use them in any place;
  only Studio's own terrain tools need the setting. A new place has room for 41 of them beside the 21 defaults.
- Trees and rocks that seem to float in a fresh Edit capture: the capture guide says the terrain can still be coarse
  and how to check before moving anything.

Facts reported by one project and not reproduced here say so in the text.

## 0.28.0 - 2026-12-24

A full review of the forge: every command, rule, probe and guide was read against the current engine
reference, and what was wrong, narrow or written around an older model is fixed. Studio-side changes are
proven on doubles, under Lune and against real Rojo, not yet in a live Studio; the README status says which.

### Added
- `rbforge evidence` and `rbforge receipt`: the top proof level can be reached from the command line. You
  confirm the screenshot after looking at it, by its sha256. A blank screenshot does not count.
- `rbforge plan "add a leaderboard"` answers as one change to an existing game: which guides to read, what
  to decide, what to prove. It used to return a design for a whole game. When the words fit both a game and a
  change, the answer is `unclear` with the command for each, not a guess.
- Kit `movement-guard`: a server check for teleporting and speeding that puts a refused body back at its last
  clean position, with a spec that fails on the obvious version.
- Probe `ui-audit` names borders that a `CanvasGroup` or a scrolling list cuts off.
- Trap T047: a scripted camera that moves without `Camera.Focus`, so lamps far from the old focus go dark.
- `rbforge doctor` shows per agent whether Studio's own MCP server is registered or on demand behind a tool
  gateway, and whether the Roblox type definitions are ready.
- `rbforge docs read BasePart` takes a bare API name or a page URL, reads whole pages with `--max-chars` and
  `--offset`, and starts at a member's declaration with `--around`. `docs search` finds the class that declares
  an inherited member (`Part.Touched`), constructors and constants.
- Guides: launch requirements (content ratings, reaching players under 16), TestService and Studio's command
  line, Studio MCP permissions, `BindReceiptHandler`, Robux transfers and Creator Rewards, journey events, a rim
  test for rocks and trees on slopes, painted faces on dynamic heads, decals on round meshes, pictures
  that show blank at first, dragging with a free cursor, claims a server should not take from a client.

### Fixed
- `rbforge save` reported success whatever Studio answered. It now succeeds only when Studio says the place is
  saved, and refuses while the `hide` probe holds a piece.
- `rbforge push` puts files where Rojo puts them: Wally packages with dots in their folder names, nested projects,
  ignored paths, run contexts, project files with comments. A folder that became `init.luau` keeps its children,
  and every file that did not land says why.
- `rbforge probe NAME --run` read the Edit place during a playtest without saying so. It reads the running game.
- Runs are no longer cut by Studio's call limit: `exec --timeout` works, and `servertest` above 240 seconds is
  split into short calls so its Script is always removed.
- Probes: `sound-audit` waits for slow sounds, covers `AudioPlayer` and ids in scripts, and names refused, silent
  and muted ones; `world-audit` ignores trigger volumes; `walk-sweep` takes slopes and water into account;
  `wall-sweep` and `box-scan` judge turned parts; `ui-audit` and `device-layout` skip closed menus and find cut-off
  elements; `restore` no longer loses a piece; `capture-quality` can restore the level after Play.
- `rbforge check` said "Clean" over high-severity trap leads. It now lists them in one warning, prints one line per
  kind of warning (`--full` for all), and no longer calls `@lune/` scripts, Jest specs, `require(assetId)`,
  commented project files or unchosen formatting a defect. Dot folders are not the game. On Windows a project below
  a folder with accented letters is reported as not typechecked, because luau-lsp cannot read it, not as broken.
- Trap lint, review and audit: `pcall(store:GetAsync(key))` is caught, retry helpers and promises count as guards,
  current `...Async` names are covered, named handlers and `OnServerInvoke` are read. HUD code, comments and
  throttled sends are no longer reported.
- The raw DataStore sample could lock a player out for ten minutes when they left while loading or during an
  autosave.
- Guides named members that do not exist, taught an old Character Controller Library API, called Tools supported
  under server authority, and gave wrong limits for MemoryStore, Quick Words, SLIM and images. The deprecation map was
  compared with the engine reference by script. The shot samples send the aim point, not a camera direction.
- `rbforge new` works in a folder that has a repository, a README or agent files but no game, reads the genre from
  the premise, and declares no require alias the engine cannot resolve. The starter's live test passes on every run
  and gives saved coins back; its action works with keyboard, gamepad and touch.
- Codex could fail to start after `agent disconnect`; a comment could count as wiring; failed wiring and blocked skill
  installs exited 0. `doctor --no-probe` reported Studio's MCP as failed.
- `Install.ps1 -Toolchain` needed Rust. It downloads a pinned rokit, checks its sha256 and fetches the type
  definitions. The `rbforge` launcher works where Python is only `python3`.

### Changed
- Guides state engine facts, options and traps. Fixed step orders, counts and one game's taste are gone, and an
  agent no longer stops after each phase to wait for the owner's play, which stays the final acceptance.
- The router skill has a row for every common request, names CLI commands that work in a default install, and is
  shorter. Install text says plainly that `agent connect` wires the forge's own server; Studio's is connected in Studio.
- The benchmark that gates 1.0.0 compares finished games for the model in real use; it no longer scores steps.
- The genre plans live in `templates/genre/` only. `docs/roblox-briefs/` is generated from `skills/`.
- MCP: compact results; `rb_vertical_slice_plan` needs only the request; `rb_docs_read` takes `offset`; the inputs
  `screenshots_inspected` (collect) and `screenshot_captured` (receipt) are gone.
- Removed `templates/source-controlled/` and an outdated list of Roblox's built-in skills.
- Scripts that import the forge's Python modules: `live.rojo_targets`, `live.script_name` and
  `live.rojo_parent_classes` are gone. `rojo_tree.read(project_file).targets` maps each file to its parent, name and
  class. The commands and their JSON are the interface that is kept stable, not the modules.

## 0.27.2 - 2026-12-23

Corrects the terrain formula in the guides and adds engine facts measured in live projects. Skills and
documentation only: no command, MCP tool or template changed.

### Fixed
- The fractional occupancy formula in the terrain guide put solid ground 2 studs above the height asked for,
  and the guide said the opposite. The `0.5 +` is gone, the rule the engine draws by is written down, and it
  covers cave roofs and walls. Terrain built with the old formula stands 2 studs high: write it again, or
  seat what stands on it with a downward ray.
- The debugging table said smooth terrain settles below the filled height; solids are drawn above it.
- `MouseDelta`, `MouseWheel` and the touch and trackpad key codes of the Input Action System are speeds per
  second. The input guide gave them no unit; it now says to multiply by the frame's delta time.

### Added
- Turning off Roblox's default camera and controls: `StarterPlayer.CreateDefaultPlayerModule = false`; an
  empty `PlayerScriptsLoader` override no longer does it.
- `VirtualInput` for tests, per input type: what reaches the game with Studio in the background and what
  needs Studio in front.
- A body the server moves is drawn late on clients (about 190 ms in one Studio session); how to time an NPC's
  swing for it and how to measure it.
- Raycasts skip a part whose collision group ignores the ray's group even when an include list names it.
- A game that binds Tab has to disable the player list first.
- Terrain checks: wait about 0.15 s after `WriteVoxels` before casting rays, and do not judge terrain by an
  Edit capture, which can show a coarse level of detail.
- Studio MCP input: typing takes `text_inputs`, clicking takes `instance_path` or `AbsolutePosition` without
  the GUI inset.
- The asset guide names `eyeproof model` as an optional look at every side of a mesh before import.

Facts reported by one project and not reproduced here say so in the text.

## 0.27.1 - 2026-12-22

Works with Studio 0.751, which changed the capture tool and keeps the Edit place usable during Play.

### Fixed
- `rbforge capture` and `rb_collect_evidence` failed on every screenshot: Studio 0.751 requires
  `datamodel_type` on `screen_capture`. Both now send the view Studio is showing (`Edit`, or `Client`
  during a playtest).
- A failed capture in `rb_collect_evidence` came back as "no screenshot" without a reason. The observation
  now has `capture_error`, and the MCP reply shows it under `capture.error`. A reply with text and no
  image counts as failed; it was reported as captured.
- A playtest is recognised by its Server or Client datamodel, not by a missing Edit one: Studio 0.751 lets
  tools use Edit during Play. `rbforge save` still refuses while a playtest runs, `capture` still takes the
  player's view, and evidence is no longer recorded as `Edit`.

### Added
- `rbforge doctor` compares the calls the forge makes with the tool schemas the installed Studio serves
  (`studio_tools`: `ok`, `drift` or `unknown`) and names each argument or tool that changed. It reads
  Studio's own cache file, so it works with `--no-probe` and beside a running agent.
- `rbforge push` reports `playtest_running`, and its note says when a playtest still runs the old sources.

### Changed
- The Studio MCP reference covers the 50 tools of Studio 0.751: `get_best_practices`, `open_place`,
  `close_place`, `get_permissions`, `request_permission_change` and `generate_animation_from_video` are
  new, and the rules for `datamodel_type` and for editing during Play are rewritten.
- `CODE_OF_CONDUCT.md` says what is in scope in plainer words; the rules are the same.

## 0.27.0 - 2026-12-22

Plans build the whole request, visual doubts get measured, and one stale copy of the skills is gone.

### Changed
- `rbforge plan` and `rbforge new` keep the request as the `scope`: the build order is the first loop to
  prove, and the plan says to carry on until everything the request names is in and played. Before, the
  rule was "build ONLY step 1", and agents delivered a slice when a game was asked for. The router skill,
  the genre recipes and `AI-INTEGRATION.md` say the same.
- Fixed style and size prescriptions are gone from the guides (one lighting preset, a four-colour palette,
  primitives by default, a 3-5 hero-prop limit). They now state what to decide and how to check it.
- The Studio MCP reference covers the current 44 tools, including `list_place`, `list_plugin_guis` and
  `capture_plugin_gui`.
- Rojo 7.8.0 -> 7.8.1 in `rokit.toml`, the scaffold manifest and the guides.
- The installed skill's `KNOWLEDGE-PATH.txt` names the RobloxForge checkout and a CLI command that works
  without `PATH`.

### Added
- "Prove what you see" in `testing-debugging.md`: for a model without vision, or with a doubt about an
  image, which probe settles the question with numbers (occlusion, clearance, scale, walkability, UI
  bounds, motion). `capabilities` and `doctor --vision no` name those probes.

### Fixed
- `capabilities` and `doctor` called live control, playtest, input and capture `verified` while Studio was
  closed, because the MCP launcher lists its tools without it. They now read `runtime_required` until a
  Studio is connected.
- `rbforge plan "<sentence>"` took the first genre-like word: "a story driven rpg" planned a horror game and
  "a zombie wave survival game" a tower defense. A genre name now wins over a feature word.
- `tools/install-toolchain.ps1` never moved a tool that rokit's global manifest already had, so tools run
  outside a checkout stayed on old versions. It now updates existing entries and reports the versions seen
  from outside the checkout.
- `typing-luau.md` claimed a dictionary keyed by an instance reads as optional. It does not; the section now
  shows what the analyzer really reports and how to make a missing key visible.

### Removed
- `knowledge/vendor/`: an older copy of the 23 specialists in `skills/` and a second copy in one-file form.
  The router sent agents to it for "deeper detail", where they found replaced advice. The archive is about
  0.3 MB smaller.
- `docs/archive/` (old state and plan files; the Git history has them).

## 0.26.4 - 2026-12-18

CI hardening: the pinned-toolchain download retries; no forge behaviour change.

### Fixed
- `scripts/install_ci_tools.py` made one download attempt per tool, so a single TLS handshake
  timeout failed a whole CI or release run (the first v0.26.3 release attempt failed this way and
  passed unchanged on a re-run). A failed download is now retried up to 4 attempts with exponential
  backoff (5, 10, 20 s) when the failure is transient: a timeout, a reset or refused connection, a
  truncated body, HTTP 408, 429 or 5xx. Any other HTTP 4xx (a wrong pin) fails at once, and a sha256
  mismatch is still refused without a retry. A new test drives the retry, the bound and the
  no-retry cases with a fake connection.

## 0.26.3 - 2026-12-18

Agent contract: the learning loop; no forge behaviour change.

### Changed
- `AGENTS.md`: a `lesson-inbox/` entry is taken on its merits (applied or rejected, not only
  reproduced as a defect) and closed with `lesson.py done <file> --into <where>`; anything learned
  about another owner's tool, forge or skill that the next agent should not rediscover goes to that
  owner with `lesson.py drop <owner>`. A few lines were tightened to keep the file under its 6 KB
  ceiling.

## 0.26.2 - 2026-12-17

The shipped knowledge now names the 0.26.1 pins; no forge behaviour change.

### Fixed
- `knowledge/source-manifest.json` listed old toolchain versions (Rojo 7.7.0, StyLua 2.6.0, Selene
  0.31.0, luau-lsp 1.70.1, Lune 0.10.5, wally-package-types 1.6.2). Each entry now names the
  `rokit.toml` pin, and a new test fails when the manifest or `typing-luau.md` falls behind
  `rokit.toml`.
- `typing-luau.md` still named luau-lsp 1.70.1 as the pinned version. It now names 1.71.0. Every
  example and every rule an analyzer can check was re-run on luau-lsp 1.70.1 and 1.71.0 with
  each version's pinned definitions, and both versions gave the same result for each one.
- Two general rules in `typing-luau.md` were stated too broadly and did not reproduce as written
  on either version. A nullable parameter can be omitted when it is the last one; it needs an
  argument only when a parameter follows it. The "Ambiguous syntax" example now ends the previous
  line with a name (`local x = y`), because a number literal (`local x = 1`) does not trigger it.
- The comments on the Rojo project-map rules in `check.py` and the matching test titles now say
  the rules were checked with Rojo 7.7.1 and 7.8.0. Both binaries were re-run on every rule.

## 0.26.1 - 2026-12-17

Toolchain pins moved to the current upstream releases; no forge behaviour change.

### Changed
- Rojo 7.7.1 -> 7.8.0, StyLua 2.6.0 -> 2.7.0 and luau-lsp 1.70.1 -> 1.71.0 in `rokit.toml`, the
  scaffold manifest, `scripts/ci-tools.lock.json` (release-asset SHA-256 digests read from GitHub on
  2026-12-17) and the tooling references. `rbforge types fetch` now caches the 1.71.0
  `globalTypes.d.luau` (new pinned SHA-256).
- luau-lsp 1.71.0 analyses with the new Luau type solver by default. The full gate with the semantic
  examples required (`RBFORGE_REQUIRE_LUAU_LSP=1`) and `rbforge check` on a fresh `rbforge new`
  scaffold give the same results as on 1.70.1.
- Rojo 7.8.0 changes `rojo upload` (new endpoints and API key scopes); the forge only runs
  `rojo build` and `rojo sourcemap`, and the project-map rules in `check.py` (optional `name` in
  `default.project.json`, data files, a folder mapped twice, `.md` refused, empty tree refused) were
  re-run against the 7.8.0 binary with the same outcome.
- `upstreams.json` records the three versions as tested.

## 0.26.0 - 2026-12-15

One skill per agent instead of 25, skill status by content, bounded listings and Kimi MCP wiring.

### Changed
- `rbforge skills install|update` now puts ONE skill in each agent, `roblox-game-development`, which
  carries the 24 specialists as `specialists/<name>/SPECIALIST.md` files (byte-identical to the source,
  MIT licence beside them) and loads them on demand. 25 listed skills cost 9,964 bytes of name and
  description in every turn of every chat in every agent root; the router costs about 400. `--full-set`
  (`Install.ps1 -FullSkillSet`, `Update.ps1 -FullSkillSet`) also installs the specialists as separate
  skills. On upgrade, separate specialist copies that RobloxForge's own manifest proves untouched are
  removed; edited copies stay where they are and are reported.
- `rbforge skills status` judges an install by content hash: a copy whose files equal what this
  checkout installs is `current` whatever release stamped it (a patch release with no skill change no
  longer reports 290 stale copies), and `stale` means the content really differs. A same-content
  reinstall copies nothing.
- Output shape: `skills status` prints a bounded summary per agent (`roots`, `mode`, `state`,
  `current`, `counts`, at most 6 `problems`, `fix`); `--full` keeps the per-skill and per-root maps.
  `probe` with no name lists name, datamodel and the first sentence of the purpose; `--full` lists the
  parameters too. Both stay under 8 KB (tested, with `capabilities` and `doctor --json`).
- JSON on stdout is compact when stdout is not a terminal, indented at a terminal.
- A usage error now also carries `fix` and `next` (the exact command to run next, for example
  `rbforge doctor --help`), and an unknown option of a subcommand is reported with that
  subcommand's usage.
- The release zip also ships `AGENTS.md`, `CLAUDE.md`, `DECISIONS.md` and `docs/INTEGRATIONS.md`, the
  files the agent contract names. The maintainer records and the suite (`STATE.md`, `PLAN.md`,
  `QUALITY.md`, `tests/`) stay in the repository, and the shipped `AGENTS.md` now says so; a test
  builds the archive and fails on any file a doc names that is neither in it nor declared
  repository-only by that same doc.
- `doctor --json` no longer repeats the live MCP tool list, the docs freshness or the tool paths in
  its `capabilities` block (`rbforge capabilities` keeps them): 8,037 bytes with a live Studio on
  this PC, now 5,826. A test builds a worst-case machine (60 live tools, deep paths, every tool
  found) and holds `doctor --json` and `capabilities` 1 KB under the 8 KB ceiling.

### Added
- `rbforge agent connect|disconnect|status kimi`: Kimi Code's `mcp.json` (`KIMI_CODE_HOME`, older
  `~/.kimi`, or `RBFORGE_KIMI_MCP`) gets `mcpServers.robloxforge` with `"enabled": false`, through a
  backup and an atomic write; other servers are never touched, and disconnect restores the file.
- `rbforge doctor` reports installed-skill drift per agent (by content hash) with its fix; drift is
  this PC's state, never a forge failure.
- `Install.ps1 -DryRun` prints what would run and changes nothing; CI runs it under Windows
  PowerShell 5.1, and CI tests Python 3.14 too.

### Fixed
- `docs update` could leave the user with no creator-docs cache on Windows: when moving the new cache
  into place failed, the restore of the old one was tried once, and a handle Defender or the indexer
  held for a moment right after the rename made it fail. Every rename in the swap now retries briefly
  through one shared helper (`paths.replace`, also used by job state files), and so does the cleanup.
  This was also the gate's flaky test.

### Docs
- `AGENTS.md` is the one home of the agent contract (real `rb_*` MCP tool names, the real conformance
  tests) and `CLAUDE.md` points at it. `STATE.md` records v0.25.2 as the last good release, the
  finished 0.25.0 plan moved to `docs/archive/PLAN-0.25.0.md`, and `PLAN.md` holds open rows only.
  `QUALITY.md` added. Decisions 15 (router install) and 16 (content-hash status).

## 0.25.2 - 2026-12-11

AI-first contract: --json accepted on every command, capabilities and plan on every forge, the optional stdio MCP server `mcp_server/server.py` (`rb_*` tools), and an agent-contract test in the suite. `plan` now takes a plain-language request as well as `<genre> <premise>`.

## 0.25.1 - 2026-12-05

### Fixed
- `scripts/build_release.py` now pins UTC and LF itself, so release builds are timezone- and
  line-ending-independent: the same tag produces byte-identical archives on every machine. Landed on
  `main` after v0.25.0 (d18bd22); this release is the first to ship it.

## 0.25.0 - 2026-12-03

A whole-project audit against the forge's own claims: every finding below was reproduced before it was
fixed and has a test. No command was removed or renamed; new JSON keys are additions.

### Fixed
- `skills install` treated every untouched older install as a user copy and backed it up, one folder per
  skill per agent per release. An install whose files still match its manifest is now upgraded in place;
  only edited files are backed up.
- A mistyped command line printed nothing on stdout. It is now the JSON error object (`RBF-ARG-001`,
  exit 2) with the usage line as the hint; a bug inside a command is `RBF-INTERNAL-001` JSON instead of
  a traceback.
- `push ALL` in a project whose `$path` folders do not exist exited 0; it is an argument error naming
  them. A push that dies on one file now reports the files that landed (`error`, `not_attempted`,
  `errors`), a failed history write no longer replaces the result (`ledger_error`), and a class-change
  push reports the backup it made. A UTF-8 BOM no longer reaches a script's `Source`.
- Jobs: a lock left by a dead process whose pid was reused no longer blocks new jobs or shows a dead job
  as running; JSON state files are written through a temp file with retries.
- `capture` restores the saved camera when a quality call fails. An official MCP launcher in a folder
  whose name holds `&` or `^` now starts. A launcher that writes a lot to stderr no longer stalls the
  doctor probe. A mistyped `RBFORGE_STUDIO` or `RBFORGE_MCP_LAUNCHER` is reported by `doctor` instead of
  being ignored or raising. `RBFORGE_HOME=~/x` is expanded.
- `check`: a fresh scaffold no longer fails on a machine without rojo (the typecheck is skipped with the
  reason); project files that rojo builds (`optional` paths, `.toml`, `.csv`, `.yml`, `.jsonc`, two names
  on one folder) are accepted and every `*.project.json` is validated; selene lints every project file,
  not only `src`; a stale `sourcemap.json` no longer hides new modules; an empty folder is one clear
  skip; `.spec.lua` files run; folders with glob characters in their names are excluded correctly.
- `check --changed-only` on a clean tree is a pass that says it is not a whole-project audit; a bad
  `--base-ref` is an argument error and can no longer be read as a git option.
- Rules: `server/` and `client/` at the top level are recognised by traps, review and the project map;
  the busy-loop, pcall, handler-body and `GetService` rules read code with strings and comments masked,
  which removes false positives and finds the cases they missed; the remote-handler scan is linear
  (a 200 KB line took minutes); `optimize` reads past the first 400 KB.
- Starter project: a player who leaves while an autosave is in flight keeps the last change, and a
  profile written by a newer schema is refused instead of being stripped and saved back.
- `templates <name>`: `..` and `.` are not kit names.
- MCP server: an unhashable tool name or deeply nested JSON no longer ends the server; arguments are
  checked against each tool's schema and a mismatch is an `RBF-ARG-001` tool error; every request with an
  id is answered; `limit` and reply sizes are bounded.
- Receipts: a receipt that names a project, scenario or revision the observation did not record is no
  longer `verified_playtest`; it is capped and says which field to bind.
- `docs search`: prose queries are ranked on every term (the first and last word used to be read as
  `Owner.member`), a qualified query needs its owner to match, result URLs no longer end in `/index`,
  and enum, datatype, library and global pages have URLs. A git timeout during `docs update` keeps the
  cache. `docs read` reports a missing cache as such, says when `--around` was not found, and accepts
  the short site path the skills use (`input/input-action-system.md`). `Enum.Material` finds the enum.
- `assets check`: a GLB with no triangles, no binary chunk, out-of-range accessors or invalid UTF-8 is
  invalid (exit 2) instead of `within_limit`.
- `plugins`: names match whole, so `AtmosphereEditor` is no longer reported as a paid tool.
- `tools/install-toolchain.ps1`: the documented exit codes 2 and 4 reach the caller, and its pins are
  read from `rokit.toml`.
- CI tool installers: every download is checked against a pinned sha256, only the tool binary is
  extracted, and the wrong asset names for Linux arm64 selene and macOS StyLua are gone.
- On Windows, a first run from a shell inside a packaged desktop app created the state folder in that
  app's private copy of AppData. The folder is now created for real, and `doctor` names a split copy.

### Added
- `doctor --json`, with `payload` (is this install complete), and `failures`; `doctor` exits 4 only when
  the forge's own files are missing. An absent Studio or tool stays a reported state, exit 0.
- `scripts/build_release.py`: the release zip from `git archive`, built twice and compared, with a
  `.sha256` and a `.receipt.json`. The release workflow downloads the published asset and compares it.
  `AI-INTEGRATION.md` now ships in the zip.
- `scripts/install_ci_tools.py` and `scripts/ci-tools.lock.json` replace four separate installers; a
  test keeps the lock, `rokit.toml`, the scaffold and the type-definition pin in agreement.
- `AGENTS.md` (maintainer runbook), `DECISIONS.md`, `uabs-companion.json`.
- `tools/install-toolchain.ps1 -ListPins`.

### Changed
- Speed (same machine, best of three): `doctor --no-probe` 6.27 s to 0.57 s, `doctor` 8.14 s to 1.66 s,
  `agent status` 5.1 s to 0.17 s (it reads the agents' config files instead of starting their CLIs),
  `skills status` 1.96 s to 0.48 s, `tools` 0.72 s to 0.34 s, `capabilities` 2.63 s to 1.87 s, `check`
  on a new project 3.9 s to 3.15 s (the static tools, the specs and the rungs run side by side).
- The unit rung stops starting specs after ten minutes and reports the rest as skipped.
- A scaffold's `rokit.toml` is the forge's own file, so the pins have one source.
- `STATE.md` holds the current release only (43 KB to under 2 KB); the earlier record is in
  `docs/archive/`. New tests live in `tests/checks_<area>.py`; a test run removes its temp folders.
- Prose `docs search` queries read every page: about 1.4 s, up from 0.6 s, for correct results.

### Removed
- Dead code: `tooling.recommend`, `plugins.render`, `capabilities.snapshot`, `skills.root_for`, two
  unused rule tables in `review.py`, an unreachable receipt branch, and a `for ... do` optimize rule that
  matched every loop.

## 0.24.0 - 2026-12-02

Cheaper scale, collision, balance and QA for a from-scratch rebuild. A large action game built with the
forge was abandoned over scale, collision, balance and test overhead; each friction point was reproduced
on a disposable place (Studio 0.749) before anything was built, and the ones that no longer reproduce
are documented as such instead of worked around.

### Added
- `rbforge servertest --suite M --only NAME[,NAME]`: run named suites (by name, file name, or file name
  without its script suffix); an unknown name is an argument error that lists the real ones. Every suite
  and streak run ends with a time budget per suite, slowest first (stderr, and `budget` in the JSON); a
  run whose timeouts add up past about nine minutes says to `--detach` before it starts.
- `rbforge exec FILE --shared` (Play): runs the file as a temporary Script (or LocalScript) inside the
  game, sharing its module cache, and prints what it returns. Plain `exec` notes on stderr when the file
  calls `require`: execute_luau keeps its own module cache (reproduced: 0 there, 2 in the game).
- `rbforge capture --views views.json --out DIR`: fronts Studio's own window, forces render quality,
  places the editor camera, waits `--settle`, captures each named view to `<name>.jpg`, flags blank
  frames (a minimized Studio returns one with no error), stops at a timeout, and restores quality and
  camera in every case. Warns in Play and names a Scriptable camera.
- `rbforge save`: `save_place` behind the save-check probe, refused with one message (`RBF-SAVE-001`,
  exit 5) while a QA slot or `Stage*`/`Debug*`/`Forge*` attribute is set, or during Play (`RBF-SAVE-002`);
  `--override REASON` saves anyway and records the reason.
- `rbforge templates [NAME --to DIR]`: copyable kits, never overwriting without `--force`, text written
  with LF whatever the checkout's line endings (`.gitattributes` keeps kits LF too):
  `qa-minimal` (server smoke + client pilot manifest), `dev-bridge` (Studio-only BindableFunction that
  exposes game state and runs fixtures that outlive a test), `balance` (Lune model on the game's own
  config: time to kill, damage taken, gold per hour per skill level, design targets asserted; Studio-only
  telemetry module), `scale-yard` (stock R15 mannequin beside door/step/bench/wall/creature references,
  capture views).
- `rbforge telemetry FILE|--live [--out CSV]`: `TELEMETRY {json}` console lines to CSV.
- Probes `walk-sweep` (holes, unclimbable steps, steep ground as regions), `wall-sweep` (visible
  walk-through surfaces, thin colliders, at knee/waist/head height), `group-check` (visible parts a
  Default ray cannot hit: collision groups, `CanQuery=false` with `CanCollide=false`), `assembly-check` (welded gear as a
  character's assembly root, heavy gear, RootPriority, network owners), `scale-check` (avatar height,
  hip and jump height; tagged references in avatar-relative bands).
- A POSIX `rbforge` launcher beside `rbforge.cmd`, so Git Bash runs `rbforge` by name (kept LF by
  `.gitattributes`, shipped in the release zip).

### Changed
- `world-audit`: `max` defaults to 200 and `max=0` shows all; a capped section says "N of M shown" and
  the header counts leads not shown; every skipped piece is listed with the pattern that matched (the
  skip list was cut at `max` before).
- `save-check` also flags `Forge*` attributes (what an interrupted capture or quality probe leaves).
- The scaffold ships thin QA: `tests/suites.json` (smoke + pilot) and `tests/Pilot.client.luau`;
  `VERIFY.md` ends with "the owner played it". **Reverses 0.23.0:** the receipt template
  `docs/evidence/TEMPLATE.md` and the receipt box are gone; the run ledger and the commit are the record.
- `servertest --detach` note: direct Studio MCP calls still work during a job.

### Docs
- `CanQuery=false` takes effect only when `CanCollide` is false (creator docs, BasePart.CanQuery);
  the older sharp-edges line that said otherwise is corrected.
- Item that no longer reproduces: an `rbforge` live call no longer displaces the agent's own Studio MCP
  connection (two StudioMCP clients served Studio at once); `studio-mcp.md` corrected.
- AI-INTEGRATION: one Studio, one place, the owner plays at gates; Windows shells (Git Bash, heredocs,
  the ten-minute tool-call limit).
- Scale first and collision probes (`worldbuilding-lighting.md`), collision and scale sharp edges, thin
  QA, dev bridge and `exec --shared` (`testing-debugging.md`), playbook rows, router skill order.
- `knowledge/CURRENT-ROBLOX-TOOLCHAIN.md` matches the 0.23.1 pins and names the Rokit "path not found"
  failure of an uninstalled pin.


## 0.23.1 - 2026-12-01

Toolchain pins moved to the current upstream releases; no behaviour change.

### Changed
- selene 0.32.0 -> 0.33.0 and Lune 0.11.1 -> 0.11.2 in `rokit.toml`, the scaffold and template manifests,
  the global toolchain installer, the CI installers and the tooling reference. Full test gate re-run with the new binaries.

## 0.23.0 - 2026-11-26

Long live runs in one Studio instance: a full
manifest outlives an agent's tool call, a merge during a run changed what it tested, and a script that
returns nothing looked like a broken `exec`. Notes already covered by 0.22.x (streaks with Play
restarts, nested worktrees left out of the gate) are cited, not rebuilt.

### Added
- `rbforge servertest --detach`: the same command in a background process; returns a job id at once.
  `rbforge runs --job ID` reports running, done (with the run's JSON report and exit code) or died (the
  process is gone without a result); `--wait [--wait-timeout S]` blocks, exit 124 while still running;
  `rbforge runs --jobs` lists recent jobs. Exit 124 = still running (a suite's own exit is its failed
  count, 0-100). The lock is taken by the launcher as soon as the child starts; a child never detaches
  again, whatever spelling of `--detach` reached it. While a job runs it holds the Studio connection: other live
  `rbforge` commands refuse with `RBF-STUDIO-004` and `doctor` skips its probe
  (`RBFORGE_IGNORE_JOB_LOCK=1` overrides).
- `servertest --sessions N`: the release proof, N runs each in a fresh Play session
  (`--repeat N --restart`).
- Snapshots: test sources are read once when a suite or test is loaded and every run executes that
  text; each result carries `source_sha256`; the report's `tested` block holds the commit, the dirty
  flag and the manifest digest read before the first run, and the ledger records that commit.
- `rbforge assets check` lists GLB meshes without UVs (`meshes_without_uv`, a warning); `--require-uv`
  fails on them (exit 2).
- Probe `device-layout`: sets real device presets through `StudioDeviceSimulatorService` (scriptable from
  `execute_luau`, which runs in plugin context), reports the viewport, off-screen `StarterGui` elements and
  buttons under 44 px per device, then stops the simulation. The device emulator is scriptable after
  all: the note that said otherwise had not read Roblox's `rbx-device-simulator-lua` skill.
- Probe `save-check`: test attributes left in the Edit place (names and prefixes are parameters) and a
  "safe to save_place: yes/no" verdict. The forge cannot block the MCP's own `save_place`.
- The scaffold ships `docs/evidence/TEMPLATE.md`, a per-task receipt.
- Docs: detach, snapshots, two-session release proof, neutral-state cleanup, retry-the-intent and
  receipts (`testing-debugging.md`); unfocused-Studio frame cap and SLIM for big static worlds
  (`performance.md`); the device simulator skill, an offline layout spec, `DisplayOrder` table and
  binding order (`ui-mobile.md`); UVs, weld-then-decimate, repeatable generated meshes, tiling checks,
  import proof (`assets.md`); stuck detectors, broken lifts, `sed` on Windows (`sharp-edges.md`);
  `execute_luau` returns only the return value (`studio-mcp.md`); integrator edits after a merge
  (`development-loop.md`).

### Changed
- `rbforge exec` says on stderr when the script returned nothing (Studio sends the text `nil`);
  stdout is unchanged.
- The `perf` probe labels a flat ~66 ms frame as a likely unfocused-Studio throttle, not game cost.

## 0.22.1 - 2026-11-25

The gate judged copies of the project as the project. Two field reports: a git worktree under
`.claude/worktrees/` added "Unknown require" type errors, and a vendored package under `ServerPackages/`
added luau-lsp errors and a StyLua diff. Rung 3 already skipped
vendored and git-ignored files; rung 1 did not.

### Fixed
- `rbforge check` rung 1 leaves out what is not the project, by the same rule rung 3 uses
  (`project.excluded`): snapshot and vendored directories (`Packages`, `ServerPackages`, `DevPackages`,
  `_Index`, backups, recovery, artifacts), git-ignored paths and nested work trees (any directory with
  its own `.git`, such as a git worktree). StyLua gets `!<dir>/**` globs for them; `--changed-only`
  drops them from the file list; luau-lsp diagnostics in them are not counted, and the detail says how
  many were dropped. An analyzer exit 1 whose every diagnostic sits in an excluded file is a pass.
- Rung 3, `audit`, `review` and the trap lint also skip nested work trees.
- Type-error summaries named a file the analyzer printed as `c:\...\X.luau [game/...]` by its absolute
  path: the DataModel suffix is stripped and the drive letter compared case-insensitively, so the
  "worst files" list is project-relative again.

### Changed
- README rebuilt around real terminal captures (`docs/presentation/`): doctor, plan + docs search,
  new + check. Corrected: 19 MCP tools (one place said 18), 261 tests, `doctor`/`check` print text (not
  JSON), `Install.ps1 -Toolchain` and `-Agent` documented. The release zip carries `docs/presentation`
  so its README renders.

### Not changed
- selene still lints vendored code under `src/` (it has no negating `--pattern`); exclude it in the
  project's `selene.toml` if it warns.

## 0.22.0 - 2026-11-24

Closing a live gate on a streak, with the evidence of every failure kept. Restarting Play by hand for
"three passes in a row" loses count, and the reason for a failure goes when Play stops. The forge now
owns that loop. The Studio MCP surface
moved again (41 tools, two renamed) and the knowledge follows it.

### Added
- `rbforge servertest --repeat N`: N runs of one test or a whole `--suite` in one Studio session; exit 0
  only for N passes in a row. `--restart` gives every run a fresh Play session (stop, wait for Edit,
  start, wait for the datamodels; starts Play from Edit); `--play-timeout` bounds the wait
  (`RBF-PLAY-003`). The first failure ends the streak and leaves that Play session running for
  inspection; `--keep-going` runs all N and reports the best streak.
- Failure forensics: every run prints a marker; a FAIL, TIMEOUT or execute_luau error reads
  `get_console_output` from that marker before anything else touches Play, puts the error lines and the
  last lines in the report and the whole text in a log file (`console_log`). Single runs and suites get it
  too.
- Run ledger: every CLI `servertest` run appends one line per test to `RBFORGE_HOME/runs/<project>.jsonl`
  (commit, dirty flag, outcome, seconds, log path). `rbforge runs [--root] [--test] [--last N] [--text]`
  reports runs, passes, pass rate, current and best streak and the last failure per test. `--no-record`
  skips it.
- `rbforge --version`.
- Starter kit: every refusal in `GameService` names its reason (`false, why`), and in Studio leaves it on
  the player as `LastRefusal`; the starter's live test asserts both.
- `testing-debugging.md`: streaks, flake numbers and failure context; what bot-driven suites need
  (refusal reasons, oracles that match the design, fixtures that rebuild the world a player would have,
  bot navigation hygiene, a tuning budget). `debugging-playbook.md`: three symptom rows.
  `sharp-edges.md`: two handlers on one input action both run.
- `studio-mcp.md`: `video_capture`, `list_plugin_actions` and `open_plugin`.

### Changed
- Studio MCP reference brought to the 2026-11-24 handshake: 41 tools; `skill` and `list_skills` are now
  `get_roblox_skill` and `list_roblox_skills` everywhere the skills teach them; 17 Roblox-authored skills
  routed (new: `rbx-import-asset`, `rbx-open-cloud-usage`, `rbx-permissions`). A test fails on any old
  name taught as current.
- A single `servertest` whose execute_luau call errors now reports an `error` outcome with its console
  (exit 1) instead of a JSON error; refusals before the run (Edit mode, a bad argument) are unchanged.

## 0.21.0 - 2026-11-24

Lessons from live work: proving multiplayer, input-driven and
long-timer behaviour inside one Studio window, an active ragdoll on the current avatar joints, state that
every server shares, and current API facts. Every API member named was re-checked against the
creator-docs cache; where that project uses a call the reference now marks deprecated, the forge teaches
the replacement.

### Added
- `testing-debugging.md`: proving it in one Studio instance - QA slots that make the owner's save
  impossible to wipe from a test, puppets (services take a player or an actor) for multi-party tests with
  conserved-totals checks, a Pilot bot that plays through scriptable input bindings and `Player:Move`,
  careful and reckless policies as a difficulty oracle, a game Clock a suite can advance, fixtures that
  outlive the test script, and the cheapest-first proof ladder.
- `animation.md`: an active ragdoll on force-based `AnimationConstraint`s with measured torques, throwing
  the whole body, socket friction, root collision, rising from where the body lies, `IKControl` on
  constraint rigs.
- `persistence.md`: world facts every server must agree on - one `UpdateAsync` as the only atomic step,
  deltas, request ids in an applied ring, MemoryStore leases, messages as hints, per-key budgets, a port
  with three injected faults.
- `development-loop.md`: delegating build work without collisions.
- `studio-mcp.md`: `execute_luau` in Edit has plugin rights (a multi-client test opens windows on the
  owner's screen), a scripted camera ignores capture camera arguments in Play, sharing one Studio.
- `current-engine.md`: `InputBinding:Fire` on a `Scriptable` binding replaces the deprecated
  `InputAction:Fire`; `AnalyticsService` `Log*` replaces the deprecated `Fire*` (with the event limits);
  SLIM level of detail and which avatars it covers; `EditableMesh` publish switch; `AudioPlayer`
  regions; `Players.MaxPlayers` is read-only; teleport data is client-visible.
- Trap lint T046 (`docs`): deprecated `AnalyticsService:Fire*` and `InputAction:Fire`.

### Changed
- `sharp-edges.md`: the camera-boom entry now also fades the non-collidable canopy it ignores; new entries for player-owned physics, input actions that do not walk, a reference named
  like a function, and selene lagging the engine.
- The 0.20.0 advice to drive fights through MCP keystrokes is replaced by staging plus a Pilot.

### Fixed
- `rbforge agent connect` wrote `sys.executable` into agent configs; run from an app's private venv the
  MCP server died when the app replaced that venv. It now writes `UABS_PYTHON`, else the base interpreter
  behind a venv, else `sys.executable` (field report).

## 0.20.0 - 2026-11-18

Field lessons: engine traps measured
live, Studio MCP behaviour, a measured mesh pipeline and test patterns. Where its evidence contradicts an
older first-party tip, the tip now says how to measure instead of naming one answer.

### Added
- Probe `world-audit`: floating anchored pieces, pieces whose parts stand inside another piece's parts
  (estimated in both parts' frames, so a rotated wall does not swallow its neighbour), and attachments
  far from their part. A skip list is reported, never silent. Run live against planted faults.
- Trap lint T045 (`live`): an `Attachment`'s `WorldCFrame`/`WorldPosition` written before it has a
  parent (the value is kept as a local offset; reproduced in Studio: 240 studs off).
- References: Studio MCP session behaviour (captures need Studio in front and a settle wait, one
  StudioMCP owner at a time, held keys for Input Actions, the person at the PC as an input source, GPU
  contention); sharp edges (rays and collision groups, `PreloadAsync` id strings load as images,
  ownership moves when welded gear becomes the assembly root, Edit does not re-solve `WeldConstraint`s,
  Beam axes, `RespectCanCollide` camera rays, literal-union narrowing, renamed shadowing locals, Audio
  API members not yet enabled); GLB-through-Open-Cloud facts; terrain filled by distance to the surface
  (no ribbed cliffs); defaults that read wrong at first look; audit-then-look; live-suite patterns
  (test hooks, client movement, persistence across a real Play restart, suite side effects, staging
  real-input scenes); blocky R15 joints and client-posed server rigs; prompts that follow the input
  device and touch hints that have listeners.

### Changed
- `rbforge push` refuses while a playtest is running (`RBF-PLAY-002`, exit 4) instead of reporting zero
  files synced with no reason.
- `assets.md`: the unconditional "imported meshes face +Z, rotate 180 degrees" rule is replaced by a
  measure-first probe; two projects measured different orientations.

### Fixed
- The scaffold's `dev.project.json` placed the floor and spawn with `Position`, which Rojo drops: both
  sat at the origin and the spawn was buried in the floor. Placement now uses `CFrame` (found by the new
  probe, confirmed in Studio).
- Lighting samples no longer use the deprecated `Instance.new(class, parent)` form.

## 0.19.0 - 2026-11-17

A knowledge audit. This release separates engine fact from one project's habits, corrects what
was wrong, and fills the gaps for starting a game and for taking one over.

### Added
- `rbforge audit [path]` and MCP `rb_audit`: a ranked health report for an existing project - player
  data loss first, then exploitable remotes, runtime faults, missing tests, monoliths, cost and
  deprecations - plus a table of every server remote handler, its arguments and the kinds of guard the
  code shows (following one level of delegation). Reports when a world or UI is built entirely by code.
- `rbforge new` / `scaffold` write a working starter kit instead of three stub files: an explicit
  service loader, a named remote registry, a token-bucket rate limiter, a data service that cannot
  overwrite a profile it failed to read (retry, kick, `UpdateAsync`, `BindToClose`, Studio-only
  in-memory mode), a cleanup helper, a HUD, four offline specs and a live server test. It passes its
  own gate (StyLua, selene, luau-lsp strict, Lune) and was run in Studio Play.
- `dev.project.json` in the scaffold builds a standalone test place with a floor and a spawn.
- Genres `shooter`, `round`, `towerdefense`, `rpg`, `horror`, `survival` (with aliases such as `fps`,
  `td`, `extraction`) in `new`, `scaffold`, `plan` and `templates/genre/`. An unknown genre is refused.
- Trap lint rules T026-T044: failed data store read treated as a new player (T038), saves without
  `BindToClose` (T039), missed existing players and characters (T040, T041), input that ignores
  `gameProcessed` (T042), client-supplied values in a handler signature (T043), unguarded test/debug
  remotes (T044), `InvokeClient`, name-keyed stores, `PromptProductPurchaseFinished` grants,
  client-side HTTP, unprotected web calls and the remaining deprecated calls. Every rule declares an
  evidence class (`docs`, `live`, `field`); a `field` rule never reports above `info`.
- References `existing-projects.md` (taking over a codebase: audit order, characterization tests,
  strangler refactors, patterns to question) and `current-engine.md` (replaced APIs and engine
  features newer than most training data; every class it names is checked against the docs cache).
- The router skill routes each kind of work to the specialist skill that owns its API facts.
- A test parses every fenced Luau block in the first-party references with StyLua.
- `servertest FILE` uses the documented default attribute `RbforgeTest`; `review` accepts a positional
  path like `check` and `audit`.

### Fixed
- `persistence.md`: the ProfileStore sample called `profile:ListenToRelease` and assigned
  `profile.OnSessionEnd`; ProfileStore has no `ListenToRelease` and `OnSessionEnd` is a signal. The
  sample, the constants (session taken after 40 s, not "30-minute lease stealing") and the method
  list now match the upstream source. (Field reports.)
- The structure rung and the security/architecture reviews audited recovery snapshots and git-ignored
  files; they now skip `artifacts/`, `backups/`, `recovery/`, vendored packages and anything git
  ignores, and say how many files that was. (Field report.)
- `luau_text.code_only` treated `-- [text]` as the start of a long comment and dropped everything up
  to the next `]]`. Every scan built on it (the loadstring/require-by-id gate, the server-test
  reporter check, the lint) could miss code after such a comment.
- Wrong or project-specific advice removed from the references: "no `+=` in `execute_luau`" (it
  runs; checked live), "a RenderStepped connection dies on its first error" (it keeps firing; checked
  live), "use `CharacterAdded`, not `player.Character`" (use both), "there is no save tool"
  (`save_place`), the HTTP-server source push (use `rbforge push`), "audio above ~6 seconds needs an
  upload" (every asset needs an id), buffer packets and schema compilers as the default for remotes,
  Fusion as the default UI route, a camera `PointLight` for viewmodels, one mesh per rig segment as
  the only import route, "time dilation" and "exactly one source and one sink" in game design.
- New defaults stated where the old text was too narrow: static worlds are authored
  in Edit and saved, not rebuilt by a server script on every start; characters are animated by clips
  through the Animator, with per-frame procedural rigs as a measured exception.
- The loader sample in `architecture.md` never set its readiness flag, swallowed player-setup errors
  and missed existing characters; it is now the scaffold's loader.
- Trap lint: T022 fired on any `Clone()` near a camera and now
  needs a viewmodel; T025 matched part names and is removed; T004 is `info`.
- The client-authority review flagged `local coins = player:GetAttribute("Coins")` as a write.
- A script-created `UIListLayout` sorts by `Name`; documented, and the starter HUD sets `SortOrder`.

## 0.18.0 - 2026-11-16

### Added
- `servertest` preflight: it asks `get_studio_state` first and refuses Edit mode with
  `RBF-PLAY-001 start Play first` (exit 4), instead of failing inside `execute_luau` with a datamodel
  error. An unrecognised state text does not block the run.
- `servertest --ready "<instance path>.<Attribute>=<value>"` waits for the game to reach a boot stage
  before the test starts; not reached -> `NOT_READY ...`, a failure.
- `servertest --dm Client` runs the test as a LocalScript in the local player's PlayerScripts.
- `servertest --grace <s>` waits after the result before cleanup, and `--keep` leaves the test Script
  in place. Destroying the test Script kills every thread it started, including deferred work the
  test triggered inside game code; this is now documented.
- `servertest --suite <manifest.json>` runs many suites in one Studio session, prints one line per
  suite on stderr, emits a JSON report and exits with the number of failed suites.
- `doctor` shows whether each open place is a cloud place (with its placeId) or a local file, and the
  report carries `studio_sessions` with `placeId`, `universeId`, `persistedToCloud` and `file`.
- `doctor` reports Claude as `reachable via <gateway>` when a tool-gateway MCP server that is given
  `ROBLOX_FORGE_ROOT` (or launches a RobloxForge server) exposes the forge, instead of "not configured".
- References: the live Studio MCP surface is 38 tools (new: `save_place`, `open_cloud_invoke`,
  `submit_feedback`, `generate_animation`; none removed), with `save_place` statuses, the Open Cloud
  rules, cloud-vs-local session fields and the `get_studio_state` text. New knowledge from a production
  game project: the Open Cloud Assets upload and revision route, a Blender rigged-mesh pipeline,
  AnimationConstraint avatars, IKControl ordering, ragdoll leftovers, and test-unit placement.

### Fixed
- `servertest` read only `workspace:GetAttribute`; a test that reports with `script:SetAttribute`
  timed out. Both are read now.
- `testing-debugging.md` said Studio refuses `Script.Source` in Play mode; a live re-check shows a new
  Script's Source can be read and set in the Server datamodel, which is what `servertest` relies on.

### Verified live (disposable local place, 2026-11-16)
- Edit mode refused with exit 4; `script:SetAttribute` result read; `--ready` unmet -> `NOT_READY`, met
  -> PASS; Client test PASS; a 4-suite manifest -> 3 pass, 1 fail, exit 1.
- Destroy, `Parent = nil` and `Disabled = true` each kill a test's `task.delay` thread, including one
  started inside a required ModuleScript; `--grace 2` and `--keep` let it run.
- A default R15 avatar in Play: 15 AnimationConstraints, 14 BallSocketConstraints, 0 Motor6Ds;
  `AnimationConstraint.C0` is read-only and `Transform` is writable.
- `doctor` printed `<file> - local file, not a cloud place` and `claude integration: reachable via toolbox`.

## 0.17.3 - 2026-11-15

### Fixed
- `doctor` named a place by its Studio UUID on the first run after the place was opened: the first
  `list_roblox_studios` entry after registration can lack the name. The probe now waits up to 3 s more
  for it (an unsaved place that never reports one costs at most those 3 s).

### Verified live, read-only, on a published place
- `servePlaceIds` against a real PlaceId: a wrong id is refused (`RBF-STUDIO-003`) before anything is
  written; the real id passes as an integer or a string. Each push named an unmapped file, so nothing
  could be written either way, and nothing was.
- Evidence collection: console read, a real JPEG capture, a receipt at `playtest_observed_partial` (no test
  ran), a mismatched scenario at `unverified`, an intact receipt chain.

## 0.17.2 - 2026-11-15

### Fixed
- **Live commands failed with "0 Studio instances open" while Studio showed "MCP Ready".** Every CLI
  command starts its own StudioMCP, and a new one lists no Studio until Studio registers it - measured
  2.7-3.6 s after spawn, against a first answer at ~0.5 s. `push`, `exec`, `probe --run`, `servertest`
  and evidence collection asked once and gave up; a session now polls until the Studio appears
  (`RBFORGE_STUDIO_WAIT` seconds, default 15), and an explicit `--studio` id waits for that id.
- `doctor` reported "(none - open a place)" beside an open place for the same reason; its probe polls
  while a Studio process is running and returns at once when none is.

### Verified live
- The push conflict guard, in a disposable unpublished place: new script `synced` with no backup;
  unchanged and file-only re-pushes `synced`; a Studio edit then push is `conflict` with the Studio
  source untouched; `--force` writes and clones the edited copy into `ServerStorage.rbforge_backups`;
  the next push is `synced` with no backup. A source ending in `]=` reads back byte-exact (the 0.17.1
  `long_string` fix).

## 0.17.1 - 2026-11-15

A whole-project audit. Every fix below was reproduced first and has a test that failed before it.

### Fixed
- **`agent connect` / `agent disconnect` crashed when Hermes or Claude Code was not installed**
  (`TypeError` from a `None` executable), and with `all` the crash stopped the loop - so `Uninstall.ps1`
  left every later agent wired. An absent agent is now reported as `skipped` and the rest carry on; Codex
  and Grok are skipped when their config folder does not exist instead of raising on a missing directory.
- A repeat `agent connect` is now a no-op for Hermes and Claude Code (it re-ran `mcp add`).
- `~/.claude.json` and the Codex/Grok configs are replaced atomically after a backup, never rewritten in
  place while the agent may be writing them.
- **`docs update` deleted the creator-docs cache before re-cloning it**, so an offline update of a cache
  without `.git` destroyed it. The clone now lands in a staging folder and is swapped in only when it
  succeeded; a failed refresh keeps the old cache and records the error.
- **Non-ASCII text on Windows without UTF-8 mode**: the MCP server decoded requests with the ANSI code
  page (`jogo_é` arrived as `jogo_Ã©`, so every path tool reported "not found"), and CLI text output
  raised `UnicodeEncodeError` on a path outside cp1252. stdio is UTF-8 in both now.
- `check --changed-only` found no changed files in a project nested inside a git repository (git printed
  repo-relative paths), so format and lint silently skipped.
- `long_string` closed early on text ending in `]` plus the bracket level's `=` signs, so `push` and
  `servertest` could send broken Luau.
- The traps review crashed (`StopIteration`) on an `ImageTransparency =` assignment split across lines.
- The security review reported `.Health == 0` and `coins == 5` comparisons as client writes.
- `rbforge types fetch` failing offline exits 4 (dependency), like every other download, instead of 1.
- A typecheck skipped because the cached definitions no longer match the pin now says so, instead of
  "no definitions".
- `servertest` rejects an attribute name Roblox would refuse before opening Studio, instead of waiting out
  the timeout.

### Changed
- `doctor` asks the agent CLIs concurrently and probes the toolchain once per report (it ran every tool's
  `--version` three times). `--no-probe` went from 15.6 s to 5.2 s on the measuring machine.
- Child processes get a closed stdin and decode output as UTF-8 with replacement, so a tool cannot read the
  MCP server's request stream or raise a decode error past its caller.
- `rbforge.cmd` in the checkout runs the CLI, so the documented `rbforge ...` commands work on a machine
  where nothing else put `rbforge` on PATH; it ships in the release archive.
- `Uninstall.ps1` names the state folder (`%LOCALAPPDATA%\RobloxForge`), keeps it by default and removes it
  with `-RemoveState`. The README and the old uninstall message said that state lived in the checkout.
- The installers require Python 3.11 (the standard-library `tomllib`); they said 3.10.

## 0.17.0 - 2026-11-14

A full audit of the CLI, the MCP server and the live Studio path, plus two ideas taken from the Roqer
project (written fresh here; see `docs/INTEGRATIONS.md`).

### Added
- **Push refuses to overwrite Studio edits.** `rbforge push` / `rb_studio_push` remember what they last wrote
  for each project, place and script. A script whose Studio source is neither that nor the new file was edited
  in Studio, and comes back as `conflict` with nothing written; `--force` (`force=true`) overwrites it.
  Any overwrite of a source RobloxForge did not write - a first push, or a forced one - clones the Studio copy
  into `ServerStorage.rbforge_backups` first, and the report lists it under `backed_up`. The guard needs no
  extra Studio round trip: Studio picks its own place key from the expectations sent with the script.
- The generated push code is now **executed** under Lune against a mock DataModel in the test suite (new,
  first push, unchanged, conflict, forced, other place), not only parsed; CI installs the pinned Lune.
- MCP: protocol negotiation (2025-06-18, 2025-03-26, 2024-11-05), server `instructions` for 2025 clients,
  `readOnlyHint`/`destructiveHint` annotations on every tool, and a catalog budget test (10,600 characters).
- `rbforge plugins` recognises the community `robloxstudio-mcp` bridge (also used by Roqer) and says which
  MCP RobloxForge's live commands drive.
- `rbforge new` / `scaffold` ship `tests/Config.spec.luau`, so a fresh project can reach `pass`: with no spec
  the unit rung always skipped and every first `rbforge check` read `incomplete`. A test proves the spec
  fails when the rule it checks breaks.

### Fixed
- A `Session` whose setup failed - most often "two Studios open, pass --studio" - left its StudioMCP process
  running. On Windows the launcher is now stopped as a process tree when it does not exit on its own.
- `rbforge check` audited zero files for a project stored under any folder whose path contained `Packages`,
  and reported the empty audit as `incomplete`. A directory that does not exist is now an argument error
  (exit 2) instead of an `incomplete` report.
- `loadstring`, `getfenv`/`setfenv` and `require(<id>)` in a comment or a string no longer fail the gate;
  client `DataStoreService` is judged on code, so a comment that names it is not a finding.
- Rojo script names keep every dot before the script suffix: `Shop.spec.luau` is `Shop.spec`, not `Shop`,
  which used to push a spec file into its own module.
- A push reply is matched on its whole checksum token (`SYNCED 13:123` no longer matches `3:123`), and push
  reports name files as they are spelled on disk instead of lowercased.
- `exec`, `servertest` and a malformed Rojo project return a JSON error with a code instead of a traceback;
  `skills status <typo>` is an error instead of an empty object.
- `rb_collect_evidence` opened one StudioMCP session it never used and two more than it needed; it now uses
  one for the place identity and one for console plus capture. Expired observations are pruned.
- The MCP server answers unparseable input with a JSON-RPC parse error, rejects non-object arguments, and
  advertises `host_vision` on `rb_capabilities`, which it already accepted.
- Kimi Code skills install into `~/.kimi-code/skills` (the legacy `~/.kimi/skills` is still searched).
- Skills are no longer installed into Hermes' `profiles/.deleted` trash, which no session loads.
- Hardened against non-object JSON in Studio MCP replies and AssistantSettings files.

## 0.16.3 - 2026-11-12

### Fixed
- `START-HERE.bat` pins delayed expansion off. Started from a folder whose name contains `!` with delayed
  expansion enabled in the calling shell, the launcher changed into a path that does not exist.

## 0.16.2 - 2026-11-11

### Added
- `sharp-edges.md`: overhead framing that casts shadows, `CFrame.lookAt` on a vertical, and scatter loops that
  reshuffle when a candidate is rejected.
- `worldbuilding-lighting.md`: step 7 of the art-direction pass - dressing the safe area around buildable land.

## 0.16.1 - 2026-11-11

### Added
- `sharp-edges.md`: material texture tiling on first-person viewmodels, viewmodel fill lights that light the
  world, and cutting foley on content instead of a fixed window.
- `debugging-playbook.md`: two symptom rows for the first two.

## 0.16.0 - 2026-11-10

Three probes and the guidance that goes with them, all from one art-direction pass on a live place.

### Added
- **`goto` probe** (Server): moves the character so an area streams in. Under StreamingEnabled a pinned camera far
  from the character captures an empty world.
- **`capture-quality` probe** (Client): forces render quality for a capture, restores it with `level=0`, and
  reports the frame rate so a throttled background Studio is recognised instead of profiled.
- **`sound-audit` probe** (Client): loads every sound id the place refers to and lists the ones that do not load,
  plus ids that exist only inside the current Studio install.
- `worldbuilding-lighting.md`: an ordered art-direction pass for a prototype world.
- `sharp-edges.md`: fixed-id skies at night, local `rbxasset://` content, background-throttled Studio, per-chunk
  yields, terrain surface height, `_G` across command sessions, wedge orientation, fogged parts versus GUIs.
- `debugging-playbook.md`: nine symptom rows for the above.

## 0.15.3 - 2026-11-08

Two reproduced result-contract bugs from 0.15.2, plus a collision in the publisher. No interface changes.

### Fixed
- **`prove()` returned a path to a file it had just deleted.** With no `--out`, the report path pointed into
  the temporary working directory that the `finally` block removes, so `ok: true` came with a path that did
  not exist. The report is already returned inline, so the result now says `report_path: null` with
  `report_persisted: false` rather than claiming a persistent file. With `--out`, the path returned is the
  one that was actually written.
- **A GLB declaring a length of zero passed.** `if declared and declared != size` skipped the check whenever
  the declared length was falsy. Any disagreement with the real file size is now a mismatch, including zero;
  the file comes back `unverified` and the CLI exits non-zero.
- **The publisher staged to a fixed filename.** `destination + ".rbf-tmp"` collided between concurrent
  proves aimed at the same destination. Publication now stages through `tempfile.mkstemp()` in the
  destination directory and `os.replace()`s it, removing the staging file on any failure without touching an
  existing report.

### Tests
163 passed, 0 failed, 0 skipped. The new assertions were reproduced as failures before the fix: a report
path that did not exist, and a zero-length header returning `within_limit`. Coverage added for every
returned `report_path` (must exist or be null), zero/exact/undersized/oversized/truncated declared lengths
with CLI exit codes, and a publication that cannot happen leaving an unrelated report byte-identical.

## 0.15.2 - 2026-11-08

Three reproduced false-success paths, closed. No new features.

### Fixed
- **Malformed glTF metadata no longer raises.** `accessors: [null]` and `attributes: [1, 2]` used to escape
  as `AttributeError` straight through the CLI, breaking its JSON contract. Accessor entries must be objects
  and each primitive's `attributes` must be an object; non-object meshes, non-array `primitives` and
  non-integer modes are reported as `invalid`. A boolean is not accepted as a mode or an index, because
  Python treats it as one.
- **Negative accessor indices are rejected.** `indices: -1` used to resolve to the last accessor through
  Python indexing and produced `within_limit`. Every accessor reference is now range-checked from zero, for
  `indices` and `POSITION` alike.
- **A lying GLB header can no longer pass.** A file declaring 99,999 bytes while holding 137 is now
  `unverified` with the mismatch in `problems`, instead of `within_limit` plus an advisory flag.
- **The map adapter cannot report a stale report.** `prove()` used to read whatever sat at `out_path`, so a
  leftover `{"result": "PASS"}` became this run's evidence. Each run now writes to a fresh temporary path,
  the report must parse, carry a known result (`PASS`/`INFO`/`WARN`/`FAIL`/`UNVERIFIABLE`) and a `checks`
  array, and must reconcile with the exit code — exit 0 with `WARN` is a contradiction, and so is exit 1
  with `PASS`. `out_path` is published only after that, atomically, and a failed run leaves any earlier
  report untouched. Launch failures and timeouts are structured results, not exceptions.
- **Blender on `PATH` is discovered** through `shutil.which()`, keeping `RBFORGE_BLENDER` ahead of it.

### Notes
- Malformed structure is `invalid`; something merely unmeasurable (an unknown primitive mode) stays
  `unverified`. Both are non-success, and the exit codes (`2` and `4`) follow the state.
- The asset and map checks still live in `tests/run_tests.py` (now ~3,900 lines). A split into
  `tests/asset_map_tests.py` is recorded as future maintenance: it needs a loader change to the runner,
  which was not worth destabilising a green suite in a correctness patch.

### Tests
163 passed, 0 failed, 0 skipped (was 157).

## 0.15.1 - 2026-11-08

Correctness pass on 0.15.0's asset validator, plus the map prover actually wired in.

### Fixed
- **The triangle limit is per mesh, not per file.** `within_limit` was computed from the file total, so two
  16k meshes (32k total, both legal) failed and the fields could contradict each other. `over_limit` is now
  the single source of the verdict; `triangles` stays as informational metadata.
- **The add-on directory used the patch version.** `addons_dir("5.2.0")` built `Blender/5.2.0/scripts/addons`,
  a folder Blender never writes. It is normalised to `5.2`, and the search now covers the user add-ons, the
  4.2+ extensions folder, the portable layout and the install-internal layout.
- **Absence is no longer assumed.** `roblox_addon.state` is `installed`, `absent` or `unknown`; `absent`
  requires that a required root existed and was searched. Every searched root is listed.
- **A file that was never measured no longer passes.** `status` is `within_limit` / `over_limit` / `invalid` /
  `unverified`, and the CLI maps `invalid`/`over_limit` to `VALIDATION` and `unverified` to `DEPENDENCY`, so
  `rbforge assets check prose.obj` exits 4 instead of 0.
- **Malformed GLBs no longer crash.** `struct.error` on a truncated chunk header is gone; truncated headers,
  short JSON chunks, invalid JSON, wrong version, mismatched declared length, out-of-range accessors and
  unsupported primitive modes all return structured results.
- **Triangle counting respects the glTF mode.** `TRIANGLES` is count/3, `TRIANGLE_STRIP` and `TRIANGLE_FAN`
  are n-2, points/lines are 0, and an unknown mode is `unverified` instead of `count // 3`. Indexed and
  non-indexed primitives both read the right accessor.

### Added
- **`rbforge map`** — an optional adapter for the external SyphoDev `roblox-map` prover. It discovers an
  install via `RBFORGE_SYPHODEV`, probes `numpy`/`scipy`/`Pillow`, runs `prove.py` and returns that tool's
  own report and artifact path. It never contacts Studio, is unavailable when a dependency is missing, and
  vendors nothing (its licence forbids resale and asks for attribution).

### Docs
- `docs/INTEGRATIONS.md` states what `assets check` does and does not prove (`counts_geometry: false`), the
  four outcome states with their exit codes, and the three real upload authorization routes - add-on OAuth,
  a creator API key, and Studio MCP-managed authorization - correcting the earlier claim that a key is
  universally required.

### Tests
157 passed, 0 failed, 0 skipped (was 152).

## 0.15.0 - 2026-11-08

Evaluated two upstream projects and adopted only the boundary that does not fork this repository.

### Added
- **`rbforge assets` / `rb_assets`** — the optional 3D route, as detection and validation only:
  Blender present and new enough for Roblox's add-on (3.2+), whether the "Upload to Roblox" add-on is
  installed (found by manifest name, not folder name), and `assets check <file>` reporting a GLB's
  triangles per mesh against Roblox's 20,000 cap, its meshes and materials. It never logs in, uploads or
  writes to an account; the interactive add-on and Studio's importer remain the upload paths.
  FBX is identified but never given a triangle verdict, because counting it needs Blender.
- `docs/INTEGRATIONS.md` — the classification of all eleven SyphoDev skills and of Roblox's Blender
  plugin, with the reasons, the licence position and the uninstall path.
- `skills/roblox-tooling` gained a "3D assets (optional, never required)" route that names the fallback
  when Blender is absent.

### Not taken
- The SyphoDev pack is **not vendored**: its licence allows free use and modification but not resale, and
  asks for attribution. No file here derives from it, and the docs say how to install it separately.
- No uploader, and no second MCP server. `roblox-code`, `create-roblox-game` and `roblox-build-orchestrator`
  were skipped as competing architectures; `roblox-skills-setup` because one agent's installer is not
  another agent's.

### Tests
152 passed, 0 failed, 0 skipped (was 148). The four new checks cover GLB measurement over and under the
cap, junk input, binary FBX identification without a verdict, add-on detection by manifest, and an
explicit `RBFORGE_BLENDER` override.

## 0.14.7 - 2026-11-08

Closes the three defects the 0.14.6 summary claimed were already closed, plus the two that were left
open: the diagnostic map still merged files, the CLI test still never touched its project, and a cached
analyzer was trusted by its filename.

### Fixed
- **The diagnostic map still merged nested same-named files.** 0.14.6 kept the last two path segments,
  which turned `src/Server/init.luau` and `tests/Server/init.luau` into one bucket - the exact case the
  0.14.6 test did not cover. The key is now the whole project-relative path, and containment is a real
  `commonpath` check rather than a string prefix, so `proj2` no longer counts as inside `proj`. A path
  outside the root keeps the name the analyzer printed.
- **The CLI test proved nothing about the path argument.** It built a temporary project and then ran
  `check` against the process cwd, accepting exit 0, 2 or 4 - so a broken positional path passed. It now
  runs `check <path>`, `check --root <path>` and `check <path> --scope static` from a cwd that is not the
  project and asserts `report.root` and `report.rungs_run`, plus one real render whose header must name
  the project.
- **A cached luau-lsp was reused without asking it its version.** `scripts/install_luau_lsp.py` now
  probes `--version`, reuses the binary only when it reports the pin, and reinstalls - naming what the
  cache actually reported - otherwise.

### Changed
- StyLua is stated as **2.6.0** everywhere (skills, `docs/roblox-briefs`, both vendored copies, and the
  knowledge source manifest, which also carried a stale luau-lsp 1.69.0). The scaffold and `rokit.toml`
  already said 2.6.0; the documentation now agrees.
- `STATE.md`: the diagnostic-map and CLI rows describe what their tests actually assert, the duplicated
  "Skill installer (previous)" row is gone, and the test count is current.

### Tests
148 passed, 0 failed, 0 skipped (was 145).

## 0.14.6 - 2026-11-07

Reliability pass on the 0.14.5 work: the documented command did not run, a "skip" counted as a pass,
and the diagnostic map merged same-named files.

### Fixed
- **`rbforge check .` was documented everywhere and accepted nowhere.** The CLI only had `--root`.
  `check` now takes an optional positional project path as well, keeps `--root` working, and refuses
  a positional path that disagrees with `--root` (exit 2, explicit message) instead of silently
  preferring one.
- **A skipped test counted as a pass.** Any non-exception return was green, so the Luau semantic test
  could report success without an analyzer on the machine. `tests/run_tests.py` now has a real SKIP
  status, prints it separately, and reports `N passed, M failed, K skipped`.
- **The doc test did not test the doc.** It embedded a copy of the example. It now extracts the
  canonical block out of `typing-luau.md`, so the reference and the test cannot drift, and a guard
  test proves a returned skip is never counted as a pass.
- **Same-named files were merged in the diagnostic map.** Grouping by basename put
  `src/Server/init.luau` and `src/Client/init.luau` in one bucket - common in Roblox projects. The map
  now groups by repository-relative path and keeps the parent directory.
- **"definitions ok" overclaimed.** File presence is not proof of a successful load; the line now says
  `definitions present` / `sourcemap present`.
- The new definition-using tests restore a pre-existing `RBFORGE_LUAU_DEFINITIONS` value instead of
  deleting it.

### Added
- `scripts/install_luau_lsp.py` - pinned luau-lsp 1.70.1, per-platform asset, `.ci-tools/` (gitignored).
- A dedicated `luau-semantics` CI job on one platform: installs the pinned analyzer, runs the suite
  with `RBFORGE_REQUIRE_LUAU_LSP=1` so the semantic examples execute for real instead of skipping. The
  other matrix legs stay tool-free and fast.

## 0.14.5 - 2026-11-07

Correction pass on 0.14.4's guidance: one explanation was wrong, one recommendation was unsafe, and
the "how to verify" section taught a method that can report a crashed analyzer as clean.

### Fixed
- **The sealed/unsealed explanation was wrong.** Table literals are unsealed by default; a type
  annotation is what seals a variable. A literal still widens into an annotated parameter or
  dictionary index. `typing-luau.md` now shows the four verified cases, keeps the annotation, and
  documents the real cause of the error that started this: a dictionary keyed by an instance type
  reads as `T?`, and assigning a fresh table into that local does not un-optionalise it, so writing it
  back into a non-optional slot fails. Fix with a fresh local, not by deleting the type.
- **`--!strict` on procedural geometry is no longer described as a mistake.** Replaced with a
  decision order (typed config, boundary validation, typed intermediates, narrow casts) and an
  explicit escape-hatch policy: `--!nonstrict` needs concrete evidence in the header comment, every
  `any` needs one line naming the invariant it relies on, and neither removes the tests.
- **`grep -c Error` is gone from the guidance.** `check.py`'s contract is documented instead:
  pass / fail / skip, with abnormal or silent analyzer exits as failures and missing definitions as a
  skip, never a pass.
- **Navmesh advice reconciled.** Wait for the world's ready signal, retry a bounded configurable
  window, then treat `NoPath` as a genuine defect - the "available after a couple of minutes" note was
  a warm-server observation and is no longer presented as a rule.
- **Case studies are labelled as case studies.** Untyped-parameter cascades, config-driven builders
  and the DataStore structural twin are scoped to the project they came from; the general language
  rules are separated from them.

### Added
- **Diagnostic map in the failure detail.** A failing `luau-lsp` rung now prints the blocking count,
  file count, analyzer exit, whether definitions and the sourcemap loaded, the worst files and the
  worst diagnostic kinds - so a weak model can find a root cause instead of reading thousands of
  repeated leaves. Pure formatting over diagnostics already parsed; no second analyzer.
- Tests: a silent abnormal exit cannot be reported clean, the summary names the worst file and kind,
  and the sealed/unsealed examples in `typing-luau.md` are re-run through the pinned analyzer so the
  doc cannot rot back into a wrong claim.

## 0.14.4 - 2026-11-07

Knowledge from taking a real 72-file game from 4,815 type errors to zero, plus the two test-harness
defects that hid failures behind a timeout.

### Added
- **`references/typing-luau.md`.** The triage that actually works: get the diagnostic distribution by
  file and message before editing, then kill the four root causes - untyped parameters (generic
  unification reports the failures at *call sites*), `nil` reassignment killing narrowing, sealed table
  literals refusing to widen, and `--!strict` on procedural geometry. Includes the boundaries where a
  cast is honest (`DataStore:UpdateAsync`'s structural twin, module-boundary tables) and why they need
  a comment.

### Changed
- **`references/sharp-edges.md`** now opens with the Luau syntax that does not exist: no default
  parameter values (`= nil` is a syntax error that cascades into hundreds of diagnostics), a line
  starting with `(` is an ambiguous argument list, and a nullable parameter is still a required
  argument.
- **`references/testing-debugging.md`** documents that the MCP Luau sandbox has its **own `require`
  cache**: module state read there is empty even while the game is running fine, `Script.Source`
  cannot be written from it in Play mode, and live-state tests therefore need a pushed Script. Also
  records that a cold-start `PathStatus.NoPath` is an asynchronous navmesh bake - retry `ComputeAsync`
  for a bounded window instead of treating it as broken geometry.

## 0.14.3 - 2026-11-06

Maintenance pass: two reports that were being dropped, and test scaffolding that leaked.

### Fixed
- **A failed backup migration vanished.** `install()` called `migrate_backups()` and discarded the
  report, so a backup that could not be moved out of a skill root stayed where agents load it as a
  skill, with no word to the caller. `migrate_backups()` now returns per-agent results and `install()`
  appends `migrated N backup(s) ...` or `MIGRATION FAILED: ...` to that agent's line - including the
  skipped and blocked paths.
- **Test scaffolding leaked.** `_prepared_root()` patched `paths.home` with a lambda that created a
  fresh temporary directory on every call and was restored by a separate `_cleanup()` helper that some
  tests bypassed. Both helpers are replaced by one `installed_tree()` context manager: it patches the
  three globals, yields `(src, root, home, agent)`, and restores all of them and deletes the temp
  directories on the way out.

### Tests
138 total (was 136): a migration that raises is surfaced by `install()` with the OSError text while the
backup stays in place, and the context manager restores every patched global and removes its directories.

## 0.14.2 - 2026-11-06

Routing that reads a project instead of a string, and a migration that only touches its own folders.

### Fixed
- **Substring routing.** `ai` matched `terrain`, `map` matched `bitmap` and `roadmapping`. Premises are
  now matched as whole words or whole phrases (plurals included), and the source scan ignores comments,
  so a `-- TODO: PathfindingService` line no longer routes a project to NPC guidance.
- **A nonexistent `--root` was silently "a small project".** It now raises `RBF-ARG-003` and the CLI
  exits 2 with `{"ok": false, "error": ...}`.
- **No readable source was called "small".** The result carries `source: "none"` and says the verdict is
  unavailable until the project has scripts.
- **Backup migration moved anything with `.rbforge-backup-` in its name.** It now only accepts
  `<our-skill>.rbforge-backup-*`, validates every agent name first (`RBF-ARG-001`), moves whole
  directories by rename, and returns `{moved, failed}` instead of swallowing errors.
- **Test isolation:** `_prepared_root()` installed a `paths.home` lambda that created a new temp
  directory on every call and was never restored. One stable home per test now, restored with the other
  patched globals in `_cleanup`.

### Added
- `rbforge new` writes the optimization profile into `PLAN.md` and returns it as `optimization`, so a
  new project starts with guidance that matches its (nearly empty) source instead of boilerplate.
- The primary skill says when to run `rbforge optimize`: project start, a new dominant system, or a
  measured slowdown - not on every change.

### Tests
136 total (was 130): terrain obby -> no NPC, bitmap UI -> no streaming, roadmapping -> no streaming,
comment-only mentions -> nothing, invalid root -> error, no-source wording, migration moves only ours
(contents intact) and refuses an unknown agent.

## 0.14.1 - 2026-11-06

Four trust defects, one of them visible in the agent UI as duplicate skills.

### Fixed
- **Installer backups were written inside skill roots**, where every directory is a loadable skill: a
  `roblox-audio.rbforge-backup-*` folder appeared as a duplicate skill in Hermes, Claude and Grok.
  Backups now go to `%LOCALAPPDATA%\RobloxForge\backups\<skill>.<stamp>`, and `migrate_backups()`
  sweeps leftovers out of every root on each install (12 removed on this machine, 0 left behind).
- **An abnormal analyzer exit could be downgraded to `warn`.** Ordering is now: no process → skip;
  exit not in (0, 1) → fail (luau-lsp documents 1 as "diagnostics"); type errors → fail; lint-only →
  warn; else pass. Exit 127 with readable lint output is a failure, not a warning.
- **Cached type definitions were trusted by size alone.** `discover()` now verifies the pinned sha256
  before using the cache, reports a tampered cache with the refetch command, and memoises the digest on
  (path, size, mtime) so one check does not rehash 850 KB repeatedly.
- **The vendored performance skill still set a universal texture rule** ("1024² max for most"). It now
  asks for a measurement at the target device tier; the amendment is disclosed in
  `THIRD-PARTY-NOTICES.md`, and no other vendored file is modified.
- A format-string bug in the ROLLBACK_FAILED message (two placeholders, one argument) surfaced through
  the new backup-location tests and is fixed.

### Added
- `rbforge optimize --premise "..."`: picks level A always, level B only from evidence (request words
  plus source patterns for streaming, networking, NPCs, physics, procedural generation, persistence,
  UI), and names the measurement level C would need. It says plainly that it is agent-guided routing,
  not measurement.

### State
- `STATE.md` no longer claims luau-lsp never runs; it records what now runs and the pin as the gap.

## 0.14.0 - 2026-11-06

The typecheck rung finally runs, and optimization advice is chosen instead of recited.

### Added
- `rbforge types status|fetch`: downloads the maintained Roblox definitions
  (`JohnnyMorganz/luau-lsp@1.70.1 scripts/globalTypes.d.luau`, 851 KB) into
  `%LOCALAPPDATA%\RobloxForge\types`, **verifies the pinned sha256 before caching**, and never
  executes what it downloads. A project-local `globalTypes.d.luau`, `types/globalTypes.d.luau` or
  `RBFORGE_LUAU_DEFINITIONS` wins over the cache.
- The typecheck rung now resolves definitions in that order, runs `luau-lsp analyze --platform=roblox`,
  and generates a temporary Rojo sourcemap when the project has a `default.project.json` and `rojo` is
  installed - which is what turns every `require` from "unknown" into a checked call.
- `references/optimization-levels.md`: level A (always), level B (feature-driven, with an evidence
  table), level C (profiling required first), and the no-universal-budgets rule.

### Fixed
- The typecheck rung was a permanent skip on every machine: without definitions luau-lsp reports
  `Unknown global 'Instance'` on every line, so the result was noise and got skipped.
- Diagnostics were parsed as `path:line:col` only; luau-lsp prints `path(line,col)`, so real
  diagnostics fell through as "exited 1 without diagnostics".
- `--ignore` for `artifacts/**`, `backups/**`, `.git/**`: recovery copies were being typechecked.
- Lint findings no longer fail the typecheck rung (selene owns lint); only `TypeError`/`SyntaxError`
  block the gate, and lint-only output is a `warn`.
- `rbforge new` now writes `default.project.json`; without it a fresh project could not be built from
  disk and every require was unknown. The server template no longer declares an unused handle.

### Verified
- On a real codebase the rung now runs with the cached definitions and reports real type errors, where it
  reported nothing before.

## 0.13.13 - 2026-11-06

One decision rule, one more case, caught by the reproduction rather than by a fresh install.

### Fixed
- **An edited `KNOWLEDGE-PATH.txt` was replaced without a backup.** `_matches_source()` ignores that
  file on purpose - its absolute vendor path differs per machine - so it cannot be used to prove the
  tree is untouched. A `modified` state therefore now goes straight to `backup-and-replace`, whatever
  `_matches_source()` says. Status said `modified`, the plan said `replace`, and the edit vanished.
- The legacy-manifest ownership fix from 0.13.12 is unchanged: a manifest without `dirs` still only
  earns `replace` when the whole tree matches the shipped copy.

### Tests
120 total (was 118): an edited pointer on same-version reinstall, and an edited pointer across a
0.13.10 -> current upgrade, both requiring a backup that contains the user's text. Negative control
with the 0.13.12 decision: `state: modified (KNOWLEDGE-PATH.txt)`, `BACKUPS: []`, edit gone.

## 0.13.12 - 2026-11-06

Two migration defects, found by upgrading a real 0.13.10 install rather than a fresh one.

### Fixed
- **Upgrading a 0.13.10 install deleted user content.** Those manifests carry `files` but no `dirs`,
  and the stale branch of `_plan()` chose `replace` without checking the tree - so a folder or link the
  user had added vanished, with no backup. Ownership is now decided only by `_matches_source()`, which
  compares files **and** directories against the shipped copy; anything else takes
  `backup-and-replace`. A missing `dirs` field is never read as proof of ownership.
- **Adjacent directory links could be missed.** `_manifest_dirs()` called `dirs.remove()` while
  iterating that same list, so pruning one link skipped the next entry. It now iterates a copy and
  prunes traversal afterwards, which matters for three or more adjacent links.

### Tests
118 total (was 115). The migration tests build a real 0.13.10-style manifest (stamp + `files`, no
`dirs`), add a user directory or link, run the upgrade, and require both a backup and the preserved
entry inside it; a third case proves three adjacent links are all inventoried.

## 0.13.11 - 2026-11-06

The inventory now sees everything the user can put inside a skill, not just files.

### Fixed
- **A user-added empty directory was deleted by uninstall.** `_manifest_files()` walked files only, so
  an empty folder was invisible; `remove()` then pruned every empty directory and, at the end,
  `rmtree`d the skill. The inventory records directories (`dirs` in the manifest), uninstall removes
  only manifest-recorded ones, and the recursive fallback is gone: an unrecognised entry now keeps the
  directory and is reported as `kept`.
- **A directory symlink or Windows junction was deleted with its contents unwatched.** Links are now
  inventoried as entries and never descended into, so the target is never touched and the link itself
  survives uninstall. Broken links behave the same.
- **An upgrade replaced such a skill in place, silently dropping the entry.** `_matches_source()` now
  compares directory entries as well as files, so a tree that gained a folder or a link is no longer
  "provably ours" and gets the backup-and-replace path.
- README line 99 no longer says "the two RobloxForge skills".

### Compatibility
- Manifests written before this version have no `dirs` key; they are still accepted and directory
  comparison is skipped until the next install writes a full manifest.

## 0.13.10 - 2026-11-06

Recovery-safety pass: four narrow defects, each reproduced with fault injection before the fix.

### Fixed
- **The in-flight skill was never restored.** The operation was only recorded after its rename
  succeeded, so when `os.replace(stage, dst)` raised, the previous copy stayed in its backup and the
  destination was empty. The operation is now recorded before activation, restored first, then the
  earlier ones roll back in reverse.
- **A restore that also fails is now explicit.** `RBF-SKILL-005` says `ROLLBACK_FAILED`, names the
  skill, and points at the `<name>.rbforge-backup-*` copy that still holds the original - instead of
  reporting a clean undo that did not happen.
- **Half-written staging directories survived.** `copytree` can create the destination and then die;
  every attempted stage is now recorded before the copy and removed on failure.
- **An edited `KNOWLEDGE-PATH.txt` was deleted on uninstall.** The pointer is generated metadata, but
  the user can edit it, so it now goes through the same manifest-hash rule as every other managed
  file: removed only when unchanged, otherwise kept and reported.
- **A version stamp with no manifest reported `current`.** It is now `legacy (no manifest)`, never
  current. Installing migrates it, replacing in place only when every byte is provably ours and
  keeping a backup otherwise.

### Tests
111 total (was 105). New fault-injection matrix: stage failure before/after the destination exists,
backup-move failure, activation failure with a user-edited installation, restore failure during
rollback, edited knowledge pointer, legacy install. README counts corrected, bundle registry already
points at `rbforge skills status`.

## 0.13.9 - 2026-11-06

Safety pass on the manifest-backed installer, driven by an independent reproduction of each defect.

### Fixed
- **Arbitrary file deletion (P0).** `remove()` joined manifest entries straight onto the skill path, so
  a manifest containing `../victim.txt` deleted a file outside the tree. Manifests are now treated as
  untrusted input: `_read_manifest()` validates schema, version, a non-empty file map, the essential
  `SKILL.md`, and every path through `safe_rel()` (absolute, drive-qualified, `..`, empty segments and
  symlink escapes are refused). A rejected manifest means `partial`, never `current`, and the skill is
  refused by `remove()` rather than deleted.
- **Foreign directories were uninstallable.** A directory with a manifest but no version stamp was
  reported `foreign` and then deleted. `remove()` now refuses anything without our stamp.
- **Modified files were deleted.** Uninstall removes only files whose bytes still match the manifest;
  a customized `SKILL.md` stops that file and the directory survives, listed as `kept`.
- **Legacy installs were `rmtree`d.** A stamped directory with no manifest is now refused with
  `legacy or invalid manifest - reinstall first` instead of being removed wholesale.
- **Empty/corrupt manifests reported `current`.** A manifest must be non-empty and name `SKILL.md`;
  `{}` and malformed JSON now report `partial`.
- **Installation was not a transaction.** Per-skill staging could leave the first skills installed when
  a later stage failed. Every skill is now staged and validated before any activation; a failed stage
  reports `nothing was replaced`, and a failed activation restores what was already activated and names
  anything it could not restore.
- **Backup names could collide.** Stage and backup paths carry a random suffix and never overwrite an
  existing backup (`_unique`).
- **Luau precheck still fooled by long brackets.** `_lua_code_only()` now parses `[[`, `[=[`, `[==[` …
  for both strings and comments at any level; dynamic attribute names still pass.

### Documentation
- README: 13 → 17 MCP tools, two → 25 skills, 33 → 105 tests, status heading 0.3.0 → 0.13.9.
- The bundle's companion registry no longer hardcodes two skill names; it points at
  `rbforge skills status` as the single source of truth.

## 0.13.8 - 2026-11-06

The installer is now safe to run twice, and safe to run over work you have already done.

### Fixed
- `skills status` called an agent `current` when only one of its roots was current. Hermes runs one
  skill tree per profile, so "profile A is fine, profile B has never seen it" read as healthy.
  `current` now requires every root, and `by_root` carries each root's state.
- A directory holding only `.rbforge-version` counted as installed. Every skill now carries
  `.rbforge-manifest.json` (relative path + sha256 per file), so `status` distinguishes `partial`
  (payload missing), `modified` (payload changed or user files added), `stale` and `foreign`.
- Reinstalling deleted user files: the old code `rmtree`d any owned directory. A directory we cannot
  prove is byte-identical to the shipped copy is now renamed to `<skill>.rbforge-backup-<stamp>` and
  kept; only a provably identical copy is replaced in place.
- A foreign skill in one root blocked halfway through a batch, after earlier skills were written.
  Preflight now inspects every root and skill first and aborts before the first write.
- Installation stages each skill next to its destination, swaps by rename, and restores the previous
  copy if activation fails; a repeated install reports `already current` and touches nothing.
- `skills remove` deletes only the files in the manifest and leaves a directory that still holds user
  files, instead of removing the tree.
- One skill root spelled two ways (`\\` vs `/`, case) was installed twice; roots are deduplicated by
  normalized path.

### Changed
- `server_test` refuses a test file with no `SetAttribute` call in *executable* code: comments and
  strings no longer count, and a dynamically built attribute name is accepted.
- `scripts/smoke_artifact.py` verifies the whole catalog (25 skills, frontmatter, descriptions)
  instead of the two skills it used to know about, and still checks the MCP handshake (17 tools).
- README no longer claims two skills.

## 0.13.7 - 2026-11-06

Proven end to end in a live Studio session, and one dead end removed.

### Added
- `server_test` refuses a test file that never writes its result attribute. The contract is
  `workspace:SetAttribute(attr, "PASS ..." | "FAIL ...")`; a file that only returns a value used to sit
  for the full 120 s timeout and report `TIMEOUT`, which hid the mistake. It now returns
  `INVALID: the test never sets workspace:<attr>` in 0.00 s with the fix in the message.

### Verified live (sandbox place, not a game)
- Evidence cycle: console read clean, a 250 KB JPEG returned by Studio with a sha256, and a real
  `PASS 1 player(s)` server test produced `verified_playtest`.
- Binding holds both ways: the same observation with a wrong `revision` returns `unverified` and names
  the mismatch; omitting `scenario` does not verify either.

## 0.13.6 - 2026-11-06

Adopted the EL4CTEO Roblox skill pack, so this repository owns the Roblox skill
catalog instead of borrowing it from a general bundle.

### Added
- 23 Agent Skills under `skills/roblox-*` (MIT, October 2026 snapshot), copied
  unmodified with `skills/ROBLOX-SKILLS-LICENSE.txt` and an entry in
  `THIRD-PARTY-NOTICES.md`.
- `OUR_SKILLS` now lists them, so install, update and doctor cover the pack.
- A test that every shipped skill is loadable, attributed **and tracked in git**:
  untracked skills install on this machine and vanish in a fresh clone.

## 0.13.5 - 2026-11-06

Corrective pass on the evidence boundary, console truth, batch safety and agent handoff.

### Fixed
- **Observation reuse by omission.** `receipt()` skipped a binding check when the receipt simply left
  `scenario` (or `revision`) out, so a `smoke-old` observation verified an unrelated task. Omission is no
  longer a match: any recorded identity field must be stated and equal, or the receipt degrades to partial.
  `revision` is now part of the receipt and the MCP schema.
- **Console false negatives.** Classification was anchored to the line start, so Studio's real shapes
  (`[Server] Error: …`, `19:52:36.782  ServerScriptService.Main:4: attempt to index nil`) read as clean.
  Timestamps, `[Tag]` prefixes and `script:line:` locations are stripped before matching; `No error was
  found` still stays clean and unreadable output stays `unknown`.
- **Batches continued after an unrecovered rollback.** `push` now stops on `rollback_failed` and marks the
  remaining files `not_attempted`, naming `ServerStorage.rbforge_backups` in the reason.
- **`rb_collect_evidence` ignored its advertised default.** The schema said `capture_screenshot: true`
  while the library default was `False`, so omitting it silently skipped the capture. The handler applies
  the default and reports `capture: {requested, images, status}`.
- **Rollback edge cases.** The restore readback is now protected (`pcall`) and a class change only reports
  `ROLLED_BACK` when the temporary replacement is verifiably gone.
- **The generated-Luau test could not fail.** The old assertion was a tautology. The gate now uses stylua's
  documented contract (exit 2 = parse error, 1 = formatting only) or selene's parse counter, and a
  deliberately invalid fixture must be rejected.
- **`STATE.md` was four releases stale** (it still said 0.13.1 and "live MCP unverified"). Rewritten into
  proven-offline / proven-live / unit-only / unverified, and a test now fails if the package version, the
  CHANGELOG's top section and STATE's version line disagree.
- **A brand-new scaffold failed its own gate.** The generator wrote CRLF files, so stylua reported
  `Config.lua` as unformatted the moment a user ran `rbforge check`. Files are written with LF now, and a
  test scaffolds a project and requires zero failures.
- **Installed skills could not resolve vendored knowledge.** `rbforge skills install` now writes
  `KNOWLEDGE-PATH.txt` beside the skill with the absolute path, and the skill documents the fallback.

### Verified live (disposable place, this session)
- Real console output containing a nil-index error is classified `errors` (2), not `ok`.
- `rb_collect_evidence` called through the MCP handler with no capture flag returns
  `capture.status = "captured"` and a 253 KB JPEG.
- Push/readback, hierarchy, `servePlaceIds`, `init.luau`, class-change backup and all three rollback
  scenarios remain as verified in 0.13.3/0.13.4.

### Still unit-only / unverified
- `ROLLBACK_FAILED` (a restore that itself fails) and the published-place/multiplayer paths.
- The weak-model benchmark; 1.0.0 stays gated on it.

## 0.13.4 - 2026-11-06

Rollback, proven against a real engine failure instead of a mock.

### Fixed
- **A class-change rollback left the original in the backup folder.** `restore()` checked `created`
  before `backup`, and a class change sets both, so a failed write removed the stand-in and returned
  "new script removed" while the original stayed orphaned in `ServerStorage.rbforge_backups`. The backup
  branch now runs first: destroy the stand-in, move the original home, verify name and parent, and only
  then report `ROLLED_BACK (original restored)`.

### Verified live (disposable place, engine-level failure)

Studio rejects `Source` at 200,000 characters — a genuine write failure, not a simulated one:

| Scenario | Result | Studio state afterwards |
|---|---|---|
| existing script, 210 KB source | `rolled_back` — `ROLLED_BACK write failed` | `Alpha` still a ModuleScript, source byte-identical |
| class change (ModuleScript → Script), 210 KB source | `rolled_back` — `ROLLED_BACK write failed (original restored)` | `Swap` back as ModuleScript with its exact original source; backups folder empty |
| brand-new script, 210 KB source | `rolled_back` — `ROLLED_BACK write failed (new script removed)` | no leftover instance |

Two regression tests lock the ordering and the write-failure branch. 78 tests.

### Known gaps
- `ROLLBACK_FAILED` (a restore that itself fails) is covered only in unit tests: forcing Studio to
  refuse the *restore* of a small source is not reachable through the documented API.
- Multiplayer, published-place path and the weak-model benchmark remain outstanding.

## 0.13.3 - 2026-11-06

Live Studio pass on a disposable sandbox place (Studio `Place1`, unpublished, `PlaceId 0`). Two real
defects only live testing could find, plus the proof the fake-session tests could not give.

### Fixed
- **`screen_capture` was called without `capture_id`.** Studio answers
  `Missing required argument: capture_id`, the collector swallowed it as "no screenshot", and every
  receipt capped at `playtest_observed_partial`. A unique `capture_id` is now passed and the returned
  `image/jpeg` block is decoded, hashed and stored (240 KB capture in the live run).
- **Evidence collection failed in Play mode.** The place name was read from the Edit datamodel, which
  does not exist during a playtest, so `collect_evidence` raised. It now falls back to the Server
  context and records which datamodel answered.

### Verified live (not mocked)
| Check | Result |
|---|---|
| `push` first write | 2 files `synced`, readback digests matched, `Alpha` = ModuleScript, `Runner` = Script |
| same-class overwrite | `synced`, no backup created |
| declared `Model` vs existing `Folder` | `HIERARCHY ServerScriptService.Containers is Folder, the project expects Model`, folder untouched |
| class change | `Swap` ModuleScript → Script `synced`; original preserved as `Swap_rbforge_1793986769000` in `ServerStorage.rbforge_backups` |
| `init.luau` mapping | `Nested` = ModuleScript with `Child` ModuleScript beneath it |
| `servePlaceIds` | wrong place → `RBF-STUDIO-003`; `["invalid"]` → `RBF-ARG-002` |
| `servertest` | PASS → `pass`, FAIL → `fail`, malformed → `unknown`, timeout → `fail`/`TIMEOUT` |
| console | `get_console_output` read, status `ok`, 0 errors |
| `collect_evidence` end to end | `verified_playtest` with a real captured image and a recorded inspection attestation |

Two regression tests were added from these runs (capture_id is sent; Play falls back to Server). 76 tests.

### Removed
- The `zToreviewandintergrateordocument` intake folder: its curated contents now live in
  `knowledge/vendor/` (Forge) and in the pack (`_CANONICAL-SKILLS/roblox-*`,
  `docs/roblox-assistant-briefs/`).

### Still not verified
- Rollback under a genuine Studio write failure was not forced; the code path is covered by unit tests
  and generated-Luau review only.
- Multiplayer, published-place path and the weak-model benchmark remain outstanding.

## 0.13.2 - 2026-11-06

Final corrective pass: verification and push now fail closed, and the docs match the code.

### Fixed
- **Screenshot trust bypass.** `collect_evidence(screenshots=..., screenshots_inspected=True)` let a
  caller-supplied path satisfy the screenshot requirement. A path is now recorded as a *claim*
  (`claimed_screenshots`); only image bytes returned by `screen_capture` become captures, stored under
  `receipts/shots/` with mime, size, and SHA-256. `screenshots_inspected` is only an attestation that
  references a captured digest, and `verified_playtest` additionally requires `console_status == "ok"`.
  Text-only capture responses are kept but marked `verified_image: False`.
- **MCP image blocks were discarded.** `Session.call()` flattened text and dropped images, so a screenshot
  could never be proven. New `Session.call_content()` returns every block; `_save_capture()` decodes
  base64 with size/type limits and rejects malformed data.
- **Console classification.** Substring matching turned "No error was found" into a failure and empty
  output into "clean". Lines must *start* like a failure (`Script error:`, `stack begin`, `attempt to`,
  `fatal:`); output that supports neither conclusion is `unknown`, which can never be verified clean.
- **Incomplete rollback.** `rolled_back` was reported on a successful `pcall`. A restore is now verified by
  reading the source back (or moving the backed-up instance home and re-checking name and parent) before
  `ROLLED_BACK` is returned; otherwise it is `ROLLBACK_FAILED` and the backup stays in
  `ServerStorage.rbforge_backups`. Write and readback are both protected.
- **Folder exemption.** A project declaring `Folder` skipped the class check, so an existing `Model` was
  accepted. Every declared class is compared.
- **`servePlaceIds` failed open.** `["invalid"]` collapsed to an empty list and disabled the guard. Invalid
  entries, non-list values and booleans now raise `RBF-ARG-002` before anything is written; an explicit
  empty list still means "unconstrained" (documented).
- **Rojo validation vs Rojo.** Tested against rojo 7.7.1: `name` is optional (Rojo falls back to the folder
  name) while an empty `tree` is rejected and `{"$className": "DataModel"}` builds. The validator now
  matches that and no longer demands a `name`.
- **CLI/MCP parity.** `--base-ref` was implemented in the core but not exposed; `rb_check`,
  `rb_collect_evidence` and `rb_verify_receipt` schemas now advertise the arguments they accept
  (`changed_only`, `base_ref`, `project`, `scenario`, `revision`, `capture_screenshot`, `studio_id`).

### Added
- Optional third-party packs vendored under `knowledge/vendor/` (MIT `roblox-skills`, 23 skills, plus 23
  Roblox-Assistant briefs) with a routing index. Not installed by `rbforge skills install`.
- Skill guidance: verification levels, screenshot-is-not-inspection, and how to read `push` states.
- Ten regression tests (74 total): claimed screenshot, image-block handling, uninspected capture, console
  classification, Folder enforcement, `servePlaceIds` table, MCP schema/implementation parity.

### Known gaps
- No live Studio: `push`, `collect_evidence`, `screen_capture` and `get_console_output` are proven against
  fake sessions and a real Luau parser only. The live matrix in `STATE.md` is still owed.
- `verify_chain()` cannot detect truncation of the final receipt (documented in the test).
- Weak-model E2E benchmark still not run; 1.0.0 stays gated on it.

## 0.13.1 - 2026-11-06

Hotfix: the push path generated invalid Luau, and several verification shortcuts were still open.

### Fixed
- **Generated Luau was not Luau.** `_push_code` pasted `json.dumps(parent_classes)` straight into the
  script, producing `local classes = {"a.b": "Model"}` - JSON syntax, which Luau cannot parse - so every
  push with a declared parent class failed inside Studio. The map now travels as a JSON *string* through
  `long_string()` and is decoded with `HttpService:JSONDecode`. Every other interpolated value (parent,
  name, class, source) also uses `long_string`, so quotes, backslashes, Unicode and long-bracket
  delimiters survive. A regression test runs the generated script through **selene**, and CI installs a
  pinned selene (`scripts/install_selene.py`) so the parser check is real.
- **Existing parents were never checked.** A `Folder` where the project declares `Model` was accepted.
  Each existing parent is now compared against the declared class and returns
  `HIERARCHY <path> is Folder, the project expects Model` without touching anything.
- **Overwrites were not recoverable.** The previous `Source` is read first; if the readback does not
  match, the old body is restored and the result is `ROLLED_BACK` (or `ROLLBACK_FAILED` when the restore
  itself fails). A newly created script is removed instead of left half-written.
- **Wrong-place pushes.** A project that declares `servePlaceIds` now refuses a Studio session on any
  other place (`RBF-STUDIO-003`) before a single source is written.
- **`record_observation` was a public promotion path.** It is now private; the only way to obtain a
  trusted observation is `collect_evidence`, which reads the place, runs the test and - new - fetches
  `get_console_output` and `screen_capture` through the Studio MCP. Tests inject a fake *session* into
  the real collector instead of fabricating a record.
- **The collector could not verify anything.** `console_logged` was hardcoded `False`, so even a passing
  test could only be partial. Console output is read for real, its error lines are counted from the text,
  and the digest is recorded. A missing tool leaves the receipt partial instead of claiming otherwise.
- **Observations were not bound to a task.** Receipts now require the observation's project and scenario
  to match; an observation from another project, scenario or Studio cannot verify a receipt.
- **Legacy receipts broke the chain.** Pre-0.13 receipts have no `sequence`; sorting them after newer
  ones made every link look broken. The legacy prefix keeps its historical order, sequenced receipts
  follow, and `verify_chain()` checks what a hash chain can actually check.
- **A misleading test.** The old deletion test restored receipt A by writing receipt B into it. Rewritten:
  exact-byte restore, then middle deletion (detected), then final deletion (documented as undetectable
  without an external anchor).
- **`--changed-only` skipped the typechecker** when the change set was empty, and ignored committed work.
  The typechecker always runs; `--base-ref` checks against a commit; the coverage note moved to
  `report["coverage"]` and states the mode, base ref and file count.
- **Rojo validation** now requires a top-level `name` and a non-empty tree.

### Tests
67 total (was 58). New: generated-Luau parsing with selene, existing-class refusal, rollback states,
wrong-place refusal, console-error counting, observation expiry, project/scenario binding, legacy receipt
migration, base-ref change detection, and Rojo `name` validation.

### Known gaps
- No live Studio in this pass: `push`, `collect_evidence` and the console/screenshot tools are proven
  against fake sessions and a real Luau parser. Live integration is still pending.
- `verify_chain()` cannot detect truncation of the final receipt; that is inherent without an external
  anchor and is now stated in the test.
- The weak-model E2E benchmark has still not been run; 1.0.0 stays gated on it.

## 0.13.0 - 2026-11-06

Final reliability audit. Verified status now depends on an observation RobloxForge recorded, not on
anything the caller can assert.

### Fixed
- **Forged provenance.** `provenance="tool"` was an argument, so an agent could manufacture
  `verified_playtest` with invented checks, a fake screenshot path and made-up tests. Trust now comes
  only from `observation_id`, an opaque id returned by `collect_evidence` / `rb_collect_evidence`,
  which runs the Studio queries itself. Observations are bound to Studio id, place, execution context
  and time, expire after 6 hours, and are rejected when unknown, stale or from another Studio. The
  `provenance` argument is recorded but ignored for trust.
- **Contradictory receipts.** A verified receipt could say `screenshot_inspected_by_vision=False` and
  `no_fatal_runtime_errors=False`. One function now decides the level, the observed checks come only
  from the observation, and a verified receipt is downgraded to `playtest_observed_partial` when a
  required observation is missing. New level `playtest_observed_partial`; `playtested_with_errors` is
  reserved for an observed failure, so a missing screenshot is no longer called an error.
- **Forked receipt history.** Two writers could both see `prev_digest=None`. Sequence allocation,
  previous-digest lookup, digest calculation and persistence now run inside one cross-process file
  lock (msvcrt / flock), records carry a monotonic `sequence`, writes go through a temp file, and
  `verify_chain()` checks unique sequence, unbroken links and payload digests.
- **Rojo projects without a tree passed.** `{"name": "has no tree"}` produced a green `project-map`.
  Validation now requires a `tree` object, string `$path`/`$className`, existing targets, no duplicate
  mappings, and script/model/directory targets.
- **Wrong parent classes on push.** A missing parent was always created as `Folder`, so a project
  declaring `Model` got the wrong hierarchy. Declared `$className` values are honoured for
  Folder/Model/Configuration and anything else is refused with a `hierarchy` result instead of a guess.
- **Cross-drive crash.** `os.path.relpath` raised `ValueError` when a source lived on another drive;
  `_rel()` falls back to the absolute path.
- **Release smoke could hang.** `scripts/smoke_artifact.py` bounded every MCP read with a thread
  timeout and a clear failure instead of a blocking `readline()`.

### Added
- `--changed-only` for `rbforge check`: format/lint scoped to changed files, with an explicit note
  that it is not a whole-project audit and skips when nothing changed.
- Real MCP contract test: spawns the server, checks `initialize`/`tools/list`, asserts
  `rb_collect_evidence` exists and `rb_verify_receipt` advertises `observation_id`, replays the forged
  provenance call and requires a non-verified result, and checks that an unknown tool errors.
- Tests for concurrency (six writers, one chain), tampering, deletion, stale/mismatched observations,
  Rojo tree validation, hierarchy refusal, cross-drive paths and changed-only scoping. 58/58.

### Known gaps
- No live Studio in this pass: `collect_evidence`, push readback and server-test parsing are proven
  against fake sessions. Live integration remains open.
- The weak-model E2E benchmark has still not been run; 1.0.0 stays gated on it.

## 0.12.2 - 2026-11-06

Second audit pass: the gate can no longer be satisfied by a tool that did not run, and verification
distinguishes what it observed from what it was told.

### Fixed
- **A crashed linter passed the gate.** selene's exit status was mapped to "warn" for anything that was
  not a clean run with the word "error" in it, so exit 127 `process terminated unexpectedly` left the
  overall gate at PASS. Exit 0 = pass, 1 = findings (fail only for `error[...]`, otherwise warn),
  anything else = tool failure = fail. A tool that cannot execute is a failure, not a skip.
- **Mixed push batches raised `KeyError`.** An unmapped path produced a result without `state`, and the
  aggregation read `r["state"]`. Every row now carries `file`, `target`, `state`, `ok`, `got`, `want`
  (+`why`), with `unmapped` and `unreadable` as first-class states.
- **Receipt chain broke at the third write.** Suffixed filenames sort `-2` before `.`, so the third
  same-second receipt chained to the first. Receipts now reserve names atomically (`O_CREAT|O_EXCL`,
  zero-padded index) and the chain is read in creation order (`mtime`, then name).
- **Evidence was still self-certifiable.** `evidence` was caller-supplied and treated as observed.
  Receipts now carry a provenance: `tool` (produced by `collect_evidence`, which talks to Studio) or
  `agent`. Agent-supplied evidence caps at the new `playtest_claimed` level; `verified_playtest`
  requires tool provenance, a logged console, zero console errors and an inspected screenshot.
- **`limitations="not tested"`** became a list of characters; strings are one item now.
- **MCP schema** for `rb_verify_receipt` gained `evidence`, `provenance` and a string-or-array
  `limitations`; the server also advertised a stale `0.3.1` version and now reports the package version.

### Added
- `scripts/smoke_artifact.py` and a real release step: the archive is unpacked and checked for a working
  import, CLI startup, an offline command, both skills and the MCP `initialize`/`tools/list` handshake.
  The previous step ran a test file that is deliberately not shipped and swallowed the failure.
- Six regression tests (53 total): crashed linter, mixed push batch, three-receipt chain, agent evidence
  cap, limitation coercion, `collect_evidence` provenance.

### Known gaps
- No live Studio run in this pass (MCP was off): `collect_evidence`, `push` readback, `server_test`
  parsing and `init.*` mapping are proven against fake sessions only.
- The weak-model E2E benchmark has still not been run.

## 0.12.1 - 2026-11-06

- `push` no longer destroys a script whose class changed (ModuleScript -> Script). The old instance is renamed
  `<name>_backup_<time>` and moved to `ServerStorage.rbforge_backups`, so a mistaken mapping is recoverable.

## 0.12.0 - 2026-11-06

Corrective audit: the gate no longer reports work it did not do.

### Fixed
- **Typechecker exit status.** `luau-lsp` was judged by counting the word "error" in its output, so a crashed
  typechecker (exit 127, no diagnostics) passed and a clean run printing "0 errors" failed. Exit status decides now;
  non-zero with no diagnostics is a failure, a missing tool is a skip, diagnostics are matched structurally.
- **Verification receipts.** Claims promoted themselves: `checks=[...]` plus `playtest_performed=True` produced
  `verified_playtest` with no evidence behind it. Receipts now separate `claimed_checks` from observed `evidence`
  (studio id, place, execution context, test scenarios with expected/actual, console read, screenshots), and only
  evidence can reach a verified level. Two receipts written in the same second no longer overwrite each other.
- **Push readback.** `push` hashed the string it had just sent, which proves only that Python can hash. It now reads
  `inst.Source` back out of Studio, compares it, and returns `synced`, `mismatch` or `unverified` per file - never a
  pass when the readback failed.
- **Server test parsing.** `"PASS" in out` accepted `NOT_PASS` as a pass. Results parse the first line exactly; unknown,
  malformed, `FAIL`, `NOT_PASS` and `TIMEOUT` never pass.
- **Rojo `init.*` files.** Directory initialisation scripts were skipped, silently dropping whole module trees from
  every push. They now map the directory itself to a Script/LocalScript/ModuleScript, with children nested under it.
- **Malformed project JSON.** An unparseable `default.project.json` returned "no missing paths" and passed the project
  map. It is now a failure that names the parse error.
- **selene on Luau.** With no `selene.toml` selene parses as Lua 5.1 and rejected valid Luau (`+=`, `continue`, types),
  and every warning was promoted to a failure. Projects without a config get the Roblox std; warnings are warnings,
  errors are failures.
- **Session claim.** The module docstring promised session reuse that does not exist; it now states that each CLI
  command opens and closes its own Studio session.
- `push` reported paths relative to the current directory, crashing when the project lived on another drive.

### Added
- Six regression tests: typechecker exit status, malformed project JSON, Rojo `init.*` mapping, exact server-test
  parsing, push readback states, and Luau compound assignment under selene. Two existing verification tests were
  rewritten to supply evidence; a new test asserts that claims alone never verify.
- `debugging-playbook.md`: **"When the owner says it's still there"** - reproduce at the reported pose and camera mode,
  baseline before editing, name the responsible object with evidence, smallest change, re-capture the same pose, check
  neighbours, revert failed fixes, classify visual/collision/geometry/replication/persistence, verify Edit vs Play vs
  saved separately, and never claim a visual fix from an indirect signal.

## 0.11.5 - 2026-11-05

### Added
- `sightlines-and-openings.md`: **search for the mechanism before you build one** (a project that already animates a
  barrier does not need a second flat door; grep gate/door/shutter/barrier first) and **clamp in the coordinate space
  you measured in** (world-space builders clamp against a world-space bound, not a local constant; verify by counting parts
  either side of the boundary).

## 0.11.4 - 2026-11-05

### Added
- Trap rule **T025**: decorative geometry (tendril, nodule, vein, foliage, cable, rubble) created with collision -
  players snag on it and "is this corridor clear" probes lie. Asserted positive and negative.
- `sightlines-and-openings.md`: **decorative geometry is not structure** - `CanCollide`/`CanQuery` false on decor, and
  clamp generated growth to the room's own bounds at creation, or it renders through the door and under the deck.

## 0.11.3 - 2026-11-05

### Added
- `sightlines-and-openings.md`: **closing an opening** - build the closure in the generator (a saved-place part is lost
  on the next rebuild), pass the plot axis instead of a hardcoded `0` when the builder is world-scoped, prove it by
  reading `Transparency` at two distances and counting parts per plot rather than screenshotting a camera wedged in a
  corridor, and keep exactly one mechanism with a comment naming it.

## 0.11.2 - 2026-11-05

### Added
- Trap rule **T024**: a `Debug*` attribute read without a `RunService:IsStudio()` guard is a switch any client can
  flip in a shipped build. Asserted positive and negative.
- `animation.md`: **framing numbers that read as held** (`SCALE 0.5`, `BASE (0.22, -0.30, -1.20)` = ~12% x 32% of the
  viewport; measure with `WorldToViewportPoint`, do not eyeball) and **one mechanism per job** - pick the fix that
  survives a fresh Play, delete the duplicate, and comment which one is authoritative.

## 0.11.1 - 2026-11-05

### Added
- Trap rules **T022** (a cloned weapon parented to the camera without destroying its `JointInstance`/`Constraint`
  welds - the anchored viewmodel then drags the player) and **T023** (`LocalTransparencyModifier` restored from a
  saved value - the engine owns the local head's value, so the head stays invisible for about a second). Both are
  asserted in the test suite, positive and negative.
- `animation.md`: "Viewmodel traps that only show up in first person" - kill the clone's joints, park the anchor
  before a `WeldConstraint` (it keeps the offset it saw at creation, so the gun ends up hundreds of studs off camera
  and looks like it never rendered), never restore a saved transparency.
- `debugging-playbook.md`: `player-state` gains the "I fly / get launched" case.

## 0.11.0 - 2026-11-05

Diagnosis stops being improvised.

### Added
- **Probes** - 14 reviewed Luau diagnostics with headers (`probe:`, `datamodel:`, `params:`, `purpose:`) in
  `templates/probes/`: `console`, `gui-overflow`, `ray-all`, `box-scan`, `hide`/`restore`, `camera-pin`/`camera-free`,
  `scene-audit`, `ui-audit`, `player-state`, `whereis`, `remotes`, `perf`. `rbforge probe [name] [--run key=value]` and
  MCP `rb_studio_probe` render them with parameter substitution; rendering never executes anything. Every probe exists
  because an agent burned a Studio boot writing the same inspection code wrong - `ray-all` and `box-scan` include
  `CanQuery = false` parts, which engine queries skip.
- **Trap lint** - `rbforge review --kind traps` and MCP `rb_traps_review`: 17 rules for Luau that compiles and still
  breaks a Roblox game (`wait`, `spawn`/`delay`, `LocalPlayer` on the server, `RenderStepped` on the server, and more),
  each carrying severity, why it bites, the fix, and the reference that explains it.
- **`references/debugging-playbook.md`** - symptom -> probe -> cause -> fix, and the fix protocol (reproduce at the
  reported pose, one decisive test, revert failed attempts, never hide a symptom, never unseal to chase a visual bug).
  The router skill now points at it first when something looks wrong.
- **`rbforge live`** (`src/rbforge/live.py`) - one stdio MCP session shared by `push`, `exec`, `probe --run` and
  `servertest`: pushes are checksum-verified against what Studio holds, and a single open Studio is picked
  automatically.

### Changed
- `sharp-edges.md` and `animation.md` corrected against what the engine actually does, not what the previous entries
  claimed.

## 0.10.1 - 2026-11-05

### Fixed (wrong guidance from 0.9.x-0.10.0)
- `live-iteration.md` claimed Edit captures never render SurfaceGuis. False: ordinary SurfaceGuis render; what did not
  render was `AlwaysOnTop = true` SurfaceGuis. Also notes `ImageLabel.IsLoaded` stays false at `ImageTransparency = 1`.
- `sightlines-and-openings.md` now leads with the real cause of a one-direction "flat colour wall": a SurfaceGui with
  `ClipsDescendants = false` (the default) painting oversized children past its part, one-sided. Includes a scan
  snippet, bisect-by-hiding with a fixed capture camera, and the fact that `GetPartBoundsInBox` skips
  `CanQuery = false` parts just like rays. Replaced "cut panels by box overlap" with splitting crossing panels around
  a corridor-sized doorway, constrained on every axis. Added process rules (reproduce at the reported pose, one
  decisive test, revert failed attempts, no symptom-hiding workarounds, never unseal to chase a visual bug).
- `sharp-edges.md`: replaced "blind a screen" with the ClipsDescendants trap, AlwaysOnTop note, query-skip note.

### Added
- `ui-craft.md`: HUD on 3D panes (pane depth, FOV-invariant depth and PixelsPerStud formulas, yaw/pitch-only pane
  tilt, sway cap), objects that follow the camera, soft backdrops.

## 0.10.0 - 2026-11-05

### Added
- `references/sightlines-and-openings.md`, linked from the router skill: how to diagnose a flat colour, "screen" or
  panel artefact that only appears from one direction. Covers sampling pixels and matching part colours, testing one
  system at a time, the signature of world geometry seen through an opening (hard edge plus sky strip), and the fixes
  that hold: carry structure past the hole, an approaching player opens the door, cut panels by box overlap never by
  centre, and never delete geometry that seals an opening. Also records the two traps that cost the most time - a
  runtime world build never persists, and generated geometry is `CanQuery = false` so rays miss it.

## 0.9.2 - 2026-11-05

### Added
- `sharp-edges.md`: **match the pixels before the code**. Sample the RGB of the surface in the user's screenshot and
  scan parts by colour proximity in the reported box - positions and raycasts alone cannot identify a visual artefact,
  and colour identifies a part in one query when geometry hypotheses keep failing.

## 0.9.1 - 2026-11-05

### Fixed
- `sharp-edges.md`: a runtime world build (terrain carve, generated geometry) never persists into the saved
  place. A user reporting a wall or plug inside a tunnel playable in Play is usually in edit mode - check for a
  missing HUD in their screenshot and a clear Play ray before touching geometry, then rebuild against the Edit
  datamodel and have the owner save once.


## 0.9.0 - 2026-11-05

Procedural animation and first-person viewmodels.

### Added
- `references/animation.md`, linked from the router skill: the additive layer (`Motor6D.Transform` after the
  Animator, joint caching, drive from real speed), a gait that reads as movement (two-joint legs, damped arm
  counter-swing while aiming, neck counter-rotation, airborne tuck, landing squash, idle breath), and the
  viewmodel recipe (one anchor and welds, scale for the eye, palette lift plus key light, hide the whole body,
  hands, sway/bob/recoil/reload on springs). Also the debug-attribute pattern for verifying states MCP cannot
  drive, and the traps: anchored clones, cloned lights and scripts, scale before welding, C0 vs Transform.


## 0.8.1 - 2026-11-05

Two traps that both read as "the build is broken" in a screenshot.

### Added
- `references/ui-craft.md`: `UIGradient.Transparency` overrides `BackgroundTransparency`, so a "glass"
  panel with a gradient starting at 0 renders as a solid black bar - the cause of the non-blending HUD.
- `references/sharp-edges.md`: cutting a hole in a curved shell - test the quad's corners rather than the
  panel centre (a wide panel covers a corridor its centre misses), gate it by height or the hole climbs
  ring by ring, trim the panel at the opening instead of deleting it (a deleted panel leaves the shell
  unsealed), carve terrain only where a structure is meant to be open, and flatten terrain in
  shell-normalised space so an offset shell does not bury itself.


## 0.8.0 - 2026-11-05

UI craft: why an agent-built HUD reads as slop, and what to build instead.

### Added
- `references/ui-craft.md`, linked from the router skill. Seven tells a reviewer spots
  immediately (everything is a rounded rectangle, default fonts, centre-stacked composition,
  rainbow gradients, emoji icons, uniform spacing, fake progress), build rules (legibility by text
  stroke, soft backdrops, eased motion, 1080p layout plus UIScale, ScreenGui vs 3D panes, only
  expose what the server can do), a check to run before claiming done, and how
  to read a concept image without flattening it into an ImageLabel.


## 0.7.0 - 2026-11-05

What a test cannot press, and how to verify a HUD.

### Added
- `references/sharp-edges.md`: what the MCP cannot press - `user_mouse_input`
  scroll does not reach a game's `MouseWheel` handler (a working zoom looks
  broken), a SurfaceGui with `Adornee` lives in PlayerGui rather than under its
  part, and an assigned camera is reset before a capture, so verify state before
  pictures.
- `references/testing-debugging.md`: count the HUD instead of only photographing
  it, and read client errors from `LogService:GetLogHistory()` rather than
  dumping the whole Studio console into context.


## 0.6.0 - 2026-11-04

Large SurfaceGui surfaces and generated image assets.

### Added
- `references/sharp-edges.md`: a screen-surface section - which `SurfaceGui.Face`
  a matrix-built panel needs (probe, do not guess), RenderStepped dying on its
  first error, client caches capturing a half-built world, the edit-session
  `require` cache and how to bust it, corner gaps on planar panels over a curved
  shell, the floating base ring of an ellipsoid, and shells that silently wall a
  walk route.
- `references/assets.md`: the generated-image upload loop (`upload_image` wants
  URLs; serve the folder over loopback), the 1024 px clamp, preload plus painted
  fallback, and the equirectangular slice maths for dome projection including the
  round-both-edges rule that keeps seams from crawling.
- `references/testing-debugging.md`: geometry tests must wait for `WorldReady`,
  and the assertion has to carry the failure detail.
- `scripts/serve_assets.py`: loopback static server for the upload loop.

All notable changes to RobloxForge. Versions are pre-1.0; the skill reference
set and the `rb_*` tool surface are the public contract.

## 0.5.0 — 2026-11-04

Building large procedural worlds through the official Studio MCP.

### Added
- `references/live-iteration.md`: disk-to-Studio sync without `rojo serve`
  (loopback server + `HttpEnabled` restored in the same call), rebuilding from
  module clones because Edit `require` caches per instance, why a Play-mode
  `require` sees an empty copy of a manager (use a temporary Script or the
  Client datamodel to fire the real remote), what captures cannot show
  (SurfaceGuis in Edit captures; Play captures show the client viewport and
  HUD), restoring the editor camera after `execute_luau`, and saving around the
  automation guard.
- `templates/studio/`: `dev-rebuild.luau`, `connectivity.luau` (union-find
  floating-part proof) and `route-matrix.luau` (pathfinding proof from every
  entry), formatted and selene-clean with their own `selene.toml`/`stylua.toml`.
- `sharp-edges.md` "Engine traps found in real builds": `BulkMoveMode` members,
  SurfaceGui Front is -Z, anchored assemblies ignore welds (move with
  `BulkMoveTo`), lights inside a part's voxel, `LightingStyle` vs `Technology`,
  no audio generator in the Audio API, `FillBlock` overwrites hollow interiors,
  `CorrodedMetal` colour multiplication, pathfinding vs thin collidables, and
  the spawn-before-world race.
- `testing-debugging.md` "Geometry proofs"; `worldbuilding-lighting.md`
  lighting style, believable mechanisms and procedural kit habits (including
  isolating private areas from the shared world).

## 0.4.0 — 2026-11-04

The Forge ships its own pinned Luau toolchain instead of only recommending it.

### Added
- Root `rokit.toml` pinning the full set the template recommends: rojo 7.7.1,
  StyLua 2.6.0, selene 0.32.0, luau-lsp 1.70.1, lune 0.11.1, wally 0.3.2,
  wally-package-types 1.7.0, run-in-roblox 0.3.0.
- `tools/install-toolchain.ps1`: installs rokit via cargo when missing, then
  `rokit self-install`, `rokit add --global` for every pinned tool and
  `rokit install` from the checkout's manifest, and prints each version.
  `Install.ps1 -Toolchain` runs it.
- `rb_toolchain_status` now also searches `~/.rokit/bin`, so a shell started
  before the install still reports the tools as found.

### Why the global manifest matters
The rokit shims in `~/.rokit/bin` resolve a tool from the *nearest* manifest.
`rbforge check` runs in a fixture directory with no manifest at all, so a bare
shim exits with "Failed to find tool" — which the gate reads as a defect (`fail`)
instead of a skip, turning a green run red on any machine that installed rokit
but never added anything globally. The global manifest makes the shims resolve
everywhere; the pinned project's own manifest still wins inside that project.

## 0.3.1 — 2026-11-04

### Fixed
- `Install.ps1`, `Update.ps1` and `Uninstall.ps1` named their helper parameter `$Args`, a PowerShell
  automatic variable, so every `rbforge` call ran with no arguments: the scripts printed usage and installed,
  updated or removed nothing (and skipped `doctor`). The parameter is now `$CliArgs`; a test rejects `$Args`
  parameters in any shipped script.

## 0.3.0 — 2026-11-01

The free-only guarantee, a beginner entry point, and optional plugin awareness.

### Added
- `references/free-stack.md`: the $0 rule as a hard constraint. What is free
  forever, what to never pay for, the free Creator Store filter
  (`scope="creator_store"` + `priceFilter="free"`), free audio rules, and how to
  get quality without money.
- `references/beginner-guide.md`: zero-experience playbook — what the user does
  (one click) vs what the agent does (everything else), session-one walkthrough,
  plain-English vocabulary, and the beginner traps the agent must absorb.
- `rbforge new <dir> --genre <g> --premise "<sentence>"`: scaffold + vertical
  slice plan + ordered next steps in one command, writing `PLAN.md`.
- `rbforge plugins` / `rb_plugins`: detects installed Studio plugins
  (ForgeGUI, GuiForge, UI Labs, Moon Animator, Archimedes, Atmos, F3X), reports
  what each changes and **its free alternative**. Detection is filename-based
  and approximate; an unmatched plugin is reported, never silently ignored.
- `assets.md`: data-driven procedural prop kit (free, no licensing, seeded
  determinism) as the fallback when a generator is unavailable.
- `rbforge plan`, `review`, `project`, `scaffold` are now reachable from the CLI
  (they previously existed only over MCP).

### Changed
- `SKILL.md` rule 8 ($0 by default) and a beginner-mode section.
- Scaffolds ship a pinned `rokit.toml`, `.luaurc`, `selene.toml`, `stylua.toml`.
- `search_asset` documentation corrected: `priceFilter` is lowercase and only
  valid with `scope="creator_store"`. The earlier draft used the wrong spelling
  and would have been rejected at runtime.

### Tests
- 33 checks (was 29): plugin detection and its free-alternative invariant, the
  calm no-plugins answer, live-schema spelling for asset filters, and the
  `new` entry point producing a filled-in plan.

## 0.2.0 — 2026-11-01

The verification gate, and a reference set that matches the live MCP.

### Added
- `rbforge check` (and `rb_check` over MCP, and `scripts/rbx_check.py` for a
  project-local copy): an offline verification gate covering rungs 1-3 of the
  ladder — format/lint/typecheck, pure-Luau unit tests through Lune, and a
  structural audit (missing Rojo `$path` targets, `loadstring`/`fenv`/
  `require(id)`, client-side `DataStoreService`, unanchored geometry, missing
  `--!strict`).
- Exit contract: `0` pass, `2` a defect was proven, `4` tooling missing.
  A missing tool makes the run `incomplete`, never `pass` — a skip is not a
  green light.
- `references/worldbuilding-lighting.md`: terrain heightmap generator, three
  lighting presets, streaming threshold.
- Hash-chained verification receipts (`digest` + `prev_digest`), so a receipt
  folder is an audit trail rather than a pile of claims.
- Scaffolded projects now ship `rokit.toml`, `.luaurc`, `selene.toml`,
  `stylua.toml`.

### Changed
- `references/studio-mcp.md` rewritten against a live handshake: **34 tools**
  (was documented as 27), including `generate_scene`, `generate_texture`,
  `generate_avatar`, `auto_setup_avatar`, `list_skills`, `create_skill`,
  `edit_skill`, and the four `subagent` types.
- `references/assistant-skills.md`: all 14 Roblox-maintained `rbx-*` skills,
  with `list_skills` as the discovery step.
- `references/architecture.md`: three-stage loader (require → priority init →
  isolated start → data-gated player hooks) and the pure-module/service DI split
  that makes headless testing possible.
- `references/persistence.md`: ProfileStore session locking, `MessageAsync`,
  reconcilation rule, migrations, and a Lune test double.
- `references/security-networking.md`: fixed-layout buffer packets and the
  schema-library choice (ByteNet Max / Blink / Zap).
- `references/ui-mobile.md`: Fusion 0.3 scoped API, with the 0.2 habits
  (`:get()`, `[Cleanup]`) called out as runtime errors.
- `references/assets.md`: real generative tool contracts plus a Creator Store
  quarantine sanitizer.
- `references/testing-debugging.md`: the five-rung ladder and console triage.
- `references/game-design.md`: juice matrix and offline economy sanity bounds.
- Toolchain pins verified 2026-11-01 (Rojo 7.7.1, StyLua 2.6.0, Selene 0.32.0,
  luau-lsp 1.70.1, Lune 0.11.1, wally-package-types 1.7.0).

### Fixed
- `doctor` crashed with `TypeError` when a connected Studio reported a place
  with no name; it now falls back to the id.
- The structure rung returned early when a project had no Luau files, silently
  skipping the Rojo `$path` audit.
- README pointed at a non-existent `docs/BENCHMARK.md`.

### Tests
- 29 checks (was 23): gate pass/fail/incomplete behaviour, Rojo path audit,
  reference routing in both directions, receipt chaining, and the doctor
  no-name regression.

## 0.1.1 — 2026-08-25

- `skills/roblox-docs/SKILL.md` shipped truncated with unclosed frontmatter and
  could never be selected. Rewritten; a test now parses every shipped SKILL.md
  as a skill.

## 0.1.0 — 2026-08-22

- Studio + official MCP detection with live handshake probe, creator-docs
  sparse cache with ranked search, doctor/capabilities, agent + skill
  installation, vertical-slice planning, reviews, verification receipts,
  11-tool MCP server, 20 tests.
