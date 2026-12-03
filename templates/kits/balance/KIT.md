# balance - an offline balance model on the game's own config table, and playtest telemetry to CSV

- `src/shared/Combat.luau` - weapons, enemies, skill levels and design targets: pure data the server
  requires unchanged. Move your real numbers here (or point the spec at your own config module); the
  point is that the game and the model read **one** table, so the model cannot drift from the game.
- `tests/Balance.spec.luau` - runs under Lune with every `rbforge check`: time to kill, damage taken per
  fight and gold per hour for novice, average and expert play, printed as CSV, and the design targets
  asserted. A tuning change that misses a target fails the gate in seconds, with no Studio.
- `src/server/Telemetry.luau` - `Telemetry.event("fight_end", {...})` prints `TELEMETRY {json}` in
  Studio only. After the owner plays: `rbforge telemetry --live --out fights.csv` (or a saved console
  file). Compare the CSV with the model and correct `Combat.Skills`.

Bots and pilots are smoke tests: they prove the code path runs, not that the fight feels right. The
model says whether the numbers are inside the targets; the owner playing says whether the targets are
right.
