import shutil
import sys
import tempfile
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
for p in (REPO / "kb", REPO / "scripts", REPO / "hooks", REPO.parent / "lib"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    """Each test has its own KB and home; none reaches real data, the network, a model or the embedding daemon."""
    vs = Path(tempfile.mkdtemp(prefix="tvs", dir="/tmp"))  # unix socket paths must stay short on macOS
    for k, v in {"TRON_HOME": tmp_path / "home", "TRON_KB_DB": tmp_path / "kb.sqlite",
                 "TRON_KB_EXPORT": tmp_path / "export", "TRON_KB_VECTORS": tmp_path / "kb.vectors.sqlite",
                 "TRON_RUNS": tmp_path / "runs", "TRON_KB_EMBED": "0", "VECSTORE_HOME": vs,
                 "VECSTORE_DISABLE": "1"}.items():
        monkeypatch.setenv(k, str(v))
    monkeypatch.delenv("TRON_UNATTENDED", raising=False)
    yield tmp_path
    shutil.rmtree(vs, ignore_errors=True)


@pytest.fixture
def fake_embed(monkeypatch):
    monkeypatch.delenv("VECSTORE_DISABLE", raising=False)
    from vecstore.daemon import FakeEncoder
    return FakeEncoder().encode
