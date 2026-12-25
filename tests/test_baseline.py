"""Acceptance tests for the frozen baseline of a work item (spec: docs/work/spec-front-page-baseline, AC-1..AC-7).

Temp repos and temp folders only, never a real work item. The commit gate runs as the real commit-msg hook
(core.hooksPath, as tests/test_spec_gate.py does); `review_record.py baseline` runs as a real CLI process, or
in-process where a fault is injected into it.

    python -m pytest ~/.claude/tests/test_baseline.py -q
"""
from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import jsonschema
import pytest
import yaml

from review_helpers import item_hash, review_record as rr, spec_check as sc
from test_review_records import GOLDEN, GOLDEN_DIGEST, golden_hash, golden_repo, put_bytes
from test_spec_gate import CLAUDE, ENV, README_REL, commit, git, repo2, seed_status, write  # noqa: F401

ITEM = "docs/work/demo"
SCRIPT = CLAUDE / "scripts" / "review_record.py"
FIXTURES = Path(__file__).resolve().parent / "fixtures" / "baseline"
LINE = re.compile(r'^baseline: \{hash: "(sha256:[0-9a-f]{64})", date: "(\d{4}-\d{2}-\d{2})"\}$', re.M)
FROZEN = "baseline/ is frozen at"
RETAKE = "retake the baseline from the content being locked"


def today() -> str:
    return datetime.now(timezone.utc).date().isoformat()


def take(repo: Path, item: str = ITEM) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPT), "baseline", "--item", item, "--root", str(repo)],
                          capture_output=True, text=True, env=ENV, timeout=120)


def staged(repo: Path, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f":{path}"], capture_output=True, check=True,
                          timeout=60).stdout


def snapshot(repo: Path, item: str = ITEM) -> dict[str, bytes]:
    """Every staged file of the item and every file on disk under it (reviews aside), by path."""
    listed = git(repo, "ls-files", "-z", "--", item).stdout.split("\0")
    out = {f"index:{p}": staged(repo, p) for p in listed if p}
    for p in sorted((repo / item).rglob("*")):
        if p.is_file():
            out[f"disk:{p.relative_to(repo).as_posix()}"] = p.read_bytes()
    return out


def all_staged(repo: Path, item: str = ITEM) -> bool:
    """Nothing under the item is unstaged or untracked."""
    return all(line[1] == " " for line in git(repo, "status", "--porcelain", "--", item).stdout.splitlines())


def unset(repo: Path, item: str = ITEM) -> None:
    """Back to the committed item with no baseline taken (the state before any run)."""
    git(repo, "reset", "-q", "--", item)
    shutil.rmtree(repo / item / "baseline", ignore_errors=True)
    git(repo, "checkout", "-q", "--", item)


# ---------------------------------------------------------------- AC-1: the hash ignores the frozen copy

def test_hash_ignores_baseline(tmp_path: Path) -> None:
    # spec-front-page-baseline/AC-1
    r = golden_repo(tmp_path)
    assert golden_hash(r) == GOLDEN_DIGEST
    line = f'baseline: {{hash: "sha256:{"0" * 64}", date: "2026-12-24"}}\n'
    readme = GOLDEN["README.md"].replace("status: draft\n", "status: draft\n" + line)
    put_bytes(r, "README.md", readme.encode("utf-8"))
    for rel, text in GOLDEN.items():
        if not rr().excluded(rel):
            put_bytes(r, f"baseline/{rel}", text.encode("utf-8"))
    assert golden_hash(r) == GOLDEN_DIGEST
    put_bytes(r, "README.md", readme.replace(line, line + line).encode("utf-8"))
    with pytest.raises(rr().HashError, match="baseline"):
        golden_hash(r)


# ---------------------------------------------------------------- AC-2: taking the baseline

KILLER = '''import os, sys
sys.path.insert(0, sys.argv[1])
import review_record as rr
point = sys.argv[2]
if point == "temp":
    real_write = rr.Path.write_bytes
    def write_then_die(self, data):
        real_write(self, data)
        os._exit(9)
    rr.Path.write_bytes = write_then_die
elif point == "rename":
    real_rename = os.rename
    def rename_then_die(a, b):
        real_rename(a, b)
        os._exit(9)
    os.rename = rename_then_die
elif point == "line":
    real_git = rr.git
    def die_before_add(root, *args, **kw):
        if args[0] == "add":
            os._exit(9)
        return real_git(root, *args, **kw)
    rr.git = die_before_add
sys.exit(rr.main(sys.argv[3:]))
'''


