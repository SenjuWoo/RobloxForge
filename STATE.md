# STATE - RobloxForge

Live source of truth. Update at every milestone. History through 0.24.0, with the evidence for every
earlier release, is in `docs/archive/STATE-through-0.24.0.md`; per-release detail is in `CHANGELOG.md`.

## Goal

Take an agent from "has Studio control" to "ships a working vertical slice" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.25.1 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Last good release: v0.25.1.

- Commit `3613ef2108a579a232ba43fdfdea7728741f6685`; CI, CodeQL and Release green on it; 0 open
  Dependabot, code-scanning and secret-scanning alerts after the push.
- Asset `RobloxForge-v0.25.1.zip`, 1,514,043 bytes, sha256
  `1ed37df63d1bf32f3c04dc9c524c2b63de14fb88add1ea3ca76f3f7c3b38a965`. Downloaded and hashed; a local
  `python scripts/build_release.py v0.25.1` on Windows gives the same digest (the published zip is
  `cmp`-identical to the local rebuild).
- Determinism (the d18bd22 fix, shipped here): pre-fix builds under differing Git line-ending config
  differed (`25b7cb9e...b56b` with `core.autocrlf=true` vs `adb76c90...cac30` with forced LF); builds
  with the fix under `TZ=Pacific/Kiritimati` + CRLF config and `TZ=America/New_York` + LF config are
  byte-identical (`1ed37df6...a965` both).

NEXT ACTION: none open. Candidates are in `PLAN.md` under "Kept on purpose" and "Still unverified" below.

## Build / run

```
python tests/run_tests.py                     # the gate (RBFORGE_TEST_ONLY=<text> for a subset)
python src/rbforge_cli.py doctor [--no-probe] [--json]
python src/rbforge_cli.py check <project> [--json]
python scripts/build_release.py HEAD --out dist
rbforge <command>                             # the same CLI by name (rbforge.cmd; POSIX shells: ./rbforge)
```

Logs and state: `%LOCALAPPDATA%\RobloxForge` (`RBFORGE_HOME`): `runs/` (test ledger, job logs),
`receipts/`, `backups/`, `creator-docs/`.

## Open items

See `PLAN.md`.

## Still unverified (do not claim these)

- Weak-model end-to-end benchmark: no baseline-versus-Forge run yet. This gates 1.0.0.
- Published-place workflow (Open Cloud upload, live server): untested. `rbforge push` ran only against
  an unpublished disposable place.
- Multiplayer behaviour with more than one real client: untested.
- Mobile device testing (touch UI, memory, thermal): untested.
