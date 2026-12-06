# STATE - RobloxForge

Live source of truth. Update at every milestone. History through 0.24.0, with the evidence for every
earlier release, is in `docs/archive/STATE-through-0.24.0.md`; per-release detail is in `CHANGELOG.md`.

## Goal

Take an agent from "has Studio control" to "ships a working vertical slice" with the fewest wasted
Studio boots, and make every success claim checkable.

## Version

0.25.1 (pre-1.0; 1.0.0 is gated on the E2E weak-model benchmark). Last good release: v0.25.0.

- Commit `b11baf9a50714917e82fe3d0e561ddff4e11172a`; CI and CodeQL green on it; 0 open Dependabot,
  code-scanning and secret-scanning alerts.
- Asset `RobloxForge-v0.25.0.zip`, 1,513,797 bytes, sha256
  `8e4b6746381ba03df4663478efd0f76623f1175c4f05a9b0af7d6cf066a2b8b4`. Downloaded and hashed; a local
  `python scripts/build_release.py v0.25.0` on Windows gives the same digest.
- After the tag: `build_release.py` pins UTC and LF itself (a Windows builder with `core.autocrlf` or
  another time zone produced different bytes). Ships with the next release.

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
