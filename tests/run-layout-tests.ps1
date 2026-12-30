# Run the tab-layout save/restore tests, then check the LIVE terminal against
# what it saved.
#
#   powershell.exe -NoProfile -File ~/.claude/tests/run-layout-tests.ps1
# Exit 0 = all pass, 1 = a test or the live check failed, 2 = the test file
# failed to load.
#
# Part 1 (unit): layout.test.lua runs on the WezTerm-bundled Lua, like
# run-pathlink-tests.ps1. Its fixtures include the owner's real Nexus and Life tabs.
# Part 2 (live): compares the panes WezTerm has open now (`wezterm cli list`)
# with session.json and repos.json, which the terminal rewrites every 30 s.
# Skipped outside WezTerm.
$ErrorActionPreference = 'Stop'

$wt     = 'C:\Program Files\WezTerm\wezterm.exe'
$claude = Join-Path $env:USERPROFILE '.claude'
$test   = Join-Path $claude 'tests\layout.test.lua'
$out    = Join-Path $claude 'tests\.last-results-layout.txt'

if (Test-Path $out) { Remove-Item $out -Force }
& $wt --config-file $test show-keys *> $null

if (-not (Test-Path $out)) {
  Write-Error 'No results written - the test file failed to load (Lua syntax/runtime error).'
  exit 2
}
Get-Content $out
$failed = [bool](Select-String -Path $out -Pattern '^FAIL' -Quiet)

# --- Part 2: live (terminal-layout-restore/AC-5) ------------------------------------------------------------
if (-not $env:WEZTERM_PANE) { 'LIVE | skipped (not inside WezTerm)'; if ($failed) { exit 1 } else { exit 0 } }

function Get-Leaves($node) {
  if ($null -ne $node.dir) { Get-Leaves $node.a; Get-Leaves $node.b } else { ,$node }
}

$panes   = & $wt cli list --format json | ConvertFrom-Json
$session = Get-Content (Join-Path $claude 'session.json') -Raw | ConvertFrom-Json
$repos   = Get-Content (Join-Path $claude 'repos.json')   -Raw | ConvertFrom-Json
$local   = Join-Path $claude 'terminal.local.lua'
$root    = if ((Test-Path $local) -and ((Get-Content $local -Raw) -match "repo_root\s*=\s*'([^']+)'")) { $Matches[1] } else { "$env:USERPROFILE/repo" }

$age = [DateTimeOffset]::UtcNow.ToUnixTimeSeconds() - [int64]$session.savedAt
if ($age -gt 90) { "LIVE FAIL | session.json is $age s old; the 30 s autosave is not running"; $failed = $true }

foreach ($tab in ($panes | Group-Object tab_id)) {
  $title = $tab.Group[0].tab_title
  # terminal-root-tab/AC-2: '.' is ROOT_TAB (a second tab on the repo root); "$root/." would miss Claude's project slug.
  $dir   = if ($title -eq 'Nexus' -or $title -eq '.') { $root } else { "$root/$title" }
  if (-not $title -or -not (Test-Path -LiteralPath $dir -PathType Container)) { "LIVE | '$title' is not a repo tab; not restored by design"; continue }

  if ($session.tabs -notcontains $title) { "LIVE FAIL | tab '$title' is open but missing from session.json"; $failed = $true; continue }
  $tree = $repos.workspaces.$title.tree
  if ($null -eq $tree) { "LIVE FAIL | tab '$title' has no saved layout in repos.json"; $failed = $true; continue }
  $leaves = @(Get-Leaves $tree)
  if ($leaves.Count -ne $tab.Count) { "LIVE FAIL | tab '$title': $($tab.Count) panes open, $($leaves.Count) saved"; $failed = $true; continue }

  # Each pane with a recorded Claude session must be saved as that exact session.
  $slug = $dir -replace '[:/\\ ]', '-'
  $bad  = $false
  foreach ($p in $tab.Group) {
    $bind = Join-Path $claude "workspaces\pane-sessions\pane-$($p.pane_id).json"
    if (-not (Test-Path $bind)) { continue }
    $sid = (Get-Content $bind -Raw | ConvertFrom-Json).session
    if (-not (Test-Path (Join-Path $claude "projects\$slug\$sid.jsonl"))) { continue }
    if (-not ($leaves | Where-Object { $_.cmd -like "claude --resume $sid *" })) {
      "LIVE FAIL | tab '$title' pane $($p.pane_id): session $sid is not in the saved layout"; $bad = $true
    }
  }
  # A Claude pane with no recorded session is saved as `claude --continue`: it would reopen the
  # folder's most recent conversation, which may be another pane's (code review 2026-12-30).
  $guess = @($leaves | Where-Object { $_.cmd -like 'claude --continue*' }).Count
  if ($guess -gt 0) {
    "LIVE FAIL | tab '$title': $guess Claude pane(s) saved without a session id; restart Claude in that pane to record it"; $bad = $true
  }
  if ($bad) { $failed = $true } else { "LIVE PASS | tab '$title': $($tab.Count) pane(s) saved, each Claude pane with its own session" }
}

if ($failed) { exit 1 } else { exit 0 }
