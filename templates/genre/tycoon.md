# Tycoon

What `rbforge plan tycoon "<premise>"` returns, and what `rbforge new` writes into PLAN.md: a first slice to
prove on top of the starter kit, not the size of the game. Change it where the request asks for something else.

## Core loop
claim plot -> earn currency -> buy dropper button -> machine spawns -> income changes

## Who owns the truth
- ownership and claims: server
- purchases: server
- button prompts: client presentation

## Build order
1. One plot with a claim pad (the server checks that the plot is free)
2. Starting currency, and income while the plot is claimed
3. ONE purchase button -> validated purchase -> the server clones the dropper model from ServerStorage
4. The dropper emits a collectible -> the collector adds currency
5. The owner leaves -> the plot is cleared and can be claimed again

## Prove it
- a second player cannot take a claimed plot
- the button deducts once and spawns exactly one dropper, also when it is touched twice
- dropper income is visible in the balance
- a plot whose owner left is empty and free
- console clean

## After the loop
chains of buttons, upgraders, multiple plots, save and load, prestige
