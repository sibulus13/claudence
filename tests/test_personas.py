"""The persona registry (agents/README.md) and its persona files agree (owner 2026-11-04, D64)."""
import re
from pathlib import Path

AGENTS = Path(__file__).resolve().parent.parent / "agents"
CORE = ("bob", "researcher", "edna", "reviewer")  # D80: bob is the implementer, edna the designer
HELPERS = ("rocket",)  # owner 2027-01-01: a cheap fact checker any persona may call; not a lifecycle stage
SHARED = "agents/README.md` § Shared rules"


def frontmatter(name: str) -> dict[str, str]:
    text = (AGENTS / f"{name}.md").read_text(encoding="utf-8")
    block = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert block, f"{name}: no frontmatter"
    return dict(re.findall(r"^(\w+):\s*(.+)$", block.group(1), re.M))


def personas() -> list[str]:
    return sorted(p.stem for p in AGENTS.glob("*.md") if p.stem != "README")


def test_exactly_the_four_lifecycle_personas_and_the_helper_exist() -> None:
    # D65: adversary and security are reviewer modes, architect is the designer's decision mode
    assert personas() == sorted(CORE + HELPERS)


def test_the_folded_personas_live_on_as_modes() -> None:
    reviewer = (AGENTS / "reviewer.md").read_text(encoding="utf-8")
    designer = (AGENTS / "edna.md").read_text(encoding="utf-8")
    for mode in ("adversary", "design", "code", "security", "verify"):
        assert re.search(rf"^- \*\*{mode}\*\*", reviewer, re.M), mode
    assert "decision mode" in designer and "Reversibility" in designer


def test_every_lifecycle_persona_runs_on_opus_at_medium_effort() -> None:
    for name in CORE:
        fm = frontmatter(name)
        assert fm.get("model") == "opus", name
        assert fm.get("effort") == "medium", name


def test_rocket_is_cheap_cannot_write_files_and_cannot_spawn() -> None:
    fm = frontmatter("rocket")
    assert (fm.get("model"), fm.get("effort")) == ("haiku", "low")
    tools = {t.strip() for t in fm["tools"].split(",")}
    assert "Bash" in tools, "it proves a claim by running it"
    assert not tools & {"Write", "Edit", "NotebookEdit", "Agent"}, tools


def test_every_other_persona_may_call_rocket() -> None:
    for name in CORE:
        assert "Agent" in frontmatter(name)["tools"], name
        assert "`rocket`" in (AGENTS / f"{name}.md").read_text(encoding="utf-8"), name


def test_every_persona_loads_the_shared_rules_first() -> None:
    for name in personas():
        text = (AGENTS / f"{name}.md").read_text(encoding="utf-8")
        assert SHARED in text, name


def test_the_registry_table_matches_each_persona_file() -> None:
    table = (AGENTS / "README.md").read_text(encoding="utf-8")
    for name in personas():
        row = re.search(rf"^\| {name} \|[^\n]*\| (\w+) \| (\w+) \|", table, re.M)
        assert row, f"README has no row for {name}"
        fm = frontmatter(name)
        assert (row.group(1), row.group(2)) == (fm["model"], fm["effort"]), name


def test_the_shared_rules_name_the_denial_rule_and_verbatim_quotes() -> None:
    text = (AGENTS / "README.md").read_text(encoding="utf-8")
    shared = text.split("## Shared rules", 1)[1].split("\n## ", 1)[0]
    assert re.search(r"denies.{0,120}stop", shared, re.I | re.S)
    assert re.search(r"verbatim", shared, re.I)
    assert re.search(r"D63", shared)


def test_persona_rename_workflows_AC1_every_workflow_agent_type_names_a_persona_file() -> None:
    """persona-rename-workflows/AC-1 (D80): a workflow that dispatches an agent type with no agents/<name>.md fails at run time."""
    workflows = AGENTS.parent / "workflows"
    used = {(p.name, name) for p in workflows.glob("*.js")
            for name in re.findall(r"agentType:\s*'([\w-]+)'", p.read_text(encoding="utf-8"))}
    assert used, "no agentType found: the pattern no longer matches the workflows"
    missing = sorted((f, n) for f, n in used if not (AGENTS / f"{n}.md").exists())
    assert missing == []
