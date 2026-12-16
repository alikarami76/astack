"""Local command jobs on the flynn agent: a job whose kind is listed in config.json "commands" runs that fixed command
(no shell) with the run id as its only argument, streams its log, uploads only the allowed files (never anything in a
cache folder) and ends with one result; any other kind is answered with an error instead of being dropped."""
import base64
import importlib
import io
import sys
import tarfile
from pathlib import Path

import pytest

FLYNN = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FLYNN / "adapters" / "agent"))

SCRIPT = r'''
import pathlib, sys
run = pathlib.Path(sys.argv[1])
for rel in ("results/a.json", "deliverables/p.xlsx", "readouts/20261104T070000/readout.json",
            "readouts/20261104T070000/cache/x.csv", "cache/raw.csv", "manifest.json", "notes.txt"):
    (run / rel).parent.mkdir(parents=True, exist_ok=True)
    (run / rel).write_text("x")
print("input says:", (run / "input.txt").read_text())
for i in range(25):
    print("line", i, flush=True)
sys.exit(int(sys.argv[2]) if len(sys.argv) > 2 else 0)
'''
UPLOAD = ["results/*", "deliverables/*", "readouts/*/readout.json", "manifest.json", "input.txt"]


class FakeServer:
    url, token, ws = "https://desk.example", "fla_test", None

    def __init__(self):
        self.events, self.uploads = [], []

    def send_events(self, job, evs, bid, timeout=10):
        return None                                   # no live connection: the HTTPS path is used

    def post(self, path, body, **kw):
        if path == "/flynn/agent/events":
            self.events += body["events"]
        elif path == "/flynn/agent/run-upload":
            self.uploads.append(body)
        return {"ok": True}

    def result(self):
        return [e for e in self.events if e["t"] == "result"][-1]


@pytest.fixture
def fa(tmp_path, monkeypatch):
    monkeypatch.setenv("FLYNN_AGENT_HOME", str(tmp_path / "agent"))
    import flynn_agent
    mod = importlib.reload(flynn_agent)
    script = tmp_path / "tool.py"
    script.write_text(SCRIPT)
    runs = str(tmp_path / "runs")
    mod.save_config({"url": "https://desk.example", "token": "fla_test", "email": "a@x", "commands": {
        "demo-cmd": {"argv": [sys.executable, str(script), "{run_dir}"], "cwd": str(tmp_path), "runs": runs,
                     "writable": ["input.txt"], "upload": UPLOAD, "upload_target": "demo", "timeout": 60},
        "demo-fail": {"argv": [sys.executable, str(script), "{run_dir}", "3"], "cwd": str(tmp_path), "runs": runs,
                      "writable": ["input.txt"], "upload": UPLOAD, "timeout": 60},
        "demo-slow": {"argv": [sys.executable, "-c", "import time; time.sleep(30)"], "runs": runs, "timeout": 1}}})
    return mod


def members(upload):
    with tarfile.open(fileobj=io.BytesIO(base64.b64decode(upload["tgz"])), mode="r:gz") as tf:
        return sorted(m.name for m in tf.getmembers() if m.isfile())


def test_listed_kind_runs_streams_and_uploads_only_the_allowed_files(fa, tmp_path):
    srv = FakeServer()
    fa.command_job(srv, {"kind": "demo-cmd", "id": "j1", "args": {"run": "2026-11-04-demo"}, "write": {"input.txt": "hello"}})
    kinds = [e["t"] for e in srv.events]
    assert kinds[0] == "started" and kinds[-1] == "result" and "log" in kinds
    lines = [ln for e in srv.events if e["t"] == "log" for ln in e["lines"]]
    assert "input says: hello" in lines and "line 24" in lines
    r = srv.result()
    assert r["ok"] is True and r["code"] == 0 and r["uploaded"] == 5 and r["tail"][-1] == "line 24" and len(r["tail"]) == 20
    assert r["run_dir"] == str(tmp_path / "runs" / "2026-11-04-demo")
    assert srv.uploads[0]["run"] == "2026-11-04-demo" and srv.uploads[0]["target"] == "demo"
    assert members(srv.uploads[0]) == ["deliverables/p.xlsx", "input.txt", "manifest.json",
                                       "readouts/20261104T070000/readout.json", "results/a.json"]
    assert not fa.CMD_RUNNING


def test_cache_folders_never_leave_even_when_a_pattern_matches_them(fa, tmp_path):
    d = tmp_path / "r"
    for rel in ("cache/a.csv", "results/cache/b.csv", "results/ok.json"):
        (d / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / rel).write_text("x")
    assert [p.relative_to(d).as_posix() for p in fa.upload_files(d, ["*"])] == ["results/ok.json"]


def test_unknown_kind_gets_an_error_result(fa):
    srv = FakeServer()
    fa.command_job(srv, {"kind": "rm-everything", "id": "j2", "args": {"run": "2026-11-04-x"}})
    assert len(srv.events) == 1 and srv.events[0]["t"] == "result" and srv.events[0]["ok"] is False
    assert "does not run 'rm-everything' jobs" in srv.events[0]["error"]


def test_handle_job_sends_unlisted_kinds_to_command_job_instead_of_dropping_them(fa, monkeypatch):
    seen = []
    monkeypatch.setattr(fa, "command_job", lambda srv, job: seen.append(job["kind"]))
    monkeypatch.setattr(fa.threading, "Thread",
                        lambda target, args, daemon: type("T", (), {"start": lambda self: target(*args)})())
    fa.handle_job(FakeServer(), None, {"kind": "something-new", "id": "j3"})
    assert seen == ["something-new"]


