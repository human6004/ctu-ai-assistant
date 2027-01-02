"""Read immutable content-addressed files, never client-supplied paths."""

import re
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile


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


def store(root: Path, data: bytes) -> str:
    digest = sha256(data).hexdigest()
    # Publish only complete blobs. Never replace an existing source, even during recovery.
    with NamedTemporaryFile(dir=root, delete_on_close=False) as temp:
        temp.write(data)
        temp.close()
        try:
            (root / digest).hardlink_to(temp.name)
        except FileExistsError:
            read(root, digest)
    return digest


def discard(root: Path, digest: str) -> None:
    if not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError
    (root / digest).unlink(missing_ok=True)
    cache = root / ("import-" + digest)
    if cache.is_dir() and not cache.is_symlink():
        for path in cache.iterdir():
            path.unlink(missing_ok=True)
        cache.rmdir()


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return fields
