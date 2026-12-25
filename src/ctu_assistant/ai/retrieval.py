"""Read-only retrieval tools with Pydantic schema checks, budget limits, and read-back."""

from __future__ import annotations

import asyncio
import math
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date
from time import monotonic
from typing import Any

from neo4j import Driver
from neo4j.exceptions import DriverError, Neo4jError
from pydantic import BaseModel, ConfigDict, Field

from ctu_assistant.graph import queries
from ctu_assistant.models import EmbeddingPort

from .public import GraphRelease


class SourceUnavailableError(Exception):
    """Required graph target or required embedding port is unavailable or mismatched."""


class BudgetExceededError(Exception):
    """Shared tool/model/deadline budget for one run was exhausted."""


@dataclass
class Budget:
    """Per-run execution bounds checked before every tool and model call."""

    max_tool_calls: int = 6
    max_model_calls: int = 6
    max_regenerations: int = 1
    max_candidates: int = 5
    max_context_tokens: int = 16384
    max_output_tokens: int = 512
    deadline_seconds: float = 30.0
    tool_calls: int = 0
    model_calls: int = 0
    regenerations: int = 0
    started: float = field(default_factory=monotonic)

    def remaining_seconds(self) -> float:
        remaining = self.deadline_seconds - (monotonic() - self.started)
        if remaining <= 0:
            raise BudgetExceededError("deadline_exceeded")
        return remaining

    def consume_tool(self) -> None:
        self.remaining_seconds()
        if self.tool_calls >= self.max_tool_calls:
            raise BudgetExceededError("max_tool_calls")
        self.tool_calls += 1

    def consume_model(self, *contents: str) -> None:
        self.remaining_seconds()
        # Conservative input bound for the trial ports until a model tokenizer is available.
        if sum(len(text.encode("utf-8")) for text in contents) > self.max_context_tokens:
            raise BudgetExceededError("max_context_tokens")
        if self.model_calls >= self.max_model_calls:
            raise BudgetExceededError("max_model_calls")
        self.model_calls += 1


class ExactLookupInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    document_number: str = Field(min_length=1, max_length=128)
    unit_labels: tuple[str, ...] = Field(min_length=1, max_length=12)
    as_of: date
    limit: int = Field(default=5, ge=1, le=20)


class VectorSearchInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    as_of: date
    top_k: int = Field(default=5, ge=1, le=20)


class ReadVersionsInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version_ids: tuple[str, ...] = Field(min_length=1, max_length=20)
    as_of: date


@dataclass(frozen=True)
class EvidenceItem:
    doc_id: str
    doc_number: str | None
    doc_title: str
    doc_issuer: str
    unit_id: str
    unit_path: str
    version_id: str
    valid_from: str
    valid_to: str | None
    quote: str
    fragment_id: str
    source_sha256: str
    page: int
    offset: int
    length: int
    source_ref: str
    release_id: str


def valid_vector(vector: object, dimension: int) -> bool:
    return (
        isinstance(vector, list)
        and len(vector) == dimension
        and all(type(v) in (float, int) and math.isfinite(v) for v in vector)
        and any(vector)
    )


def _is_valid_at(valid_from: str | None, valid_to: str | None, as_of: date) -> bool:
    if not valid_from:
        return False
    day = as_of.isoformat()
    return valid_from <= day and (valid_to is None or day < valid_to)


def _row_to_evidence(row: dict[str, Any], release_id: str) -> EvidenceItem:
    if row.get("release_id") != release_id:
        raise SourceUnavailableError("release_mismatch")
    text = row.get("text")
    fragment_text = row.get("fragment_text")
    valid_from = row.get("valid_from")
    sha256 = row.get("source_sha256")
    fragment_id = row.get("fragment_id")
    version_id = row.get("version_id")
    doc_id = row.get("doc_id")
    doc_title = row.get("doc_title")
    doc_issuer = row.get("doc_issuer")
    unit_id = row.get("unit_id")
    unit_path = row.get("unit_path")
    page = row.get("page")
    offset = row.get("offset")
    length = row.get("length")
    if (
        not isinstance(text, str)
        or not text
        or text != fragment_text
        or not isinstance(valid_from, str)
        or not isinstance(sha256, str)
        or not sha256
        or not isinstance(fragment_id, str)
        or not isinstance(version_id, str)
        or not isinstance(doc_id, str)
        or not isinstance(doc_title, str)
        or not isinstance(doc_issuer, str)
        or not isinstance(unit_id, str)
        or not isinstance(unit_path, str)
        or not isinstance(page, int)
        or not isinstance(offset, int)
        or not isinstance(length, int)
        or length != len(text.encode("utf-8"))
        or page < 1
        or offset < 0
    ):
        raise SourceUnavailableError("invalid_source_fragment")
    source_ref = f"{sha256}#page={page}&offset={offset}&length={length}&fragment={fragment_id}"
    return EvidenceItem(
        doc_id=doc_id,
        doc_number=row.get("doc_number"),
        doc_title=doc_title,
        doc_issuer=doc_issuer,
        unit_id=unit_id,
        unit_path=unit_path,
        version_id=version_id,
        valid_from=valid_from,
        valid_to=row.get("valid_to"),
        quote=text,
        fragment_id=fragment_id,
        source_sha256=sha256,
        page=page,
        offset=offset,
        length=length,
        source_ref=source_ref,
        release_id=release_id,
    )


