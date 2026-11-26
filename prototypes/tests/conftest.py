import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
from stack import Stack  # noqa: E402


@pytest.fixture(params=["monolith", "multi-service"])
def stack(request, tmp_path):
    """The same tests run once against each variant."""
    s = Stack(request.param, tmp_path)
    s.start_all()
    yield s
    s.stop_all()


@pytest.fixture
def multi(tmp_path):
    """Only the multi-service variant (for its extra failure test)."""
    s = Stack("multi-service", tmp_path)
    s.start_all()
    yield s
    s.stop_all()