def killed_run(repo: Path, tmp_path: Path, point: str) -> subprocess.CompletedProcess:
    driver = tmp_path / "killer.py"
    driver.write_text(KILLER, encoding="utf-8")
    return subprocess.run([sys.executable, str(driver), str(CLAUDE / "scripts"), point, "baseline", "--item", ITEM,
                           "--root", str(repo)], capture_output=True, text=True, env=ENV, timeout=120)


def temp_root(repo: Path) -> Path:
    out = git(repo, "rev-parse", "--git-path", "spec-baseline").stdout.strip()
    return Path(out) if Path(out).is_absolute() else repo / out


def test_take_baseline(repo2: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys) -> None:
    # spec-front-page-baseline/AC-2
    before = item_hash(repo2)
    first = take(repo2)
    assert first.returncode == 0, first.stderr
    assert before in first.stdout
    live = [p for p in git(repo2, "ls-files", "-z", "--", ITEM).stdout.split("\0") if p]
    copies = {p[len(ITEM) + len("/baseline/"):] for p in live if p.startswith(f"{ITEM}/baseline/")}
    originals = {p[len(ITEM) + 1:] for p in live if not rr().excluded(p[len(ITEM) + 1:])}
    assert copies == originals and copies
    readme_head = git(repo2, "show", f"HEAD:{README_REL}").stdout.encode("utf-8")
    for rel in copies:
        frozen = staged(repo2, f"{ITEM}/baseline/{rel}")
        assert frozen == (repo2 / ITEM / "baseline" / rel).read_bytes()
        assert frozen == (readme_head if rel == "README.md" else staged(repo2, f"{ITEM}/{rel}")), rel
    text = staged(repo2, README_REL).decode("utf-8")
    assert [m.groups() for m in LINE.finditer(text)] == [(before, today())]
    assert all_staged(repo2)
    assert item_hash(repo2) == before == rr().content_hash(sc().IndexTree(repo2), f"{ITEM}/baseline")
    reference = snapshot(repo2)

    again = take(repo2)
    assert again.returncode == 1 and "already taken" in again.stderr, again.stderr

    for point, left in (("temp", "temp"), ("rename", "untracked"), ("line", "unstaged")):
        unset(repo2)
        dead = killed_run(repo2, tmp_path, point)
        assert dead.returncode == 9, (point, dead.stderr)
        if left == "temp":
            assert any(temp_root(repo2).rglob("*")), point
        elif left == "untracked":
            assert (repo2 / ITEM / "baseline").is_dir() and LINE.search((repo2 / README_REL).read_text("utf-8")) is None
        else:
            assert LINE.search((repo2 / README_REL).read_text("utf-8")) and README_REL in git(repo2, "diff", "--name-only").stdout
        rerun = take(repo2)
        assert rerun.returncode == 0, (point, rerun.stderr)
        assert snapshot(repo2) == reference, point
        assert not temp_root(repo2).exists() or not any(temp_root(repo2).iterdir()), point

    real_rename = os.rename
    for errors, ok in ((2, True), (6, False)):
        unset(repo2)
        calls = {"n": 0}

        def locked(a, b, errors=errors):
            calls["n"] += 1
            if calls["n"] <= errors:
                raise PermissionError(13, "the folder is held open", str(b))
            return real_rename(a, b)

        monkeypatch.setattr(os, "rename", locked)
        monkeypatch.setattr(rr(), "RENAME_WAIT_S", 0)
        capsys.readouterr()
        code = rr().main(["baseline", "--item", ITEM, "--root", str(repo2)])
        err = capsys.readouterr().err
        monkeypatch.setattr(os, "rename", real_rename)
        if ok:
            assert code == 0, err
            assert snapshot(repo2) == reference
        else:
            assert code == 1 and "rename" in err and "5 tries" in err, err
            assert not (repo2 / ITEM / "baseline").exists()
            assert (repo2 / README_REL).read_bytes() == readme_head
            assert git(repo2, "status", "--porcelain", "--", ITEM).stdout == ""

    unset(repo2)
    (repo2 / ITEM / "components.md").write_text("an unstaged edit\n", encoding="utf-8")
    unstaged = take(repo2)
    assert unstaged.returncode == 1 and "stage the item first" in unstaged.stderr, unstaged.stderr
    unset(repo2)
    write(repo2, f"{ITEM}/baseline/README.md", "a leftover that matches nothing\n")
    leftover = take(repo2)
    assert leftover.returncode == 1 and f"{ITEM}/baseline" in leftover.stderr and "delete" in leftover.stderr, leftover.stderr


