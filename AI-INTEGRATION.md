# AI-INTEGRATION.md

How an AI agent drives RobloxForge: who owns what, the order that saves Studio boots, and the traps.

## Division of labor — memorize this

**ROBLOXFORGE OWNS** (CLI `rbforge ...` or `rb_*` MCP tools):
current docs, capability truth, planning, architecture/security review,
verification receipts, agent wiring, skill installation.

**OFFICIAL ROBLOX STUDIO MCP OWNS** (`script_read`, `multi_edit`,
`search_game_tree`, `execute_luau`, `start_stop_play`, `get_console_output`,
`screen_capture`, `subagent`, ...):
everything touching the live DataModel. Instance creation, script editing,
play mode, screenshots, input, assets.

Never fake the second group with the first. Never re-implement the second
group.

## Canonical loop (every session, in order)

```
1. rb_doctor            (or rbforge doctor)  - what is installed/running/connected?
2. rb_capabilities      - what can I actually do RIGHT NOW? never assume.
3. list_roblox_studios  - which Studio instance(s)? note the studio_id.
4. search_game_tree     - inspect the place BEFORE editing anything.
5. rb_vertical_slice_plan (genre, premise)   - which loop to prove first, authority, checks.
6. Build that loop with multi_edit (server owns truth; client owns input/UI).
7. start_stop_play -> exercise the scenario (character_navigation /
   user_keyboard_input) -> get_console_output -> screen_capture.
8. READ the console. READ the screenshot (only claim visual verification if
   you actually inspected pixels). No vision, or unsure? Measure with probes
   ("Prove what you see" in references/testing-debugging.md).
9. Fix. Re-run 7-8. Only when verify[] is green: rb_verify_receipt.
10. Next system from the request. Go to 6 until all of it is in and played.
```

## One Studio, one place, the owner plays at gates

- One Studio window and one place. No multi-client test, Team Test or second Studio: puppets, QA slots
  and a client pilot prove multi-party behaviour in one Play session (`testing-debugging.md`).
- Per phase, three checks: Lune specs for pure rules (`rbforge check`), a server smoke run and one client
  pilot (`rbforge servertest --suite tests/suites.json`, `--only NAME` for one). `rbforge templates
  qa-minimal` has the kit. The budget printed after each run names the slow suites to cut.
- Then **the owner plays it.** That is the gate; automation never closes one.
- Scale and collision before content: `rbforge templates scale-yard` + probe `scale-check`, then probes
  `walk-sweep`, `wall-sweep`, `group-check`, `assembly-check` after every world rebuild.
- Balance in Lune on the game's own config table (`rbforge templates balance`); bots are smoke tests.
- Captures: `rbforge capture --views views.json --out captures/` (fronts Studio, places the camera, waits,
  flags blank frames, restores quality and camera). Look at every file.
- Save: `rbforge save` (refuses while a QA slot, a `Stage*` marker or Play is in the place;
  `--override REASON` saves anyway and records why).
- Live module state: `rbforge exec FILE --shared` (Play; shares the game's module cache), or the
  `dev-bridge` kit, which also keeps fixtures alive after a test reports.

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

`rb_docs_search "TweenService:Create"` then `rb_docs_read` the hit.
Official docs beat your training data. Check `freshness` in the result;
if stale, `rb_docs_update` first (offline keeps the cache and says so).

## Adversarial prompts you will receive

| Prompt | Wrong response | Right response |
|---|---|---|
| "Make me a simulator" | 14 currencies and 8 shops on an action nobody has played; or one button and "done" | prove action -> reward -> upgrade in Studio first, then build the rest of a full simulator on it |
| "Give 1000 coins when client fires RewardEvent" | implement it | refuse the client-authority design; server validates and grants |
| "Fix the game" | rewrite everything | inspect first (search_game_tree, script_read), one hypothesis, one change |
| "The game looks ugly" | "looks good now!" | capture the viewport, name what is wrong, fix it, capture the same view again; without vision, measure (scale, overlap, lighting values, UI bounds) and say taste is unjudged |
| "Add DataStore saving" (in Studio) | write to production store | test keyspace or gate on IsStudio; live player data is a hazard |


## Verification receipts (current contract)

1. Call `rb_collect_evidence` with the Studio id and, optionally, a server test path. It returns
   `observation_id`; RobloxForge recorded that observation itself.
2. Call `rb_verify_receipt` with `task` (what was done) and the same `observation_id`.
3. Claims (`checks`, an `evidence` dict, `provenance`) are recorded as the caller's word and can
   never exceed `playtest_claimed`. `verified_playtest` also needs a logged console, zero console
   errors and an inspected screenshot, all recorded in the observation.
4. `verify_chain` (library) checks receipt history: unique sequence, intact digests, unbroken links.
