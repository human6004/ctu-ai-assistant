"""Read immutable content-addressed files, never client-supplied paths."""

import re
from hashlib import sha256
from pathlib import Path


def read(root: Path, digest: str) -> bytes:
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError
    path = root / digest
    if path.is_symlink() or not path.is_file():
        raise FileNotFoundError
    data = path.read_bytes()
    if sha256(data).hexdigest() != digest:
        raise ValueError
    return data
