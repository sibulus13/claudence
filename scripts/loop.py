"""The enforced loop's pure rules: answers from given facts, no git and no file written (work item enforced-loop).

contracts/work-item.lifecycle.v1.json is the one config file, and `load_config` is its one parser. The record writer, the
move rule and the dispatch check ask this module; the contracts are docs/work/enforced-loop/contracts.md (C1, C5, C7).

Searched scripts/ and contracts/ for a size, tier or triage rule: found spec_v3.computed_tier (criteria and flags to a
tier). `size_of` feeds it with the counts and does not replace it; no size, lens, triage or tag rule existed.
"""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Literal, NamedTuple, get_args

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from pydantic.alias_generators import to_camel

CONFIG_PATH = Path(__file__).resolve().parents[1] / "contracts" / "work-item.lifecycle.v1.json"
ANY = "*"

Size = Literal["S", "M", "L"]
Impact = Literal["low", "high", "severe"]
Result = Literal["blocks", "amendment", "backlog"]
SIZES, IMPACTS, RESULTS = get_args(Size), get_args(Impact), get_args(Result)
Edge = tuple[str, str]


class ContractError(RuntimeError):
    """A contract file is missing, unparseable or invalid. The message is `contract <path> <reason>`."""

    def __init__(self, path: Path, reason: str) -> None:
        super().__init__(f"contract {path.as_posix()} {reason}")


class TagProblem(ValueError):
    """The first line of a brief is not a dispatch tag. The message names the fault."""


# ---------------------------------------------------------------- the config file (contracts C1)

