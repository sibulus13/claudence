-- Tests for the tab-layout save/restore logic (~/.claude/layout.lua).
-- Run:  powershell.exe -NoProfile -File ~/.claude/tests/run-layout-tests.ps1
-- Results are written to ~/.claude/tests/.last-results-layout.txt.
local wezterm = require 'wezterm'
local L = dofile(wezterm.home_dir .. '/.claude/layout.lua')

local OUT = wezterm.home_dir .. '/.claude/tests/.last-results-layout.txt'

local log, pass, fail = {}, 0, 0
local function check(name, cond, detail)
  if cond then pass = pass + 1; log[#log + 1] = 'PASS | ' .. name
  else fail = fail + 1; log[#log + 1] = 'FAIL | ' .. name .. '  -- ' .. tostring(detail or '') end
end

-- A stand-in for a WezTerm pane: split() carves the new pane out of this one the
-- way WezTerm does (the new pane takes `size` of the axis, one cell is the divider).
local function fake_tab(width, height, cmd)
  local panes = {}
  local function new_pane(left, top, w, h, c)
    local p = { left = left, top = top, width = w, height = h, cmd = c }
    function p:split(o)
      -- The real pane:split throws on anything but Left/Right/Top/Bottom.
      assert(o.direction == 'Right' or o.direction == 'Bottom', 'bad direction ' .. tostring(o.direction))
      assert(o.size > 0 and o.size < 1, 'size is not a fraction: ' .. tostring(o.size))
      local horiz = o.direction == 'Right'
      local total = (horiz and self.width or self.height) - 1
      local take  = math.floor(total * o.size + 0.5)
      local n
      if horiz then
        self.width = total - take
        n = new_pane(self.left + self.width + 1, self.top, take, self.height, o.args)
      else
        self.height = total - take
        n = new_pane(self.left, self.top + self.height + 1, self.width, take, o.args)
      end
      return n
    end
    panes[#panes + 1] = p
    return p
  end
  return new_pane(0, 0, width, height, cmd), panes
end

-- Save `rects`, restore them into a fake tab through the SAME L.build the
-- terminal uses, and return the restored panes sorted like the input.
local function round_trip(rects, width, height)
  local tree = L.tree(rects)
  -- The saved recipe goes through repos.json, so test what comes back from JSON.
  tree = wezterm.json_parse(wezterm.json_encode(tree))
  local first, panes = fake_tab(width, height, L.first_leaf(tree).cmd)
  L.build(first, tree, function(node) return { args = L.first_leaf(node).cmd } end)
  table.sort(panes, function(a, b)
    if a.left ~= b.left then return a.left < b.left end
    return a.top < b.top
  end)
  return panes, tree
end

local function matches(panes, rects)
  if #panes ~= #rects then return false, 'pane count ' .. #panes .. ' ~= ' .. #rects end
  for i, r in ipairs(rects) do
    local p = panes[i]
    if p.cmd ~= r.cmd then return false, 'pane ' .. i .. ' cmd ' .. tostring(p.cmd) end
    for _, k in ipairs({ 'left', 'top', 'width', 'height' }) do
      if math.abs(p[k] - r[k]) > 1 then
        return false, 'pane ' .. i .. ' ' .. k .. ' ' .. p[k] .. ' ~= ' .. r[k]
      end
    end
  end
  return true
end

-- ── The owner's live setup, captured 2026-12-08 from `wezterm cli list` ───────
-- Nexus: three Claude sessions side by side (eng | business | creative).
-- Life:  one Claude session filling the tab.
local NEXUS = {
  { left = 0,   top = 0, width = 72, height = 49, cmd = 'claude --resume eng-id --permission-mode auto' },
  { left = 73,  top = 0, width = 78, height = 49, cmd = 'claude --resume business-id --permission-mode auto' },
  { left = 152, top = 0, width = 60, height = 49, cmd = 'claude --resume creative-id --permission-mode auto' },
}
local LIFE = {
  { left = 0, top = 0, width = 212, height = 49, cmd = 'claude --resume life-id --permission-mode auto' },
}

do
  local panes = round_trip(NEXUS, 212, 49)
  local ok, why = matches(panes, NEXUS)
  -- terminal-layout-restore/AC-1
  check('live Nexus: 3 columns come back with each session in its own column', ok, why)
end

do
  local panes, tree = round_trip(LIFE, 212, 49)
  local ok, why = matches(panes, LIFE)
  -- terminal-layout-restore/AC-2
  check('live Life: a single Claude pane comes back unsplit', ok and tree.dir == nil, why)
end

-- ── Other shapes (terminal-layout-restore/AC-3) ─────────────────────────────────────────────────────────────
do
  local rects = {
    { left = 0,   top = 0,  width = 126, height = 49, cmd = 'claude --continue' },
    { left = 127, top = 0,  width = 85,  height = 24, cmd = "& 'pnpm' 'dev'" },
    { left = 127, top = 25, width = 85,  height = 24 },
  }
  local panes = round_trip(rects, 212, 49)
  local ok, why = matches(panes, rects)
  check('work pane + stacked service and shell panes', ok, why)
end

do
  local rects = {
    { left = 0,   top = 0,  width = 105, height = 24, cmd = 'a' },
    { left = 0,   top = 25, width = 105, height = 24, cmd = 'b' },
    { left = 106, top = 0,  width = 106, height = 24, cmd = 'c' },
    { left = 106, top = 25, width = 106, height = 24, cmd = 'd' },
  }
  local panes = round_trip(rects, 212, 49)
  local ok, why = matches(panes, rects)
  check('2x2 grid', ok, why)
end

do
  -- Overlapping rectangles (no clean cut): keep one pane, never loop or error.
  local tree = L.tree({
    { left = 0, top = 0, width = 100, height = 49, cmd = 'a' },
    { left = 50, top = 0, width = 100, height = 49, cmd = 'b' },
  })
  check('no clean cut -> a single pane with the first command', tree.dir == nil and tree.cmd == 'a')
  check('no panes -> an empty single pane', L.tree({}).dir == nil and L.tree({}).cmd == nil)
end

-- ── Recipes written before the tree existed (terminal-layout-restore/AC-4) ──────────────────────────────────
do
  local t = L.from_recipe(nil, 0.4)
  check('no recipe -> the default work + service split',
    t.dir == 'Right' and t.size == 0.4 and t.a.cmd == nil and t.b.cmd == nil)
  t = L.from_recipe({ split = false, left = 'claude --continue' }, 0.4)
  check('legacy single pane', t.dir == nil and t.cmd == 'claude --continue')
  t = L.from_recipe({ split = true, split_direction = 'Down', split_size = 0.3, left = 'x', right = 'y' }, 0.4)
  check('legacy split keeps direction, size and both commands',
    t.dir == 'Bottom' and t.size == 0.3 and t.a.cmd == 'x' and t.b.cmd == 'y')
  local sliver = L.tree({
    { left = 0, top = 0, width = 211, height = 49 }, { left = 211, top = 0, width = 1, height = 49 },
  })
  check('a sliver pane keeps a fractional size', sliver.size > 0 and sliver.size < 1, sliver.size)
  local saved = L.tree(NEXUS)
  check('a saved tree wins over legacy fields', L.from_recipe({ tree = saved, split = false }, 0.4) == saved)
end

-- ── Change detection (keeps the 30 s autosave from rewriting repos.json) ─────
do
  local a = L.tree(NEXUS)
  local b = wezterm.json_parse(wezterm.json_encode(L.tree(NEXUS)))
  check('same: a tree equals its JSON round trip', L.same(a, b))
  local moved = { NEXUS[1], NEXUS[2], { left = 152, top = 0, width = 60, height = 49, cmd = 'other' } }
  check('same: a changed command is a change', not L.same(a, L.tree(moved)))
  check('same: nil never equals a tree', not L.same(nil, a))
end

-- ── One pane per conversation in a tab ───────────────────────────────────────
-- terminal-one-session-per-pane/AC-1; the cases above are its MNC-1
-- (terminal-one-session-per-pane/MNC-1: layout save and restore unchanged).
do
  local cont = 'claude --continue --permission-mode auto'
  local eng  = 'claude --resume eng-id --permission-mode auto'
  local biz  = 'claude --resume business-id --permission-mode auto'
  local dev  = "& 'pnpm' 'dev'"
  local function is(got, want, n)
    for i = 1, n do if got[i] ~= want[i] then return false end end
    return true
  end
  -- The recipe of the 2026-12-15 restart: --continue may be the resumed session.
  check('unique: beside a resumed session, every --continue opens a shell',
    is(L.unique({ eng, cont, cont }, 3), { eng, nil, nil }, 3))
  check('unique: --continue before a resumed session opens a shell too',
    is(L.unique({ cont, eng }, 2), { nil, eng }, 2))
  check('unique: with no resumed session, only the first --continue launches',
    is(L.unique({ cont, nil, cont }, 3), { cont, nil, nil }, 3))
  check('unique: a repeated session id opens a shell',
    is(L.unique({ eng, biz, eng }, 3), { eng, biz, nil }, 3))
  check('unique: distinct session ids all launch',
    is(L.unique({ eng, biz }, 2), { eng, biz }, 2))
  -- terminal-one-session-per-pane/MNC-2
  check('unique: other programs may repeat',
    is(L.unique({ dev, dev, cont }, 3), { dev, dev, cont }, 3))
  -- The order L.build spawns panes in: the tree's first pane, then each split's new pane.
  local order = L.leaves(L.tree(NEXUS))
  check('leaves: every pane once', #order == 3 and order[1].cmd == NEXUS[1].cmd
    and order[2].cmd == NEXUS[2].cmd and order[3].cmd == NEXUS[3].cmd)
end

log[#log + 1] = ('---- %d passed, %d failed ----'):format(pass, fail)
local f = io.open(OUT, 'w')
if f then f:write(table.concat(log, '\n') .. '\n'); f:close() end
return {}
