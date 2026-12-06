# statusline.ps1
# One short row per session, so two or more sessions side by side are not truncated (owner 2026-12-06).
#
# Layout:  prio · FB5.2 H · 2h14m · ctx 62%
#
#   prio     session name (from /rename), only when set, cut to 14 characters
#   FB5.2 H  model tier + version, effort (L M H XH MX A)
#   2h14m    time since the session started
#   ctx 62%  how far the context has gone toward this session's auto-compact window (100% = compaction).
#            Claude Code's `used_percentage` is already measured against that window, whatever its size
#            (seen 2026-12-06: 156,831 tokens of a 1,000,000 window reported as 39%, a 400k limit).
#
# Colour: everything is dim. Only a value that needs attention is coloured:
#   ctx yellow from 70%, red from 90%; "!retro" red when a retrospective is due;
#   one amber row per blocker in the working folder's helm-status.json.

[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding            = [System.Text.Encoding]::UTF8

$E      = [char]27
$reset  = "${E}[0m"
$yellow = "${E}[33m"
$red    = "${E}[31m"
$dim    = "${E}[2m"
$sep    = " ${dim}" + [char]0x00B7 + "${reset} "

$CTX_WARN_PCT     = 70   # yellow: compact at the next logical boundary
$CTX_ALERT_PCT    = 90   # red: compaction is close
$NAME_MAX         = 14
$MAX_BLOCKER_ROWS = 3
$HELM_FRESH_HOURS = 24

$stdin_raw = [Console]::In.ReadToEnd()
$d = try { $stdin_raw | ConvertFrom-Json -ErrorAction Stop } catch { $null }

# --- Plan usage time series: the real 5h / 7-day meter, appended only when it changes ---
# ~/.claude/telemetry/rate-limits.jsonl, one line per change. Foreman/Cortex read it to
# weigh a run's cost against the actual subscription windows.
try {
    $rl = if ($d) { $d.rate_limits } else { $null }
    if ($rl -and $rl.five_hour -and $rl.seven_day) {
        $rl_key  = "$($rl.five_hour.used_percentage)|$($rl.five_hour.resets_at)|$($rl.seven_day.used_percentage)|$($rl.seven_day.resets_at)"
        $rl_last = "$HOME\.claude\telemetry\rate-limits.last"
        $prev    = if (Test-Path $rl_last) { Get-Content $rl_last -Raw } else { '' }
        if ($prev.Trim() -ne $rl_key) {
            $row = [ordered]@{ at = (Get-Date).ToUniversalTime().ToString('o'); fiveHourPct = $rl.five_hour.used_percentage; fiveHourResetsAt = $rl.five_hour.resets_at; sevenDayPct = $rl.seven_day.used_percentage; sevenDayResetsAt = $rl.seven_day.resets_at }
            [IO.File]::AppendAllText("$HOME\.claude\telemetry\rate-limits.jsonl", ($row | ConvertTo-Json -Compress) + "`n")
            Set-Content -Path $rl_last -Value $rl_key -Encoding utf8
        }
    }
} catch { }

function Get-Prop($obj, [string]$name) {
    if ($null -ne $obj -and $obj.PSObject.Properties[$name]) { return $obj.PSObject.Properties[$name].Value }
    return $null
}

$parts = @()

# --- Session name ---
$name = [string](Get-Prop $d 'session_name')
if ($name) {
    if ($name.Length -gt $NAME_MAX) { $name = $name.Substring(0, $NAME_MAX - 1) + [char]0x2026 }
    $parts += "${dim}${name}${reset}"
}

# --- Model and effort ---
# Effort on stdin is a string or {level:"high"}; fall back to settings.json.
$eff_val = Get-Prop $d 'effort'
if ($null -eq $eff_val) {
    $cfg = try { Get-Content "$HOME\.claude\settings.json" -Raw -ErrorAction Stop | ConvertFrom-Json -ErrorAction Stop } catch { $null }
    $eff_val = Get-Prop $cfg 'effortLevel'
}
$effort = if ($eff_val -is [string]) { $eff_val } else { [string](Get-Prop $eff_val 'level') }
$eff_abbr = ''
if ($effort) {
    $el = $effort.ToLower()
    $eff_abbr = switch -Exact ($el) {
        'low' { 'L' } 'medium' { 'M' } 'high' { 'H' } 'xhigh' { 'XH' } 'max' { 'MX' } 'auto' { 'A' }
        default { $el.Substring(0, [Math]::Min(2, $el.Length)).ToUpper() }
    }
}
$model_name = [string](Get-Prop (Get-Prop $d 'model') 'display_name')
if ($model_name) {
    $tier = if ($model_name -match 'Opus') { 'OP' } elseif ($model_name -match 'Sonnet') { 'SN' } elseif ($model_name -match 'Haiku') { 'HK' } elseif ($model_name -match 'Fable') { 'FB' } else { $model_name.Substring(0, [Math]::Min(2, $model_name.Length)).ToUpper() }
    $ver  = if ($model_name -match '(\d+(?:\.\d+)?)') { $Matches[1] } else { '' }
    $parts += ("${dim}${tier}${ver} ${eff_abbr}".TrimEnd() + $reset)
}

# --- Time since the session started ---
$elapsed_min = $null
$dur_ms = Get-Prop (Get-Prop $d 'cost') 'total_duration_ms'
if ($null -ne $dur_ms) {
    $elapsed_min = [int][Math]::Floor([double]$dur_ms / 60000)
} else {
    $sid = [string](Get-Prop $d 'session_id')
    $state_file = "$HOME\.claude\telemetry\state-$sid.json"
    if ($sid -and (Test-Path $state_file)) {
        try {
            $started = (Get-Content $state_file -Raw | ConvertFrom-Json -ErrorAction Stop).started_at
            if ($started) { $elapsed_min = [int][Math]::Floor(([DateTime]::Now - [DateTime]::Parse($started)).TotalMinutes) }
        } catch { }
    }
}
if ($null -ne $elapsed_min) {
    $t = if ($elapsed_min -ge 60) { '{0}h{1:00}m' -f [Math]::Floor($elapsed_min / 60), ($elapsed_min % 60) } else { "${elapsed_min}m" }
    $parts += "${dim}${t}${reset}"
}

# --- Context, as a share of the session's auto-compact window ---
$used = Get-Prop (Get-Prop $d 'context_window') 'used_percentage'
if ($used -is [ValueType]) {
    $ctx = [int][Math]::Round([double]$used)
    $col = if ($ctx -ge $CTX_ALERT_PCT) { $red } elseif ($ctx -ge $CTX_WARN_PCT) { $yellow } else { $dim }
    $parts += "${col}ctx ${ctx}%${reset}"
}

# --- Retrospective due (red, only when due) ---
$cum_file = "$HOME\.claude\telemetry\cumulative.json"
if (Test-Path $cum_file) {
    try {
        $cum = Get-Content $cum_file -Raw | ConvertFrom-Json -ErrorAction Stop
        if (([int]$cum.sessions_since_review) -ge 3 -and ([int]$cum.total_score) -ge 6) { $parts += "${red}!retro${reset}" }
    } catch { }
}

Write-Host ($parts -join $sep)

# --- Blockers (amber, one row each): from the working folder's helm-status.json ---
$cwd = [string](Get-Prop (Get-Prop $d 'workspace') 'current_dir')
if (-not $cwd) { $cwd = [string](Get-Prop $d 'cwd') }
if ($cwd) {
    $helm_file = Join-Path $cwd 'helm-status.json'
    if (Test-Path $helm_file) {
        # The file may be mid-write by an agent: a partial read skips this tick.
        $helm = try { Get-Content $helm_file -Raw | ConvertFrom-Json -ErrorAction Stop } catch { $null }
        $fresh = $true
        if ($helm -and $helm.updatedAt) {
            try { $fresh = ([DateTime]::UtcNow - [DateTimeOffset]::Parse([string]$helm.updatedAt).UtcDateTime).TotalHours -lt $HELM_FRESH_HOURS } catch { }
        }
        if ($helm -and $fresh) {
            $cols = 100
            if ($env:COLUMNS) { $tmp = 0; if ([int]::TryParse($env:COLUMNS, [ref]$tmp)) { $cols = $tmp } }
            $max = [Math]::Max(20, $cols - 4)
            $blk = @($helm.blockers | Where-Object { $_ })
            $show = [Math]::Min($blk.Count, $MAX_BLOCKER_ROWS)
            for ($i = 0; $i -lt $show; $i++) {
                $s = ([string]$blk[$i]) -replace '\s+', ' '
                if ($s.Length -gt $max) { $s = $s.Substring(0, $max - 1) + [char]0x2026 }
                Write-Host ("${yellow}" + [char]0x26A0 + " ${s}${reset}")
            }
            if ($blk.Count -gt $show) { Write-Host ("${yellow}" + [char]0x26A0 + ' +' + ($blk.Count - $show) + " more${reset}") }
        }
    }
}
