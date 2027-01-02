"""Contract tests of the enforced loop's pure rules (docs/work/enforced-loop, track F): size and tier, config, triage.

    python -m pytest tests/test_loop.py -q
"""
from __future__ import annotations

import importlib
import itertools
import json
import sys
from pathlib import Path

import pytest
import yaml
from jsonschema import Draft202012Validator

CLAUDE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(CLAUDE / "scripts"))
import review_record  # noqa: E402
import spec_gate  # noqa: E402
import spec_v3  # noqa: E402
import work_item_schema  # noqa: E402
from test_spec_v3 import check, has, readme, show  # noqa: E402

CONTRACTS = CLAUDE / "contracts"
LIFECYCLE = CONTRACTS / "work-item.lifecycle.v1.json"
FIXTURES = CONTRACTS / "fixtures" / "loop"


def lp():
    return importlib.import_module("loop")


def size(happy_paths: int, components: int, contract: bool, flags: list[str], acs: int) -> str:
    counts = lp().SizeCounts(happy_paths=happy_paths, components=components, service_contract=contract)
    return lp().size_of(counts, flags, acs)


# ---------------------------------------------------------------- AC-1: size and tier

COUNT_TABLE = [  # contracts C2: happy paths, components, service contract, criteria -> size before flags, with a flag
    (1, 1, False, 1, "S", "M"), (1, 1, False, 5, "S", "M"),
    (1, 1, False, 6, "M", "L"), (2, 1, False, 5, "M", "L"), (3, 1, False, 5, "M", "L"),
    (1, 2, False, 5, "M", "L"), (1, 3, False, 5, "M", "L"), (3, 9, False, 15, "M", "L"),
    (4, 1, False, 5, "L", "L"), (9, 3, False, 9, "L", "L"), (1, 1, True, 5, "L", "L"),
]


@pytest.mark.parametrize("hp,comp,contract,acs,plain,flagged", COUNT_TABLE)
def test_ac1_the_size_and_tier_equal_the_count_table(hp, comp, contract, acs, plain, flagged) -> None:
    # enforced-loop/AC-1
    tiers = lp().load_config().loop.tier
    for flags, expected in ([], plain), (["security"], flagged), (["live"], flagged), (["data", "removal"], flagged):
        got = size(hp, comp, contract, flags, acs)
        assert got == expected, flags
        assert tiers[got] == ("T1" if expected == "S" else "T2")


@pytest.mark.parametrize("acs", [1, 5, 6, 15])
@pytest.mark.parametrize("risk,live", [([], False), (["security"], False), ([], True)])
def test_ac1_an_item_with_the_smallest_counts_gets_the_tier_the_checker_computes_today(acs, risk, live) -> None:
    # enforced-loop/AC-1: size feeds the one tier rule, so the two may not disagree where both can answer
    v3 = work_item_schema.read_v3(readme(risk=tuple(risk), tier="T2"))
    flags = spec_v3.effective_flags(v3, live)
    assert lp().load_config().loop.tier[size(1, 1, False, flags, acs)] == spec_v3.computed_tier(v3, acs, live)


@pytest.mark.parametrize("bad", [{"happy_paths": 0}, {"components": 0}, {"happy_paths": "many"}, {"size": "S"}])
def test_ac1_a_count_that_is_not_a_count_is_refused(bad: dict) -> None:
    # enforced-loop/AC-1
    with pytest.raises(ValueError):
        lp().SizeCounts(**{"happy_paths": 1, "components": 1, "service_contract": False, **bad})


@pytest.mark.xfail(strict=True, raises=AssertionError,
                   reason="not built: spec_v3.computed_tier reads the counts in track A, which owns scripts/spec_v3.py")
def test_ac1_a_declared_tier_below_the_counts_is_refused(tmp_path: Path) -> None:
    # enforced-loop/AC-1
    counts = "{happy_paths: 2, components: 1, service_contract: false}"
    errors = check(tmp_path, readme(tier="T1", fm={"size": counts}))
    assert has(errors, "CK-V3-TIER", "T1", "T2"), show(errors)


# ---------------------------------------------------------------- the lenses of the one round (contracts C1, answer B4)