@pytest.mark.parametrize("args", [{"run": "2026-11-04-x; touch /tmp/pwned"}, {"run": "../../etc"}, {"run": "x"},
                                  {"run": "2026-11-04-ok", "goal": "/etc/passwd"}, {},
                                  {"run": "2026-11-04-ab\n"}, {"run": "\u0662\u0660\u0662\u0666-11-04-ab"}])
def test_only_a_run_id_is_accepted(fa, args, tmp_path):
    srv = FakeServer()
    fa.command_job(srv, {"kind": "demo-cmd", "id": "j4", "args": args, "write": {"input.txt": "x"}})
    assert [e["t"] for e in srv.events] == ["result"] and srv.result()["ok"] is False
    assert not (tmp_path / "runs").exists()


@pytest.mark.parametrize("write", [{"../evil.txt": "x"}, {"manifest.json": "x"}, {"input.txt": 3}, ["input.txt"]])
def test_only_listed_files_may_be_written(fa, write, tmp_path):
    srv = FakeServer()
    fa.command_job(srv, {"kind": "demo-cmd", "id": "j5", "args": {"run": "2026-11-04-ok"}, "write": write})
    assert srv.result()["ok"] is False and "only ['input.txt'] may be written" in srv.result()["error"]
    assert not (tmp_path / "runs").exists()


def test_a_failing_command_reports_its_exit_code_and_last_lines(fa):
    srv = FakeServer()
    fa.command_job(srv, {"kind": "demo-fail", "id": "j6", "args": {"run": "2026-11-04-ff"}, "write": {"input.txt": "y"}})
    r = srv.result()
    assert r["ok"] is False and r["code"] == 3 and r["error"] == "exited 3" and r["tail"][-1] == "line 24"
    assert "target" not in srv.uploads[0]          # no upload_target: the person's own runs folder


def test_a_command_past_its_timeout_is_stopped(fa):
    srv = FakeServer()
    fa.command_job(srv, {"kind": "demo-slow", "id": "j7", "args": {"run": "2026-11-04-ss"}})
    r = srv.result()
    assert r["ok"] is False and "stopped after 1s" in r["error"]


def test_login_keeps_the_commands(fa, monkeypatch):
    monkeypatch.setattr(fa, "prefer_https", lambda srv: None)
    monkeypatch.setattr(fa.Server, "get", lambda self, path, **kw: {"email": "a@x"})
    assert fa.main(["login", "https://desk.example", "fla_" + "n" * 43]) == 0
    assert set(fa.config()["commands"]) == {"demo-cmd", "demo-fail", "demo-slow"}


def test_run_name_patterns_reject_a_trailing_newline_and_unicode_digits():
    import agent_hub
    for rx in (agent_hub.RUN_NAME, importlib.import_module("flynn_agent").RUN_NAME):
        assert rx.match("2026-11-04-ab") and not rx.match("2026-11-04-ab\n") and not rx.match("\u0662\u0660\u0662\u0666-11-04-ab")


def test_a_timeout_also_stops_grandchildren_holding_the_output(fa, tmp_path):
    import time
    fa.save_config({**fa.config(), "commands": {"gc": {
        "argv": [sys.executable, "-c", "import subprocess,time; subprocess.Popen(['sleep','30']); time.sleep(30)"],
        "runs": str(tmp_path / "runs"), "timeout": 1}}})
    srv, t0 = FakeServer(), time.time()
    fa.command_job(srv, {"kind": "gc", "id": "j8", "args": {"run": "2026-11-04-gc"}})
    assert time.time() - t0 < 10 and "stopped after 1s" in srv.result()["error"] and not fa.CMD_RUNNING


def test_a_queued_job_counts_as_running_and_blocks_a_restart(fa, tmp_path):
    import threading
    assert fa.busy(type("W", (), {"job": None})()) is False
    seen = []
    fa._CMD_LOCK.acquire()
    th = threading.Thread(target=fa.command_job, args=(FakeServer(), {"kind": "demo-fail", "id": "q1",
                          "args": {"run": "2026-11-04-qq"}, "write": {"input.txt": "y"}}))
    th.start()
    import time
    for _ in range(50):
        if "q1" in fa.CMD_RUNNING:
            break
        time.sleep(0.05)
    seen.append(fa.busy(type("W", (), {"job": None})()))
    fa._CMD_LOCK.release()
    th.join(30)
    assert seen == [True] and not fa.CMD_RUNNING


def test_symlinks_are_never_uploaded(fa, tmp_path):
    d, out = tmp_path / "r", tmp_path / "outside"
    (d / "results").mkdir(parents=True)
    out.mkdir()
    (out / "secret.json").write_text("s")
    (d / "results" / "ok.json").write_text("x")
    (d / "results" / "link.json").symlink_to(out / "secret.json")
    (d / "linked").symlink_to(out, target_is_directory=True)
    assert [p.relative_to(d).as_posix() for p in fa.upload_files(d, ["*"])] == ["results/ok.json"]


def test_a_malformed_commands_config_answers_with_an_error(fa):
    fa.save_config({"url": "https://desk.example", "token": "fla_test", "commands": ["x"]})
    srv = FakeServer()
    fa.command_job(srv, {"kind": "demo-cmd", "id": "j9", "args": {"run": "2026-11-04-ok"}})
    assert srv.result()["ok"] is False
