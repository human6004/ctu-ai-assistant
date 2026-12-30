"""One Builder job per invocation. The snapshot adapter is supplied at composition."""

from pathlib import Path

import psycopg
from psycopg.rows import dict_row

from ctu_assistant import registry
from ctu_assistant.builder.intake import Decoder, validate


def run_once(dsn: str, root: Path, decode: Decoder) -> bool:
    with psycopg.connect(dsn, autocommit=True, row_factory=dict_row) as db:
        job = registry.claim(db)
        if not job:
            return False
        report = validate(root, job["snapshot_hash"], job["version"], decode)
        registry.finish(db, job["job_id"], report)
        return True