@pytest.mark.parametrize("item_size,flags,surfaces,expected", [
    ("S", [], ["page"], {"holistic"}),
    ("M", [], [], {"adversarial"}),
    ("M", ["security"], [], {"adversarial", "security"}),
    ("L", ["contract"], [], {"adversarial", "security"}),
    ("M", [], ["page"], {"adversarial", "ux"}),
    ("L", [], ["message", "service"], {"adversarial", "ux", "scalability"}),
    ("L", ["live"], ["scheduled-job"], {"adversarial", "security", "scalability"}),
    (None, [], [], {"holistic"}),
    (None, ["security"], ["page"], {"holistic"}),  # an item with no counts, and every v2 item
])
def test_the_lenses_a_size_needs(item_size, flags, surfaces, expected) -> None:
    # enforced-loop/AC-1 (the size picks the lenses)
    assert lp().required_lenses(item_size, flags, surfaces) == expected


# ---------------------------------------------------------------- AC-2: one config file

def status_errors(validator: Draft202012Validator, status: object) -> list:
    return [e for e in validator.iter_errors({"status": status}) if list(e.absolute_path) == ["status"]]


def test_ac2_the_schemas_accept_exactly_the_states_of_the_file_and_hold_no_list() -> None:
    # enforced-loop/AC-2
    states = json.loads(LIFECYCLE.read_text(encoding="utf-8"))["states"]
    assert states == ["draft", "reviewed", "spec-locked", "building", "shipped", "killed", "promoted"]
    v2 = json.loads((CONTRACTS / "work-item.v2.json").read_text(encoding="utf-8"))
    v3 = json.loads((CONTRACTS / "work-item.v3.json").read_text(encoding="utf-8"))
    assert "enum" not in v2["properties"]["status"] and "enum" not in v3["frontmatter"]["properties"]["status"]
    for validator in (work_item_schema.VALIDATOR, work_item_schema.load_contract().validator):
        assert not [s for s in states if status_errors(validator, s)]
        for stray in ("built", "backlog", "Draft", "", None):
            errors = status_errors(validator, stray)
            assert errors and {work_item_schema.rule_of(e) for e in errors} == {"CK-2"}, stray


def load_fixture(monkeypatch: pytest.MonkeyPatch, path: Path):
    monkeypatch.setattr(lp(), "CONFIG_PATH", path)
    return lp().load_config()


@pytest.mark.parametrize("name,key", [("lifecycle-unknown-state.json", "edges"), ("lifecycle-no-loop.json", "loop")])
def test_ac2_a_broken_fixture_is_refused_naming_the_file_and_the_key(monkeypatch, name: str, key: str) -> None:
    # enforced-loop/AC-2
    with pytest.raises(work_item_schema.ContractError, match=rf"{name}.*`{key}`"):
        load_fixture(monkeypatch, FIXTURES / name)


FAULTS = {
    "directEdges": lambda c: c.pop("directEdges"),
    "initial": lambda c: c.update(initial="new"),
    "typeEdges": lambda c: c["typeEdges"].update(experiment=[["draft", "gone"]]),
    "loop.from": lambda c: c["loop"].update({"from": "soon"}),
    "loop.size.M.happy_path": lambda c: c["loop"]["size"]["M"].update(happy_path=2),
    "loop.tier": lambda c: c["loop"]["tier"].pop("M"),
    "loop.review.lenses.ux.sizes": lambda c: c["loop"]["review"]["lenses"]["ux"].pop("sizes"),
    "loop.review.result.status": lambda c: c["loop"]["review"]["result"].update(status="done"),
    "loop.triage": lambda c: c["loop"]["triage"].pop(),
    "loop.triage.0.result": lambda c: c["loop"]["triage"][0].update(result="later"),
    "loop.dispatch.modes.build.statuses": lambda c: c["loop"]["dispatch"]["modes"]["build"].update(statuses=["locked"]),
}


@pytest.mark.parametrize("key", FAULTS)
def test_ac2_any_other_fault_is_refused_by_its_key_and_never_read_as_a_default(monkeypatch, tmp_path, key: str) -> None:
    # enforced-loop/AC-2
    config = json.loads((FIXTURES / "lifecycle-valid.json").read_text(encoding="utf-8"))
    FAULTS[key](config)
    path = tmp_path / "lifecycle.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    with pytest.raises(work_item_schema.ContractError) as refused:
        load_fixture(monkeypatch, path)
    assert f"`{key}`" in str(refused.value)


def test_ac2_a_missing_or_unparseable_file_is_refused_by_name(monkeypatch, tmp_path: Path) -> None:
    # enforced-loop/AC-2
    path = tmp_path / "lifecycle.json"
    for text in (None, "{not json", "[]"):
        if text is not None:
            path.write_text(text, encoding="utf-8")
        with pytest.raises(work_item_schema.ContractError, match="lifecycle.json"):
            load_fixture(monkeypatch, path)


