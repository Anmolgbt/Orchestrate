import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agent.store import Store  # noqa: E402


@pytest.fixture(scope="session")
def store():
    return Store()
