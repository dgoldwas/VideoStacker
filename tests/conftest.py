import os
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from tests import throwaway  # noqa: E402

# Parallel workers (pytest-xdist) share the folder of the run that started them.
_SHARED = os.environ.get("VIDEOSTACKER_TEST_PROFILE")
_PROFILE = Path(_SHARED or tempfile.mkdtemp(prefix="videostacker-tests-"))
throwaway.use(_PROFILE)
os.environ["VIDEOSTACKER_TEST_PROFILE"] = str(_PROFILE)


def pytest_unconfigure() -> None:
    if not _SHARED:
        shutil.rmtree(_PROFILE, ignore_errors=True)


@pytest.fixture(autouse=True)
def private_and_offline(tmp_path, monkeypatch):
    """A fresh profile for each test, and no way to reach GitHub or start an installer."""
    from vs import updates

    monkeypatch.setenv("APPDATA", str(tmp_path / "Roaming"))
    monkeypatch.setattr(updates, "work_folder", lambda: tmp_path / "update")
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda *_a, **_k: pytest.fail("A test tried to go online."))
