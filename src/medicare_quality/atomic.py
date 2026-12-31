"""Publish complete new files using same-filesystem, exclusive hard links."""

import os
import tempfile
from pathlib import Path


def write_new(path, content):
    """Readers see complete bytes. Existing targets win even under races."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
