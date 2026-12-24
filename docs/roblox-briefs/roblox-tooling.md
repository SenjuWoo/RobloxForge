---
name: roblox-tooling
description: Professional Roblox toolchain - Studio Script Sync vs Rojo, Rokit, Wally/pesde packages, luau-lsp with sourcemaps, StyLua, selene, darklua, Lune, roblox-ts, .luaurc, git, GitHub Actions CI and Open Cloud publishing. Use when creating a Roblox repo, configuring VS Code/Cursor, adding packages, fixing sourcemap/require typing, or automating builds and deploys.
enabled: true
---
# Roblox tooling

## Pick a sync model

| Need | Use |
| --- | --- |
| Edit scripts in an external editor / git for code only; keep Studio as source of truth; Team Create | **Studio Script Sync** (built in: right-click a folder → **Sync to…**) |
| Whole project as files, file system is the source of truth, CI builds, packages | **Rojo** (`rojo serve` + Studio plugin) |

Script Sync syncs only `Script`/`LocalScript`/`ModuleScript`/`Folder` (≤ 10,000 scripts per synced
root, ≤ 128 roots); don't sync scripts that carry attributes/tags (they're not written to disk).
Pair either with the **Luau Language Server** VS Code extension + its **Luau Language Server Companion**
Studio plugin (sends the DataModel tree so requires and instance paths type-check).

## Rokit: pinned toolchain

```toml
# rokit.toml (commit it; run `rokit install`)
[tools]
rojo = "rojo-rbx/rojo@7.8.1"
wally = "UpliftGames/wally@0.3.2"
lune = "lune-org/lune@0.11.2"
stylua = "JohnnyMorganz/StyLua@2.7.0"
selene = "Kampfkarren/selene@0.33.0"
luau-lsp = "JohnnyMorganz/luau-lsp@1.71.0"
darklua = "seaofvoices/darklua@0.19.0"
```

Install Rokit: `curl -sSf https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.sh | bash`
(Windows: `install.ps1`). Add tools with `rokit add owner/repo`. Versions above are current as of
December 2026; bump deliberately. (Aftman and Foreman are older equivalents.)

## Rojo project

```json
{
  "name": "my-game",
  "tree": {
    "$className": "DataModel",
    "ReplicatedStorage": {
      "Shared": { "$path": "src/shared" },
      "Packages": { "$path": "Packages" }
    },
    "ServerScriptService": {
      "Server": { "$path": "src/server" },
      "ServerPackages": { "$path": "ServerPackages" }
    },
    "StarterPlayer": {
      "StarterPlayerScripts": {
        "Client": { "$path": "src/client" }
      }
    },
    "Workspace": {
      "$properties": { "StreamingEnabled": true }
    }
  }
}
```

File mapping: `Foo.luau` → ModuleScript, `Foo.server.luau` → Script, `Foo.client.luau` → LocalScript,
folder with `init.luau`/`init.server.luau`/`init.client.luau` → that script with children,
`*.meta.json` → properties/attributes, `*.model.json`/`.rbxm`/`.rbxmx` → instances, `*.json`/`*.toml`/`*.txt`
→ ModuleScript returning data / StringValue. Commands: `rojo serve`, `rojo build -o game.rbxl`,
`rojo sourcemap default.project.json -o sourcemap.json` (for luau-lsp), `rojo upload` / Open Cloud for
publishing. Keep maps/art in Studio (or `.rbxm` files) and code in Rojo — partially managed trees are fine.

## Packages

- **Wally** (`wally.toml`, `wally install` → `Packages/`, `ServerPackages/` for `realm = "server"`):
  ```toml
  [dependencies]
  React = "jsdotlua/react@17.2.1"
  ReactRoblox = "jsdotlua/react-roblox@17.2.1"
  [server-dependencies]
  ProfileStore = "lm-loleris/profilestore@1.0.3"
  ```
  Wally thunks lose types: run `wally-package-types --sourcemap sourcemap.json Packages/` after install.
  Check each package's page on wally.run for its exact name/version.