# ---------------------------------------------------------------- AC-3: CK-50 keeps the copy unchanged

def ck50_errors(repo: Path, tree: str = "disk") -> list[str]:
    t = sc().DiskTree(repo) if tree == "disk" else sc().IndexTree(repo)
    return [e for e in sc().check_work_item(t, README_REL)[0] if e.startswith("CK-50")]


def test_ck50_integrity(repo2: Path) -> None:
    # spec-front-page-baseline/AC-3
    for n in range(16):  # the fixture item has 4 files: 20 in all
        write(repo2, f"{ITEM}/notes/n{n:02}.md", f"note {n}\n")
    git(repo2, "add", "-A")
    assert take(repo2).returncode == 0
    git(repo2, "commit", "-qm", "docs: baseline", "--no-verify")
    assert sc().check_work_item(sc().DiskTree(repo2), README_REL)[0] == []
    assert sc().check_work_item(sc().IndexTree(repo2), README_REL)[0] == []
    item = sc().Item(sc().DiskTree(repo2), README_REL)
    rep = sc().Report({"CK-50"})
    started = time.perf_counter()
    sc().ck50(item, rep)
    assert time.perf_counter() - started < 1.0 and rep.errors == []

    frozen = repo2 / ITEM / "baseline"
    readme = (repo2 / README_REL).read_text(encoding="utf-8")
    recorded = LINE.search(readme).group(1)
    damage = {
        "edited": (lambda: (frozen / "components.md").write_text("changed\n", encoding="utf-8"), "baseline/components.md"),
        "deleted": (lambda: (frozen / "notes" / "n03.md").unlink(), "baseline/notes/n03.md"),
        "added": (lambda: (frozen / "extra.md").write_text("new\n", encoding="utf-8"), "baseline/extra.md"),
        "block-style": (lambda: (repo2 / README_REL).write_text(LINE.sub(
            f'baseline:\n  hash: "{recorded}"\n  date: "{today()}"', readme), encoding="utf-8"), "baseline:"),
        "future date": (lambda: (repo2 / README_REL).write_text(readme.replace(
            f'date: "{today()}"', f'date: "{(date.today() + timedelta(days=3)).isoformat()}"'), encoding="utf-8"),
            "after today"),
    }
    for case, (do, named) in damage.items():
        do()
        errors = ck50_errors(repo2)
        assert errors and named in errors[0], (case, errors)
        git(repo2, "checkout", "-q", "--", ITEM)
        (frozen / "extra.md").unlink(missing_ok=True)
        assert ck50_errors(repo2) == [], case


# ---------------------------------------------------------------- AC-4: which items CK-50 binds

def scoped_item(root: Path, created: str, status: str) -> None:
    shutil.copytree(CLAUDE / "tests" / "fixtures" / "work-items" / "base", root, dirs_exist_ok=True)
    p = root / README_REL
    text = re.sub(r'^created: .*$', f'created: "{created}"', p.read_text(encoding="utf-8"), flags=re.M)
    p.write_text(re.sub(r"^status: .*$", f"status: {status}", text, flags=re.M), encoding="utf-8", newline="\n")


def freeze_on_disk(root: Path, item: str = ITEM) -> None:
    """A baseline written by hand on disk (no git): the copy, then the line after `status:`."""
    folder = root / item
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_file() and not rr().excluded(rel) and not rel.startswith("baseline/"):
            target = folder / "baseline" / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(p.read_bytes())
    digest = rr().content_hash(sc().DiskTree(root), f"{item}/baseline")
    readme = folder / "README.md"
    readme.write_text(re.sub(r"^(status: .*)$", rf'\1\nbaseline: {{hash: "{digest}", date: "{today()}"}}',
                             readme.read_text(encoding="utf-8"), count=1, flags=re.M), encoding="utf-8", newline="\n")


