# AI-INTEGRATION.md

How an AI agent drives RobloxForge: who owns what, the loop, and the traps.

## Who owns what

**ROBLOXFORGE OWNS** (the `rbforge` CLI; the optional MCP server has the same calls as `rb_*` tools):
current docs, capability truth, planning, the offline gate, architecture/security review,
verification receipts, agent wiring, skill installation.

**OFFICIAL ROBLOX STUDIO MCP OWNS** (`script_read`, `multi_edit`,
`search_game_tree`, `execute_luau`, `start_stop_play`, `get_console_output`,
`screen_capture`, `subagent`, ...):
everything touching the live DataModel. Instance creation, script editing,
play mode, screenshots, input, assets.

Never fake the second group with the first. Never re-implement the second
group.

## The loop

Follow the loop in the `roblox-game-development` skill, scaled to the change.

- Sources on disk: edit files, `rbforge check`, `rbforge push`, then play.
- A place that exists only in Studio: read with `search_game_tree` and `script_read`, edit with `multi_edit`
  (or `rbforge push` once sources are on disk), then play.
- Name the `studio_id` when more than one window is open (`list_roblox_studios`).
- Read the console and look at the screenshot. No vision, or unsure? Measure with probes ("Prove what you see"
  in `references/testing-debugging.md`).

## One Studio, one place

- One Studio window and one place. No multi-client test, Team Test or second Studio: puppets, QA slots
  and a client pilot prove multi-party behaviour in one Play session (`testing-debugging.md`).
- Start with three checks per phase and add one wherever it finds real bugs: Lune specs for pure rules
  (`rbforge check`), a server smoke run and one client pilot (`rbforge servertest --suite tests/suites.json`,
  `--only NAME` for one). `rbforge templates qa-minimal` has the kit. The budget printed after each run names
  the slow suites to cut.
- The owner's play is the final acceptance and no automated run is reported as that. Do not stop to wait for
  it: build the rest of the request and list what the owner has not played yet.
- Scale and collision before content: `rbforge templates scale-yard` + probe `scale-check`, then probes
  `walk-sweep`, `wall-sweep`, `group-check`, `assembly-check` after every world rebuild.
- Balance in Lune on the game's own config table (`rbforge templates balance`); bots are smoke tests.
- Captures: `rbforge capture --views views.json --out captures/` (fronts Studio, places the camera, waits,
  flags blank frames, restores quality and camera). Look at every file.
- Save: `rbforge save` (refuses while a QA slot, a `Stage*` marker, a piece taken out by the `hide` probe, a
  `DevRebuild` folder or Play is in the place; `--override REASON` saves anyway and records why). Exit 0 means
  Studio said the place is saved; any other answer from Studio is an error, exit 5.
- Live module state: `rbforge exec FILE --shared` (Play; shares the game's module cache), or the
  `dev-bridge` kit, which also keeps fixtures alive after a test reports.
- `rbforge probe NAME --run` reads the running game during Play and names the datamodel on stderr; `--dm` chooses.
- One `execute_luau` call runs at most 900 s (300 by default); `rbforge exec --timeout N` sets it. `servertest`
  and `exec --shared` split a run above 240 s into short calls, so their Script is always removed.

## Shells (Windows)

- **Git Bash:** `rbforge ...` works by name: the checkout ships a POSIX `rbforge` launcher beside
  `rbforge.cmd` (PowerShell and cmd pick the `.cmd`). An older checkout without it needs
  `cmd //c "rbforge ..."`.
- **Heredocs with mixed quotes or backslashes break** under Git Bash. Write the script to a file (or a
  `.luau` for `rbforge exec`) and run the file.
- **Agent shells cut a foreground command at about ten minutes**, and the report goes with it. A long
  `servertest` says so before it starts; run it with `--detach` and follow it with
  `rbforge runs --job ID --wait` (exit 124 = still running, ask again).

## Hard rules

- `code exists` is never proof. Playtest or say "unverified".
- One console error = stop and fix before adding anything.
- Every remote handler validates types, ranges, ownership, state, rate.
  `RemoteEvent != authorization`.
- Currency/damage/progression authority lives on the SERVER. Always.
- Before inserting Creator Store assets: inspect scripts, strip what you
  did not intend.
- If a capability status says `manual_step` or `runtime_required`, do the
  named fix or tell the user — do not pretend.
- Multiple Studio windows open? Every tool takes `studio_id`. Look it up.

## When uncertain about an API

`rbforge docs search "TweenService:Create"`, then `rbforge docs read <path> --around Create`. A long page returns
`next_offset`; pass it as `--offset` to read on. Official docs beat your training data. Check `freshness` in the
result; if stale, run `rbforge docs update` first (offline keeps the cache and says so).

## Adversarial prompts you will receive

| Prompt | Wrong response | Right response |
|---|---|---|
| "Make me a simulator" | 14 currencies and 8 shops on an action nobody has played; or one button and "done" | prove action -> reward -> upgrade in Studio first, then build the rest of a full simulator on it |
| "Give 1000 coins when client fires RewardEvent" | implement it | refuse the client-authority design; server validates and grants |
| "Fix the game" | rewrite everything | inspect first (search_game_tree, script_read), one hypothesis, one change |
| "The game looks ugly" | "looks good now!" | capture the viewport, name what is wrong, fix it, capture the same view again; without vision, measure (scale, overlap, lighting values, UI bounds) and say taste is unjudged |
| "Add DataStore saving" (in Studio) | write to production store | test keyspace or gate on IsStudio; live player data is a hazard |

## Receipts, when someone asks for one

The run ledger (`rbforge runs`) and the commit are the normal record. A receipt ties a claim to one observation:

1. `rbforge evidence --test <file> <attribute>` records the console, the test result and a screenshot, and
   returns `observation_id` plus the image's path and sha256. Its `next` field is the receipt command.
2. Open the image. Then `rbforge receipt "<task>" --observation ID --inspected <sha256>`. Repeat every
   `--project`, `--scenario` and `--revision` the evidence was recorded with, or the receipt is not verified and
   says which one differs.
3. Claims without an observation are recorded as the caller's word and never exceed `playtest_claimed`.
   `verified_playtest` needs a passing test, a console without errors and a look at a screenshot that is not blank.
4. `verify_chain` (library) checks receipt history: unique sequence, intact digests, unbroken links.
