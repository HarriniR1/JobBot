import pytest


@pytest.fixture(autouse=True)
def _no_apply_session(monkeypatch):
    """Tests use the shared work/apply/current.json and claim.json unless a test sets a session id itself
    (running pytest from inside an apply session must not change the paths)."""
    monkeypatch.delenv("JOBBOT_APPLY_SESSION", raising=False)
