---
name: roblox-docs
description: Use when needing CURRENT Roblox API facts, Luau syntax, service behavior, or Roblox documentation - DataStore, RemoteEvent, TweenService, ProcessReceipt, Streaming, task scheduler, engine limits. Searches the official creator-docs corpus locally instead of recalling it.
---

# Roblox docs (RobloxForge current-knowledge system)

Roblox changes the engine every week, so anything remembered can be out of date,
and a wrong method signature or DataStore limit often fails only in production.

This skill reads the official `Roblox/creator-docs` corpus from a local cache,
so the answer comes from the documentation rather than from recall.

## Resolution priority

```
observed runtime  >  current official docs  >  verified community practice  >  model memory
```

If the docs do not state something, try it in Studio through the Roblox Studio MCP
before writing it down as fact, and mark what stayed unproven.

## Use it

```bash
rbforge docs status
rbforge docs search "TweenService:Create"
rbforge docs read <path-from-search> --around Create   # next_offset in the answer: read on with --offset
rbforge docs update
```

`rbforge docs status` reports cache freshness honestly, including when the cache
is absent or stale. A stale cache is still evidence; with no cache, mark the answer
as unchecked.

## What to look up rather than recall

These change, or are easy to misremember:

- `DataStoreService` request budgets, throttling, and `UpdateAsync` semantics
- `ProcessReceipt` idempotency requirements and correct return values
- `RemoteEvent` / `RemoteFunction` trust boundaries and rate limits
- `TweenService` easing behavior and completion signals
- Streaming-enabled replication and instance lifetime
- `task.*` scheduling versus the deprecated `wait` / `spawn`
- Instance, string, and network limits

## Making the answer checkable

- A name that is in neither the engine reference nor the running engine errors when the code runs, so look up
  each class, member, enum and limit you are not sure of.
- Quote the doc path you took a fact from, so it can be re-checked.
- A search result is only a snippet: open the page before saying what it states.
- If search returns nothing, report that. It does not mean the API does not exist.
