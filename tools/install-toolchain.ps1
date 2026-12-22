# RobloxForge -- toolchain installer.
#
# Installs the pinned Luau toolchain so `rbforge check` runs for real instead
# of reporting `incomplete`: rokit itself, then every tool pinned in the
# checkout's `rokit.toml` [tools] table (rojo / stylua / selene / luau-lsp /
# lune / wally / wally-package-types / run-in-roblox), also added to rokit's
# global manifest so the tools resolve from any directory, including a temp
# fixture. `rokit.toml` is the only pin list: nothing is repeated here.
#
# Nothing here needs admin. Exit codes: 0 ok, 2 network/registry reachable
# but a tool failed to resolve, 4 a prerequisite (cargo, rokit.toml) is missing.
# Failures are written to stderr and returned as that exit code; the script
# never throws, so a caller running with $ErrorActionPreference = 'Stop' still
# reaches its own $LASTEXITCODE check.
#
#   -ListPins   print the pins as name=owner/repo@version and exit (installs nothing)
[CmdletBinding()]
param([switch]$ListPins)
$ErrorActionPreference = 'Stop'

function Exit-WithError([string]$Message, [int]$Code) {
  # The error cmdlet would be terminating under Stop and always surface as exit 1.
  [Console]::Error.WriteLine($Message)
  exit $Code
}

function Get-NativeText([string]$Exe, [string[]]$Arguments) {
  # Under Stop, Windows PowerShell 5.1 turns any stderr line of a native command captured with 2>&1
  # into a terminating NativeCommandError (exit 1). A version probe may write to stderr, so it runs
  # with Continue, which only applies inside this function.
  $ErrorActionPreference = 'Continue'
  $lines = & $Exe @Arguments 2>&1 | ForEach-Object { "$_" }
  return ($lines -join ' ')
}

function Invoke-Native([string]$Exe, [string[]]$Arguments) {
  # Same reason: a tool's progress or warning output on stderr must not abort the install.
  $ErrorActionPreference = 'Continue'
  & $Exe @Arguments | Out-Host
  return $LASTEXITCODE
}

function Read-RokitPins([string]$Path) {
  # The [tools] table of rokit.toml: `name = "owner/repo@version"` lines until the next table.
  $pins = [ordered]@{}
  $inTools = $false
  foreach ($line in [System.IO.File]::ReadAllLines($Path)) {
    $text = $line.Trim()
    if ($text -match '^\[(.+)\]$') { $inTools = ($Matches[1].Trim() -eq 'tools'); continue }
    if ($inTools -and $text -match '^([A-Za-z0-9_-]+)\s*=\s*"([^"]+)"') { $pins[$Matches[1]] = $Matches[2] }
  }
  return $pins
}

$root = if ($PSScriptRoot) { $PSScriptRoot } else { (Get-Location).Path }
$root = Split-Path -Parent $root
$manifest = Join-Path $root 'rokit.toml'
if (-not (Test-Path -LiteralPath $manifest -PathType Leaf)) {
  Exit-WithError "rokit.toml not found at $manifest -- run this from the RobloxForge checkout." 4
}
$pins = Read-RokitPins $manifest
if ($pins.Count -eq 0) {
  Exit-WithError "rokit.toml at $manifest has no [tools] pins." 4
}
if ($ListPins) {
  foreach ($name in $pins.Keys) { Write-Output ("{0}={1}" -f $name, $pins[$name]) }
  exit 0
}

Write-Host '== RobloxForge toolchain =='
Write-Host "checkout: $root"

$rokit = (Get-Command rokit -ErrorAction SilentlyContinue)
if (-not $rokit) {
  Write-Host '-> rokit not on PATH; installing it with cargo'
  $cargo = (Get-Command cargo -ErrorAction SilentlyContinue)
  if (-not $cargo) {
    Exit-WithError 'cargo not found on PATH. Install Rust (rustup) to get cargo, or install rokit by hand from https://github.com/rojo-rbx/rokit, then re-run.' 4
  }
  $code = Invoke-Native $cargo.Source @('install', 'rokit', '--locked')
  if ($code -ne 0) {
    Exit-WithError "cargo install rokit exited $code" 2
  }
  $rokit = (Get-Command rokit -ErrorAction SilentlyContinue)
  if (-not $rokit) {
    $cargoBin = Join-Path $HOME '.cargo\\bin'
    $env:PATH = "$cargoBin;$env:PATH"
    $rokit = (Get-Command rokit -ErrorAction SilentlyContinue)
  }
  if (-not $rokit) {
    Exit-WithError 'rokit was installed but is still not on PATH (restart your terminal).' 2
  }
}
Write-Host ("rokit   : " + (Get-NativeText $rokit.Source @('--version')))

Write-Host '-> rokit self-install (tool links in ~/.rokit/bin)'
$code = Invoke-Native $rokit.Source @('self-install')
if ($code -ne 0) { Write-Warning "self-install exited $code" }

# Global manifest: without it the rokit shims only resolve inside a project
# directory that pins the tool, which makes `rbforge check` fail (not skip)
# for fixture roots. Adding globally keeps the shims working everywhere.
$failed = 0
$globalManifest = Join-Path $HOME '.rokit\rokit.toml'
$globalPins = @{}
if (Test-Path -LiteralPath $globalManifest -PathType Leaf) { $globalPins = Read-RokitPins $globalManifest }
foreach ($name in $pins.Keys) {
  $t = $pins[$name]
  if ($globalPins[$name] -eq $t) {
    Write-Host "-> $t is already the global pin"
    continue
  }
  # `add` refuses a tool the global manifest already has (and --force leaves its old version there), so an
  # existing entry moves with `update`; `add` is for a tool that is not there yet.
  Write-Host "-> rokit update --global $t"
  $code = Invoke-Native $rokit.Source @('update', '--global', $t)
  if ($code -ne 0) {
    Write-Host "-> rokit add --global $t"
    $code = Invoke-Native $rokit.Source @('add', '--global', $t)
  }
  if ($code -ne 0) { $failed++; Write-Warning "$t exited $code" }
}

Write-Host '-> rokit install (project, pinned by rokit.toml)'
Push-Location $root
try {
  $code = Invoke-Native $rokit.Source @('install')
  if ($code -ne 0) { $failed++; Write-Warning "install exited $code" }
} finally {
  Pop-Location
}

$rokitBin = Join-Path $HOME '.rokit\\bin'
if ($env:PATH -notlike "*$rokitBin*") { $env:PATH = "$rokitBin;$env:PATH" }

Write-Host ''
Write-Host '== versions (outside any checkout) =='
Set-Location ([System.IO.Path]::GetTempPath())
foreach ($name in $pins.Keys) {
  $cmd = (Get-Command $name -ErrorAction SilentlyContinue)
  if ($cmd) { Write-Host ("  {0,-20} {1}" -f $name, (Get-NativeText $cmd.Source @('--version'))) }
  else { Write-Host ("  {0,-20} NOT FOUND" -f $name); $failed++ }
}

Write-Host ''
if ($failed) {
  Write-Warning "$failed tool(s) did not resolve. New terminals need ~/.rokit/bin on PATH -- rokit self-install usually adds it."
  exit 2
}
Write-Host 'Toolchain ready. `rbforge check` will now run the static rung for real.'
exit 0