class Shape(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", alias_generator=to_camel)


class Threshold(BaseModel):
    """The lowest count that reaches a size; the keys are the front matter's own (C2)."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    happy_paths: int | None = None
    components: int | None = None
    service_contract: Literal[True] | None = None


class SizeRules(Shape):
    M: Threshold = Field(alias="M")
    L: Threshold = Field(alias="L")
    flag_raises: int
    small_max_acs: int


class Steps(Shape):
    research: bool
    grill: bool
    approval: bool


class Lens(Shape):
    """Needed when every key present holds. `uncounted`: also for an item with no counts, and then alone."""
    sizes: list[Size]
    any_risk: bool = False
    surfaces: list[str] | None = None
    uncounted: bool = False


class ResultReview(Shape):
    types: list[str]
    status: str
    rounds: int


class Review(Shape):
    rounds: int
    result: ResultReview
    retries_per_lens: int
    lenses: dict[str, Lens]


class TriageRow(Shape):
    likely: bool | None = None
    impact: list[Impact] | None = None
    widespread: bool | None = None
    result: Result


class Mode(Shape):
    agents: list[str]
    except_agents: list[str] = []
    statuses: list[str] = []
    lens: bool = False
    before_round: bool = False
    item: bool = True


class Dispatch(Shape):
    tools: dict[str, str | None]
    modes: dict[str, Mode]


class Loop(Shape):
    from_: date | None = Field(alias="from")
    size: SizeRules
    tier: dict[Size, Literal["T1", "T2"]]
    steps: dict[Size, Steps]
    review: Review
    triage: list[TriageRow]
    dispatch: Dispatch


class LoopConfig(Shape):
    comment: str | None = Field(None, alias="$comment")
    version: Literal[1]
    initial: str
    states: list[str] = Field(min_length=1)
    edges: list[Edge]
    type_edges: dict[str, list[Edge]]
    direct_edges: list[Edge]
    loop: Loop


def config_fault(config: LoopConfig) -> str | None:
    """What the types cannot say: every state named is in `states`, and no size or finding is left without an answer."""
    loop = config.loop
    ends = lambda edges: [s for edge in edges for s in edge]  # noqa: E731
    named = {"initial": [config.initial], "edges": ends(config.edges), "directEdges": ends(config.direct_edges),
             "typeEdges": [s for edges in config.type_edges.values() for s in ends(edges)],
             "loop.review.result.status": [loop.review.result.status],
             **{f"loop.dispatch.modes.{name}.statuses": [s for s in mode.statuses if s != ANY]
                for name, mode in loop.dispatch.modes.items()}}
    for key, states in named.items():
        if stray := [s for s in states if s not in config.states]:
            return f"`{key}` names `{stray[0]}`, which `states` does not hold"
    for key, table in ("loop.tier", loop.tier), ("loop.steps", loop.steps):
        if missing := [s for s in SIZES if s not in table]:
            return f"`{key}` has no size {missing[0]}"
    if not loop.triage or loop.triage[-1] != TriageRow(result=loop.triage[-1].result):
        return "`loop.triage` must end with a row that matches every finding"
    return None


def load_config() -> LoopConfig:
    try:
        config = LoopConfig.model_validate(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
    except OSError as e:
        raise ContractError(CONFIG_PATH, f"cannot be read: {e}") from e
    except ValidationError as e:
        first = e.errors()[0]
        raise ContractError(CONFIG_PATH, f"is invalid: `{'.'.join(map(str, first['loc']))}`: {first['msg']}") from e
    except ValueError as e:
        raise ContractError(CONFIG_PATH, f"is not valid JSON: {e}") from e
    if fault := config_fault(config):
        raise ContractError(CONFIG_PATH, f"is invalid: {fault}")
    return config


def edges_for(item_type: str, on_loop: bool) -> list[list[str]]:
    """The status moves open to an item. Only an item that is not on the loop may use `directEdges`."""
    config = load_config()
    edges = [*config.edges, *config.type_edges.get(item_type, []), *([] if on_loop else config.direct_edges)]
    return [list(edge) for edge in edges]


# ---------------------------------------------------------------- size, lenses, triage

class SizeCounts(BaseModel):
    """The counts stated in the front matter (C2)."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    happy_paths: int = Field(ge=1)
    components: int = Field(ge=1)
    service_contract: bool


class Finding(BaseModel):
    """The three answers about one finding (C4)."""
    model_config = ConfigDict(frozen=True, extra="forbid")
    likely: bool
    impact: Impact
    widespread: bool


def size_of(counts: SizeCounts, flags: Sequence[str], ac_count: int) -> str:
    """S, M or L. `flags` are the effective risk flags, the derived `live` included."""
    rules = load_config().loop.size

    def reaches(t: Threshold) -> bool:
        return bool((t.happy_paths and counts.happy_paths >= t.happy_paths)
                    or (t.components and counts.components >= t.components)
                    or (t.service_contract and counts.service_contract))

    rank = 2 if reaches(rules.L) else 1 if reaches(rules.M) or ac_count > rules.small_max_acs else 0
    return SIZES[min(rank + (rules.flag_raises if flags else 0), len(SIZES) - 1)]


def required_lenses(size: str | None, flags: Sequence[str], surfaces: Sequence[str]) -> frozenset[str]:
    """The lenses the one design round needs. `size` is None for an item with no counts, which every v2 item is."""
    lenses = load_config().loop.review.lenses
    if size is None:
        return frozenset(name for name, lens in lenses.items() if lens.uncounted)
    return frozenset(name for name, lens in lenses.items()
                     if size in lens.sizes and (flags or not lens.any_risk)
                     and (lens.surfaces is None or set(lens.surfaces) & set(surfaces)))


def triage(finding: Finding) -> str:
    """The result of the first row that matches; a key the row leaves out matches anything."""
    return next(row.result for row in load_config().loop.triage
                if row.likely in (None, finding.likely) and row.widespread in (None, finding.widespread)
                and (row.impact is None or finding.impact in row.impact))


# ---------------------------------------------------------------- the dispatch tag (contracts C5)

TAG = re.compile(r"\[([a-z-]+)(?::([a-z-]+))?(?: ([^\[\]]+))?\]")
ITEM = re.compile(r"(?:[A-Za-z]:)?/(?:.+/)?docs/work/(?!\.\.?/?$)[\w.-]+/?")


class Tag(NamedTuple):
    mode: str
    lens: str | None
    item: str | None


def parse_tag(body: str) -> Tag:
    """The tag on the first line of a brief; the item comes back with forward slashes and no trailing one."""
    first = body.split("\n", 1)[0].rstrip()
    if not (m := TAG.fullmatch(first)):
        raise TagProblem("the first line must be the dispatch tag alone, such as `[build D:/path/docs/work/my-item]`")
    config = load_config().loop
    mode, lens, item = m.groups()
    if mode not in config.dispatch.modes:
        raise TagProblem(f"unknown mode `{mode}`; the modes are {', '.join(config.dispatch.modes)}")
    rules = config.dispatch.modes[mode]
    if rules.lens and lens is None:
        raise TagProblem(f"mode `{mode}` needs a lens, such as `[{mode}:{next(iter(config.review.lenses))} <item folder>]`")
    if lens is not None and not rules.lens:
        raise TagProblem(f"mode `{mode}` takes no lens")
    if lens is not None and lens not in config.review.lenses:
        raise TagProblem(f"unknown lens `{lens}`; the lenses are {', '.join(config.review.lenses)}")
    if not rules.item:
        if item is not None:
            raise TagProblem(f"mode `{mode}` takes no item")
        return Tag(mode, lens, None)
    path = (item or "").replace("\\", "/")
    if path.count("docs/work/") > 1:
        raise TagProblem("the tag names more than one work item; it takes exactly one work item folder")
    if not ITEM.fullmatch(path):
        raise TagProblem(f"the item must be the absolute folder of one work item, `<repo>/docs/work/<id>`, got `{path}`")
    if path.endswith("/README.md"):
        raise TagProblem(f"the item must be the absolute folder, not its README.md, got `{path}`")
    return Tag(mode, lens, path.rstrip("/"))