class Retriever:
    """Read-only retrieval bound strictly to the pinned active Graph Release."""

    def __init__(
        self,
        graphs: Mapping[str, Driver] | None = None,
        embeddings: EmbeddingPort | None = None,
    ) -> None:
        self.graphs = graphs or {}
        self.embeddings = embeddings

    def _driver(self, release: GraphRelease) -> Driver:
        driver = self.graphs.get(release.target)
        if driver is None:
            raise SourceUnavailableError("graph_target_unavailable")
        return driver

    @staticmethod
    async def _read(
        budget: Budget, query: Callable[[float], list[dict[str, Any]]]
    ) -> list[dict[str, Any]]:
        budget.consume_tool()
        timeout = min(10.0, budget.remaining_seconds())
        try:
            async with asyncio.timeout(timeout):
                return await asyncio.to_thread(query, timeout)
        except (
            queries.ReleaseUnavailableError,
            Neo4jError,
            DriverError,
            OSError,
            TimeoutError,
        ) as exc:
            raise SourceUnavailableError("graph_query_failed") from exc

    async def exact_lookup(
        self,
        release: GraphRelease,
        *,
        document_number: str,
        unit_labels: tuple[str, ...],
        as_of: date,
        budget: Budget,
    ) -> list[EvidenceItem]:
        args = ExactLookupInput(
            document_number=document_number,
            unit_labels=unit_labels,
            as_of=as_of,
            limit=budget.max_candidates,
        )
        driver = self._driver(release)
        rows = await self._read(
            budget,
            lambda timeout: queries.exact_lookup(
                driver,
                release_id=str(release.release_id),
                document_number=args.document_number,
                unit_labels=list(args.unit_labels),
                as_of=args.as_of.isoformat(),
                limit=args.limit,
                timeout=timeout,
            ),
        )

        items: list[EvidenceItem] = []
        seen_versions: set[str] = set()
        for row in rows:
            ev = _row_to_evidence(row, str(release.release_id))
            if ev.version_id not in seen_versions and _is_valid_at(
                ev.valid_from, ev.valid_to, args.as_of
            ):
                seen_versions.add(ev.version_id)
                items.append(ev)
        return items

    async def vector_search(
        self,
        release: GraphRelease,
        *,
        query: str,
        as_of: date,
        budget: Budget,
    ) -> list[EvidenceItem]:
        args = VectorSearchInput(query=query, as_of=as_of, top_k=budget.max_candidates)
        driver = self._driver(release)
        if self.embeddings is None or self.embeddings.profile != release.embedding:
            raise SourceUnavailableError("embedding_unavailable_or_mismatch")
        budget.consume_tool()
        timeout = min(10.0, budget.remaining_seconds())
        try:
            async with asyncio.timeout(timeout):
                vectors = await asyncio.to_thread(self.embeddings.embed, [args.query])
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            raise SourceUnavailableError("embedding_failed") from exc

        if (
            not isinstance(vectors, list)
            or len(vectors) != 1
            or not valid_vector(vectors[0], release.embedding.dimension)
        ):
            raise SourceUnavailableError("invalid_query_vector")

        hits = await self._read(
            budget,
            lambda timeout: queries.vector_search(
                driver,
                release_id=str(release.release_id),
                vector=[float(x) for x in vectors[0]],
                top_k=args.top_k,
                timeout=timeout,
            ),
        )

        ordered_units = list(dict.fromkeys(hit["unit_id"] for hit in hits))
        if not ordered_units:
            return []

        rows = await self._read(
            budget,
            lambda timeout: queries.read_unit_evidence(
                driver,
                release_id=str(release.release_id),
                unit_ids=ordered_units,
                as_of=args.as_of.isoformat(),
                timeout=timeout,
            ),
        )

        by_unit: dict[str, EvidenceItem] = {}
        for row in rows:
            ev = _row_to_evidence(row, str(release.release_id))
            if ev.unit_id not in by_unit and _is_valid_at(ev.valid_from, ev.valid_to, args.as_of):
                by_unit[ev.unit_id] = ev
        return [by_unit[uid] for uid in ordered_units if uid in by_unit]

    async def read_versions(
        self,
        release: GraphRelease,
        *,
        version_ids: tuple[str, ...],
        as_of: date,
        budget: Budget,
    ) -> dict[str, tuple[EvidenceItem, bool]]:
        args = ReadVersionsInput(version_ids=version_ids, as_of=as_of)
        driver = self._driver(release)
        rows = await self._read(
            budget,
            lambda timeout: queries.read_version_evidence(
                driver,
                release_id=str(release.release_id),
                version_ids=list(args.version_ids),
                as_of=args.as_of.isoformat(),
                timeout=timeout,
            ),
        )

        result: dict[str, tuple[EvidenceItem, bool]] = {}
        for row in rows:
            ev = _row_to_evidence(row, str(release.release_id))
            active = bool(row.get("active_at_as_of")) and _is_valid_at(
                ev.valid_from, ev.valid_to, args.as_of
            )
            result[ev.version_id] = (ev, active)
        return result
