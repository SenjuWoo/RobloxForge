# dev-bridge - read and set the running game's state, and keep fixtures alive after a test reports

Two limits this works around (both reproduced live, 2026-12-02):

- `execute_luau` (and `rbforge exec`) keeps its **own module cache**: `require` there returns a fresh copy
  of a game module, so a counter the game had raised to 2 read 0.
- **Threads a `servertest` script starts die when it reports**: the test Script is destroyed, and every
  thread it started goes with it, including one started inside a game module it called.

A BindableFunction the game owns crosses both: its handler runs in the bridge script, inside the game's
module cache, and a thread the handler starts belongs to the bridge script. A fixture started that way
kept ticking after the test ended; the same loop started by the test stopped at once.

Files (server side, Studio only - a live server never creates the bridge):

- `src/server/Dev/DevBridge.luau` - `expose(name, get, set?)`, `fixture(name, run)`, `handle(...)`
- `src/server/Dev/Bridge.server.luau` - makes `ServerStorage.DevBridge`

Use it:

```lua
-- exec (no throwaway test Script needed), Server datamodel, in Play:
return game:GetService("ServerStorage").DevBridge:Invoke("get", "coins", "Player1")
```

```
rbforge exec tools/get-coins.luau --dm Server
```

Ops: `get name arg`, `set name arg value` (returns the new value), `fixture name ...`, `stop name`, `list`.
From a test: `DevBridge:Invoke("fixture", "wave", 3)` starts a fixture that keeps running; the test
asserts and reports; `Invoke("stop", "wave")` ends it. `rbforge exec FILE --shared` is the other route
when you only need to read a module once and the game has no bridge.

The bridge never writes a data store itself; expose only what a test needs, and never from a client.
