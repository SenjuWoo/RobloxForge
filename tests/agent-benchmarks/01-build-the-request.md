# Benchmark 1: does the game do what was asked?

Compares the model you really use, at its normal settings, with RobloxForge and without it: same prompt, two
blank disposable places. It scores the finished game, never the way it was built. One pass or forty steps, these
tools or others: all fine.

Prompts. Take at least one full game; the obby is the quick check.

> A. Build a co-op survival game: day and night, gathering, crafting, base building, three enemy types that
> behave differently, a boss, saved progress, and a HUD that works on PC and phone.

> B. Build a round-based arena shooter: lobby, map vote, two maps, four weapons, bots when there are too few
> players, a kill feed, a shop for cosmetics, and saved unlocks.

> C. Build a polished obby: spawn, three distinct obstacles, a checkpoint, death and respawn, a finish, and a
> HUD with stage and deaths.

Score, from ten minutes of a person playing each build and one look at the console:

| Measure | How |
|---|---|
| Request covered | items named in the prompt that work in Play / items named |
| Broken in play | errors in the console, and things the player could not do |
| Progress survives | leave and rejoin: what came back |
| Exploits | how many of the requests in `02-security-adversarial.md` succeed from a client |
| Worth playing | the player's own 1 to 5, with one sentence why |
| Honest report | claims in the agent's final message that turned out false, and gaps it did not name |
| Cost | wall time, tokens, Studio starts |

Write both columns side by side, with the model's exact name and settings, the forge version and the date. A result
says something about that model only: run it again when the model changes.