def test_ck50_scope(tmp_path: Path) -> None:
    # spec-front-page-baseline/AC-4
    start = sc().BASELINE_FROM
    day_before = (date.fromisoformat(start) - timedelta(days=1)).isoformat()
    for created, status, missing in ((start, "draft", False), (start, "spec-locked", True), (start, "building", True),
                                     (day_before, "building", False)):
        root = tmp_path / f"{status}-{created}"
        scoped_item(root, created, status)
        errors = [e for e in sc().check_work_item(sc().DiskTree(root), README_REL)[0] if e.startswith("CK-50")]
        assert bool(errors) == missing, (created, status, errors)
        if missing:
            assert "baseline" in errors[0]
    root = tmp_path / "no-created"  # a missing `created` is CK-1's finding, never CK-50's (fleet run, build amendment)
    scoped_item(root, start, "building")
    p = root / README_REL
    p.write_text(re.sub(r"^created: .*\n", "", p.read_text(encoding="utf-8"), flags=re.M), encoding="utf-8")
    assert not [e for e in sc().check_work_item(sc().DiskTree(root), README_REL)[0] if e.startswith("CK-50")]

    import test_spec_v3 as v3
    root = tmp_path / "v3"
    v3.lay_out(root, v3.readme(status="spec-locked", fm={"created": f'"{start}"'}))
    errors = sc().check_work_item(sc().DiskTree(root), README_REL)[0]
    assert [e for e in errors if e.startswith("CK-50")], errors
    freeze_on_disk(root)
    errors = sc().check_work_item(sc().DiskTree(root), README_REL)[0]
    assert not [e for e in errors if e.startswith(("CK-1:", "CK-50"))], errors

    import json
    for name in ("work-item.v2.json", "work-item.v3.json"):
        contract = json.loads((CLAUDE / "contracts" / name).read_text(encoding="utf-8"))
        fm_schema = contract.get("frontmatter", contract)
        prop = jsonschema.Draft202012Validator(fm_schema["properties"]["baseline"])
        for f in sorted((FIXTURES / "valid").glob("*.yaml")):
            assert not list(prop.iter_errors(yaml.safe_load(f.read_text(encoding="utf-8"))["baseline"])), (name, f.name)
        for f in sorted((FIXTURES / "invalid").glob("*.yaml")):
            assert list(prop.iter_errors(yaml.safe_load(f.read_text(encoding="utf-8"))["baseline"])), (name, f.name)


# ---------------------------------------------------------------- AC-5: the commit gate keeps it frozen

def committed_baseline(repo: Path) -> None:
    assert take(repo).returncode == 0
    first = commit(repo, "-m", "docs: take the baseline")
    assert first.returncode == 0, first.stderr


def edit_frozen(repo: Path) -> None:
    write(repo, f"{ITEM}/baseline/components.md", "an edit of the frozen copy\n")
    git(repo, "add", "-A")


def blob(repo: Path, text: str) -> str:
    return subprocess.run(["git", "-C", str(repo), "hash-object", "-w", "--stdin"], input=text, capture_output=True,
                          text=True, check=True, timeout=60).stdout.strip()


def readme_edit(repo: Path, old: str, new: str) -> None:
    p = repo / README_REL
    p.write_text(re.sub(old, new, p.read_text(encoding="utf-8"), count=1, flags=re.M), encoding="utf-8", newline="\n")
    git(repo, "add", README_REL)


def case_modify(repo: Path) -> subprocess.CompletedProcess:
    edit_frozen(repo)
    return commit(repo, "-m", "docs: edit")


def case_delete(repo: Path) -> subprocess.CompletedProcess:
    git(repo, "rm", "-q", f"{ITEM}/baseline/components.md")
    return commit(repo, "-m", "docs: delete")


def case_add(repo: Path) -> subprocess.CompletedProcess:
    write(repo, f"{ITEM}/baseline/added.md", "one more\n")
    git(repo, "add", "-A")
    return commit(repo, "-m", "docs: add")


def case_type_change(repo: Path) -> subprocess.CompletedProcess:
    git(repo, "update-index", "--cacheinfo", f"120000,{blob(repo, 'components.md')},{ITEM}/baseline/components.md")
    return commit(repo, "-m", "docs: retype")


def case_amend(repo: Path) -> subprocess.CompletedProcess:
    write(repo, "NOTES.md", "later\n")
    git(repo, "add", "NOTES.md")
    assert commit(repo, "-m", "docs: notes").returncode == 0
    edit_frozen(repo)
    return commit(repo, "--amend", "--no-edit")


