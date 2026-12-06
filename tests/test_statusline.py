"""statusline.ps1: one short row; colour only on a value that needs attention."""
import json
import re
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "statusline.ps1"
ANSI = re.compile(r"\x1b\[[0-9;]*m")
YELLOW, RED = "\x1b[33m", "\x1b[31m"


def run(used_pct, **extra):
    payload = {
        "model": {"display_name": "Fable 5.2"},
        "effort": {"level": "high"},
        "cost": {"total_duration_ms": 134 * 60000},
        "context_window": {"used_percentage": used_pct},
        "cwd": str(Path(__file__).parent),
        **extra,
    }
    out = subprocess.run(
        ["powershell.exe", "-NoProfile", "-File", str(SCRIPT)],
        input=json.dumps(payload).encode(), capture_output=True, timeout=30, check=True,
    ).stdout.decode("utf-8")
    return out.splitlines()[0]


def body(row):
    return ANSI.sub("", row).replace(" !retro", "").rstrip(" ·")


def test_row_holds_name_model_effort_uptime_context():
    # statusline-short-row/AC-1
    assert body(run(45, session_name="prio")) == "prio · FB5.2 H · 2h14m · ctx 45%"


def test_healthy_context_has_no_alert_colour():
    # statusline-short-row/AC-2
    row = run(45).split("ctx")[0] + run(45).split("ctx")[1][:4]
    assert YELLOW not in row and RED not in row


def test_context_turns_yellow_then_red_toward_the_limit():
    # statusline-short-row/AC-3
    assert f"{YELLOW}ctx 72%" in run(72)
    assert f"{RED}ctx 94%" in run(94)


def test_bad_input_prints_no_error():
    # statusline-short-row/AC-4
    out = subprocess.run(
        ["powershell.exe", "-NoProfile", "-File", str(SCRIPT)],
        input=b"not json", capture_output=True, timeout=30,
    )
    assert out.returncode == 0 and b"ctx" not in out.stdout and not out.stderr.strip()
