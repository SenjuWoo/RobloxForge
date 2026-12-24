# qa-minimal - three checks per phase: a server smoke run, pure rules under Lune, one client pilot

Live suites are slow and need upkeep. Start with three checks per phase and add one wherever it finds real
bugs:

1. **Pure rules** (`tests/*.spec.luau`, offline): damage, prices, cooldowns, state machines. `rbforge check`
   runs them in seconds with no Studio. Most bugs belong here.
2. **Smoke** (`tests/Smoke.server.luau`, live, Server): the place boots, a character spawns and stands on
   the ground, nothing errors. One run, about ten seconds.
3. **Pilot** (`tests/Pilot.client.luau`, live, Client): the player's own input moves the character.
   Replace the walk with the one action the phase added, driven through the player's routes.

```
rbforge check .
rbforge servertest --suite tests/suites.json            # smoke + pilot, one Play session
rbforge servertest --suite tests/suites.json --only pilot
```

The owner's play is the final acceptance and no automated run is reported as that. Do not stop to wait
for it: build the rest of the request and list what the owner has not played yet.

A live suite earns its place on something a spec cannot reach (replication, physics, a real remote round
trip); delete one when it stops finding bugs. `servertest` prints a time budget per suite, slowest first.
The run ledger (`rbforge runs`) and the commit are the record.
