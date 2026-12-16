-- Pure tab-layout logic for terminal.lua: turn a tab's pane rectangles into a
-- split tree that can be saved, and replay that tree into a new tab.
-- Unit-tested in tests/layout.test.lua (same split as attention.lua / pathlink.lua).
--
-- A tree is either a pane      { cmd = <command to relaunch, or nil for a shell> }
-- or a split                   { dir = 'Right'|'Bottom', size = <fraction>, a = tree, b = tree }
-- where `b` is the new pane of the split and `size` is its share of the axis:
-- exactly the arguments pane:split{} takes. pane:split names directions
-- Left/Right/Top/Bottom; 'Down' belongs to the act.SplitPane key action and
-- makes pane:split throw.
local M = {}

local AXES = {
  { pos = 'left', len = 'width',  dir = 'Right'  },
  { pos = 'top',  len = 'height', dir = 'Bottom' },
}

-- pane:split reads a size of 1 or more as a cell count and 0 as "half", so a
-- sliver pane must stay a fraction strictly between them.
local MIN_FRAC, MAX_FRAC = 0.05, 0.95

-- rects: { { left, top, width, height, cmd }, ... } in cells, one per pane.
-- WezTerm only ever makes panes by splitting one in two, so some straight cut
-- always separates the panes into two groups; recurse on each side.
function M.tree(rects)
  if #rects > 1 then
    for _, ax in ipairs(AXES) do
      local lo, hi, cuts = math.huge, -math.huge, {}
      for _, r in ipairs(rects) do
        lo = math.min(lo, r[ax.pos])
        hi = math.max(hi, r[ax.pos] + r[ax.len])
      end
      for _, r in ipairs(rects) do
        if r[ax.pos] > lo then cuts[#cuts + 1] = r[ax.pos] end
      end
      table.sort(cuts)
      for _, x in ipairs(cuts) do
        local a, b, clean = {}, {}, true
        for _, r in ipairs(rects) do
          if r[ax.pos] >= x then b[#b + 1] = r
          elseif r[ax.pos] + r[ax.len] <= x then a[#a + 1] = r
          else clean = false; break end
        end
        if clean then
          return {
            dir  = ax.dir,
            size = math.max(MIN_FRAC, math.min(MAX_FRAC,
                     math.floor((hi - x) / (hi - lo) * 100 + 0.5) / 100)),
            a    = M.tree(a),
            b    = M.tree(b),
          }
        end
      end
    end
  end
  -- One pane, none, or rectangles no cut separates (a zoomed pane overlaps the rest).
  return { cmd = rects[1] and rects[1].cmd }
end

-- The pane a (sub)tree starts from: the one that exists before any of its splits.
function M.first_leaf(node)
  while node.dir do node = node.a end
  return node
end

-- Replay `node` into `pane`. spawn_of(subtree) returns the pane:split fields that
-- launch the subtree's first pane (args, cwd); direction and size are added here.
function M.build(pane, node, spawn_of)
  if not node.dir then return end
  local opts = spawn_of(node.b)
  opts.direction, opts.size = node.dir, node.size
  local new = pane:split(opts)
  M.build(pane, node.a, spawn_of)
  M.build(new,  node.b, spawn_of)
end

-- The tree for a saved repos.json recipe. Recipes written before the tree existed
-- hold one optional split (left/right/split/split_direction/split_size); a tab
-- with no recipe gets the default work + service split.
function M.from_recipe(ws, default_frac)
  ws = ws or {}
  if ws.tree then return ws.tree end
  if ws.split == false then return { cmd = ws.left } end
  return {
    -- Old recipes stored the key-action name 'Down', which pane:split rejects.
    dir  = ws.split_direction == 'Down' and 'Bottom' or ws.split_direction or 'Right',
    size = ws.split_size or default_frac,
    a    = { cmd = ws.left },
    b    = { cmd = ws.right },
  }
end

-- Every pane of a (sub)tree, left to right / top to bottom.
function M.leaves(node, out)
  out = out or {}
  if node.dir then M.leaves(node.a, out); M.leaves(node.b, out) else out[#out + 1] = node end
  return out
end

-- The commands of one tab's panes (`cmds[1..n]`, nil = a shell), with every Claude
-- command that would open a conversation another pane already holds turned into a
-- shell. All panes of a tab start in one directory, and `claude --continue` opens
-- that directory's newest conversation, which may be the one a `--resume` pane
-- names. So a session id launches once, and `--continue` launches once and only in
-- a tab with no `--resume` pane. Other programs are left alone.
function M.unique(cmds, n)
  local out, seen, resumed = {}, {}, false
  local function claude(c) return c and c:match('^claude ') end
  local function key(c) return c:match('%-%-resume ') and c or '--continue' end
  for i = 1, n do
    if claude(cmds[i]) and key(cmds[i]) ~= '--continue' then resumed = true end
  end
  for i = 1, n do
    local c = cmds[i]
    if claude(c) then
      local k = key(c)
      if seen[k] or (k == '--continue' and resumed) then c = nil end
      seen[k] = true
    end
    out[i] = c
  end
  return out
end

function M.same(x, y)
  if type(x) ~= 'table' or type(y) ~= 'table' then return x == y end
  for k, v in pairs(x) do if not M.same(v, y[k]) then return false end end
  for k in pairs(y) do if x[k] == nil then return false end end
  return true
end

return M
