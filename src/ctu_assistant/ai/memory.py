"""Encrypted LangGraph checkpoint persistence in PostgreSQL schema `ai`."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from secrets import token_bytes

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.base import (
    ChannelVersions,
    Checkpoint,
    CheckpointMetadata,
    get_serializable_checkpoint_metadata,
)
from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
from langgraph.checkpoint.serde.encrypted import EncryptedSerializer
from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from psycopg import AsyncConnection
from psycopg.conninfo import make_conninfo
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

_CHECKPOINT_AAD = b"ctu-checkpoint-v1"
_CHECKPOINT_CIPHER = "aesgcm"
_HKDF_INFO = b"ctu-ai-checkpoint-v1"

ALLOWED_CHECKPOINT_MODULES: tuple[tuple[str, str], ...] = (
    ("ctu_assistant.models", "EmbeddingProfile"),
    ("ctu_assistant.ai.public", "Answer"),
    ("ctu_assistant.ai.public", "Citation"),
    ("ctu_assistant.ai.public", "CitationDocument"),
    ("ctu_assistant.ai.public", "CitationSource"),
    ("ctu_assistant.ai.public", "CitationVersion"),
    ("ctu_assistant.ai.public", "Claim"),
    ("ctu_assistant.ai.public", "ClarificationRequest"),
    ("ctu_assistant.ai.public", "GraphRelease"),
    ("ctu_assistant.ai.public", "Run"),
    ("ctu_assistant.ai.public", "RunTrace"),
    ("ctu_assistant.ai.public", "UserContext"),
    ("ctu_assistant.ai.planning", "QuestionSlots"),
    ("ctu_assistant.ai.planning", "RouteClassification"),
    ("ctu_assistant.ai.planning", "RouteDecision"),
    ("ctu_assistant.ai.retrieval", "EvidenceItem"),
    ("ctu_assistant.ai.retrieval", "ExternalRef"),
    ("ctu_assistant.ai.retrieval", "ResolvedUnitEvidence"),
    ("ctu_assistant.ai.rules", "AllOf"),
    ("ctu_assistant.ai.rules", "AnyOf"),
    ("ctu_assistant.ai.rules", "ApplicabilityEvaluation"),
    ("ctu_assistant.ai.rules", "ApplicabilityUnitInput"),
    ("ctu_assistant.ai.rules", "AppliedPrecedence"),
    ("ctu_assistant.ai.rules", "ClaimSignal"),
    ("ctu_assistant.ai.rules", "ConditionInput"),
    ("ctu_assistant.ai.rules", "ConflictDetail"),
    ("ctu_assistant.ai.rules", "Decision"),
    ("ctu_assistant.ai.rules", "Exclude"),
    ("ctu_assistant.ai.rules", "FactPredicate"),
    ("ctu_assistant.ai.rules", "FactRequirement"),
    ("ctu_assistant.ai.rules", "OrgRequirement"),
    ("ctu_assistant.ai.rules", "RegulationResolution"),
    ("ctu_assistant.ai.rules", "SourcedFact"),
    ("ctu_assistant.ai.rules", "SubjectRequirement"),
    ("ctu_assistant.ai.rules", "TemporalResolution"),
    ("ctu_assistant.ai.rules", "UsedAssumption"),
    ("ctu_assistant.ai.answer", "DraftClaim"),
    ("ctu_assistant.ai.answer", "EvidenceGap"),
    ("ctu_assistant.ai.answer", "GeneratedDraft"),
    ("ctu_assistant.ai.answer", "VerifiedResult"),
)


def derive_checkpoint_key(message_key: bytes) -> bytes:
    """Derive a domain-separated 32-byte AES-GCM subkey for LangGraph checkpoints."""
    if len(message_key) != 32:
        raise ValueError("Cần khóa mã hóa dài 32 byte.")
    return HKDF(
        algorithm=hashes.SHA256(),
        length=32,
        salt=None,
        info=_HKDF_INFO,
    ).derive(message_key)


class AESGCMCheckpointCipher:
    """Application-level AES-256-GCM cipher for LangGraph EncryptedSerializer."""

    def __init__(self, key: bytes) -> None:
        self._aesgcm = AESGCM(key)

    def encrypt(self, plaintext: bytes) -> tuple[str, bytes]:
        nonce = token_bytes(12)
        return _CHECKPOINT_CIPHER, nonce + self._aesgcm.encrypt(nonce, plaintext, _CHECKPOINT_AAD)

    def decrypt(self, ciphername: str, ciphertext: bytes) -> bytes:
        if ciphername != _CHECKPOINT_CIPHER or len(ciphertext) < 28:
            raise ValueError("Dữ liệu checkpoint mã hóa không hợp lệ.")
        return self._aesgcm.decrypt(ciphertext[:12], ciphertext[12:], _CHECKPOINT_AAD)


def checkpoint_serializer(message_key: bytes) -> EncryptedSerializer:
    inner = JsonPlusSerializer(allowed_msgpack_modules=ALLOWED_CHECKPOINT_MODULES)
    return EncryptedSerializer(AESGCMCheckpointCipher(derive_checkpoint_key(message_key)), inner)


class EncryptedPostgresSaver(AsyncPostgresSaver):
    """AsyncPostgresSaver that moves every channel value into encrypted checkpoint_blobs.

    Stock AsyncPostgresSaver inlines primitive values (`str`, `int`, `float`, `bool`)
    in plaintext inside `checkpoints.checkpoint -> 'channel_values'`. Moving all
    channel values to `checkpoint_blobs` guarantees zero plaintext state in PostgreSQL.
    """

    async def aput(
        self,
        config: RunnableConfig,
        checkpoint: Checkpoint,
        metadata: CheckpointMetadata,
        new_versions: ChannelVersions,
    ) -> RunnableConfig:
        configurable = config["configurable"].copy()
        thread_id = configurable.pop("thread_id")
        checkpoint_ns = configurable.pop("checkpoint_ns")
        checkpoint_id = configurable.pop("checkpoint_id", None)

        copy = checkpoint.copy()
        blob_values = dict(checkpoint["channel_values"])
        copy["channel_values"] = {}
        next_config: RunnableConfig = {
            "configurable": {
                "thread_id": thread_id,
                "checkpoint_ns": checkpoint_ns,
                "checkpoint_id": checkpoint["id"],
            }
        }

        async with self._cursor(pipeline=True) as cur:
            if blob_versions := {k: v for k, v in new_versions.items() if k in blob_values}:
                await cur.executemany(
                    self.UPSERT_CHECKPOINT_BLOBS_SQL,
                    await asyncio.to_thread(
                        self._dump_blobs,
                        thread_id,
                        checkpoint_ns,
                        blob_values,
                        blob_versions,
                    ),
                )
            await cur.execute(
                self.UPSERT_CHECKPOINTS_SQL,
                (
                    thread_id,
                    checkpoint_ns,
                    checkpoint["id"],
                    checkpoint_id,
                    Jsonb(copy),
                    Jsonb(get_serializable_checkpoint_metadata(config, metadata)),
                ),
            )
        return next_config


@asynccontextmanager
async def open_checkpointer(
    dsn: str, *, message_key: bytes, max_size: int = 4
) -> AsyncIterator[EncryptedPostgresSaver]:
    """Open an AsyncConnectionPool scoped to schema `ai` for encrypted checkpoints."""
    ai_dsn = make_conninfo(dsn, options="-c search_path=ai")
    async with AsyncConnectionPool[AsyncConnection[DictRow]](
        ai_dsn,
        min_size=1,
        max_size=max_size,
        kwargs={"autocommit": True, "prepare_threshold": 0, "row_factory": dict_row},
        open=False,
    ) as pool:
        await pool.open(wait=True)
        yield EncryptedPostgresSaver(pool, serde=checkpoint_serializer(message_key))
