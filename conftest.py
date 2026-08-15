"""Pytest registration for the package-local SCTP test harness."""

import sys
from pathlib import Path


_TEST_ROOT = str(Path(__file__).parent)
sys.path.insert(0, _TEST_ROOT)
try:
    from pysctp_test_peer import sctp_test_peer
finally:
    sys.path.remove(_TEST_ROOT)

__all__ = ["sctp_test_peer"]
