"""Synthetic format only. This adapter ships exclusively with the tests."""

import json
import sys
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from ctu_assistant.worker import run_once


class Manifest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version: str
    records: list[object] = Field(min_length=1)


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def decode(data: bytes, version: str) -> list[object]:
    manifest = Manifest.model_validate_json(data, strict=True)
    # Strict validation checks encoding and depth but silently keeps the last permission.
    json.loads(data, object_pairs_hook=unique_fields)
    if version != manifest.version:
        raise ValueError
    return manifest.records


if __name__ == "__main__":
    if not run_once(sys.stdin.read(), Path(sys.argv[1]), decode):
        raise SystemExit("No job")
