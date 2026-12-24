# Simulator

What `rbforge plan simulator "<premise>"` returns, and what `rbforge new` writes into PLAN.md: a first slice to
prove on top of the starter kit, not the size of the game. Change it where the request asks for something else.

## Core loop
perform action -> server grants reward -> HUD updates -> buy 1 upgrade -> action yields more

## Who owns the truth
- currency balance: server
- upgrade effects: server
- click feedback: client

## Build order
1. The starter kit already runs this loop (DoAction, Coins, the Power upgrade): turn its action into this game's action, in the world and with feedback worth repeating
2. Reward and price formulas in the shared Rules module, with a spec
3. One upgrade from a server catalog: price shown, purchase validated on the server, a difference the player notices
4. Decide what is saved, and check it after a rejoin

## Prove it
- the action increments the currency (server-checked)
- rapid-fire requests get rate-limited (no double income)
- buy the upgrade: the balance drops once and the action yields more
- a purchase without the money, or of an unknown upgrade, is refused
- rejoin restores what the design says is saved
- console clean

## After the loop
pets, zones, rebirths, quests, codes, monetization
