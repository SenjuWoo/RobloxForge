# qa-minimal - three checks per phase: a server smoke run, pure rules under Lune, one client pilot

Thirty live suites cost more than they find. Per phase, keep:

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

Then **the owner plays it**. That is the gate; automation never closes it.

Add a live suite only for something a spec cannot reach (replication, physics, a real remote round
trip), and delete one when it stops finding bugs: `servertest` prints a time budget per suite, slowest
first. No receipts, no restamping: the run ledger (`rbforge runs`) and the commit are the record.
