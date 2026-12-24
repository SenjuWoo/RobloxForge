# Any other game

What `rbforge plan generic "<premise>"` returns, and what `rbforge new` writes into PLAN.md: a first slice to
prove on top of the starter kit, not the size of the game. Change it where the request asks for something else.

## Core loop
player spawns -> performs the core action -> server responds -> visible feedback

## Who owns the truth
- anything earned, spent, won or saved: server
- input, camera, effects: client

## Build order
1. Name the one core action of this game in a sentence: what the player does again and again
2. A server module that owns the state the action changes
3. One remote that carries the intent only
4. Client: the input, and feedback that reacts to what the server published

## Prove it
- the action works end to end
- a refused request changes nothing
- the state survives a rejoin, if it is saved
- console clean

## After the loop
the other systems, maps and screens the request names, one at a time