# The moves the gate allowed before this track. Track A changes this table on purpose, with the gate that reads the rest.
EDGES_BEFORE = [["draft", "spec-locked"], ["spec-locked", "draft"], ["spec-locked", "building"], ["building", "shipped"],
                ["draft", "killed"], ["spec-locked", "killed"], ["building", "killed"], ["shipped", "killed"]]
PROMOTIONS = [[s, "promoted"] for s in ("draft", "spec-locked", "building", "shipped")]


@pytest.mark.parametrize("item_type", ["feature", "bugfix", "research", "experiment"])
def test_ac2_todays_gate_allows_exactly_the_moves_it_allowed_before(item_type: str) -> None:
    # enforced-loop/AC-2 (answer B6)
    def allowed(frm: str, to: str) -> bool:
        return spec_gate.move_allowed(frm, to, item_type, merging=False)

    assert allowed("draft", "spec-locked") and allowed("spec-locked", "draft")
    edges = EDGES_BEFORE + (PROMOTIONS if item_type == "experiment" else [])
    states = lp().load_config().states
    assert [[a, b] for a, b in itertools.permutations(states, 2) if allowed(a, b)] == \
        [[a, b] for a, b in itertools.permutations(states, 2) if [a, b] in edges]
    assert all("reviewed" not in spec_gate.reachable(s, item_type) for s in states if s != "reviewed")
    assert lp().load_config().loop.from_ is None, "track F ships switched off"


def test_ac2_the_frozen_target_opens_the_direct_lock_only_off_the_loop(monkeypatch) -> None:
    # enforced-loop/AC-2 (contracts C1, directEdges)
    load_fixture(monkeypatch, FIXTURES / "lifecycle-valid.json")
    on, off = (lp().edges_for("feature", on_loop=flag) for flag in (True, False))
    assert ["draft", "spec-locked"] not in on and ["draft", "spec-locked"] in off
    assert ["draft", "reviewed"] in on and ["draft", "reviewed"] in off
    assert ["draft", "promoted"] in lp().edges_for("experiment", on_loop=True) and ["draft", "promoted"] not in on


def test_ac2_the_front_matter_takes_the_counts_and_surfaces() -> None:
    # enforced-loop/AC-2 (contracts C2)
    counts = {"happy_paths": 2, "components": 1, "service_contract": False}
    v3 = work_item_schema.read_v3(readme(fm={"size": json.dumps(counts), "surfaces": "[page]"}))
    assert (v3.size, v3.surfaces) == (counts, ["page"])
    assert work_item_schema.read_v3(readme()).size is None
    for bad in ({"size": "M"}, {"size": "{happy_paths: 2}"}, {"surfaces": "[screen]"}):
        with pytest.raises(work_item_schema.V3Refusal):
            work_item_schema.read_v3(readme(fm=bad))


def test_ac2_a_lens_names_only_surfaces_the_front_matter_accepts() -> None:
    # enforced-loop/AC-2
    accepted = json.loads((CONTRACTS / "work-item.v3.json").read_text(encoding="utf-8"))["$defs"]["surface"]["enum"]
    lenses = lp().load_config().loop.review.lenses.values()
    assert {s for lens in lenses for s in lens.surfaces or ()} == set(accepted)


# ---------------------------------------------------------------- AC-3: triage

IMPACTS = ("low", "high", "severe")
BLOCKS = {(True, "severe", True), (True, "severe", False), (True, "high", True)}


@pytest.mark.parametrize("likely,impact,widespread", itertools.product((True, False), IMPACTS, (True, False)))
def test_ac3_every_combination_equals_the_table(likely: bool, impact: str, widespread: bool) -> None:
    # enforced-loop/AC-3
    expected = "blocks" if (likely, impact, widespread) in BLOCKS else "amendment" if likely else "backlog"
    assert lp().triage(lp().Finding(likely=likely, impact=impact, widespread=widespread)) == expected


def test_ac3_an_impact_outside_the_scale_is_refused_not_triaged() -> None:
    # enforced-loop/AC-3
    with pytest.raises(ValueError, match="impact"):
        lp().Finding(likely=True, impact="critical", widespread=False)


# ---------------------------------------------------------------- the tag parser and the record contract (C4, C5)

def test_a_well_formed_tag_is_read_and_only_the_first_line_counts() -> None:
    # enforced-loop/AC-2 (contracts C5; the dispatch rule over it is AC-8, track B)
    tag = lp().parse_tag("[design-review:adversarial D:/repo/SaaS/My App/docs/work/my-item]\r\nReview it.")
    assert (tag.mode, tag.lens, tag.item) == ("design-review", "adversarial", "D:/repo/SaaS/My App/docs/work/my-item")
    assert lp().parse_tag("[build D:\\repo\\x\\docs\\work\\my-item\\]").item == "D:/repo/x/docs/work/my-item"
    assert lp().parse_tag("[none]") == lp().Tag("none", None, None)


