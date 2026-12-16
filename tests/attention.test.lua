-- Tests for the notification decision logic (~/.claude/attention.lua).
-- Run:  wezterm --config-file ~/.claude/tests/attention.test.lua show-keys
-- Results are written to scratchpad/attention-test-out.txt (read that, not stdout).
local wezterm = require 'wezterm'
local A = dofile(wezterm.home_dir .. '/.claude/attention.lua')

local OUT = wezterm.home_dir .. '/.claude/tests/.last-results.txt'

local log, pass, fail = {}, 0, 0
local function check(name, cond, detail)
  if cond then pass = pass + 1; log[#log + 1] = 'PASS | ' .. name
  else fail = fail + 1; log[#log + 1] = 'FAIL | ' .. name .. '  -- ' .. tostring(detail or '') end
end
local function has(list, v)
  for _, x in ipairs(list) do if x == v then return true end end
  return false
end
local function count(t) local n = 0; for _ in pairs(t) do n = n + 1 end; return n end

local NOW = 1000000
local function ctx(over)
  local c = {
    pane_to_tab = {}, active_tab_id = -1,
    now = NOW, max_age = 43200, repo_dir_norm = 'd:/repo',
  }
  for k, v in pairs(over or {}) do c[k] = v end
  return c
end

-- 1. live pane, non-active tab -> flagged + one chip, nothing removed
do
  local r = A.decide({ { path = 'p1', cwd = 'd:/repo/web/cashcow', repo = 'cashcow', pane = 32, ts = NOW } },
    ctx({ pane_to_tab = { [32] = 5 } }))
  check('live non-active -> flagged', r.flagged_tabs[5] == 'cashcow', 'flagged_tabs=' .. tostring(r.flagged_tabs[5]))
  check('live non-active -> 1 chip', #r.chips == 1 and r.chips[1].label == 'cashcow' and r.chips[1].count == 1)
  check('live non-active -> no removal', #r.remove == 0)
end

-- 2. pane not live (orphan) -> removed, no chip/flag
do
  local r = A.decide({ { path = 'p2', cwd = 'd:/repo/x', repo = 'x', pane = 99, ts = NOW } },
    ctx({ pane_to_tab = {} }))
  check('orphan -> removed', has(r.remove, 'p2'))
  check('orphan -> no flag', count(r.flagged_tabs) == 0)
  check('orphan -> no chip', #r.chips == 0)
end

-- 3. legacy flag (no pane field) is treated as orphan; is_legacy_name helper
do
  local r = A.decide({ { path = 'leg', cwd = 'd:/repo/life', repo = 'life', pane = nil, ts = NOW } }, ctx())
  check('legacy(no pane) -> removed', has(r.remove, 'leg'))
  check('is_legacy_name old', A.is_legacy_name('d-repo-life__abc.json') == true)
  check('is_legacy_name pane', A.is_legacy_name('pane-2.json') == false)
end

-- terminal-pane-attention/AC-1
-- 4. flagged pane sits in the active tab but is NOT the focused pane -> stays
-- flagged (tab dot + pane tint), no chip, not removed. Being on the tab is not
-- attending: only focusing the pane itself clears (owner 2026-12-15).
do
  local r = A.decide({ { path = 'p4', cwd = 'd:/repo/web/cashcow', repo = 'cashcow', pane = 32, ts = NOW } },
    ctx({ pane_to_tab = { [32] = 1, [33] = 1 }, active_tab_id = 1, active_pane_id = 33 }))
  check('active tab, other pane focused -> flagged', r.flagged_tabs[1] == 'cashcow')
  check('active tab, other pane focused -> pane flagged', r.flagged_panes[32] == true)
  check('active tab, other pane focused -> no chip', #r.chips == 0)
  check('active tab, other pane focused -> not removed', #r.remove == 0)
end

-- terminal-pane-attention/AC-2
-- 5. the flagged pane IS the focused pane -> removed at once (attended), no dwell
do
  local r = A.decide({ { path = 'p5', cwd = 'd:/repo/web/cashcow', repo = 'cashcow', pane = 32, ts = NOW } },
    ctx({ pane_to_tab = { [32] = 1 }, active_tab_id = 1, active_pane_id = 32 }))
  check('focused pane -> removed', has(r.remove, 'p5'))
  check('focused pane -> no tab flag', count(r.flagged_tabs) == 0)
  check('focused pane -> no pane flag', count(r.flagged_panes) == 0)
end

-- 6. stale by age -> removed even when pane is live + non-active
do
  local r = A.decide({ { path = 'p6', cwd = 'd:/repo/x', repo = 'x', pane = 7, ts = NOW - 50000 } },
    ctx({ pane_to_tab = { [7] = 9 } }))
  check('stale -> removed', has(r.remove, 'p6'))
  check('stale -> no flag', count(r.flagged_tabs) == 0)
end

-- 7. Nexus label for the repo root
do
  local r = A.decide({ { path = 'p7', cwd = 'd:/repo', repo = 'repo', pane = 0, ts = NOW } },
    ctx({ pane_to_tab = { [0] = 3 } }))
  check('nexus label chip', #r.chips == 1 and r.chips[1].label == 'Nexus')
  check('nexus label flag', r.flagged_tabs[3] == 'Nexus')
end

-- 8. same repo across two non-active tabs -> single chip, count 2
do
  local r = A.decide({
    { path = 'a', cwd = 'd:/repo/web/cashcow', repo = 'cashcow', pane = 10, ts = NOW },
    { path = 'b', cwd = 'd:/repo/web/cashcow', repo = 'cashcow', pane = 11, ts = NOW },
  }, ctx({ pane_to_tab = { [10] = 7, [11] = 8 } }))
  check('dedup -> 1 chip', #r.chips == 1, '#chips=' .. #r.chips)
  check('dedup -> count 2', r.chips[1] and r.chips[1].count == 2)
  check('dedup -> both tabs flagged', r.flagged_tabs[7] == 'cashcow' and r.flagged_tabs[8] == 'cashcow')
end

-- 9. distinct repos -> ordered chips
do
  local r = A.decide({
    { path = 'a', cwd = 'd:/repo/aa', repo = 'aa', pane = 10, ts = NOW },
    { path = 'b', cwd = 'd:/repo/bb', repo = 'bb', pane = 11, ts = NOW },
  }, ctx({ pane_to_tab = { [10] = 7, [11] = 8 } }))
  check('order chip1=aa', r.chips[1] and r.chips[1].label == 'aa')
  check('order chip2=bb', r.chips[2] and r.chips[2].label == 'bb')
end

-- 10. norm_path
do
  check('norm leading/trailing slash', A.norm_path('/D:/repo/Foo/') == 'd:/repo/foo', A.norm_path('/D:/repo/Foo/'))
  check('norm backslashes', A.norm_path('D:\\repo\\Bar') == 'd:/repo/bar', A.norm_path('D:\\repo\\Bar'))
  check('norm empty', A.norm_path('') == '')
  check('norm nil', A.norm_path(nil) == '')
end

-- terminal-pane-attention/AC-1
-- 11. window not focused (active_pane_id nil: you are in another app) -> the
-- flag survives even though its pane is the window's active pane
do
  local r = A.decide({ { path = 'p11', cwd = 'd:/repo/x', repo = 'x', pane = 4, ts = NOW } },
    ctx({ pane_to_tab = { [4] = 1 }, active_tab_id = 1 }))
  check('window unfocused -> not removed', #r.remove == 0)
  check('window unfocused -> flagged', r.flagged_tabs[1] == 'x' and r.flagged_panes[4] == true)
end

-- 12. no flags -> all empty
do
  local r = A.decide({}, ctx())
  check('empty -> no remove', #r.remove == 0)
  check('empty -> no flags', count(r.flagged_tabs) == 0)
  check('empty -> no chips', #r.chips == 0)
end

-- 13. tab_paint: focus and state are INDEPENDENT channels. Focus owns the bg,
-- state owns the fg — so a flag clearing never flips the bg (no flicker) and
-- focusing a tab never hides its state (the old bug: focus painted over state).
do
  local fa = A.tab_paint(true,  true,  'idle')     -- focused + flagged
  local ua = A.tab_paint(false, true,  'idle')     -- unfocused + flagged
  local fi = A.tab_paint(true,  false, 'idle')     -- focused, flag cleared
  local fr = A.tab_paint(true,  false, 'running')  -- focused, running
  check('paint focused bg', fa.bg == 'focus' and fi.bg == 'focus' and ua.bg == 'tab')
  check('NO-FLICKER: flag clear keeps bg', fa.bg == fi.bg)
  check('paint focus keeps state colour', fr.fg == 'running' and fa.fg == 'attn')
  check('paint flagged -> attn + dot + bold', ua.fg == 'attn' and ua.dot == true and ua.bold == true)
end

-- terminal-pane-attention/AC-5
-- 14. tint_plan: which panes to tint and which to clear, given what is flagged
-- now and what was tinted before. Tint only on the transition (no re-inject each
-- tick); clear every pane that was tinted and is no longer flagged.
do
  local p = A.tint_plan({ [3] = true, [5] = true }, { [5] = true, [9] = true })
  check('tint_plan tints newly flagged only', #p.tint == 1 and p.tint[1] == 3)
  check('tint_plan clears no-longer-flagged', #p.clear == 1 and p.clear[1] == 9)
  local q = A.tint_plan({}, {})
  check('tint_plan empty', #q.tint == 0 and #q.clear == 0)
end

-- 15. is_claude_pane: the title is the reliable signal. The REGRESSION case —
-- Claude running a bash/pwsh tool, so the foreground process is the shell, NOT
-- claude.exe — must still read as Claude because Claude owns the OSC title.
do
  -- idle: process IS claude.exe
  check('claude by proc', A.is_claude_pane('C:\\Users\\m\\.local\\bin\\claude.exe', '✳ Claude Code') == true)
  -- working under a tool: proc is the shell, title carries the braille spinner
  check('claude by title (bash tool)', A.is_claude_pane('C:\\Program Files\\Git\\usr\\bin\\bash.exe', '⠂ Reduce terminal name contrast') == true)
  -- working under a tool: proc is pwsh, title has the ✳ sparkle
  check('claude by title (pwsh tool)', A.is_claude_pane('...\\powershell.exe', '✳ Dedup and standardize resume') == true)
  -- "Claude Code" substring catches it regardless of glyph
  check('claude by substring', A.is_claude_pane('node.exe', 'Claude Code — building') == true)
  -- a plain shell pane is NOT Claude (no marker, no claude in proc/title)
  check('shell pane not claude', A.is_claude_pane('...\\powershell.exe', 'powershell.exe') == false)
  check('cmd pane not claude', A.is_claude_pane('C:\\Windows\\System32\\cmd.exe', 'cmd.exe') == false)
  check('cmd-with-args not claude', A.is_claude_pane('...\\powershell.exe', 'C:\\WINDOWS\\system32\\cmd.exe - .\\services') == false)
  -- nil/empty inputs are safe and negative
  check('nil/empty not claude', A.is_claude_pane(nil, nil) == false and A.is_claude_pane('', '') == false)
end

-- 16. title_has_claude_marker: sparkle + braille spinner lead glyphs only;
-- generic markers (bullets/stars) are intentionally NOT treated as Claude.
do
  check('marker sparkle', A.title_has_claude_marker('✳ x') == true)
  check('marker braille ⠂', A.title_has_claude_marker('⠂ x') == true)
  check('marker braille ⠋ (spinner frame)', A.title_has_claude_marker('⠋ x') == true)
  check('marker none (plain text)', A.title_has_claude_marker('powershell.exe') == false)
  check('marker none (bullet not claude)', A.title_has_claude_marker('• x') == false)
  check('marker empty/nil', A.title_has_claude_marker('') == false and A.title_has_claude_marker(nil) == false)
end

-- 17. claude_state + tab_paint precedence. REGRESSION (2026-09-30): Claude Code's
-- current spinner is the ◐◓◑◒ half-circle, not braille — a running Crucible tab
-- ('◑ Cruicible', proc = bash) read as NO Claude and painted grey.
do
  check('state running half-circle', A.claude_state('bash.exe', '◑ Cruicible') == 'running')
  check('state running ◐', A.claude_state('claude.exe', '◐ West term tab colors') == 'running')
  check('state running braille', A.claude_state('pwsh.exe', '⠂ x') == 'running')
  check('state idle sparkle', A.claude_state('claude.exe', '✳ Cost tracking') == 'idle')
  check('state idle by proc only', A.claude_state('claude.exe', 'whatever') == 'idle')
  check('state none shell', A.claude_state('powershell.exe', 'powershell.exe') == 'none')
  check('state none geometric ■ not spinner', A.claude_state('pwsh.exe', '■ x') == 'none')
  check('paint running', A.tab_paint(false, false, 'running').fg == 'running')
  check('paint idle', A.tab_paint(false, false, 'idle').fg == 'idle')
  check('paint none -> noclaude', A.tab_paint(false, false, nil).fg == 'noclaude')
  check('paint flag beats running', A.tab_paint(false, true, 'running').fg == 'attn')
  check('paint flagged no-claude stays attn', A.tab_paint(false, true, nil).fg == 'attn')
end

log[#log + 1] = ('---- %d passed, %d failed ----'):format(pass, fail)
local f = io.open(OUT, 'w')
if f then f:write(table.concat(log, '\n') .. '\n'); f:close() end
return {}
