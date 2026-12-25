"""notify-attention.ps1: when the Stop / permission signal raises a pane's flag.

Runs the real script against a throwaway profile folder. Always `-Silent`, so no
sound is played. Spec: docs/work/terminal-pane-attention/README.md (AC-3, AC-4).
"""
import json
import os
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "telemetry" / "notify-attention.ps1"
PANE = "77"
TIMEOUT_S = 30


def run(tmp_path, payload, reason="stop"):
    env = dict(os.environ, USERPROFILE=str(tmp_path), WEZTERM_PANE=PANE)
    subprocess.run(
        ["powershell.exe", "-NoProfile", "-File", str(SCRIPT), "-Reason", reason, "-Silent"],
        input=json.dumps(payload), text=True, env=env, timeout=TIMEOUT_S, check=True,
    )
    return tmp_path / ".claude" / "workspaces" / "attention" / f"pane-{PANE}.json"


def payload(tasks=None):
    p = {"cwd": "D:/repo/x", "session_id": "s1", "hook_event_name": "Stop"}
    if tasks is not None:
        p["background_tasks"] = tasks
    return p


def test_stop_with_nothing_running_raises_the_flag(tmp_path):
    # terminal-pane-attention/AC-4
    flag = run(tmp_path, payload([]))
    assert json.loads(flag.read_text(encoding="utf-8"))["pane"] == int(PANE)


def test_stop_without_the_field_raises_the_flag(tmp_path):
    # terminal-pane-attention/AC-4
    assert run(tmp_path, payload()).exists()


def test_stop_is_held_while_a_subagent_runs(tmp_path):
    # terminal-pane-attention/AC-3
    flag = run(tmp_path, payload([{"id": "a1", "type": "subagent", "status": "running"}]))
    assert not flag.exists()


def test_stop_is_held_on_an_unknown_status(tmp_path):
    # terminal-pane-attention/AC-3
    flag = run(tmp_path, payload([{"id": "a1", "type": "subagent", "status": "some-new-word"}]))
    assert not flag.exists()


def test_stop_is_held_while_a_workflow_or_teammate_runs(tmp_path):
    # terminal-pane-attention/AC-3
    for kind in ("workflow", "teammate"):
        assert not run(tmp_path, payload([{"id": "w1", "type": kind, "status": "running"}])).exists()


def test_a_finished_subagent_does_not_hold(tmp_path):
    # terminal-pane-attention/AC-4
    assert run(tmp_path, payload([{"id": "a1", "type": "subagent", "status": "completed"}])).exists()


def test_a_running_shell_task_does_not_hold(tmp_path):
    # terminal-pane-attention/AC-4
    assert run(tmp_path, payload([{"id": "b1", "type": "shell", "status": "running"}])).exists()


def test_a_permission_request_is_never_held(tmp_path):
    # terminal-pane-attention/AC-4
    flag = run(tmp_path, payload([{"id": "a1", "type": "subagent", "status": "running"}]), reason="permission")
    assert flag.exists()


def test_a_running_shell_or_monitor_task_delays_the_flag(tmp_path):
    # terminal-pane-attention/AC-6: a script the session waits for wakes it first; a server lets the delay pass
    for kind in ("shell", "monitor"):
        flag = json.loads(run(tmp_path, payload([{"id": "b1", "type": kind, "status": "running"}])).read_text(encoding="utf-8"))
        assert flag["not_before"] > flag["ts"]


def test_a_stop_with_nothing_running_is_not_delayed(tmp_path):
    # terminal-pane-attention/AC-6
    assert "not_before" not in json.loads(run(tmp_path, payload([])).read_text(encoding="utf-8"))


def test_a_new_turn_clears_the_flag(tmp_path):
    # terminal-pane-attention/AC-7
    flag = run(tmp_path, payload([]))
    assert flag.exists()
    assert not run(tmp_path, payload(), reason="clear").exists()


def shell(description):
    return [{"id": "b1", "type": "shell", "status": "running", "description": description, "command": "x"}]


def test_a_running_job_holds_the_flag(tmp_path):
    # terminal-pane-attention/AC-8: a script the work needs; its end wakes the session, and that stop signals
    assert not run(tmp_path, payload(shell("job: run the test suite"))).exists()


def test_a_running_service_neither_holds_nor_delays(tmp_path):
    # terminal-pane-attention/AC-8: a server kept up never ends, so it must not hide the signal
    flag = json.loads(run(tmp_path, payload(shell("Service: dev server on port 3000"))).read_text(encoding="utf-8"))
    assert "not_before" not in flag
