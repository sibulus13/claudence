-- pathlink.lua — PURE decision logic for resolving a clicked terminal
-- hyperlink that has no drive-letter prefix (a "bare relative" file
-- reference: the common shape when a citation forgets D:/..., or when raw
-- tool output — a stack trace, a test-runner line, `git diff` — cites a path
-- relative to some working directory). No wezterm/io/os dependencies, so it
-- is unit-tested in isolation (see tests/pathlink.test.lua) the same way
-- attention.lua is. terminal.lua does the actual I/O (pane cwd lookup,
-- file-exists checks, the bounded fuzzy PowerShell search) and calls into
-- this module for the pure parts of the decision.

local M = {}

-- Splits a clicked reference into its path portion and a trailing ":line" or
-- ":line:col" suffix, if present. "foo/bar.md:12:3" -> "foo/bar.md", ":12:3".
-- "foo/bar.md" (no suffix) -> "foo/bar.md", "".
function M.split_suffix(ref)
  if not ref or ref == '' then return '', '' end
  local path_part, suffix = ref:match('^(.-)(:%d+:?%d*)$')
  if path_part and path_part ~= '' then return path_part, suffix end
  return ref, ''
end

-- Classifies a hyperlink-rule match so open-uri knows which branch to take:
--   "absolute" -- already has a drive letter ("D:/..." or "D:\...", with or
--                 without a leading "/" from a file:// URL)
--   "relative" -- looks like a bare file reference with no drive letter
--                 (a path ending in ".ext", optional trailing :line:col)
--   "other"    -- a URL scheme (http://, mailto:, etc.) or anything else --
--                 hand it back to WezTerm's own default handling
function M.classify(uri)
  if not uri or uri == '' then return 'other' end
  if uri:match('^file:') or uri:match('^/?%a:[/\\]') then return 'absolute' end
  if uri:match('^%a[%w+.-]*://') or uri:match('^mailto:') then return 'other' end
  local path_part = M.split_suffix(uri)
  if path_part:match('%.%a[%w]*$') then return 'relative' end
  return 'other'
end

-- Ordered list of absolute directories to try a direct join against, walking
-- from `cwd` up to (and including) `repo_root`, bounded so it can never walk
-- past the repo root or loop forever on a malformed cwd. Comparison against
-- repo_root is case-insensitive (Windows drive letters/paths). Pure string
-- logic -- callers do the actual io.open existence check against each entry.
function M.ancestor_dirs(cwd, repo_root)
  local out = {}
  if not cwd or cwd == '' then return out end
  cwd = cwd:gsub('\\', '/'):gsub('/+$', '')
  repo_root = (repo_root or ''):gsub('\\', '/'):gsub('/+$', '')
  local seen = {}
  local dir = cwd
  for _ = 1, 12 do
    if seen[dir:lower()] then break end
    seen[dir:lower()] = true
    out[#out + 1] = dir
    if repo_root ~= '' and dir:lower() == repo_root:lower() then break end
    local parent = dir:match('^(.*)/[^/]+$')
    if not parent or parent == '' then break end
    if repo_root ~= '' and #parent < #repo_root then break end
    dir = parent
  end
  return out
end

-- From a list of fuzzy-search hits (absolute paths under the search root),
-- picks the most likely intended match: shortest path wins (closest to the
-- search root = fewest directory hops from where the reference was likely
-- made), ties broken alphabetically for determinism. Returns nil for an
-- empty list.
function M.pick_closest(hits)
  if not hits or #hits == 0 then return nil end
  local best = hits[1]
  for i = 2, #hits do
    local h = hits[i]
    if #h < #best or (#h == #best and h < best) then best = h end
  end
  return best
end

-- A terminal UI (Claude Code) breaks a long link over two rows with a real line
-- break, so each hyperlink rule only ever sees half of it. Given the pane's rows
-- and the clicked half, returns the possible whole links, each as
-- { joined, line, dir }: "forward" = the half ends its row and the next row's
-- first word is appended; "backward" = the half starts its row and the previous
-- row's last word is prepended. `line` is the row that was broken (the caller
-- checks it reached the wrap width before trusting a join it cannot verify).
-- A forward join is offered twice when the next word ends in punctuation.
function M.wrap_joins(lines, uri)
  local out = {}
  if not lines or not uri or uri == '' then return out end
  for i, line in ipairs(lines) do
    local row = line:gsub('%s+$', '')
    local next_word = lines[i + 1] and lines[i + 1]:match('^%s*(%S+)')
    -- The hyperlink rule may underline only part of a half (".claude" reads as a
    -- file extension, so "C:/Users/x/.claude" is all it matches of a longer cut
    -- path), so the clicked text is looked for inside the row's last or first
    -- word and the rest of that word comes along.
    local last_word = row:match('(%S+)$')
    local at = last_word and last_word:find(uri, 1, true)
    if next_word and at then
      local head = last_word:sub(at)
      local indent = #lines[i + 1]:match('^%s*')
      local alone = row:match('^%s*(.*)$') == uri  -- the half is the only thing on its row
      out[#out + 1] = { joined = head .. next_word, line = row, dir = 'forward', indent = indent, alone = alone }
      local bare = next_word:gsub('[%).,;:]+$', '')
      if bare ~= next_word and bare ~= '' then
        out[#out + 1] = { joined = head .. bare, line = row, dir = 'forward', indent = indent, alone = alone }
      end
    end
    local prev = lines[i - 1] and lines[i - 1]:gsub('%s+$', '')
    local prev_word = prev and prev:match('(%S+)$')
    local first_word = line:match('^%s*(%S+)')
    local _, to = (first_word or ''):find(uri, 1, true)
    if prev_word and to then
      out[#out + 1] = { joined = prev_word .. first_word:sub(1, to), line = prev, dir = 'backward' }
    end
  end
  return out
end

-- The local path of an absolute link. A file URL (a markdown link Claude Code
-- prints as a real hyperlink) is percent-encoded, so "%20" becomes a space;
-- a plain path is returned as it is, a "%" in it is part of the name.
function M.file_url_path(uri)
  if not uri:match('^file:') then return uri end
  local path = uri:gsub('^file://', ''):gsub('^/(%a:)', '%1')
  return (path:gsub('%%(%x%x)', function(h) return string.char(tonumber(h, 16)) end))
end

-- A path with spaces in it: the hyperlink rule underlines only a part, and the
-- wrap cuts it at a space, so wrap_joins (one word glued to one word) cannot
-- rebuild it. Returns one group per place `uri` is seen in the pane's rows; a
-- group lists the possible whole paths, longest first: forward = the clicked
-- text up to each later file ending (".ext"); backward = each earlier drive
-- letter up to the clicked text. Each is offered with the row breaks read as a
-- space and as nothing. The caller opens the first one that is a real file.
-- shortcut: looks SPAN characters each way and reads every row break in one
-- path the same way, upgrade when Claude Code emits OSC 8 links.
local SPAN = 300
function M.span_candidates(lines, uri)
  local groups = {}
  if not lines or not uri or uri == '' then return groups end
  local rows = {}
  for i, line in ipairs(lines) do rows[i] = line:match('^%s*(.-)%s*$') end
  local text = table.concat(rows, '\n')
  local from = 1
  while true do
    local s, e = text:find(uri, from, true)
    if not s then break end
    -- "ramp.mp4" inside "onramp.mp4" is another file's name, not the click
    -- a drive path right after "file:///" is that URL's own path, not a longer name
    local inside = s > 1 and text:sub(s - 1, s - 1):match('[%w_./\\-]')
      and text:sub(math.max(1, s - 8), s - 1) ~= 'file:///'
    local raw = {}
    local tail = text:sub(e + 1, e + SPAN)
    for pos in tail:gmatch('%.%w+()') do table.insert(raw, 1, uri .. tail:sub(1, pos - 1)) end
    local head = text:sub(math.max(1, s - SPAN), s - 1)
    for pos in head:gmatch('()%f[%a]%a:[/\\]') do raw[#raw + 1] = head:sub(pos) .. uri end
    local group = {}
    for _, c in ipairs(raw) do
      local spaced, glued = c:gsub('\n', ' '), c:gsub('\n', '')
      group[#group + 1] = spaced
      if glued ~= spaced then group[#group + 1] = glued end
    end
    if not inside then groups[#groups + 1] = group end
    from = e + 1
  end
  return groups
end

-- Whether a forward join of a web link may be opened. A web link cannot be
-- checked for existence, so the join is trusted only when wrapping must have cut
-- it: the half sits alone on its row, that row reached the pane's column count
-- `cols` (give or take one column), and the joined link is too wide to fit on the
-- continuation row. Claude Code moves a word that fits onto the next row whole,
-- so a link that fits was never cut; without these tests a complete link ending
-- a full row of prose got the next row's first word glued on (WezTerm's row API
-- also drops blank rows, so that next row can be a new paragraph).
-- shortcut: a cut link that shares its first row with other words is not
-- joined and opens cut, as before; a complete link that alone fills a row to
-- within one column is joined wrongly. `width` measures a string in terminal columns.
function M.web_join_trusted(c, cols, width)
  if not c or not c.alone then return false end  -- only forward joins carry `alone`
  return width(c.line) >= cols - 1 and width(c.joined) > cols - c.indent
end

-- The one value in `list`, or nil when it is empty or holds two different
-- values. A click does not say which row it came from, so a wrapped-link join
-- is opened only when every row that could explain the click names the same
-- file; two candidates means the click is ambiguous and nothing is joined.
function M.sole(list)
  local one
  for _, v in ipairs(list or {}) do
    if one and v ~= one then return nil end
    one = v
  end
  return one
end

-- How many times `uri` appears in the pane's rows. A click does not say which
-- row it came from; when the clicked text is on screen exactly once, that one
-- place is the click, so a wrapped-link join found there is certain.
function M.occurrences(lines, uri)
  local n = 0
  if not uri or uri == '' then return n end
  for _, line in ipairs(lines or {}) do
    local from = 1
    while true do
      local _, to = line:find(uri, from, true)
      if not to then break end
      n, from = n + 1, to + 1
    end
  end
  return n
end

return M