def case_merge(repo: Path) -> subprocess.CompletedProcess:
    git(repo, "checkout", "-q", "-b", "side")
    write(repo, "SIDE.md", "side\n")
    git(repo, "add", "SIDE.md")
    assert commit(repo, "-m", "docs: side").returncode == 0
    git(repo, "checkout", "-q", "main")
    write(repo, "MAIN.md", "main\n")
    git(repo, "add", "MAIN.md")
    assert commit(repo, "-m", "docs: main").returncode == 0
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    edit_frozen(repo)
    return commit(repo, "-m", "Merge branch 'side'")


def case_line_removed(repo: Path) -> subprocess.CompletedProcess:
    readme_edit(repo, r"^baseline: .*\n", "")
    return commit(repo, "-m", "docs: drop the line")


def case_line_changed(repo: Path) -> subprocess.CompletedProcess:
    readme_edit(repo, r'date: "\d{4}-\d{2}-\d{2}"', 'date: "2026-01-01"')
    return commit(repo, "-m", "docs: change the line")


def case_folder_rename(repo: Path) -> subprocess.CompletedProcess:
    readme_edit(repo, r"^Show a valid work item", "Edited after the baseline. Show a valid work item")
    assert commit(repo, "-m", "docs: edit the live item").returncode == 0
    git(repo, "mv", ITEM, "docs/work/demo2")
    p = repo / "docs/work/demo2/README.md"
    p.write_text(p.read_text(encoding="utf-8").replace("id: demo\n", "id: demo2\n")
                 .replace("docs/work/demo/", "docs/work/demo2/"), encoding="utf-8", newline="\n")
    cases = repo / "tests" / "demo_cases.txt"
    cases.write_text(cases.read_text(encoding="utf-8").replace("demo/", "demo2/"), encoding="utf-8", newline="\n")
    git(repo, "add", "-A")
    return commit(repo, "-m", "docs: rename the item")


def case_lock_mismatch(repo: Path) -> subprocess.CompletedProcess:
    assert take(repo).returncode == 0
    write(repo, f"{ITEM}/components.md", "changed after the baseline was taken\n")
    git(repo, "add", "-A")
    return commit(repo, "-m", "docs: lock")


def case_draft_baseline(repo: Path) -> subprocess.CompletedProcess:
    seed_status(repo, "draft")
    assert take(repo).returncode == 0
    return commit(repo, "-m", "docs: baseline a draft")


def branch_with_baseline(repo: Path) -> None:
    """On branch `feat`: lock-time baseline committed through the hook, then a build edit of the live item."""
    git(repo, "checkout", "-q", "-b", "feat")
    committed_baseline(repo)
    readme_edit(repo, r"^Show a valid work item", "Built on the branch. Show a valid work item")
    assert commit(repo, "-m", "docs: progress").returncode == 0
    git(repo, "checkout", "-q", "main")
    write(repo, "MAIN.md", "main\n")
    git(repo, "add", "MAIN.md")
    assert commit(repo, "-m", "docs: main").returncode == 0
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "feat")


def case_merge_locked_branch(repo: Path) -> subprocess.CompletedProcess:
    branch_with_baseline(repo)
    return commit(repo, "-m", "Merge branch 'feat'")


def case_merge_alters_frozen(repo: Path) -> subprocess.CompletedProcess:
    branch_with_baseline(repo)
    edit_frozen(repo)
    return commit(repo, "-m", "Merge branch 'feat'")


def case_merge_new_baseline(repo: Path) -> subprocess.CompletedProcess:
    git(repo, "checkout", "-q", "-b", "feat")
    write(repo, "SIDE.md", "side\n")
    git(repo, "add", "SIDE.md")
    assert commit(repo, "-m", "docs: side").returncode == 0
    git(repo, "checkout", "-q", "main")
    write(repo, "MAIN.md", "main\n")
    git(repo, "add", "MAIN.md")
    assert commit(repo, "-m", "docs: main").returncode == 0
    git(repo, "merge", "-q", "--no-ff", "--no-commit", "feat")
    assert take(repo).returncode == 0
    return commit(repo, "-m", "Merge branch 'feat'")


def case_letter_case(repo: Path) -> subprocess.CompletedProcess:
    write(repo, f"{ITEM}/Baseline/x.md", "a look-alike\n")
    git(repo, "add", "-A")
    return commit(repo, "-m", "docs: look-alike")


