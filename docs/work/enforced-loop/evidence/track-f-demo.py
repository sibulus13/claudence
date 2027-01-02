"""Track F demo: size, tier, lenses and one triage of real items. Flags and criteria are read from each README; the counts
are arguments, because no item states them yet.

    python track-f-demo.py <item>=<happy paths>,<components>,<service contract yes|no>[,<surface>...] ...
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "scripts"))
import loop  # noqa: E402
import spec_v3  # noqa: E402
import work_item_schema  # noqa: E402

live = spec_v3.live_of((ROOT / "CLAUDE.md").read_text(encoding="utf-8"))
for arg in sys.argv[1:]:
    item, _, stated = arg.partition("=")
    paths, components, contract, *surfaces = stated.split(",")
    text = (ROOT / "docs" / "work" / item / "README.md").read_text(encoding="utf-8")
    v3 = work_item_schema.read_v3(text)
    flags, acs = spec_v3.effective_flags(v3, live), spec_v3.ac_count(text, v3)
    counts = loop.SizeCounts(happy_paths=paths, components=components, service_contract=contract)
    size = loop.size_of(counts, flags, acs)
    print(f"{item}: {paths} happy path(s), {components} component(s), service contract {contract}, {acs} criteria, "
          f"flags {', '.join(flags) or 'none'}, surfaces {', '.join(surfaces) or 'none'}")
    print(f"  size {size}, tier {loop.load_config().loop.tier[size]} (declared {v3.tier}), "
          f"lenses {', '.join(sorted(loop.required_lenses(size, flags, surfaces)))}")
finding = loop.Finding(likely=True, impact="severe", widespread=False)
print(f"triage: likely yes, impact severe, widespread no -> {loop.triage(finding)}")
