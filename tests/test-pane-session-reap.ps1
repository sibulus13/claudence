# Tests for scripts/pane-session-reap.ps1 (terminal-layout-restore, code review 2026-12-30, finding 1).
#   powershell.exe -NoProfile -File ~/.claude/tests/test-pane-session-reap.ps1
# Exit 0 = all pass, 1 = a test failed.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '..\scripts\pane-session-reap.ps1')

$failed = $false
function Check($name, $cond) {
  if ($cond) { "PASS | $name" } else { "FAIL | $name"; $script:failed = $true }
}

$dir = Join-Path ([IO.Path]::GetTempPath()) ("pane-reap-" + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $dir | Out-Null
try {
  $old = (Get-Date).AddDays(-30)
  foreach ($id in 1, 2, 3) {
    $f = Join-Path $dir "pane-$id.json"
    Set-Content -Path $f -Value '{}'
    if ($id -ne 3) { (Get-Item $f).LastWriteTime = $old }   # panes 1 and 2 are old, pane 3 is fresh
  }
  $cutoff = (Get-Date).AddDays(-7)

  # The list of open panes is unknown (wezterm did not answer): nothing may be deleted.
  Remove-StalePaneSessions -Dir $dir -OpenPanes $null -Cutoff $cutoff
  Check 'unknown open panes: nothing is deleted' ((Get-ChildItem $dir).Count -eq 3)

  # Pane 1 is old but still open; pane 2 is old and closed.
  Remove-StalePaneSessions -Dir $dir -OpenPanes @(1, 3) -Cutoff $cutoff
  Check 'an old binding of an open pane is kept'    (Test-Path (Join-Path $dir 'pane-1.json'))
  Check 'an old binding of a closed pane is removed' (-not (Test-Path (Join-Path $dir 'pane-2.json')))
  Check 'a fresh binding is kept'                    (Test-Path (Join-Path $dir 'pane-3.json'))
} finally {
  Remove-Item -Recurse -Force $dir
}
if ($failed) { exit 1 } else { exit 0 }