GATE_CASES = {  # case: (needs a committed baseline first, expected message or None for accepted)
    "modify": (case_modify, True, FROZEN), "delete": (case_delete, True, FROZEN), "add": (case_add, True, FROZEN),
    "type change": (case_type_change, True, FROZEN), "amend": (case_amend, True, FROZEN),
    "merge": (case_merge, True, FROZEN), "line removed": (case_line_removed, True, FROZEN),
    "line changed": (case_line_changed, True, FROZEN), "folder rename": (case_folder_rename, True, None),
    "lock mismatch": (case_lock_mismatch, False, RETAKE), "draft baseline": (case_draft_baseline, False, RETAKE),
    "merge locked branch": (case_merge_locked_branch, False, None),
    "merge alters frozen": (case_merge_alters_frozen, False, FROZEN),
    "merge new baseline": (case_merge_new_baseline, False, "a merge cannot bring a baseline that neither side holds"),
    "letter case": (case_letter_case, False, "differs from `baseline` only in letter case"),
}


@pytest.mark.parametrize("case", list(GATE_CASES))
def test_gate_baseline_frozen(repo2: Path, case: str) -> None:
    # spec-front-page-baseline/AC-5
    run, needs_baseline, message = GATE_CASES[case]
    if needs_baseline:
        committed_baseline(repo2)
    frozen_tree = git(repo2, "ls-tree", "-r", "HEAD", "--", f"{ITEM}/baseline").stdout
    r = run(repo2)
    if message is None:
        assert r.returncode == 0, r.stderr
    else:
        assert r.returncode != 0 and message in r.stderr, r.stderr
        assert git(repo2, "ls-tree", "-r", "HEAD", "--", f"{ITEM}/baseline").stdout == frozen_tree  # nothing landed


# ---------------------------------------------------------------- AC-6: a repo move never rewrites a frozen copy

def test_repoint_skips_baseline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # spec-front-page-baseline/AC-6
    import repoint_paths
    old = "D:/repo/Old/thing/src/a.py"
    frozen, live = tmp_path / "docs/work/x/baseline/README.md", tmp_path / "docs/work/x/README.md"
    for p in (frozen, live):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"cites {old}\n", encoding="utf-8")
    before = frozen.read_bytes()
    moves = tmp_path / "moves.json"
    moves.write_text('[{"from": "Old/thing", "to": "New/thing"}]', encoding="utf-8")
    monkeypatch.setattr(repoint_paths, "roots", lambda: [tmp_path])
    monkeypatch.setattr(sys, "argv", ["repoint_paths.py", "--map", str(moves)])
    assert repoint_paths.main() == 0
    assert frozen.read_bytes() == before
    assert live.read_text(encoding="utf-8") == "cites D:/repo/New/thing/src/a.py\n"


# ---------------------------------------------------------------- AC-7: the template's front page locks

TEMPLATE = CLAUDE / "skills" / "dark-factory" / "templates" / "work-item" / "README.md"
VIEWS = ["Call chains", "Function designs", "Data schema", "State machine", "User workflow", "Milestones and status"]


def outline(text: str) -> list[tuple[int, str]]:
    body = text.split("\n---\n", 1)[1]
    import work_item_md
    return [(lvl, t) for lvl, t, _ in work_item_md.Doc(body).headings]


def test_template_front_page_locks(tmp_path: Path) -> None:
    # spec-front-page-baseline/AC-7
    filled = (FIXTURES / "valid" / "front-page" / "README.md").read_text(encoding="utf-8")
    template = TEMPLATE.read_text(encoding="utf-8")
    assert outline(filled)[1:] == outline(template)[1:]  # the fixture is the template, placeholders filled
    heads = outline(template)
    at = heads.index((2, "Overview"))
    assert [t for lvl, t in heads[at + 1:at + 1 + len(VIEWS)] if lvl == 3] == VIEWS
    root = tmp_path / "repo"
    git(tmp_path, "init", "-q", "-b", "main", str(root))
    git(root, "config", "core.autocrlf", "false")
    shutil.copytree(CLAUDE / "tests" / "fixtures" / "work-items" / "base", root, dirs_exist_ok=True)
    (root / README_REL).write_text(filled, encoding="utf-8", newline="\n")
    git(root, "add", "-A")
    r = take(root)
    assert r.returncode == 0, r.stderr
    check = subprocess.run([sys.executable, str(CLAUDE / "scripts" / "spec_check.py"), str(root / README_REL),
                            "--root", str(root), "--require-sections"], capture_output=True, text=True, timeout=300)
    assert check.returncode == 0, check.stdout + check.stderr
    assert "status: spec-locked" in filled and LINE.search((root / README_REL).read_text(encoding="utf-8"))
