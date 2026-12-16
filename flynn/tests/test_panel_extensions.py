"""Optional extensions of the chat server (FLYNN_EXTENSIONS) and agent run uploads into an extension's own folder."""
import base64
import importlib.util
import json
import pathlib
import sys
import textwrap
import threading
import urllib.error
import urllib.request

import pytest

FLYNN = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FLYNN / "adapters/penpot/panel"))

EXT = textwrap.dedent('''
    import json, os, pathlib
    PREFIX = "/demo/"
    STARTED = []

    def _dir(email):
        if email != "sara@example.com":
            raise PermissionError("not yours")
        return pathlib.Path(os.environ["DEMO_DIR"])

    def start(hub, upload_targets):
        STARTED.append(hub)
        upload_targets["demo"] = _dir

    def handle(h, method, path, q, me):
        n = int(h.headers.get("Content-Length") or 0)
        body = json.dumps({"method": method, "path": path, "q": q, "who": (me or {}).get("email"),
                           "body": h.rfile.read(n).decode() if n else ""}).encode()
        h.send_response(200 if me else 403)
        h.send_header("Content-Type", "application/json")
        h.send_header("Content-Length", str(len(body)))
        h.end_headers()
        h.wfile.write(body)
''')


@pytest.fixture
def desk(tmp_path, monkeypatch):
    (tmp_path / "ext").mkdir()
    (tmp_path / "ext" / "demo_ext.py").write_text(EXT)
    monkeypatch.syspath_prepend(str(tmp_path / "ext"))
    sys.modules.pop("demo_ext", None)
    monkeypatch.setenv("FLYNN_EXTENSIONS", "demo_ext, missing_ext_xyz")
    monkeypatch.setenv("DEMO_DIR", str(tmp_path / "demo"))
    monkeypatch.setenv("FLYNN_PANEL_STATE", str(tmp_path / "state"))
    monkeypatch.setenv("FLYNN_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("FLYNN_PANEL_CONTEXT", "0")
    monkeypatch.setenv("FLYNN_ENGINE", "remote")
    monkeypatch.setenv("FLYNN_REQUIRE_AUTH", "1")
    monkeypatch.setenv("FLYNN_PUBLIC_URL", "https://desk.example")
    monkeypatch.delenv("FLYNN_DB_URL", raising=False)
    import agent_hub
    import session_auth
    people = {"good-cookie": {"id": "u1", "email": "sara@example.com", "name": "Sara"}}
    monkeypatch.setattr(session_auth, "_fetch_profile", lambda tok: people.get(tok))
    monkeypatch.setattr(agent_hub, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(agent_hub, "HUB", agent_hub.Hub())
    monkeypatch.setattr(agent_hub, "UPLOAD_TARGETS", {})
    spec = importlib.util.spec_from_file_location("panel_server", FLYNN / "adapters/penpot/panel/panel_server.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    srv = mod.make_server(port=0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield mod, f"http://127.0.0.1:{srv.server_port}", tmp_path, agent_hub
    srv.shutdown()


def call(base, path, body=None, cookie=None, token=None):
    h = {"Content-Type": "application/json"}
    if cookie:
        h["Cookie"] = f"auth-token={cookie}"
    if token:
        h["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(base + path, json.dumps(body).encode() if body is not None else None, h,
                                 method="POST" if body is not None else "GET")
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def test_extension_loads_once_and_a_missing_one_is_skipped(desk):
    mod, base, _, hub = desk
    import demo_ext
    assert [m.__name__ for m in mod.EXTENSIONS] == ["demo_ext"] and demo_ext.STARTED == [hub.HUB]
    assert call(base, "/flynn/api/health")[0] == 200


def test_signed_in_requests_reach_the_extension_and_anonymous_ones_get_401(desk):
    _, base, _, _ = desk
    s, b = call(base, "/demo/x?a=1", cookie="good-cookie")
    assert s == 200 and b == {"method": "GET", "path": "/demo/x", "q": {"a": ["1"]}, "who": "sara@example.com", "body": ""}
    assert call(base, "/flynn/demo/x")[0] == 401                 # no session: the gate answers before the extension
    assert call(base, "/flynn/demo/y", body={})[0] == 401
    s, b = call(base, "/demo/y", body={"k": 1}, cookie="good-cookie")
    assert s == 200 and b["method"] == "POST" and json.loads(b["body"]) == {"k": 1}
    assert call(base, "/flynn/api/conversations?file=x")[0] == 401   # every other route keeps the gate


def test_run_upload_into_an_extension_folder(desk):
    _, base, tmp, hub = desk
    src = tmp / "src"
    (src / "results").mkdir(parents=True)
    (src / "results" / "a.json").write_text("{}")
    tgz = base64.b64encode(hub.pack_dir(src)).decode()
    sara, bob = hub.issue("sara@example.com"), hub.issue("bob@example.com")
    s, b = call(base, "/flynn/agent/run-upload", {"run": "2026-11-04-demo", "target": "demo", "tgz": tgz}, token=sara)
    assert s == 200 and b["files"] == 1 and (tmp / "demo" / "2026-11-04-demo" / "results" / "a.json").exists()
    assert call(base, "/flynn/agent/run-upload", {"run": "2026-11-04-demo", "target": "nope", "tgz": tgz}, token=sara)[0] == 404
    assert call(base, "/flynn/agent/run-upload", {"run": "2026-11-04-demo", "target": "demo", "tgz": tgz}, token=bob)[0] == 403
    s, _ = call(base, "/flynn/agent/run-upload", {"run": "2026-11-04-demo", "tgz": tgz}, token=sara)
    assert s == 200 and (tmp / "runs" / "2026-11-04-demo" / "results" / "a.json").exists()


def test_an_extension_marked_public_is_reached_without_a_session(desk):
    import demo_ext
    mod, base, _, _ = desk
    assert call(base, "/demo/x")[0] == 401
    demo_ext.PUBLIC = True
    assert call(base, "/demo/x")[0] == 403          # now the extension's own answer
    assert call(base, "/demo/x", body={})[0] == 403