@pytest.mark.parametrize("body,fault", [
    ("", "first line"), ("Review it.\n[build D:/r/docs/work/a]", "first line"),
    ("please [build D:/r/docs/work/a]", "first line"), ("[build D:/r/docs/work/a] now", "first line"),
    ("[ship D:/r/docs/work/a]", "mode `ship`"), ("[design-review review-records]", "needs a lens"),
    ("[design-review D:/r/docs/work/a]", "needs a lens"), ("[design-review:taste D:/r/docs/work/a]", "lens `taste`"),
    ("[build:security D:/r/docs/work/a]", "takes no lens"), ("[build docs/work/a]", "absolute"),
    ("[build D:/r/docs/work/a/README.md]", "absolute"), ("[build D:/r/docs/work/..]", "absolute"),
    ("[build D:/r/docs/work/a D:/r/docs/work/b]", "one work item"), ("[build]", "absolute"),
    ("[none D:/r/docs/work/a]", "takes no item"),
])
def test_a_tag_look_alike_is_refused_naming_the_fault(body: str, fault: str) -> None:
    # enforced-loop/AC-2 (contracts C5)
    with pytest.raises(lp().TagProblem, match=fault):
        lp().parse_tag(body)


def front_matter(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8").split("---")[1])


@pytest.mark.parametrize("name,valid", [
    ("record-design-logged.md", True), ("record-spec-approval.md", True), ("record-round-void.md", True),
    ("record-mislabelled.md", True),  # its content, not its shape, is the fault: the writer refuses it (AC-6)
    ("record-spec-approval-no-words.md", False),
])
def test_the_record_fixtures_against_the_record_schema(name: str, valid: bool) -> None:
    # enforced-loop/AC-2 (contracts C4)
    assert review_record.validator().is_valid(front_matter(FIXTURES / name)) is valid


@pytest.mark.parametrize("name,change", [
    ("record-spec-approval.md", {"words_checked": False}), ("record-spec-approval.md", {"channel": "telefi"}),
    ("record-spec-approval.md", {"verdict": "fix-first"}), ("record-spec-approval.md", {"reviewer": "someone"}),
    ("record-round-void.md", {"verdict": "pass"}), ("record-round-void.md", {"reason": ""}),
    ("record-design-logged.md", {"owner_words": "yes"}), ("record-design-logged.md", {"reason": "x"}),
    ("record-design-logged.md", {"findings": [{"id": "F-1"}]}),
])
def test_a_record_may_not_borrow_or_weaken_the_keys_of_its_kind(name: str, change: dict) -> None:
    # enforced-loop/AC-2 (contracts C4)
    assert not review_record.validator().is_valid({**front_matter(FIXTURES / name), **change})


def test_every_committed_record_stays_valid() -> None:
    # enforced-loop/AC-2 (contracts C4: additive). Tracked files only: another session's unfiled draft is not a record yet.
    listed = review_record.git(CLAUDE, "ls-files", "docs/work/*/reviews/*.md").split()
    records = sorted(CLAUDE / name for name in listed)
    assert len(records) > 20
    assert [p.name for p in records if not review_record.validator().is_valid(front_matter(p))] == []


def test_the_triage_words_of_a_record_are_the_words_of_the_rules() -> None:
    # enforced-loop/AC-3: two files must spell them, so this pins them together
    finding = review_record.schema()["properties"]["findings"]["items"]["properties"]
    assert finding["impact"]["enum"] == list(lp().IMPACTS) and finding["result"]["enum"] == list(lp().RESULTS)


PRIVATE_KEYS = {"cwd", "session_id", "transcript_path"}


def keys_of(value: object) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for v in value.values() for k in keys_of(v)}
    return {k for v in value for k in keys_of(v)} if isinstance(value, list) else set()


def test_the_dispatch_fixture_carries_no_private_field_and_only_tags_that_parse() -> None:
    # enforced-loop/AC-2 (To consider N2)
    calls = json.loads((FIXTURES / "dispatch-three-reviews.json").read_text(encoding="utf-8"))["calls"]
    assert not keys_of(calls) & PRIVATE_KEYS
    for call in calls:
        assert call["tag"] is None or lp().parse_tag(call["tag"]).item
        with pytest.raises(lp().TagProblem):
            lp().parse_tag(call["body"])
