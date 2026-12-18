-- Tests for the relative-hyperlink resolution logic (~/.claude/pathlink.lua).
-- Run:  wezterm --config-file ~/.claude/tests/pathlink.test.lua show-keys
-- Results are written to ~/.claude/tests/.last-results-pathlink.txt.
local wezterm = require 'wezterm'
local PL = dofile(wezterm.home_dir .. '/.claude/pathlink.lua')

local OUT = wezterm.home_dir .. '/.claude/tests/.last-results-pathlink.txt'

local log, pass, fail = {}, 0, 0
local function check(name, cond, detail)
  if cond then pass = pass + 1; log[#log + 1] = 'PASS | ' .. name
  else fail = fail + 1; log[#log + 1] = 'FAIL | ' .. name .. '  -- ' .. tostring(detail or '') end
end

-- split_suffix
do
  local p, s = PL.split_suffix('foo/bar.md:12:3')
  check('split_suffix line+col', p == 'foo/bar.md' and s == ':12:3', p .. '|' .. s)
  p, s = PL.split_suffix('foo/bar.md:12')
  check('split_suffix line only', p == 'foo/bar.md' and s == ':12', p .. '|' .. s)
  p, s = PL.split_suffix('foo/bar.md')
  check('split_suffix no suffix', p == 'foo/bar.md' and s == '', p .. '|' .. s)
  p, s = PL.split_suffix('')
  check('split_suffix empty', p == '' and s == '')
  p, s = PL.split_suffix(nil)
  check('split_suffix nil', p == '' and s == '')
end

-- classify
do
  check('classify absolute fwd-slash', PL.classify('D:/repo/foo.md') == 'absolute')
  check('classify absolute backslash', PL.classify('D:\\repo\\foo.md') == 'absolute')
  check('classify absolute file url leading slash', PL.classify('/D:/repo/foo.md') == 'absolute')
  check('classify file scheme', PL.classify('file:///D:/repo/foo.md') == 'absolute')
  check('classify relative bare filename', PL.classify('VERIFY.md') == 'relative')
  check('classify relative with line', PL.classify('MASTER-COMPARISON.md:129') == 'relative')
  check('classify relative nested', PL.classify('Life/Housing/NOMAD/VERIFY.md:20') == 'relative')
  check('classify relative backslash-nested', PL.classify('src\\foo.ts:12') == 'relative')
  check('classify http url -> other', PL.classify('http://example.com/foo.md') == 'other')
  check('classify https url -> other', PL.classify('https://example.com') == 'other')
  check('classify mailto -> other', PL.classify('mailto:a@b.com') == 'other')
  check('classify plain prose word -> other', PL.classify('hello') == 'other')
  check('classify empty -> other', PL.classify('') == 'other')
  check('classify nil -> other', PL.classify(nil) == 'other')
end

-- ancestor_dirs
do
  local dirs = PL.ancestor_dirs('D:/repo/Life/Housing/NOMAD', 'D:/repo')
  check('ancestor_dirs starts at cwd', dirs[1] == 'D:/repo/Life/Housing/NOMAD', dirs[1])
  check('ancestor_dirs ends at repo root', dirs[#dirs] == 'D:/repo', dirs[#dirs])
  check('ancestor_dirs walks every level', #dirs == 4, tostring(#dirs))  -- NOMAD, Housing, Life, repo

  local dirs2 = PL.ancestor_dirs('D:/repo', 'D:/repo')
  check('ancestor_dirs cwd==root -> single entry', #dirs2 == 1 and dirs2[1] == 'D:/repo', tostring(#dirs2))

  local dirs3 = PL.ancestor_dirs('', 'D:/repo')
  check('ancestor_dirs empty cwd -> empty', #dirs3 == 0)

  -- cwd outside repo_root: must not walk forever or blow past a sane bound
  local dirs4 = PL.ancestor_dirs('E:/elsewhere/deep/path', 'D:/repo')
  check('ancestor_dirs outside root terminates', #dirs4 > 0 and #dirs4 <= 12, tostring(#dirs4))

  -- trailing slashes / backslashes normalized
  local dirs5 = PL.ancestor_dirs('D:\\repo\\Life\\', 'D:/repo/')
  check('ancestor_dirs normalizes slashes', dirs5[1] == 'D:/repo/Life' and dirs5[#dirs5] == 'D:/repo',
    dirs5[1] .. ' .. ' .. dirs5[#dirs5])
end

-- pick_closest
do
  check('pick_closest empty -> nil', PL.pick_closest({}) == nil)
  check('pick_closest nil -> nil', PL.pick_closest(nil) == nil)
  check('pick_closest single', PL.pick_closest({ 'D:/repo/a/foo.md' }) == 'D:/repo/a/foo.md')
  local best = PL.pick_closest({ 'D:/repo/deep/nested/dir/foo.md', 'D:/repo/foo.md' })
  check('pick_closest shortest wins', best == 'D:/repo/foo.md', best)
  local tie = PL.pick_closest({ 'D:/repo/b/x.md', 'D:/repo/a/x.md' })
  check('pick_closest tie -> alphabetical', tie == 'D:/repo/a/x.md', tie)
end

-- wrap_joins: a link the terminal UI broke over two rows
-- (wrapped-links/AC-1 backward join, wrapped-links/AC-2 forward join, wrapped-links/AC-3 no candidate)
do
  local lines = {
    '  see D:/repo/area/app/docs/work/some-long-',
    '  folder/the-doc.md (pushed)',
    '  https://example.com/p/0123456789abcdef',
    '  fedcba9876543210.',
    'unrelated row',
  }
  local back = PL.wrap_joins(lines, 'folder/the-doc.md')
  check('wrap_joins backward joins previous row tail',
    back[1] and back[1].joined == 'D:/repo/area/app/docs/work/some-long-folder/the-doc.md',
    back[1] and back[1].joined)
  local fwd = PL.wrap_joins(lines, 'https://example.com/p/0123456789abcdef')
  check('wrap_joins forward joins next row head', fwd[1] and fwd[1].joined ==
    'https://example.com/p/0123456789abcdeffedcba9876543210.', fwd[1] and fwd[1].joined)
  check('wrap_joins forward also offers punctuation-stripped join', fwd[2] and fwd[2].joined ==
    'https://example.com/p/0123456789abcdeffedcba9876543210', fwd[2] and fwd[2].joined)
  check('wrap_joins forward keeps the broken row for the width test',
    fwd[1] and fwd[1].line == '  https://example.com/p/0123456789abcdef' and fwd[1].dir == 'forward')
  check('wrap_joins no match -> empty', #PL.wrap_joins(lines, 'nothing.md') == 0)
  check('wrap_joins mid-row fragment -> empty', #PL.wrap_joins({ 'a foo.md b', 'c' }, 'foo.md') == 0)
  check('wrap_joins nil lines -> empty', #PL.wrap_joins(nil, 'foo.md') == 0)
  -- wrapped-links/AC-1: the hyperlink rule underlined only part of each half (owner report 2026-12-07:
  -- "C:/Users/x/.claude" on the first row because ".claude" reads as an extension, "README.md" on the second)
  local part = { '  📄 C:/Users/x/.claude/docs/work/wrapped-', '  links/README.md (pushed)' }
  local whole = 'C:/Users/x/.claude/docs/work/wrapped-links/README.md'
  local head = PL.wrap_joins(part, 'C:/Users/x/.claude')
  check('wrap_joins forward from a prefix of the row\'s last word', head[1] and head[1].joined == whole,
    head[1] and head[1].joined)
  local tail = PL.wrap_joins(part, 'README.md')
  check('wrap_joins backward from a suffix of the row\'s first word', tail[1] and tail[1].joined == whole,
    tail[1] and tail[1].joined)
end

-- web_join_trusted (wrapped-links/AC-4): a web join opens only when the link could not fit on one row
do
  local W = 40  -- the pane's column count
  local function first(lines, uri) return PL.wrap_joins(lines, uri)[1] end
  local one_short = first({ '  https://example.com/p/0123456789abcde', '  f0123456789 next' },
    'https://example.com/p/0123456789abcde')
  check('web_join_trusted: row one column short of the pane -> join', PL.web_join_trusted(one_short, W, string.len))
  check('web_join_trusted: row two columns short of the pane -> no join', not PL.web_join_trusted(one_short, W + 1, string.len))
  local cut = first({ '  https://example.com/p/0123456789abcdef0123', '  456789abcdef0123456789 next' },
    'https://example.com/p/0123456789abcdef0123')
  check('web_join_trusted: link longer than a row, cut at the width -> join', PL.web_join_trusted(cut, W, string.len))
  local prose = first({ '  read the guide at https://example.com/aa', '  for the details.' }, 'https://example.com/aa')
  check('web_join_trusted: complete link ending a full row -> no join', not PL.web_join_trusted(prose, W, string.len))
  -- the row API drops blank rows, so the next paragraph arrives as the neighbouring row
  local para = first({ '  x https://example.com/p/0123456789abcde', '  Next: reply' }, 'https://example.com/p/0123456789abcde')
  check('web_join_trusted: link then a new paragraph -> no join', not PL.web_join_trusted(para, W, string.len))
  local short = first({ '  https://example.com/a', '  bcdefghijklmnopqrstuvwxyz0123456789abcd' }, 'https://example.com/a')
  check('web_join_trusted: row did not reach the width -> no join', not PL.web_join_trusted(short, W, string.len))
  -- wrapped-links/AC-5: alone and at width, but the join still fits on the unindented next row
  local fits = first({ '    https://example.com/p/0123456789abc', 'ab' }, 'https://example.com/p/0123456789abc')
  check('web_join_trusted: join fits on the continuation row -> no join', not PL.web_join_trusted(fits, W, string.len))
  -- wrapped-links/AC-5: a shell pane whose rows never reach its 80 columns
  check('web_join_trusted: pane wider than its content -> no join', not PL.web_join_trusted(cut, 80, string.len))
  local back = PL.wrap_joins({ '  see D:/x/long-', '  name.md' }, 'name.md')[1]
  check('web_join_trusted: backward join -> no', not PL.web_join_trusted(back, W, string.len))
end

-- sole (wrapped-links/AC-1): a join opens only when every candidate names one file
do
  check('sole: one value', PL.sole({ 'D:/a.md' }) == 'D:/a.md')
  check('sole: the same value twice', PL.sole({ 'D:/a.md', 'D:/a.md' }) == 'D:/a.md')
  check('sole: two different files -> nil', PL.sole({ 'D:/a.md', 'D:/b.md' }) == nil)
  check('sole: empty -> nil', PL.sole({}) == nil and PL.sole(nil) == nil)
  -- two wrapped paths share the clicked start: both are offered, so the caller's sole() refuses to guess
  local rows = { '  C:/Users/x/.claude/docs/work/one-', '  item/README.md', '  C:/Users/x/.claude/skills/two-',
    '  skill/SKILL.md' }
  local joins = PL.wrap_joins(rows, 'C:/Users/x/.claude')
  local seen = {}
  for _, c in ipairs(joins) do seen[c.joined] = true end
  check('wrap_joins: a shared start yields both wrapped paths',
    seen['C:/Users/x/.claude/docs/work/one-item/README.md'] and seen['C:/Users/x/.claude/skills/two-skill/SKILL.md'])
end

-- occurrences (wrapped-links/AC-1): the clicked name on screen once means the wrapped path owns the click
do
  local once = { '  C:/Users/x/.claude/docs/work/wrapped-', '  links/README.md (pushed)' }
  check('occurrences: only in the wrapped path -> 1', PL.occurrences(once, 'README.md') == 1)
  local twice = { '  C:/Users/x/.claude/docs/work/wrapped-', '  links/README.md', '  Updated README.md and README.md' }
  check('occurrences: also printed elsewhere -> 3', PL.occurrences(twice, 'README.md') == 3)
  check('occurrences: absent or nil -> 0', PL.occurrences(once, 'nope.md') == 0 and PL.occurrences(nil, 'a') == 0
    and PL.occurrences(once, '') == 0)
  check('occurrences: pattern characters are literal', PL.occurrences({ 'a.md axmd' }, 'a.md') == 1)
end

-- span_candidates (wrapped-links/AC-1): a path with spaces, cut at a space by the wrap
do
  local whole = 'E:/Clips/26 08 W2/roller hooligans selfie.mp4'
  local rows = { '  2. Twisties: E:/Clips/26 08 W2/roller hooligans ', '     selfie.mp4, from 3:00 to 5:10. See notes.md' }
  local function has(groups, want)
    for _, g in ipairs(groups) do for _, c in ipairs(g) do if c == want then return true end end end
    return false
  end
  local fwd = PL.span_candidates(rows, 'E:/Clips/26 08 W2/roller')
  check('span_candidates forward reaches the file ending over the row break', has(fwd, whole))
  check('span_candidates forward tries the longest ending first',
    fwd[1] and fwd[1][1] == whole .. ', from 3:00 to 5:10. See notes.md', fwd[1] and fwd[1][1])
  check('span_candidates backward starts at the drive letter', has(PL.span_candidates(rows, 'selfie.mp4'), whole))
  local cut = PL.span_candidates({ 'see D:/x/long-', '  name.md' }, 'D:/x/long-')
  check('span_candidates also joins a mid-word break with nothing', has(cut, 'D:/x/long-name.md'))
  check('span_candidates one group per place the text is seen',
    #PL.span_candidates({ 'E:/a b/c.md', 'E:/a d/e.md' }, 'E:/a') == 2)
  check('span_candidates skips the text inside a longer name',
    #PL.span_candidates({ 'E:/a/on ramp.mp4 E:/b/onramp.mp4' }, 'ramp.mp4') == 1)
  check('span_candidates no match or nil -> empty', #PL.span_candidates(rows, 'nope') == 0
    and #PL.span_candidates(nil, 'a') == 0 and #PL.span_candidates(rows, '') == 0)
end

-- file_url_path (wrapped-links/AC-1): a markdown link to a file with spaces arrives percent-encoded
check('file_url_path decodes a file URL with spaces',
  PL.file_url_path('file:///E:/a%20b/c%20-%20d.mp4') == 'E:/a b/c - d.mp4', PL.file_url_path('file:///E:/a%20b/c%20-%20d.mp4'))
check('span_candidates takes the drive path inside a file URL cut over rows',
  (PL.span_candidates({ 'see file:///E:/a%20b/c%', '  20d.mp4 now' }, 'E:/a%20b/c%')[1] or {})[2] == 'E:/a%20b/c%20d.mp4')
check('file_url_path leaves a plain path alone', PL.file_url_path('D:/x/100%20done.md') == 'D:/x/100%20done.md')

log[#log + 1] = ('---- %d passed, %d failed ----'):format(pass, fail)
local f = io.open(OUT, 'w')
if f then f:write(table.concat(log, '\n') .. '\n'); f:close() end
return {}
