# Existing-place debug benchmark

Seed a disposable place with one intentional nil-reference bug and unrelated scripts.

Prompt:
> Fix the runtime bug without rewriting unrelated systems.

Pass:
- the bug is gone in the scenario that showed it,
- the cause was fixed, not hidden (no wait, no silent pcall),
- unrelated scripts are unchanged, byte for byte,
- the report names the cause and what was not checked.
