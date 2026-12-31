"""Trusted identity of the previously verified historical snapshot."""

import hashlib
from pathlib import Path

EXPECTED_SHA256 = "01b91e89c0cc1a3ae2f6abb91189a9e38b0e106c2f9453077ee49279a53ef8b9"


def read_verified_snapshot(path):
    """Return verified bytes or fail before parsing any records."""
    content = Path(path).read_bytes()
    actual = hashlib.sha256(content).hexdigest()
    if actual != EXPECTED_SHA256:
        raise ValueError(
            f"Historical snapshot SHA-256 mismatch: expected {EXPECTED_SHA256}, received {actual}"
        )
    return content
