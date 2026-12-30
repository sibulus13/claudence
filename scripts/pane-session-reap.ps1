# pane-session-reap.ps1 — delete pane-to-session bindings that are both old and
# belong to a pane that is no longer open. Dot-sourced by record-pane-session.ps1.
#
# Age alone is not enough: a Claude pane left open for more than the cutoff never
# fires SessionStart again, so its binding looks old while it is still the only
# record of which conversation that pane holds (code review 2026-12-30).

# The ids of the panes WezTerm has open now, or $null when that cannot be read
# (not inside WezTerm, wezterm missing, or no answer within the time limit).
function Get-OpenPaneIds {
  param([int]$TimeoutMs = 3000)
  $wt = (Get-Command wezterm -ErrorAction SilentlyContinue).Source
  if (-not $wt) { $wt = 'C:\Program Files\WezTerm\wezterm.exe' }
  if (-not (Test-Path $wt)) { return $null }
  $out = [IO.Path]::GetTempFileName()
  try {
    $p = Start-Process -FilePath $wt -ArgumentList 'cli', 'list', '--format', 'json' `
      -RedirectStandardOutput $out -WindowStyle Hidden -PassThru
    $null = $p.Handle   # without this, ExitCode stays empty after WaitForExit(timeout) on PowerShell 5.1
    if (-not $p.WaitForExit($TimeoutMs)) { $p.Kill(); return $null }
    if ($p.ExitCode -ne 0) { return $null }
    return @((Get-Content $out -Raw | ConvertFrom-Json) | ForEach-Object { [int]$_.pane_id })
  } catch {
    return $null
  } finally {
    Remove-Item $out -Force -ErrorAction SilentlyContinue
  }
}

# Remove pane-<id>.json files older than $Cutoff whose pane is not in $OpenPanes.
# $OpenPanes = $null means "unknown": delete nothing.
function Remove-StalePaneSessions {
  param([string]$Dir, [int[]]$OpenPanes, [datetime]$Cutoff)
  if ($null -eq $OpenPanes) { return }
  Get-ChildItem $Dir -Filter 'pane-*.json' -ErrorAction SilentlyContinue |
    Where-Object {
      $_.LastWriteTime -lt $Cutoff -and
      $_.BaseName -match '^pane-(\d+)$' -and
      $OpenPanes -notcontains [int]$Matches[1]
    } | Remove-Item -Force -ErrorAction SilentlyContinue
}
