"""Read-only 4-channel Hybrid Retrieval, RRF fusion, shared Budget, and read-back."""

from __future__ import annotations

import asyncio
import math
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from time import monotonic
from typing import Any, Literal

from neo4j import Driver
from neo4j.exceptions import DriverError, Neo4jError
from pydantic import BaseModel, ConfigDict, Field

from ctu_assistant.graph import queries
from ctu_assistant.models import EmbeddingPort, RerankerPort

from .public import GraphRelease

type FulltextVariant = Literal["f06", "syllable_only"]

WORD_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
QUOTED_PHRASE = re.compile(r'"([^"]+)"|“([^”]+)”')


class SourceUnavailableError(Exception):
    """Required graph target or required embedding port is unavailable or mismatched."""


class BudgetExceededError(Exception):
    """Shared tool/model/iteration/depth/token/deadline budget for one run was exhausted."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class BudgetConfig:
    """Per-run execution bounds. Only max_graph_depth=1 is fixed; other defaults stay TBD."""

    max_iterations: int = 2
    max_tool_calls: int = 16
    max_model_calls: int = 8
    max_parallel_tasks: int = 4
    max_graph_depth: int = 1
    max_regenerations: int = 1
    max_candidates_per_channel: int = 5
    max_context_tokens: int = 16384
    max_output_tokens: int = 512
    max_clarify_per_turn: int = 1
    deadline_ms: int = 30_000

    def __post_init__(self) -> None:
        if (
            self.max_iterations < 0
            or self.max_tool_calls < 0
            or self.max_model_calls < 0
            or self.max_regenerations < 0
            or self.max_clarify_per_turn < 0
            or self.max_context_tokens < 0
            or self.max_output_tokens < 0
        ):
            raise ValueError("Budget bounds must not be negative.")
        if (
            self.max_parallel_tasks < 1
            or self.max_graph_depth < 1
            or not (1 <= self.max_candidates_per_channel <= 20)
            or self.deadline_ms < 1
        ):
            raise ValueError("Budget positive bounds are out of range.")

    def create(self, *, deadline_seconds: float | None = None) -> Budget:
        ms = (
            min(self.deadline_ms, max(1, int(deadline_seconds * 1000)))
            if deadline_seconds is not None
            else self.deadline_ms
        )
        return Budget(
            max_iterations=self.max_iterations,
            max_tool_calls=self.max_tool_calls,
            max_model_calls=self.max_model_calls,
            max_parallel_tasks=self.max_parallel_tasks,
            max_graph_depth=self.max_graph_depth,
            max_regenerations=self.max_regenerations,
            max_candidates_per_channel=self.max_candidates_per_channel,
            max_context_tokens=self.max_context_tokens,
            max_output_tokens=self.max_output_tokens,
            max_clarify_per_turn=self.max_clarify_per_turn,
            deadline_ms=ms,
        )


@dataclass
class Budget:
    """Shared per-run budget checked before every tool, traversal, iteration, and model call."""

    max_iterations: int = 2
    max_tool_calls: int = 16
    max_model_calls: int = 8
    max_parallel_tasks: int = 4
    max_graph_depth: int = 1
    max_regenerations: int = 1
    max_candidates_per_channel: int = 5
    max_context_tokens: int = 16384
    max_output_tokens: int = 512
    max_clarify_per_turn: int = 1
    deadline_ms: int = 30_000
    iterations: int = 0
    tool_calls: int = 0
    model_calls: int = 0
    regenerations: int = 0
    clarifications: int = 0
    exhausted_reason: str | None = None
    started: float = field(default_factory=monotonic)
    _semaphore: asyncio.Semaphore | None = field(default=None, init=False, repr=False)

    @property
    def semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(max(1, self.max_parallel_tasks))
        return self._semaphore

    def _fail(self, reason: str) -> BudgetExceededError:
        if self.exhausted_reason is None:
            self.exhausted_reason = reason
        return BudgetExceededError(reason)

    def mark_exhausted(self, reason: str) -> None:
        if self.exhausted_reason is None:
            self.exhausted_reason = reason

    def expire_deadline(self) -> BudgetExceededError:
        return self._fail("deadline_ms")

    def is_expired(self) -> bool:
        return (self.deadline_ms / 1000.0) - (monotonic() - self.started) <= 0

    def remaining_seconds(self) -> float:
        remaining = (self.deadline_ms / 1000.0) - (monotonic() - self.started)
        if remaining <= 0:
            raise self._fail("deadline_ms")
        return remaining

    def consume_iteration(self) -> None:
        self.remaining_seconds()
        if self.iterations >= self.max_iterations:
            raise self._fail("max_iterations")
        self.iterations += 1

    def check_graph_depth(self, depth: int) -> None:
        if depth < 1 or depth > self.max_graph_depth:
            raise self._fail("max_graph_depth")

    def consume_tool(self) -> None:
        self.remaining_seconds()
        if self.tool_calls >= self.max_tool_calls:
            raise self._fail("max_tool_calls")
        self.tool_calls += 1

    def consume_model(self, *contents: str, max_output_tokens: int | None = None) -> int:
        self.remaining_seconds()
        # Conservative UTF-8 byte bound until a real local model tokenizer is attached.
        input_cost = sum(len(text.encode("utf-8")) for text in contents)
        if input_cost > self.max_context_tokens:
            raise self._fail("max_context_tokens")
        if self.max_output_tokens <= 0:
            raise self._fail("max_output_tokens")
        requested_out = self.max_output_tokens if max_output_tokens is None else max_output_tokens
        if requested_out <= 0 or requested_out > self.max_output_tokens:
            raise self._fail("max_output_tokens")
        if self.model_calls >= self.max_model_calls:
            raise self._fail("max_model_calls")
        self.model_calls += 1
        return requested_out

    def consume_regeneration(self) -> None:
        self.remaining_seconds()
        if self.regenerations >= self.max_regenerations:
            raise self._fail("max_regenerations")
        self.regenerations += 1

    def consume_clarification(self) -> None:
        self.remaining_seconds()
        if self.clarifications >= self.max_clarify_per_turn:
            raise self._fail("max_clarify_per_turn")
        self.clarifications += 1

    def clarifications_remaining(self) -> int:
        if self.exhausted_reason is not None or self.is_expired():
            return 0
        return max(0, self.max_clarify_per_turn - self.clarifications)

    def retrievals_remaining(self) -> int:
        if self.exhausted_reason is not None or self.is_expired():
            return 0
        if self.tool_calls >= self.max_tool_calls:
            return 0
        return max(0, self.max_iterations - self.iterations)


@dataclass(frozen=True)
class RetrievalConfig:
    """Configurable PROPOSED/EXPERIMENTAL retrieval parameters (MVP baseline by default)."""

    rrf_k: int = 60
    rrf_top_k: int = 5
    fulltext_variant: FulltextVariant = "f06"
    reranker_enabled: bool = False
    traversal_relations: tuple[str, ...] = queries.DEFAULT_TRAVERSAL_RELATIONS

    def __post_init__(self) -> None:
        if self.rrf_k < 1 or self.rrf_top_k < 1:
            raise ValueError("Tham số RRF phải lớn hơn 0.")
        disallowed = [r for r in self.traversal_relations if r not in queries.TRAVERSAL_ALLOWLIST]
        if disallowed:
            raise ValueError(f"Relations outside traversal allowlist: {disallowed}")


class ExactLookupInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    document_number: str = Field(min_length=1, max_length=128)
    unit_labels: tuple[str, ...] = Field(min_length=1, max_length=12)
    as_of: date
    limit: int = Field(default=5, ge=1, le=20)


class HybridSearchInput(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    query: str = Field(min_length=1, max_length=2000)
    as_of: date
    top_k: int = Field(default=5, ge=1, le=20)
    document_numbers: tuple[str, ...] = ()
    unit_labels: tuple[str, ...] = ()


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
    chapter: str | None = None
    parent_article: str | None = None


@dataclass(frozen=True)
class ExternalRef:
    source_doc_id: str
    source_doc_number: str | None
    source_doc_title: str
    source_unit_id: str
    source_unit_path: str
    source_version_id: str
    ref_id: str
    status: Literal["MISSING_DOCUMENT", "UNRESOLVED"]
    target_doc_number: str | None = None
    target_doc_title: str | None = None
    target_unit_location: str | None = None
    reference_text: str | None = None


@dataclass(frozen=True)
class HybridSearchResult:
    evidences: list[EvidenceItem]
    external_refs: list[ExternalRef]
    channels_used: tuple[str, ...]
    candidates_by_channel: dict[str, int]
    fused_unit_count: int
    allowlist_version: str
    fulltext_variant: FulltextVariant
    reranker_used: bool = False
    reranker_fallback: bool = False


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


def build_fulltext_query(query: str, *, variant: FulltextVariant = "f06") -> str | None:
    """Build a Lucene-safe Vietnamese full-text query (F-06: syllable, diacritics, no stop-words, phrase priority)."""
    normalized = unicodedata.normalize("NFC", query)
    # Extract tokens preserving Vietnamese diacritics and stop-words; lowercase prevents Lucene AND/OR/NOT injection.
    tokens = [tok.casefold() for tok in WORD_TOKEN.findall(normalized)][:24]
    if not tokens:
        return None
    if variant == "syllable_only":
        return " OR ".join(dict.fromkeys(tokens))

    clauses: list[str] = []
    seen: set[str] = set()

    def add(clause: str) -> None:
        if clause not in seen:
            seen.add(clause)
            clauses.append(clause)

    # Highest boost for explicit quoted phrases.
    for match in QUOTED_PHRASE.finditer(normalized):
        raw_phrase = match.group(1) or match.group(2) or ""
        phrase_tokens = [tok.casefold() for tok in WORD_TOKEN.findall(raw_phrase)][:8]
        if len(phrase_tokens) >= 2:
            add(f'"{" ".join(phrase_tokens)}"^8')

    # Contiguous n-grams prioritize exact Vietnamese legal terms while keeping individual terms for recall.
    if 2 <= len(tokens) <= 5:
        add(f'"{" ".join(tokens)}"^6')
    for n, boost in ((4, 5), (3, 4), (2, 2)):
        for i in range(len(tokens) - n + 1):
            add(f'"{" ".join(tokens[i : i + n])}"^{boost}')
    for tok in tokens:
        add(tok)
    return " OR ".join(clauses)


def fuse_rrf(
    ranked_lists: Mapping[str, Sequence[tuple[str, str]]],
    *,
    k: int = 60,
    top_k: int = 5,
) -> list[str]:
    """Deduplicate by LegalUnit per channel and fuse ranks with Reciprocal Rank Fusion."""
    scores: dict[str, float] = {}
    best_rank: dict[str, int] = {}
    for entries in ranked_lists.values():
        seen_in_channel: set[str] = set()
        rank = 0
        for unit_id, _ in entries:
            if not unit_id or unit_id in seen_in_channel:
                continue
            seen_in_channel.add(unit_id)
            rank += 1
            scores[unit_id] = scores.get(unit_id, 0.0) + 1.0 / (k + rank)
            if unit_id not in best_rank or rank < best_rank[unit_id]:
                best_rank[unit_id] = rank
    ordered = sorted(scores, key=lambda uid: (-scores[uid], best_rank[uid], uid))
    return ordered[:top_k]


def _extract_ancestors(row: dict[str, Any]) -> tuple[str | None, str | None]:
    chapter: str | None = None
    parent_article: str | None = None
    for prefix in ("parent", "grandparent", "great_grandparent"):
        kind = row.get(f"{prefix}_kind")
        label = row.get(f"{prefix}_label")
        text = row.get(f"{prefix}_text")
        value = (
            text if isinstance(text, str) and text else label if isinstance(label, str) else None
        )
        if not value:
            continue
        label_norm = label.casefold() if isinstance(label, str) else ""
        if chapter is None and (kind == "CHAPTER" or label_norm.startswith("chương ")):
            chapter = value
        elif parent_article is None and (kind == "ARTICLE" or label_norm.startswith("điều ")):
            parent_article = value
    return chapter, parent_article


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
    chapter, parent_article = _extract_ancestors(row)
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
        chapter=chapter,
        parent_article=parent_article,
    )


def _row_to_external_ref(row: dict[str, Any]) -> ExternalRef | None:
    status = row.get("ref_status")
    if status not in ("MISSING_DOCUMENT", "UNRESOLVED"):
        return None
    source_doc_id = row.get("source_doc_id")
    source_doc_title = row.get("source_doc_title")
    source_unit_id = row.get("source_unit_id")
    source_unit_path = row.get("source_unit_path")
    source_version_id = row.get("source_version_id")
    ref_id = row.get("ref_id")
    if (
        not isinstance(source_doc_id, str)
        or not source_doc_id
        or not isinstance(source_doc_title, str)
        or not source_doc_title
        or not isinstance(source_unit_id, str)
        or not source_unit_id
        or not isinstance(source_unit_path, str)
        or not source_unit_path
        or not isinstance(source_version_id, str)
        or not source_version_id
        or not isinstance(ref_id, str)
        or not ref_id
    ):
        return None
    return ExternalRef(
        source_doc_id=source_doc_id,
        source_doc_number=row.get("source_doc_number"),
        source_doc_title=source_doc_title,
        source_unit_id=source_unit_id,
        source_unit_path=source_unit_path,
        source_version_id=source_version_id,
        ref_id=ref_id,
        status=status,
        target_doc_number=row.get("target_doc_number"),
        target_doc_title=row.get("target_doc_title"),
        target_unit_location=row.get("target_unit_location"),
        reference_text=row.get("reference_text"),
    )


class Retriever:
    """Read-only retrieval bound strictly to the pinned active Graph Release."""

    def __init__(
        self,
        graphs: Mapping[str, Driver] | None = None,
        embeddings: EmbeddingPort | None = None,
        *,
        reranker: RerankerPort | None = None,
        config: RetrievalConfig | None = None,
    ) -> None:
        self.graphs = graphs or {}
        self.embeddings = embeddings
        self.reranker = reranker
        self.config = config or RetrievalConfig()

    def _driver(self, release: GraphRelease) -> Driver:
        driver = self.graphs.get(release.target)
        if driver is None:
            raise SourceUnavailableError("graph_target_unavailable")
        return driver

    @staticmethod
    async def _read(
        budget: Budget, query: Callable[[float], list[dict[str, Any]]]
    ) -> list[dict[str, Any]]:
        async with budget.semaphore:
            budget.consume_tool()
            remaining = budget.remaining_seconds()
            timeout = min(10.0, remaining)
            try:
                async with asyncio.timeout(timeout):
                    return await asyncio.to_thread(query, timeout)
            except TimeoutError as exc:
                if remaining <= 10.0:
                    raise budget.expire_deadline() from exc
                budget.remaining_seconds()
                raise SourceUnavailableError("graph_query_failed") from exc
            except (
                queries.ReleaseUnavailableError,
                Neo4jError,
                DriverError,
                OSError,
            ) as exc:
                raise SourceUnavailableError("graph_query_failed") from exc

    async def _embed_query(self, release: GraphRelease, query: str, budget: Budget) -> list[float]:
        if self.embeddings is None or self.embeddings.profile != release.embedding:
            raise SourceUnavailableError("embedding_unavailable_or_mismatch")
        async with budget.semaphore:
            budget.consume_tool()
            remaining = budget.remaining_seconds()
            timeout = min(10.0, remaining)
            try:
                async with asyncio.timeout(timeout):
                    vectors = await asyncio.to_thread(self.embeddings.embed, [query])
            except asyncio.CancelledError:
                raise
            except TimeoutError as exc:
                if remaining <= 10.0:
                    raise budget.expire_deadline() from exc
                budget.remaining_seconds()
                raise SourceUnavailableError("embedding_failed") from exc
            except Exception as exc:
                raise SourceUnavailableError("embedding_failed") from exc
        if (
            not isinstance(vectors, list)
            or len(vectors) != 1
            or not valid_vector(vectors[0], release.embedding.dimension)
        ):
            raise SourceUnavailableError("invalid_query_vector")
        return [float(x) for x in vectors[0]]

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
            limit=budget.max_candidates_per_channel,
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

    async def _read_units_at_as_of(
        self,
        driver: Driver,
        release: GraphRelease,
        ordered_units: Sequence[str],
        as_of: date,
        budget: Budget,
    ) -> list[EvidenceItem]:
        unit_ids = list(ordered_units)
        if not unit_ids:
            return []
        rows = await self._read(
            budget,
            lambda timeout: queries.read_unit_evidence(
                driver,
                release_id=str(release.release_id),
                unit_ids=unit_ids,
                as_of=as_of.isoformat(),
                timeout=timeout,
            ),
        )
        by_unit: dict[str, EvidenceItem] = {}
        for row in rows:
            ev = _row_to_evidence(row, str(release.release_id))
            if ev.unit_id not in by_unit and _is_valid_at(ev.valid_from, ev.valid_to, as_of):
                by_unit[ev.unit_id] = ev
        return [by_unit[uid] for uid in unit_ids if uid in by_unit]

    async def _read_external_refs(
        self,
        driver: Driver,
        release: GraphRelease,
        unit_ids: Sequence[str],
        as_of: date,
        budget: Budget,
    ) -> list[ExternalRef]:
        if not unit_ids:
            return []
        rows = await self._read(
            budget,
            lambda timeout: queries.read_external_references(
                driver,
                release_id=str(release.release_id),
                unit_ids=list(unit_ids),
                as_of=as_of.isoformat(),
                timeout=timeout,
            ),
        )
        refs: list[ExternalRef] = []
        seen: set[str] = set()
        for row in rows:
            parsed = _row_to_external_ref(row)
            if parsed and parsed.ref_id not in seen:
                seen.add(parsed.ref_id)
                refs.append(parsed)
        return refs

    async def _maybe_rerank(
        self, query: str, evidences: list[EvidenceItem], budget: Budget
    ) -> tuple[list[EvidenceItem], bool, bool]:
        """Apply optional EXPERIMENTAL RerankerPort; errors or disabled cleanly keep RRF order."""
        if not self.config.reranker_enabled or self.reranker is None or len(evidences) <= 1:
            return evidences, False, False
        reranker = self.reranker
        remaining = 10.0
        try:
            async with budget.semaphore:
                budget.consume_tool()
                remaining = budget.remaining_seconds()
                timeout = min(10.0, remaining)
                async with asyncio.timeout(timeout):
                    scores = await asyncio.to_thread(
                        reranker.rerank, query, [ev.quote for ev in evidences]
                    )
            if (
                not isinstance(scores, list)
                or len(scores) != len(evidences)
                or not all(type(s) in (float, int) and math.isfinite(s) for s in scores)
            ):
                return evidences, False, True
            order = sorted(range(len(evidences)), key=lambda i: (-float(scores[i]), i))
            return [evidences[i] for i in order], True, False
        except (asyncio.CancelledError, BudgetExceededError):
            raise
        except TimeoutError as exc:
            if remaining <= 10.0:
                raise budget.expire_deadline() from exc
            budget.remaining_seconds()
            return evidences, False, True
        except Exception:  # noqa: BLE001 - AI_PIPELINE §10: reranker failure keeps RRF order
            return evidences, False, True

    async def hybrid_search(
        self,
        release: GraphRelease,
        *,
        query: str,
        as_of: date,
        budget: Budget,
        document_numbers: tuple[str, ...] = (),
        unit_labels: tuple[str, ...] = (),
        top_k: int | None = None,
    ) -> HybridSearchResult:
        """4-channel retrieval (Exact, Vector, Full-text, 1-step Traversal) -> RRF -> readback at as_of."""
        per_channel = budget.max_candidates_per_channel
        args = HybridSearchInput(
            query=query,
            as_of=as_of,
            top_k=per_channel,
            document_numbers=document_numbers,
            unit_labels=unit_labels,
        )
        driver = self._driver(release)
        release_id = str(release.release_id)
        variant = self.config.fulltext_variant
        ft_query = build_fulltext_query(args.query, variant=variant)

        async def run_exact() -> list[tuple[str, str]]:
            if not args.document_numbers and not args.unit_labels:
                return []
            rows = await self._read(
                budget,
                lambda timeout: queries.exact_candidates(
                    driver,
                    release_id=release_id,
                    document_numbers=args.document_numbers,
                    unit_labels=args.unit_labels,
                    top_k=per_channel,
                    timeout=timeout,
                ),
            )
            return [(str(r["unit_id"]), str(r["matched_version_id"])) for r in rows]

        async def run_vector() -> list[tuple[str, str]]:
            vector = await self._embed_query(release, args.query, budget)
            rows = await self._read(
                budget,
                lambda timeout: queries.vector_search(
                    driver,
                    release_id=release_id,
                    vector=vector,
                    top_k=per_channel,
                    timeout=timeout,
                ),
            )
            return [(str(r["unit_id"]), str(r["matched_version_id"])) for r in rows]

        async def run_fulltext() -> list[tuple[str, str]]:
            if not ft_query:
                return []
            rows = await self._read(
                budget,
                lambda timeout: queries.fulltext_search(
                    driver,
                    release_id=release_id,
                    query=ft_query,
                    top_k=per_channel,
                    timeout=timeout,
                ),
            )
            return [(str(r["unit_id"]), str(r["matched_version_id"])) for r in rows]

        exact_hits, vector_hits, fulltext_hits = await asyncio.gather(
            run_exact(), run_vector(), run_fulltext()
        )

        # Seed 1-step allowlisted graph traversal from top units returned by the first three channels.
        seed_units = fuse_rrf(
            {"exact": exact_hits, "vector": vector_hits, "fulltext": fulltext_hits},
            k=self.config.rrf_k,
            top_k=per_channel,
        )
        traversal_hits: list[tuple[str, str]] = []
        if seed_units and self.config.traversal_relations:
            budget.check_graph_depth(1)
            rows = await self._read(
                budget,
                lambda timeout: queries.traverse_one_hop(
                    driver,
                    release_id=release_id,
                    seed_unit_ids=seed_units,
                    relations=self.config.traversal_relations,
                    depth=1,
                    max_depth=budget.max_graph_depth,
                    limit=per_channel,
                    timeout=timeout,
                ),
            )
            traversal_hits = [(str(r["unit_id"]), str(r["matched_version_id"])) for r in rows]

        ranked_lists: dict[str, list[tuple[str, str]]] = {
            "exact": exact_hits,
            "vector": vector_hits,
            "fulltext": fulltext_hits,
            "traversal": traversal_hits,
        }
        channels_used = tuple(name for name, hits in ranked_lists.items() if hits)
        candidates_by_channel = {name: len(hits) for name, hits in ranked_lists.items()}
        fused_limit = top_k if top_k is not None else self.config.rrf_top_k
        fused = fuse_rrf(ranked_lists, k=self.config.rrf_k, top_k=fused_limit)

        evidences = await self._read_units_at_as_of(driver, release, fused, args.as_of, budget)
        evidences, reranker_used, reranker_fallback = await self._maybe_rerank(
            args.query, evidences, budget
        )
        external_refs = await self._read_external_refs(
            driver, release, [ev.unit_id for ev in evidences], args.as_of, budget
        )
        return HybridSearchResult(
            evidences=evidences,
            external_refs=external_refs,
            channels_used=channels_used,
            candidates_by_channel=candidates_by_channel,
            fused_unit_count=len(fused),
            allowlist_version=queries.TRAVERSAL_ALLOWLIST_VERSION,
            fulltext_variant=variant,
            reranker_used=reranker_used,
            reranker_fallback=reranker_fallback,
        )

    async def targeted_retrieve(
        self,
        release: GraphRelease,
        *,
        target: str,
        seed_unit_ids: Sequence[str],
        as_of: date,
        budget: Budget,
        document_numbers: tuple[str, ...] = (),
        unit_labels: tuple[str, ...] = (),
    ) -> HybridSearchResult:
        """Targeted follow-up retrieval triggered by Decision Policy RETRIEVE_MORE."""
        per_channel = budget.max_candidates_per_channel
        driver = self._driver(release)
        release_id = str(release.release_id)
        variant = self.config.fulltext_variant
        seed_list = list(dict.fromkeys(seed_unit_ids))

        ranked_lists: dict[str, list[tuple[str, str]]] = {
            "exact": [],
            "vector": [],
            "fulltext": [],
            "traversal": [],
        }

        # 1. Always try 1-step allowlisted graph traversal from current seed units if depth allows.
        if seed_list and self.config.traversal_relations:
            budget.check_graph_depth(1)
            t_rows = await self._read(
                budget,
                lambda timeout: queries.traverse_one_hop(
                    driver,
                    release_id=release_id,
                    seed_unit_ids=seed_list,
                    relations=self.config.traversal_relations,
                    depth=1,
                    max_depth=budget.max_graph_depth,
                    limit=per_channel,
                    timeout=timeout,
                ),
            )
            ranked_lists["traversal"] = [
                (str(r["unit_id"]), str(r["matched_version_id"])) for r in t_rows
            ]

        # 2. If target is not purely a graph directive, also run targeted Exact + Full-text (+ Vector).
        cleaned_target = target.strip()
        if cleaned_target and not cleaned_target.startswith("graph:"):
            if document_numbers or unit_labels:
                e_rows = await self._read(
                    budget,
                    lambda timeout: queries.exact_candidates(
                        driver,
                        release_id=release_id,
                        document_numbers=document_numbers,
                        unit_labels=unit_labels,
                        top_k=per_channel,
                        timeout=timeout,
                    ),
                )
                ranked_lists["exact"] = [
                    (str(r["unit_id"]), str(r["matched_version_id"])) for r in e_rows
                ]
            ft_query = build_fulltext_query(cleaned_target, variant=variant)
            if ft_query:
                f_rows = await self._read(
                    budget,
                    lambda timeout: queries.fulltext_search(
                        driver,
                        release_id=release_id,
                        query=ft_query,
                        top_k=per_channel,
                        timeout=timeout,
                    ),
                )
                ranked_lists["fulltext"] = [
                    (str(r["unit_id"]), str(r["matched_version_id"])) for r in f_rows
                ]
            seed_set = set(seed_list)
            has_new_exact = any(uid not in seed_set for uid, _ in ranked_lists["exact"])
            if not has_new_exact:
                vector = await self._embed_query(release, cleaned_target, budget)
                v_rows = await self._read(
                    budget,
                    lambda timeout: queries.vector_search(
                        driver,
                        release_id=release_id,
                        vector=vector,
                        top_k=per_channel,
                        timeout=timeout,
                    ),
                )
                ranked_lists["vector"] = [
                    (str(r["unit_id"]), str(r["matched_version_id"])) for r in v_rows
                ]

        channels_used = tuple(name for name, hits in ranked_lists.items() if hits)
        candidates_by_channel = {name: len(hits) for name, hits in ranked_lists.items()}
        seed_set = set(seed_list)
        filtered_lists = {
            name: [(uid, vid) for uid, vid in hits if uid not in seed_set]
            for name, hits in ranked_lists.items()
        }
        fused = fuse_rrf(filtered_lists, k=self.config.rrf_k, top_k=per_channel)
        evidences = await self._read_units_at_as_of(driver, release, fused, as_of, budget)
        all_units = list(dict.fromkeys([*seed_list, *(ev.unit_id for ev in evidences)]))
        external_refs = await self._read_external_refs(driver, release, all_units, as_of, budget)
        return HybridSearchResult(
            evidences=evidences,
            external_refs=external_refs,
            channels_used=channels_used,
            candidates_by_channel=candidates_by_channel,
            fused_unit_count=len(fused),
            allowlist_version=queries.TRAVERSAL_ALLOWLIST_VERSION,
            fulltext_variant=variant,
        )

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