- **pesde** (`pesde.toml`): newer manager for Roblox/Lune/Luau that can also depend on Wally packages.
- Commit `wally.lock`/`pesde.lock`; don't commit `Packages/`.

## Code quality

- **luau-lsp** (editor + CLI) — type checking against Roblox definitions. CLI:
  `luau-lsp analyze --definitions=@roblox=globalTypes.d.luau --sourcemap=sourcemap.json --base-luaurc=.luaurc src/`
  (definitions: `https://raw.githubusercontent.com/JohnnyMorganz/luau-lsp/main/scripts/globalTypes.d.luau`).
  Enable the new solver in the editor (`luau-lsp.fflags.enableNewSolver`) to match Studio.
- **StyLua** — formatter. `stylua.toml`: `indent_type = "Tabs"`, `column_width = 120`. `stylua --check src`.
- **selene** — linter. `selene.toml`: `std = "roblox"` (generate/refresh with `selene generate-roblox-std`).
- **darklua** — code transforms (e.g. convert string requires, bundle) for publishing pipelines.
- `.luaurc` — per-directory type-check mode and require aliases:
  ```json
  { "languageMode": "strict", "aliases": { "Shared": "src/shared", "Packages": "Packages" } }
  ```
  Roblox resolves string requires relative to the DataModel (`./`, `../`, `@self`, `@game`); custom
  `.luaurc` aliases need tooling (luau-lsp/darklua) that understands your mapping.

## Lune

Standalone Luau runtime for scripts outside Roblox: build steps, place file manipulation
(`@lune/roblox` reads/writes `.rbxl`/`.rbxm`), asset pipelines, running pure-Luau unit tests, calling
Open Cloud with `@lune/net`. `lune run scripts/build`.

## Studio from the command line

`RobloxStudioBeta.exe` (Windows) and `RobloxStudio` (macOS) take documented arguments: `--task EditFile
--localPlaceFile <file>` opens a place, `--task RunScript --runScriptFile <absolute path>` runs a script (see
`roblox-testing`), and `--fullApi <file>` writes the full API surface as JSON and exits (`--api` and `--apiV2`
for the other formats). Each call starts a Studio process of its own. Docs: `studio/cli.md`.

## roblox-ts

If the repo has `tsconfig.json`, `package.json` with `roblox-ts` and `@rbxts/types`, write TypeScript:
`npx rbxtsc -w` compiles `src/*.ts` to `out/*.luau`, and Rojo syncs `out/`. Use `@rbxts/services`,
`@rbxts/*` packages from npm. Don't hand-edit generated Luau.

## Git and CI

`.gitignore`: `*.rbxl.lock`, `*.rbxlx.lock`, `Packages/`, `ServerPackages/`, `sourcemap.json`, build outputs.
A ready-to-use GitHub Actions workflow (install tools, format check, lint, type-check, build, publish via
Open Cloud): [references/ci-workflow.md](#reference-references-ci-workflow-md).

## 3D assets (optional, never required)

Everything above builds in Luau. When a mesh is genuinely needed, the route is:

1. `rbforge assets` — is Blender installed, is new enough (3.2+) for Roblox's "Upload to Roblox" add-on, and
   is that add-on present. It reports facts; it never logs in or uploads.
2. Author or generate in Blender. Upload through the add-on's own panel (interactive), or import a finished
   `.glb`/`.fbx` through Studio's 3D importer for scripted work.
3. `rbforge assets check <file.glb>` before importing — it counts triangles per mesh against Roblox's 20,000
   cap. It reads the glTF JSON chunk only: vertex validity, normals and degenerate faces are not inspected,
   and it says so. A `status` of `unverified` (FBX, OBJ, an unaccountable GLB) exits `DEPENDENCY`, never OK.
4. No Blender? Build the object from parts (see `roblox-world-building`), or import a finished export. A
   project never needs Blender to be a valid Roblox project.

For map layout with a reachability proof, `rbforge map` runs the external SyphoDev prover **where it lives**
(it is not vendored). Set `RBFORGE_SYPHODEV` to that clone, then `rbforge map` reports whether it is usable
and `rbforge map prove <spec>` runs one spec and returns its own report. With `numpy`/`scipy`/`Pillow`
missing it refuses instead of half-working, and it never touches a Studio place.

For text-prompt 3D/UI/VFX/animation generators, the rest of that pack
([SyphoDev skill pack](https://github.com/SyphoDev-yt/roblox-ai-skills)) is the specialist tool; it is not
vendored here (its licence forbids resale and asks for attribution). See `docs/INTEGRATIONS.md` for what was
evaluated and why only the detection/validation boundary and the map prover were adopted.

## Related skills

`roblox-testing` (running tests in CI), `roblox-open-cloud` (publishing, Luau execution),
`roblox-studio-mcp` (driving Studio from an agent), `roblox-luau`.

---

<a id="reference-references-ci-workflow-md"></a>

## Appendix: references/ci-workflow.md

### GitHub Actions CI for a Rojo project

Assumes `rokit.toml` (with rojo, wally, stylua, selene, luau-lsp), `default.project.json`, `wally.toml`,
`selene.toml`, `stylua.toml`, and optionally `.luaurc`.

```yaml
# .github/workflows/ci.yml
name: CI
on:
  push:
    branches: [main]
  pull_request:

jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Install Rokit and tools
        run: |
          curl -sSf https://raw.githubusercontent.com/rojo-rbx/rokit/main/scripts/install.sh | bash
          echo "$HOME/.rokit/bin" >> "$GITHUB_PATH"
          "$HOME/.rokit/bin/rokit" authenticate github --token "$GITHUB_PAT" # avoid API rate limits
          "$HOME/.rokit/bin/rokit" install --no-trust-check
        env:
          GITHUB_PAT: ${{ secrets.GITHUB_TOKEN }}

      - name: Install packages
        run: |
          wally install
          rojo sourcemap default.project.json -o sourcemap.json

      - name: Format
        run: stylua --check src

      - name: Lint
        run: selene src

      - name: Type check
        run: |
          curl -fsSL -o globalTypes.d.luau \
            https://raw.githubusercontent.com/JohnnyMorganz/luau-lsp/main/scripts/globalTypes.d.luau
          luau-lsp analyze \
            --definitions=@roblox=globalTypes.d.luau \
            --sourcemap=sourcemap.json \
            --base-luaurc=.luaurc \
            --ignore="Packages/**" \
            src

      - name: Build place
        run: rojo build default.project.json -o build.rbxl

      - uses: actions/upload-artifact@v4
        with:
          name: place
          path: build.rbxl
```

Notes:
- Rokit's installer path and flags may change between versions; check its README if the step fails.
- Cache `~/.rokit` and `Packages/` with `actions/cache` keyed on `rokit.toml`/`wally.lock` for speed.

## Publishing with Open Cloud

Create an API key (Creator Dashboard → Open Cloud → API Keys) with the **universe-places** permission (write) for the
target universe, store it as a repository secret `ROBLOX_API_KEY`, then:

```yaml
  publish:
    needs: check
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    steps:
      - uses: actions/download-artifact@v4
        with:
          name: place
      - name: Publish place version
        run: |
          curl --fail -X POST \
            "https://apis.roblox.com/universes/v1/${{ vars.UNIVERSE_ID }}/places/${{ vars.PLACE_ID }}/versions?versionType=Published" \
            -H "x-api-key: ${{ secrets.ROBLOX_API_KEY }}" \
            -H "Content-Type: application/octet-stream" \
            --data-binary @build.rbxl
```

Use `versionType=Saved` to upload without publishing (e.g. to a staging place). Publish to a separate
**staging universe** first and run tests there (see `roblox-testing` for running tests in the cloud
with Open Cloud Luau execution).
