"""Read-only 4-channel Hybrid Retrieval, RRF fusion, shared Budget, and read-back."""

from __future__ import annotations

import asyncio
import json
import math
import re
import unicodedata
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from time import monotonic
from typing import Any, Literal, cast

from neo4j import Driver
from neo4j.exceptions import DriverError, Neo4jError
from pydantic import BaseModel, ConfigDict, Field

from ctu_assistant.endpoints import Embeddings
from ctu_assistant.graph import queries
from ctu_assistant.models import EmbeddingPort, RerankerPort

from .public import GraphRelease, UserContext
from .rules import (
    AllOf,
    AnyOf,
    ApplicabilityContext,
    ApplicabilityEvaluation,
    ApplicabilityUnitInput,
    AsOfSource,
    ConditionExpr,
    ConditionInput,
    ConditionOp,
    DocumentBasis,
    DocumentClass,
    EffectScope,
    EffectType,
    EvaluatedRegulation,
    Exclude,
    FactPredicate,
    IssuerLevel,
    IssuerScope,
    OrgRequirement,
    PrecedenceRule,
    PrecedenceStrategy,
    ProfileHint,
    RegulationResolution,
    SourcedFact,
    SubjectRequirement,
    TemporalDocument,
    TemporalEffect,
    TemporalResolution,
    TemporalTransition,
    TemporalUnitInput,
    TemporalVersion,
    evaluate_applicability,
    extract_question_applicability,
    resolve_applicable_rules,
    resolve_unit_version,
)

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
    assignment_candidates: int = 0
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
    structured_conditions_enabled: bool = False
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
    note: str | None = None


@dataclass(frozen=True)
class Assignment:
    org_id: str
    name: str
    evidence: EvidenceItem
    companions: tuple[EvidenceItem, ...]


@dataclass(frozen=True)
class ResolvedUnitEvidence:
    resolution: TemporalResolution
    doc_label: str
    unit_label: str
    evidence: EvidenceItem | None = None
    companions: tuple[EvidenceItem, ...] = ()
    system_notes: tuple[str, ...] = ()
    applicability_input: ApplicabilityUnitInput | None = None
    delegation_evidence: EvidenceItem | None = None
    effective_from: date | None = None


@dataclass(frozen=True)
class ExactLookupResult:
    evidences: list[EvidenceItem]
    resolutions: list[ResolvedUnitEvidence]
    required_companions: dict[str, tuple[str, ...]] = field(default_factory=dict)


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
    resolutions: list[ResolvedUnitEvidence] = field(default_factory=list)
    required_companions: dict[str, tuple[str, ...]] = field(default_factory=dict)
    regulation_resolution: RegulationResolution | None = None
    disallowed_version_ids: frozenset[str] = frozenset()
    conflicting_version_ids: frozenset[str] = frozenset()
    conflicting_evidences: list[EvidenceItem] = field(default_factory=list)
    clarify_evidences: list[EvidenceItem] = field(default_factory=list)
    clarify_units: tuple[ApplicabilityUnitInput, ...] = ()
    org_aliases: tuple[tuple[str, str], ...] = ()
    direct_units: frozenset[str] = frozenset()


def valid_vector(vector: object, dimension: int) -> bool:
    return (
        isinstance(vector, list)
        and len(vector) == dimension
        and all(type(v) in (float, int) and math.isfinite(v) for v in vector)
        and any(vector)
    )


def _parse_iso_date(raw: object) -> date | None:
    if isinstance(raw, date):
        return raw
    if isinstance(raw, str) and raw:
        try:
            return date.fromisoformat(raw)
        except ValueError:
            return None
    return None


def _vn_date(raw: date | str | None) -> str:
    parsed = _parse_iso_date(raw)
    return parsed.strftime("%d/%m/%Y") if parsed else ""


def _vn_period(valid_from: str | None, valid_to: str | None) -> str:
    start = _vn_date(valid_from)
    end = _vn_date(valid_to)
    if start and end:
        return f"{start} – {end}"
    return f"từ {start}" if start else "không rõ hiệu lực"


def _format_unknown_note(reason: str | None, target_label: str, as_of: date) -> str:
    day = _vn_date(as_of)
    if reason == "effective_to_boundary_tbd":
        return (
            f"Chưa xác định được hiệu lực của {target_label} tại ngày xét {day} "
            "do trùng biên ngày hết hiệu lực (effective_to) chưa chốt quy ước (TBD)."
        )
    if reason == "undetermined_effect_scope":
        return (
            f"Chưa xác định được hiệu lực của {target_label} tại ngày xét {day} "
            "do tồn tại tác động pháp lý có phạm vi chưa xác định (UNDETERMINED)."
        )
    if reason == "missing_effective_basis":
        return (
            f"Chưa xác định được hiệu lực của {target_label} tại ngày xét {day} "
            "do thiếu căn cứ hiệu lực rõ ràng (bao gồm quy chế kèm quyết định chưa đủ căn cứ kế thừa)."
        )
    return (
        f"Chưa xác định được hiệu lực của {target_label} tại ngày xét {day} "
        "do thiếu hoặc mâu thuẫn dữ liệu nguồn về thời gian hiệu lực."
    )


def _dossier_to_temporal_input(
    row: dict[str, Any],
    *,
    matched_version_ids: tuple[str, ...] = (),
) -> tuple[TemporalUnitInput, dict[str, dict[str, Any]]]:
    prom_doc: TemporalDocument | None = None
    if isinstance(row.get("prom_id"), str) and row["prom_id"]:
        prom_doc = TemporalDocument(
            doc_id=str(row["prom_id"]),
            effective_from=_parse_iso_date(row.get("prom_effective_from")),
            effective_to=_parse_iso_date(row.get("prom_effective_to")),
            basis="OWN",
            has_effective_basis_source=True,
        )
    basis_raw = row.get("doc_basis")
    basis: DocumentBasis = (
        cast(DocumentBasis, basis_raw) if basis_raw in ("OWN", "INHERITED", "UNKNOWN") else "OWN"
    )
    doc = TemporalDocument(
        doc_id=str(row["doc_id"]),
        effective_from=_parse_iso_date(row.get("doc_effective_from")),
        effective_to=_parse_iso_date(row.get("doc_effective_to")),
        basis=basis,
        has_effective_basis_source=bool(row.get("doc_has_effective_basis", True)),
        promulgated_by=prom_doc,
        issued_date=_parse_iso_date(row.get("doc_issued")),
    )

    raw_versions: dict[str, dict[str, Any]] = {}
    versions: list[TemporalVersion] = []
    for item in row.get("versions") or ():
        vid = str(item["version_id"])
        if vid in raw_versions:
            continue
        raw_versions[vid] = item
        has_src = (
            isinstance(item.get("fragment_id"), str)
            and bool(item["fragment_id"])
            and isinstance(item.get("source_sha256"), str)
            and bool(item["source_sha256"])
        )
        versions.append(
            TemporalVersion(
                version_id=vid,
                label=str(item.get("label") or ""),
                effective_from=_parse_iso_date(item.get("valid_from")),
                effective_to=_parse_iso_date(item.get("valid_to")),
                has_source=has_src,
                merged_unverified=bool(item.get("merged_unverified", False)),
            )
        )

    effects: list[TemporalEffect] = []
    seen_effects: set[str] = set()
    for eff in row.get("effects") or ():
        eid = str(eff["effect_id"])
        if eid in seen_effects:
            continue
        seen_effects.add(eid)
        eff_type = eff.get("effect_type")
        scope = eff.get("scope")
        if eff_type not in (
            "AMEND",
            "SUPPLEMENT",
            "REPLACE",
            "REPEAL",
            "EXPIRE",
            "SUSPEND",
            "RESUME",
            "CORRECT",
        ) or scope not in ("DOCUMENT", "UNIT", "UNDETERMINED"):
            continue
        ver_status: Literal["VERIFIED", "PENDING"] = (
            "VERIFIED" if eff.get("verification_status") == "VERIFIED" else "PENDING"
        )
        t_kind = eff.get("target_kind")
        target_kind: Literal["DOCUMENT", "UNIT", "PROMULGATING_DOCUMENT"] = (
            cast(Literal["DOCUMENT", "UNIT", "PROMULGATING_DOCUMENT"], t_kind)
            if t_kind in ("DOCUMENT", "UNIT", "PROMULGATING_DOCUMENT")
            else "UNIT"
        )
        effects.append(
            TemporalEffect(
                effect_id=eid,
                effect_type=cast(EffectType, eff_type),
                scope=cast(EffectScope, scope),
                effective_from=_parse_iso_date(eff.get("effective_from")),
                effective_to=_parse_iso_date(eff.get("effective_to")),
                verification_status=ver_status,
                has_source=bool(eff.get("has_source", False)),
                target_kind=target_kind,
                terminates_version_ids=tuple(
                    str(x) for x in (eff.get("terminates_version_ids") or ()) if x
                ),
                produces_version_ids=tuple(
                    str(x) for x in (eff.get("produces_version_ids") or ()) if x
                ),
                causing_version_id=str(eff["causing_version_id"])
                if eff.get("causing_version_id")
                else None,
            )
        )

    transitions: list[TemporalTransition] = []
    seen_trs: set[str] = set()
    for tr in row.get("transitions") or ():
        rid = str(tr["rule_id"])
        if rid in seen_trs:
            continue
        seen_trs.add(rid)
        transitions.append(
            TemporalTransition(
                rule_id=rid,
                continues_version_id=str(tr["continues_version_id"]),
                source_version_id=str(tr["source_version_id"]),
                before=_parse_iso_date(tr.get("before")),
                effective_from=_parse_iso_date(tr.get("effective_from")),
                effective_to=_parse_iso_date(tr.get("effective_to")),
                source_fragment_id=str(tr["source_fragment_id"])
                if tr.get("source_fragment_id")
                else None,
                has_source=bool(tr.get("has_source", False)),
            )
        )

    unit_input = TemporalUnitInput(
        unit_id=str(row["unit_id"]),
        document=doc,
        versions=tuple(versions),
        effects=tuple(effects),
        transitions=tuple(transitions),
        matched_version_ids=matched_version_ids,
    )
    return unit_input, raw_versions


def _dossier_version_to_evidence(
    dossier: dict[str, Any], ver: dict[str, Any], release_id: str
) -> EvidenceItem:
    merged = {
        "doc_id": dossier.get("doc_id"),
        "doc_number": dossier.get("doc_number"),
        "doc_title": dossier.get("doc_title"),
        "doc_issuer": dossier.get("doc_issuer"),
        "unit_id": dossier.get("unit_id"),
        "unit_path": ver.get("label"),
        "version_id": ver.get("version_id"),
        "valid_from": ver.get("valid_from"),
        "valid_to": ver.get("valid_to"),
        "text": ver.get("text"),
        "release_id": ver.get("release_id"),
        "fragment_id": ver.get("fragment_id"),
        "fragment_text": ver.get("fragment_text"),
        "page": ver.get("page"),
        "offset": ver.get("offset"),
        "length": ver.get("length"),
        "source_sha256": ver.get("source_sha256"),
        "parent_kind": dossier.get("parent_kind"),
        "parent_label": dossier.get("parent_label"),
        "parent_text": dossier.get("parent_text"),
        "grandparent_kind": dossier.get("grandparent_kind"),
        "grandparent_label": dossier.get("grandparent_label"),
        "grandparent_text": dossier.get("grandparent_text"),
        "great_grandparent_kind": dossier.get("great_grandparent_kind"),
        "great_grandparent_label": dossier.get("great_grandparent_label"),
        "great_grandparent_text": dossier.get("great_grandparent_text"),
    }
    return _row_to_evidence(merged, release_id)


def _append_note(existing: str | None, addition: str | None) -> str | None:
    if not addition:
        return existing
    if not existing:
        return addition
    if addition in existing:
        return existing
    return f"{existing} {addition}"


def _parse_condition_expr_obj(obj: object) -> ConditionExpr | None:
    if not isinstance(obj, dict):
        return None
    if "all" in obj and isinstance(obj["all"], list):
        items = [_parse_condition_expr_obj(x) for x in obj["all"]]
        if any(i is None for i in items):
            return None
        return AllOf(tuple(cast(list[ConditionExpr], items)))
    if "any" in obj and isinstance(obj["any"], list):
        items = [_parse_condition_expr_obj(x) for x in obj["any"]]
        if any(i is None for i in items):
            return None
        return AnyOf(tuple(cast(list[ConditionExpr], items)))
    if "exclude" in obj and isinstance(obj["exclude"], dict):
        base = _parse_condition_expr_obj(obj["exclude"].get("base"))
        exc = _parse_condition_expr_obj(obj["exclude"].get("exception"))
        if base is None or exc is None:
            return None
        return Exclude(base=base, exception=exc)
    fact_key = obj.get("fact_key")
    op = obj.get("op")
    value = obj.get("value")
    if (
        isinstance(fact_key, str)
        and fact_key
        and op in ("eq", "neq", "in", "not_in", "gte", "gt", "lte", "lt")
    ):
        if isinstance(value, list) and all(isinstance(v, str) for v in value):
            return FactPredicate(fact_key, cast(ConditionOp, op), tuple(value))
        if isinstance(value, (str, int, float, bool)):
            return FactPredicate(fact_key, cast(ConditionOp, op), value)
    return None


def _parse_condition_expr(raw_json: object) -> ConditionExpr | None:
    if not isinstance(raw_json, str) or not raw_json.strip():
        return None
    try:
        parsed = json.loads(raw_json)
    except ValueError:
        return None
    return _parse_condition_expr_obj(parsed)


def _verified_companion_evidence(
    companion_rows: Mapping[str, dict[str, Any]],
    version_id: str,
    fragment_id: object,
    release_id: str,
    *,
    as_of: date,
    event_date: date | None,
) -> EvidenceItem | None:
    """Verify a delegation or precedence-rule source clause is active, verified, and provenance-exact."""
    dossier = companion_rows.get(version_id)
    if not dossier or dossier.get("doc_authority_verified") is not True:
        return None
    unit_input, versions = _dossier_to_temporal_input(dossier)
    support = resolve_unit_version(
        unit_input, question_date=as_of, explicit_as_of=as_of, event_date=event_date
    )
    if (
        support.status != "ACTIVE"
        or support.selected_version_id != version_id
        or versions[version_id].get("application_pending")
    ):
        return None
    ev = _dossier_version_to_evidence(dossier, versions[version_id], release_id)
    return ev if ev.fragment_id == fragment_id else None


def _build_applicability_input(
    dossier: dict[str, Any],
    ver: dict[str, Any],
    res: TemporalResolution,
    doc_label: str,
    companion_rows: Mapping[str, dict[str, Any]],
    release_id: str,
    *,
    as_of: date,
    event_date: date | None,
) -> tuple[ApplicabilityUnitInput, EvidenceItem | None]:
    subjects = tuple(
        SubjectRequirement(
            dimension=str(s["dimension"]),
            name=str(s["name"]),
            source_fragment_id=str(s["fragment_id"]) if s.get("fragment_id") else None,
            verified=bool(s.get("verified", True)),
        )
        for s in (ver.get("subjects") or ())
        if isinstance(s, dict) and s.get("dimension") and s.get("name")
    )
    organizations = tuple(
        OrgRequirement(
            org_key=str(o["org_key"]),
            org_name=str(o.get("org_name") or o["org_key"]),
            effective_from=_parse_iso_date(o.get("effective_from")),
            effective_to=_parse_iso_date(o.get("effective_to")),
            source_fragment_id=str(o["fragment_id"]) if o.get("fragment_id") else None,
            verified=bool(o.get("verified", True)),
            is_general=bool(o.get("is_general", False)),
        )
        for o in (ver.get("organizations") or ())
        if isinstance(o, dict) and o.get("org_key")
    )
    conditions = tuple(
        ConditionInput(
            condition_id=str(c["condition_id"]),
            text=str(c["text"]),
            source_fragment_id=str(c["fragment_id"]) if c.get("fragment_id") else None,
            verified=bool(c.get("verified", True)),
            expression=_parse_condition_expr(c.get("expression_json")),
        )
        for c in (ver.get("conditions") or ())
        if isinstance(c, dict) and c.get("condition_id") and c.get("text")
    )

    deleg_verified = False
    deleg_vid: str | None = None
    deleg_frag: str | None = None
    deleg_ev: EvidenceItem | None = None
    raw_deleg = ver.get("delegation")
    if isinstance(raw_deleg, dict) and raw_deleg.get("verified") and raw_deleg.get("version_id"):
        cand_vid = str(raw_deleg["version_id"])
        verified_ev = _verified_companion_evidence(
            companion_rows,
            cand_vid,
            raw_deleg.get("fragment_id"),
            release_id,
            as_of=as_of,
            event_date=event_date,
        )
        if verified_ev is not None:
            deleg_verified = True
            deleg_vid = cand_vid
            deleg_frag = verified_ev.fragment_id
            deleg_ev = verified_ev

    raw_scope = dossier.get("doc_issuer_scope")
    issuer_scope: IssuerScope = (
        cast(IssuerScope, raw_scope) if raw_scope in ("EXTERNAL", "CTU", "UNIT") else "CTU"
    )
    raw_level = dossier.get("doc_issuer_level")
    issuer_level: IssuerLevel = (
        cast(IssuerLevel, raw_level)
        if raw_level in ("CENTRAL", "MINISTRY", "UNIVERSITY", "UNIT")
        else "UNIVERSITY"
    )
    raw_class = dossier.get("doc_class")
    doc_class: DocumentClass = (
        cast(DocumentClass, raw_class)
        if raw_class in ("NORMATIVE", "ADMINISTRATIVE")
        else "ADMINISTRATIVE"
    )
    app_unit = ApplicabilityUnitInput(
        unit_id=str(dossier["unit_id"]),
        version_id=str(ver["version_id"]),
        doc_id=str(dossier["doc_id"]),
        doc_label=doc_label,
        unit_label=str(ver.get("label") or dossier["unit_id"]),
        subjects=subjects,
        organizations=organizations,
        conditions=conditions,
        audience_hints=tuple(str(a) for a in (dossier.get("doc_audience") or ()) if a),
        issuer_scope=issuer_scope,
        issuer_level=issuer_level,
        document_class=doc_class,
        legal_rank=int(dossier.get("doc_legal_rank") or 0),
        topic=str(ver["topic"]) if ver.get("topic") else None,
        norm_aspect=str(ver["norm_aspect"]) if ver.get("norm_aspect") else None,
        norm_value=str(ver["norm_value"]) if ver.get("norm_value") is not None else None,
        complementary_to=tuple(ver.get("complementary_version_ids") or ()),
        authority_verified=dossier.get("doc_authority_verified") is True,
        issuer=dossier.get("doc_issuer"),
        delegation_verified=deleg_verified,
        delegation_source_version_id=deleg_vid,
        delegation_source_fragment_id=deleg_frag,
        temporal_status=res.status,
    )
    return app_unit, deleg_ev


def _resolve_dossier(
    dossier: dict[str, Any],
    companion_rows: Mapping[str, dict[str, Any]],
    release_id: str,
    *,
    as_of: date,
    event_date: date | None,
    as_of_source: AsOfSource,
    matched_version_ids: tuple[str, ...] = (),
) -> ResolvedUnitEvidence:
    unit_input, raw_versions = _dossier_to_temporal_input(
        dossier, matched_version_ids=matched_version_ids
    )
    res = resolve_unit_version(
        unit_input,
        question_date=as_of,
        explicit_as_of=as_of if as_of_source == "explicit_as_of" else None,
        event_date=event_date,
    )
    doc_label = str(
        dossier.get("doc_number")
        or dossier.get("prom_number")
        or dossier.get("doc_title")
        or dossier.get("doc_id")
    )
    fallback_unit_label = next(
        (str(v["label"]) for v in raw_versions.values() if v.get("label")),
        str(dossier["unit_id"]),
    )
    target_label = f"{fallback_unit_label} ({doc_label})"
    as_of_vn = _vn_date(as_of)

    def _old_match_note(selected_ev: EvidenceItem) -> str | None:
        if not res.matched_old_version_id:
            return None
        old_raw = raw_versions.get(res.matched_old_version_id)
        old_label = (
            str(old_raw.get("label"))
            if old_raw and old_raw.get("label")
            else (res.matched_old_label or selected_ev.unit_path)
        )
        old_period = (
            _vn_period(old_raw.get("valid_from"), old_raw.get("valid_to"))
            if old_raw
            else "phiên bản trước"
        )
        cur_period = _vn_period(selected_ev.valid_from, selected_ev.valid_to)
        if old_label != selected_ev.unit_path:
            return (
                f"Lưu ý khác biệt phiên bản: Truy vấn khớp phiên bản cũ ({old_label}, hiệu lực "
                f"{old_period}); tại ngày xét {as_of_vn}, điều khoản áp dụng là "
                f"{selected_ev.unit_path} (hiệu lực {cur_period})."
            )
        return (
            f"Lưu ý khác biệt phiên bản: Từ khóa khớp phiên bản cũ ({old_label}, hiệu lực "
            f"{old_period}); tại ngày xét {as_of_vn}, đang áp dụng phiên bản hiện hành "
            f"(hiệu lực {cur_period})."
        )

    companions: dict[str, EvidenceItem] = {}
    for cid in res.companion_version_ids:
        source = companion_rows.get(cid)
        if source:
            source_unit, versions = _dossier_to_temporal_input(source)
            support = resolve_unit_version(
                source_unit, question_date=as_of, explicit_as_of=as_of, event_date=event_date
            )
            if support.status == "ACTIVE" and support.selected_version_id == cid:
                companions[cid] = _dossier_version_to_evidence(source, versions[cid], release_id)
                continue
        res = replace(
            res,
            status="UNKNOWN",
            selected_version_id=None,
            companion_version_ids=(),
            missing_fact=None,
            reason="invalid_companion_source",
        )
        break

    app_input = deleg_ev = None
    if res.selected_version_id in raw_versions:
        app_input, deleg_ev = _build_applicability_input(
            dossier,
            raw_versions[res.selected_version_id],
            res,
            doc_label,
            companion_rows,
            release_id,
            as_of=as_of,
            event_date=event_date,
        )

    if res.status == "ACTIVE" and res.selected_version_id in raw_versions:
        ver_raw = raw_versions[res.selected_version_id]
        ev = _dossier_version_to_evidence(dossier, ver_raw, release_id)
        old_note = _old_match_note(ev)
        if old_note:
            ev = replace(ev, note=old_note)
        return ResolvedUnitEvidence(
            resolution=res,
            doc_label=doc_label,
            unit_label=ev.unit_path,
            evidence=ev,
            system_notes=(old_note,) if old_note else (),
            applicability_input=app_input,
            delegation_evidence=deleg_ev,
            effective_from=_parse_iso_date(ver_raw.get("valid_from")),
        )

    if res.status == "UNVERIFIED_MERGE" and res.selected_version_id in raw_versions:
        ver_raw = raw_versions[res.selected_version_id]
        orig_ev = _dossier_version_to_evidence(dossier, ver_raw, release_id)
        amend_evs: list[EvidenceItem] = []
        for cid in res.companion_version_ids:
            amend_evs.append(
                replace(
                    companions[cid],
                    note="Khoản sửa đổi bổ sung (nội dung ghép chưa xác minh; không lấy bản ghép làm căn cứ).",
                )
            )
        merge_note = (
            f"Lưu ý: Nội dung ghép sau sửa đổi của {orig_ev.unit_path} ({doc_label}) tại ngày xét "
            f"{as_of_vn} chưa được xác minh; Trợ lý không lấy bản ghép làm căn cứ mà trích cả "
            "khoản gốc và khoản sửa đổi."
        )
        old_note = _old_match_note(orig_ev)
        orig_note = (
            "Khoản gốc (nội dung ghép sau sửa đổi chưa xác minh; đối chiếu kèm khoản sửa đổi)."
        )
        if old_note:
            orig_note = f"{orig_note} {old_note}"
        orig_ev = replace(orig_ev, note=orig_note)
        notes = (merge_note, old_note) if old_note else (merge_note,)
        return ResolvedUnitEvidence(
            resolution=res,
            doc_label=doc_label,
            unit_label=orig_ev.unit_path,
            evidence=orig_ev,
            companions=tuple(amend_evs),
            system_notes=notes,
            applicability_input=app_input,
            delegation_evidence=deleg_ev,
            effective_from=_parse_iso_date(ver_raw.get("valid_from")),
        )

    if res.status == "TRANSITION_APPLIED" and res.selected_version_id in raw_versions:
        ver_raw = raw_versions[res.selected_version_id]
        cont_ev = _dossier_version_to_evidence(dossier, ver_raw, release_id)
        tr_evs: list[EvidenceItem] = []
        for cid in res.companion_version_ids:
            tr_evs.append(
                replace(
                    companions[cid],
                    note=f"Điều khoản chuyển tiếp làm căn cứ tiếp tục áp dụng phiên bản cũ tại ngày xét {as_of_vn}.",
                )
            )
        tr_ref = f"{tr_evs[0].unit_path} ({tr_evs[0].doc_number or tr_evs[0].doc_title})"
        tr_reason = (
            f"Áp dụng điều khoản chuyển tiếp {tr_ref} vì ngày nộp hồ sơ {_vn_date(event_date)} "
            f"trước mốc {_vn_date(res.transition_before)}, tiếp tục áp dụng phiên bản cũ "
            f"{cont_ev.unit_path} ({doc_label}, hiệu lực {_vn_period(cont_ev.valid_from, cont_ev.valid_to)}) "
            f"tại ngày xét {as_of_vn}."
        )
        old_note = _old_match_note(cont_ev)
        cont_ev = replace(cont_ev, note=f"{tr_reason} {old_note}" if old_note else tr_reason)
        notes = (tr_reason, old_note) if old_note else (tr_reason,)
        return ResolvedUnitEvidence(
            resolution=res,
            doc_label=doc_label,
            unit_label=cont_ev.unit_path,
            evidence=cont_ev,
            companions=tuple(tr_evs),
            system_notes=notes,
            applicability_input=app_input,
            delegation_evidence=deleg_ev,
            effective_from=_parse_iso_date(ver_raw.get("valid_from")),
        )

    if res.status == "NEEDS_CLARIFICATION":
        before_vn = _vn_date(res.transition_before)
        clause = next(iter(companions.values()))
        tr_evs_cl = (
            replace(
                clause,
                note=f"Điều khoản chuyển tiếp yêu cầu làm rõ mốc thời gian (trước hay từ ngày {before_vn}).",
            ),
        )
        tr_ref = f"{clause.unit_path} ({clause.doc_number or clause.doc_title})"
        clarify_note = (
            f"Cần làm rõ ngày nộp hồ sơ. Hồ sơ được nộp trước hay từ ngày {before_vn}? "
            f"Theo điều khoản chuyển tiếp {tr_ref}, mốc này quyết định quy định cũ "
            f"hay mới áp dụng tại ngày xét {as_of_vn}."
        )
        return ResolvedUnitEvidence(
            resolution=res,
            doc_label=doc_label,
            unit_label=fallback_unit_label,
            evidence=None,
            companions=tuple(tr_evs_cl),
            system_notes=(clarify_note,),
        )

    if res.status == "UNKNOWN":
        return ResolvedUnitEvidence(
            resolution=res,
            doc_label=doc_label,
            unit_label=fallback_unit_label,
            evidence=None,
            system_notes=(_format_unknown_note(res.reason, target_label, as_of),),
        )

    return ResolvedUnitEvidence(
        resolution=res,
        doc_label=doc_label,
        unit_label=fallback_unit_label,
        evidence=None,
    )


def _matched_versions_by_unit(
    exact_hits: Sequence[tuple[str, str]],
    fulltext_hits: Sequence[tuple[str, str]],
    vector_hits: Sequence[tuple[str, str]],
) -> dict[str, tuple[str, ...]]:
    """Prefer lexical/exact hits over vector hits so small graphs never mask old-version keyword matches."""
    exact_map: dict[str, list[str]] = {}
    for uid, vid in exact_hits:
        if vid not in exact_map.setdefault(uid, []):
            exact_map[uid].append(vid)
    ft_map: dict[str, list[str]] = {}
    for uid, vid in fulltext_hits:
        if vid not in ft_map.setdefault(uid, []):
            ft_map[uid].append(vid)
    vec_top: dict[str, str] = {}
    for uid, vid in vector_hits:
        vec_top.setdefault(uid, vid)
    result: dict[str, tuple[str, ...]] = {}
    for uid in set(exact_map) | set(ft_map) | set(vec_top):
        if uid in ft_map:
            result[uid] = tuple(ft_map[uid])
        elif uid in exact_map:
            result[uid] = tuple(exact_map[uid])
        else:
            result[uid] = (vec_top[uid],)
    return result


def merge_evidences(items: Sequence[EvidenceItem]) -> list[EvidenceItem]:
    """Keep retrieval order and retain companion notes on independently matched clauses."""
    by_version: dict[str, EvidenceItem] = {}
    for item in items:
        first = by_version.setdefault(item.version_id, item)
        if item.note and not first.note:
            by_version[item.version_id] = replace(first, note=item.note)
    return list(by_version.values())


def _collect_resolved_evidences(
    resolved_list: Sequence[ResolvedUnitEvidence],
) -> tuple[list[EvidenceItem], dict[str, tuple[str, ...]]]:
    evidences: list[EvidenceItem] = []
    required_companions: dict[str, tuple[str, ...]] = {}
    for item in resolved_list:
        if item.evidence is None:
            continue
        evidences.append(item.evidence)
        if item.companions:
            comp_ids: list[str] = []
            for comp in item.companions:
                comp_ids.append(comp.version_id)
                evidences.append(comp)
            main = item.evidence.version_id
            required_companions[main] = tuple(
                dict.fromkeys((*required_companions.get(main, ()), *comp_ids))
            )
            if item.resolution.status == "UNVERIFIED_MERGE":
                for cid in comp_ids:
                    required_companions[cid] = (*required_companions.get(cid, ()), main)
    return merge_evidences(evidences), required_companions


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


def _has_applicability_metadata(
    resolutions: Sequence[ResolvedUnitEvidence], raw_rules: Sequence[dict[str, Any]]
) -> bool:
    if raw_rules:
        return True
    for item in resolutions:
        app = item.applicability_input
        if app is None:
            continue
        if (
            app.subjects
            or app.organizations
            or app.conditions
            or app.topic
            or app.norm_aspect
            or app.delegation_verified
            or app.issuer_scope != "CTU"
            or app.document_class != "ADMINISTRATIVE"
        ):
            return True
    return False


def _build_org_and_rule_context(
    raw_orgs: Sequence[dict[str, Any]],
    raw_rules: Sequence[dict[str, Any]],
    companions: Mapping[str, dict[str, Any]],
    release_id: str,
    *,
    as_of: date,
    event_date: date | None,
) -> tuple[
    tuple[tuple[str, str], ...],
    frozenset[str],
    tuple[tuple[str, str], ...],
    tuple[tuple[str, str], ...],
    tuple[PrecedenceRule, ...],
    dict[str, EvidenceItem],
]:
    org_parents: list[tuple[str, str]] = []
    verified_keys: set[str] = set()
    org_aliases: list[tuple[str, str]] = []
    unit_org_aliases: list[tuple[str, str]] = []

    for row in raw_orgs:
        key = str(row["org_key"])
        name = str(row.get("org_name") or key)
        o_from = _parse_iso_date(row.get("effective_from"))
        o_to = _parse_iso_date(row.get("effective_to"))
        if o_from is not None and as_of < o_from:
            continue
        if o_to is not None and as_of >= o_to:
            continue
        verified_keys.add(key)
        org_aliases.append((name, key))
        org_aliases.append((key, key))
        if not bool(row.get("is_general", False)):
            unit_org_aliases.append((name, key))
            if len(key) >= 2:
                unit_org_aliases.append((key, key))
        for parent in row.get("parents") or ():
            if isinstance(parent, str) and parent:
                org_parents.append((key, parent))

    active_rules: list[PrecedenceRule] = []
    rule_evidences: dict[str, EvidenceItem] = {}
    valid_strategies = {
        "HIGHER_LEGAL_HIERARCHY",
        "DELEGATED_UNIT_SPECIFIC",
        "SPECIALIZED_SCOPE",
        "NEWER_SAME_AUTHORITY",
    }
    for row in raw_rules:
        strategy = row.get("strategy")
        src_vid = row.get("source_version_id")
        src_frag = row.get("source_fragment_id")
        if strategy not in valid_strategies or not isinstance(src_vid, str) or not src_vid:
            continue
        rule_ev = _verified_companion_evidence(
            companions, src_vid, src_frag, release_id, as_of=as_of, event_date=event_date
        )
        if rule_ev is None:
            continue
        rule_evidences[src_vid] = rule_ev
        active_rules.append(
            PrecedenceRule(
                rule_id=str(row["rule_id"]),
                version=str(row["version"]),
                release_id=str(row["release_id"]),
                strategy=cast(PrecedenceStrategy, strategy),
                source_version_id=src_vid,
                source_fragment_id=str(src_frag) if src_frag else None,
                description=str(row.get("description") or ""),
                verified=row.get("verification_status") == "VERIFIED",
                effective_from=_parse_iso_date(row.get("effective_from")),
                effective_to=_parse_iso_date(row.get("effective_to")),
                topic=str(row["topic"]) if row.get("topic") else None,
                requires_delegation=bool(row.get("requires_delegation", False)),
            )
        )

    return (
        tuple(dict.fromkeys(org_parents)),
        frozenset(verified_keys),
        tuple(dict.fromkeys(org_aliases)),
        tuple(dict.fromkeys(unit_org_aliases)),
        tuple(active_rules),
        rule_evidences,
    )


def _scope_note_for(app: ApplicabilityUnitInput) -> str:
    if app.issuer_scope == "UNIT":
        org_names = [o.org_name for o in app.organizations if not o.is_general]
        label = ", ".join(org_names) if org_names else "đơn vị"
        return f"Quy định riêng của đơn vị ({label})."
    if app.issuer_scope == "CTU":
        return "Quy định chung của Trường (CTU)."
    return "Văn bản cấp trên / ngoài Trường."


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
    async def _read[T](budget: Budget, query: Callable[[float], T]) -> T:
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

    def can_embed(self, release: GraphRelease) -> bool:
        port = self.embeddings
        return (
            port is not None
            and port.profile == release.embedding
            and (not isinstance(port, Embeddings) or port.allowed(release.release_id))
        )

    async def _embed_query(self, release: GraphRelease, query: str, budget: Budget) -> list[float]:
        if self.embeddings is None or not self.can_embed(release):
            raise SourceUnavailableError("embedding_unavailable_or_mismatch")
        async with budget.semaphore:
            budget.consume_tool()
            remaining = budget.remaining_seconds()
            timeout = min(10.0, remaining)
            try:
                async with asyncio.timeout(timeout):
                    if isinstance(self.embeddings, Embeddings):
                        vectors = await asyncio.to_thread(
                            self.embeddings.embed, [query], release_id=release.release_id
                        )
                    else:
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

    async def resolve_units(
        self,
        release: GraphRelease,
        *,
        unit_ids: Sequence[str],
        as_of: date,
        budget: Budget,
        event_date: date | None = None,
        as_of_source: AsOfSource = "explicit_as_of",
        matched_versions: Mapping[str, tuple[str, ...]] | None = None,
    ) -> list[ResolvedUnitEvidence]:
        """Shared temporal resolution used by chat retrieval, exact lookup, and independent lookup."""
        ordered = list(dict.fromkeys(unit_ids))
        if not ordered:
            return []
        driver = self._driver(release)
        release_id = str(release.release_id)
        dossiers, companions = await self._read(
            budget,
            lambda timeout: queries.read_unit_temporal(
                driver,
                release_id=release_id,
                unit_ids=ordered,
                as_of=as_of.isoformat(),
                timeout=timeout,
            ),
        )
        by_unit: dict[str, dict[str, Any]] = {}
        for row in dossiers:
            uid = str(row["unit_id"])
            by_unit.setdefault(uid, row)
        matched = matched_versions or {}
        return [
            _resolve_dossier(
                by_unit[uid],
                companions,
                release_id,
                as_of=as_of,
                event_date=event_date,
                as_of_source=as_of_source,
                matched_version_ids=matched.get(uid, ()),
            )
            for uid in ordered
            if uid in by_unit
        ]

    async def exact_lookup(
        self,
        release: GraphRelease,
        *,
        document_number: str,
        unit_labels: tuple[str, ...],
        as_of: date,
        budget: Budget,
        event_date: date | None = None,
        as_of_source: AsOfSource = "question_date",
    ) -> ExactLookupResult:
        args = ExactLookupInput(
            document_number=document_number,
            unit_labels=unit_labels,
            as_of=as_of,
            limit=budget.max_candidates_per_channel,
        )
        driver = self._driver(release)
        release_id = str(release.release_id)
        candidates, dossiers, companions = await self._read(
            budget,
            lambda timeout: queries.exact_temporal_lookup(
                driver,
                release_id=release_id,
                document_number=args.document_number,
                unit_labels=list(args.unit_labels),
                as_of=args.as_of.isoformat(),
                limit=args.limit,
                timeout=timeout,
            ),
        )
        if not candidates:
            return ExactLookupResult(evidences=[], resolutions=[])

        # Prefer units whose active version at as_of matches the label directly over renumbered old labels.
        has_active_label = any(c.get("active_label_match") == 1 for c in candidates)
        selected_candidates = (
            [c for c in candidates if c.get("active_label_match") == 1]
            if has_active_label
            else candidates
        )
        by_unit: dict[str, dict[str, Any]] = {}
        for row in dossiers:
            by_unit.setdefault(str(row["unit_id"]), row)

        resolutions: list[ResolvedUnitEvidence] = []
        for cand in selected_candidates:
            uid = str(cand["unit_id"])
            if uid not in by_unit:
                continue
            matched_vids = tuple(str(v) for v in (cand.get("matched_version_ids") or ()) if v)
            resolutions.append(
                _resolve_dossier(
                    by_unit[uid],
                    companions,
                    release_id,
                    as_of=args.as_of,
                    event_date=event_date,
                    as_of_source=as_of_source,
                    matched_version_ids=matched_vids,
                )
            )
        evidences, required_companions = _collect_resolved_evidences(resolutions)
        return ExactLookupResult(
            evidences=evidences,
            resolutions=resolutions,
            required_companions=required_companions,
        )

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
        original_question: str | None = None,
        document_numbers: tuple[str, ...] = (),
        unit_labels: tuple[str, ...] = (),
        top_k: int | None = None,
        event_date: date | None = None,
        as_of_source: AsOfSource = "question_date",
        user_context: UserContext | None = None,
        state_facts: Sequence[SourcedFact] = (),
        excluded_state_facts: Sequence[tuple[str, str]] = (),
        channel: str | None = None,
        seed: str | None = None,
        prior_units: Sequence[str] = (),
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

        async def run_exact() -> list[tuple[str, str, float]]:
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
            return [
                (str(r["unit_id"]), str(r["matched_version_id"]), float(r.get("score") or 1.0))
                for r in rows
            ]

        async def run_vector() -> list[tuple[str, str, float]]:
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
            return [
                (str(r["unit_id"]), str(r["matched_version_id"]), float(r.get("score") or 0.0))
                for r in rows
            ]

        async def run_fulltext() -> list[tuple[str, str, float]]:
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
            return [
                (str(r["unit_id"]), str(r["matched_version_id"]), float(r.get("score") or 0.0))
                for r in rows
            ]

        if channel is None:
            exact_scored, vector_scored, fulltext_scored = await asyncio.gather(
                run_exact(), run_vector(), run_fulltext()
            )
        else:
            exact_scored = await run_exact() if channel == "exact" else []
            vector_scored = await run_vector() if channel == "vector" else []
            fulltext_scored = await run_fulltext() if channel == "fulltext" else []
        exact_hits = [(u, v) for u, v, _ in exact_scored]
        vector_hits = [(u, v) for u, v, _ in vector_scored]
        fulltext_hits = [(u, v) for u, v, _ in fulltext_scored]

        top_ft = max((s for _, _, s in fulltext_scored), default=0.0)
        top_vec = max((s for _, _, s in vector_scored), default=0.0)
        strong_units: set[str] = {uid for uid, _ in exact_hits}
        if top_ft > 0:
            strong_units.update(uid for uid, _, s in fulltext_scored if s >= 0.55 * top_ft)
        if top_vec >= 0.55:
            strong_units.update(
                uid for uid, _, s in vector_scored if s >= max(0.55, 0.75 * top_vec)
            )

        # Seed 1-step allowlisted graph traversal from strong matches (never low-score tail noise).
        seed_units = [seed] if channel == "traversal" and seed else []
        if channel is None:
            initial_fused = fuse_rrf(
                {"exact": exact_hits, "vector": vector_hits, "fulltext": fulltext_hits},
                k=self.config.rrf_k,
                top_k=per_channel,
            )
            seed_units = [uid for uid in initial_fused if uid in strong_units] or initial_fused[:1]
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
        fused_limit = top_k if top_k is not None else self.config.rrf_top_k
        fused = (
            list(dict.fromkeys(uid for uid, _ in ranked_lists[channel]))[:fused_limit]
            if channel
            else fuse_rrf(ranked_lists, k=self.config.rrf_k, top_k=fused_limit)
        )
        matched_versions = _matched_versions_by_unit(exact_hits, fulltext_hits, vector_hits)
        if not strong_units and fused:
            strong_units.add(fused[0])
        # Re-evaluate scope and conflicts across searches, as for targeted retrieval.
        if prior_units and fused:
            fused = list(dict.fromkeys([*prior_units, *fused]))
            strong_units.update(prior_units)
        return await self._resolve_candidates(
            release,
            args,
            budget,
            ranked_lists,
            fused,
            matched_versions,
            strong_units,
            event_date,
            as_of_source,
            user_context,
            original_question=original_question,
            state_facts=state_facts,
            excluded_state_facts=excluded_state_facts,
        )

    async def _resolve_candidates(
        self,
        release: GraphRelease,
        args: HybridSearchInput,
        budget: Budget,
        ranked_lists: dict[str, list[tuple[str, str]]],
        fused: list[str],
        matched_versions: dict[str, tuple[str, ...]],
        strong_units: set[str],
        event_date: date | None,
        as_of_source: AsOfSource,
        user_context: UserContext | None,
        *,
        original_question: str | None = None,
        state_facts: Sequence[SourcedFact] = (),
        excluded_state_facts: Sequence[tuple[str, str]] = (),
    ) -> HybridSearchResult:
        """Apply the same release, temporal and scope checks after every retrieval."""
        driver = self._driver(release)
        release_id = str(release.release_id)
        per_channel = budget.max_candidates_per_channel
        variant = self.config.fulltext_variant
        channels_used = tuple(name for name, hits in ranked_lists.items() if hits)
        candidates_by_channel = {name: len(hits) for name, hits in ranked_lists.items()}
        dossiers, companions, raw_orgs, raw_rules = (
            await self._read(
                budget,
                lambda timeout: queries.read_unit_dossiers_with_context(
                    driver,
                    release_id=release_id,
                    unit_ids=fused,
                    as_of=args.as_of.isoformat(),
                    timeout=timeout,
                ),
            )
            if fused
            else ([], {}, [], [])
        )
        by_unit: dict[str, dict[str, Any]] = {}
        for row in dossiers:
            by_unit.setdefault(str(row["unit_id"]), row)
        resolutions = [
            _resolve_dossier(
                by_unit[uid],
                companions,
                release_id,
                as_of=args.as_of,
                event_date=event_date,
                as_of_source=as_of_source,
                matched_version_ids=matched_versions.get(uid, ()),
            )
            for uid in fused
            if uid in by_unit
        ]

        # Only engage applicability & conflict rules when the release carries applicability/rule data.
        if not _has_applicability_metadata(resolutions, raw_rules) and not any(
            v.get("application_pending") for row in dossiers for v in row["versions"]
        ):
            evidences, required_companions = _collect_resolved_evidences(resolutions)
            evidences, reranker_used, reranker_fallback = await self._maybe_rerank(
                args.query, evidences, budget
            )
            external_refs = await self._read_external_refs(
                driver, release, [ev.unit_id for ev in evidences], args.as_of, budget
            )
            return HybridSearchResult(
                evidences=evidences,
                direct_units=frozenset(matched_versions),
                external_refs=external_refs,
                channels_used=channels_used,
                candidates_by_channel=candidates_by_channel,
                fused_unit_count=len(fused),
                allowlist_version=queries.TRAVERSAL_ALLOWLIST_VERSION,
                fulltext_variant=variant,
                reranker_used=reranker_used,
                reranker_fallback=reranker_fallback,
                resolutions=resolutions,
                required_companions=required_companions,
            )

        # Identify relevant topics from strong channel matches (never low-score tail noise)
        # so general CTU and conflicting sibling regulations on the same topic are always included (AC3/AC4/AC5).
        relevant_topics = list(
            dict.fromkeys(
                r.applicability_input.topic
                for r in resolutions
                if r.applicability_input is not None
                and r.applicability_input.topic
                and r.resolution.unit_id in strong_units
            )
        )
        if (
            not relevant_topics
            and resolutions
            and not any(r.resolution.unit_id in strong_units for r in resolutions)
        ):
            first_topic = next(
                (
                    r.applicability_input.topic
                    for r in resolutions
                    if r.applicability_input is not None and r.applicability_input.topic
                ),
                None,
            )
            if first_topic:
                relevant_topics = [first_topic]

        if relevant_topics:
            sibling_ids = await self._read(
                budget,
                lambda timeout: queries.read_topic_siblings(
                    driver,
                    release_id=release_id,
                    topics=relevant_topics,
                    exclude_unit_ids=fused,
                    limit=max(per_channel, 10),
                    timeout=timeout,
                ),
            )
            if sibling_ids:
                sib_dossiers, sib_companions = await self._read(
                    budget,
                    lambda timeout: queries.read_unit_temporal(
                        driver,
                        release_id=release_id,
                        unit_ids=sibling_ids,
                        as_of=args.as_of.isoformat(),
                        timeout=timeout,
                    ),
                )
                companions.update(sib_companions)
                sib_by_unit = {str(row["unit_id"]): row for row in sib_dossiers}
                by_unit.update(sib_by_unit)
                for uid in sibling_ids:
                    if uid in sib_by_unit:
                        resolutions.append(
                            _resolve_dossier(
                                sib_by_unit[uid],
                                companions,
                                release_id,
                                as_of=args.as_of,
                                event_date=event_date,
                                as_of_source=as_of_source,
                            )
                        )

        # A pending label or unknown sibling is not evidence that the general rule wins.
        for item in resolutions:
            uid = item.resolution.unit_id
            versions = by_unit[uid]["versions"]
            pending = any(
                v.get("application_pending")
                and v["version_id"] == item.resolution.selected_version_id
                for v in versions
            )
            uncertain = item.resolution.status in ("UNKNOWN", "NEEDS_CLARIFICATION")
            if (pending and uid in strong_units) or (
                uncertain and any(v.get("topic") in relevant_topics for v in versions)
            ):
                pending_resolution = (
                    RegulationResolution(
                        kind="UNKNOWN",
                        selected_version_ids=(),
                        general_version_ids=(),
                        unit_specific_version_ids=(),
                        complementary_version_ids=(),
                        conflicting_version_ids=(),
                    )
                    if pending
                    else None
                )
                return HybridSearchResult(
                    evidences=[],
                    external_refs=[],
                    channels_used=channels_used,
                    candidates_by_channel=candidates_by_channel,
                    fused_unit_count=len(fused),
                    allowlist_version=queries.TRAVERSAL_ALLOWLIST_VERSION,
                    fulltext_variant=variant,
                    resolutions=[] if pending else [item],
                    regulation_resolution=pending_resolution,
                )

        (
            org_parents,
            verified_org_keys,
            org_aliases,
            unit_org_aliases,
            active_rules,
            rule_evidences,
        ) = _build_org_and_rule_context(
            raw_orgs,
            raw_rules,
            companions,
            release_id,
            as_of=args.as_of,
            event_date=event_date,
        )

        q_app = extract_question_applicability(
            original_question or args.query,
            org_aliases=unit_org_aliases,
        )
        profile_hint = (
            ProfileHint(
                org_id=user_context.org_id,
                organization_name=user_context.account_unit_name,
                position=user_context.position,
                account_only_unit=user_context.org_id is None,
            )
            if user_context is not None
            else None
        )
        # A later clarification can replace a stated value. Keep tenure bounds
        # for the compatibility check in resolve_effective_facts.
        updated = {f.key for f in state_facts if f.source == "state"}
        app_ctx = ApplicabilityContext(
            question_facts=tuple(
                f
                for f in q_app.facts
                if (f.key, f.value) not in excluded_state_facts
                and (
                    f.key not in updated
                    or (f.key == "years_of_service" and isinstance(f.value, str))
                )
            ),
            excluded_facts=(*q_app.excluded_facts, *excluded_state_facts),
            long_term_facts=tuple(f for f in state_facts if f.source == "long_term_memory"),
            state_facts=tuple(f for f in state_facts if f.source != "long_term_memory"),
            profile=profile_hint,
            asking_for_other=q_app.asking_for_other,
            organization_parents=org_parents,
            verified_org_keys=verified_org_keys,
            org_aliases=org_aliases,
        )

        scoped_resolutions = [
            r
            for r in resolutions
            if r.applicability_input is not None
            and r.evidence is not None
            and not any(
                v.get("application_pending") and v["version_id"] == r.resolution.selected_version_id
                for v in by_unit[r.resolution.unit_id]["versions"]
            )
            and (
                (not relevant_topics and r.resolution.unit_id in strong_units)
                or (bool(relevant_topics) and r.applicability_input.topic in relevant_topics)
                or (r.applicability_input.topic is None and r.resolution.unit_id in strong_units)
            )
        ]

        evaluated: list[EvaluatedRegulation] = []
        eval_by_vid: dict[str, ApplicabilityEvaluation] = {}
        res_by_vid: dict[str, ResolvedUnitEvidence] = {}
        for item in scoped_resolutions:
            assert item.applicability_input is not None and item.evidence is not None
            unit = item.applicability_input
            if unit.conditions and not self.config.structured_conditions_enabled:
                unit = replace(
                    unit,
                    conditions=tuple(
                        ConditionInput(
                            c.condition_id, c.text, c.source_fragment_id, verified=c.verified
                        )
                        for c in unit.conditions
                    ),
                )
            ev_res = evaluate_applicability(unit, app_ctx, as_of=args.as_of)
            evaluated.append(EvaluatedRegulation(unit, ev_res, item.effective_from))
            eval_by_vid[item.evidence.version_id] = ev_res
            res_by_vid[item.evidence.version_id] = item

        reg_resolution = resolve_applicable_rules(
            evaluated,
            active_rules,
            as_of=args.as_of,
            release_id=release_id,
        )

        # Build annotated EvidenceItems, required companions, and H1 guards.
        base_evidences, required_companions = _collect_resolved_evidences(scoped_resolutions)
        all_by_vid: dict[str, EvidenceItem] = {ev.version_id: ev for ev in base_evidences}
        for item in scoped_resolutions:
            if item.delegation_evidence is not None:
                all_by_vid.setdefault(
                    item.delegation_evidence.version_id,
                    replace(
                        item.delegation_evidence,
                        note=_append_note(
                            item.delegation_evidence.note,
                            "Căn cứ phân cấp thẩm quyền ban hành quy định riêng của đơn vị.",
                        ),
                    ),
                )
        for vid, rule_ev in rule_evidences.items():
            all_by_vid.setdefault(vid, rule_ev)

        applied_by_winner = {ap.winner_version_id: ap for ap in reg_resolution.applied_precedence}
        conflicting_set = frozenset(reg_resolution.conflicting_version_ids)
        disallowed_set = frozenset(
            vid for vid, ev_res in eval_by_vid.items() if ev_res.status == "NOT_SATISFIED"
        )

        # Merge required_companions from PrecedenceRule / Delegation into temporal required_companions.
        for winner_vid, comp_ids in reg_resolution.required_companions:
            required_companions[winner_vid] = tuple(
                dict.fromkeys((*required_companions.get(winner_vid, ()), *comp_ids))
            )

        # Keep both scopes together for the same topic, without coupling independent claims.
        for vid in reg_resolution.complementary_version_ids:
            scope = res_by_vid[vid].applicability_input
            assert scope
            if not scope.topic or scope.issuer_scope == "EXTERNAL":
                continue
            peers = [
                other
                for other in reg_resolution.complementary_version_ids
                if (peer := res_by_vid[other].applicability_input)
                and peer.topic == scope.topic
                and {peer.issuer_scope, scope.issuer_scope} == {"CTU", "UNIT"}
            ]
            if peers:
                required_companions[vid] = (*required_companions.get(vid, ()), *peers)

        # Annotate EvidenceItems with verified scope, precedence, and conflict notes.
        for vid, item in res_by_vid.items():
            assert item.applicability_input is not None
            ev = all_by_vid[vid]
            note = _append_note(ev.note, _scope_note_for(item.applicability_input))
            if vid in applied_by_winner:
                ap = applied_by_winner[vid]
                note = _append_note(
                    note,
                    f"Được chọn áp dụng theo quy tắc suy luận {ap.rule_id} "
                    f"(phiên bản {ap.rule_version}, release {ap.release_id}): {ap.reason}",
                )
            elif vid in reg_resolution.superseded_version_ids:
                note = _append_note(
                    note,
                    "Quy định được giữ lại để đối chiếu; trong trường hợp này ưu tiên "
                    "áp dụng quy định được chọn theo quy tắc suy luận đã xác minh.",
                )
            elif vid in reg_resolution.complementary_version_ids:
                note = _append_note(note, "Bổ sung cùng quy định liên quan.")
            elif vid in conflicting_set:
                note = _append_note(
                    note,
                    "Cảnh báo xung đột: quy định đang mâu thuẫn với nguồn khác và chưa có quy tắc "
                    "suy luận đã xác minh để chọn.",
                )
            all_by_vid[vid] = replace(ev, note=note)

        for ap in reg_resolution.applied_precedence:
            if ap.source_version_id in all_by_vid:
                rule_ev = all_by_vid[ap.source_version_id]
                all_by_vid[ap.source_version_id] = replace(
                    rule_ev,
                    note=_append_note(
                        rule_ev.note,
                        f"Căn cứ quy tắc suy luận {ap.rule_id} (phiên bản {ap.rule_version}, "
                        f"release {ap.release_id}): {ap.reason}",
                    ),
                )

        # Ordered candidate evidence list: selected -> retained general CTU -> companions -> conflicting.
        ordered_vids: list[str] = []
        for vid in (
            *reg_resolution.selected_version_ids,
            *reg_resolution.superseded_version_ids,
            *reg_resolution.conflicting_version_ids,
        ):
            if vid not in ordered_vids and vid in all_by_vid and vid not in disallowed_set:
                ordered_vids.append(vid)
                for comp_id in required_companions.get(vid, ()):
                    if comp_id not in ordered_vids and comp_id in all_by_vid:
                        ordered_vids.append(comp_id)

        ordered_evidences = [all_by_vid[vid] for vid in ordered_vids]
        conflicting_evidences = [
            all_by_vid[vid] for vid in reg_resolution.conflicting_version_ids if vid in all_by_vid
        ]
        clarify_evidences = [
            all_by_vid[vid]
            for vid, ev_res in eval_by_vid.items()
            if ev_res.status == "UNKNOWN" and ev_res.missing_facts and vid in all_by_vid
        ]
        clarify_units = tuple(
            ev.unit
            for ev in evaluated
            if ev.applicability.status == "UNKNOWN" and ev.applicability.missing_facts
        )
        external_refs = await self._read_external_refs(
            driver,
            release,
            list(dict.fromkeys(ev.unit_id for ev in ordered_evidences)),
            args.as_of,
            budget,
        )
        return HybridSearchResult(
            evidences=ordered_evidences,
            direct_units=frozenset(matched_versions),
            external_refs=external_refs,
            channels_used=channels_used,
            candidates_by_channel=candidates_by_channel,
            fused_unit_count=len(fused),
            allowlist_version=queries.TRAVERSAL_ALLOWLIST_VERSION,
            fulltext_variant=variant,
            reranker_used=False,
            reranker_fallback=False,
            resolutions=resolutions,
            required_companions=required_companions,
            regulation_resolution=reg_resolution,
            disallowed_version_ids=disallowed_set,
            conflicting_version_ids=conflicting_set,
            conflicting_evidences=conflicting_evidences,
            clarify_evidences=clarify_evidences,
            clarify_units=clarify_units,
            org_aliases=unit_org_aliases,
        )

    async def targeted_retrieve(
        self,
        release: GraphRelease,
        *,
        target: str,
        question: str,
        user_context: UserContext,
        seed_unit_ids: Sequence[str],
        as_of: date,
        budget: Budget,
        document_numbers: tuple[str, ...] = (),
        unit_labels: tuple[str, ...] = (),
        event_date: date | None = None,
        as_of_source: AsOfSource = "question_date",
        state_facts: Sequence[SourcedFact] = (),
        excluded_state_facts: Sequence[tuple[str, str]] = (),
    ) -> HybridSearchResult:
        """Targeted follow-up retrieval triggered by Decision Policy RETRIEVE_MORE."""
        per_channel = budget.max_candidates_per_channel
        driver = self._driver(release)
        release_id = str(release.release_id)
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
            ft_query = build_fulltext_query(cleaned_target, variant=self.config.fulltext_variant)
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

        seed_set = set(seed_list)
        filtered_lists = {
            name: [(uid, vid) for uid, vid in hits if uid not in seed_set]
            for name, hits in ranked_lists.items()
        }
        fused = fuse_rrf(filtered_lists, k=self.config.rrf_k, top_k=per_channel)
        matched_versions = _matched_versions_by_unit(
            filtered_lists["exact"], filtered_lists["fulltext"], filtered_lists["vector"]
        )
        strong_units = set(seed_list)
        strong_units.update(uid for uid, _ in filtered_lists["exact"])
        if fused:
            strong_units.add(fused[0])
        return await self._resolve_candidates(
            release,
            HybridSearchInput(query=question, as_of=as_of, top_k=per_channel),
            budget,
            ranked_lists,
            [*seed_list, *fused],
            matched_versions,
            strong_units,
            event_date,
            as_of_source,
            user_context,
            state_facts=state_facts,
            excluded_state_facts=excluded_state_facts,
        )

    async def find_assignments(
        self,
        release: GraphRelease,
        *,
        question: str,
        original_question: str,
        user_context: UserContext,
        state_facts: Sequence[SourcedFact],
        excluded_state_facts: Sequence[tuple[str, str]],
        exact_cues: tuple[tuple[str, ...], tuple[str, ...]],
        as_of: date,
        event_date: date | None,
        as_of_source: AsOfSource,
        budget: Budget,
        cited: Sequence[str] = (),
        cited_only: bool = False,
        located: Sequence[str] = (),
    ) -> tuple[list[Assignment], HybridSearchResult | None]:
        question = " ".join(unicodedata.normalize("NFC", question).casefold().split())
        documents, labels = exact_cues
        numbers = {number.casefold() for number in documents}
        step = re.search(r"\bbước (\d{1,6})\b", question)
        limit = budget.max_candidates_per_channel
        rows = await self._read(
            budget,
            lambda timeout: queries.assignments(
                self._driver(release),
                release_id=str(release.release_id),
                question=question,
                cited=located or cited,
                step=int(step[1]) if step else None,
                as_of=as_of.isoformat(),
                timeout=timeout,
                limit=limit + 1,
            ),
        )
        # One lookahead row prevents claiming a truncated list is complete.
        budget.assignment_candidates = min(limit, len(rows))
        if len(rows) > limit:
            budget.mark_exhausted("max_candidates_per_channel")
            raise BudgetExceededError("max_candidates_per_channel")
        words = set(WORD_TOKEN.findall(question))
        before_step = WORD_TOKEN.findall(question[: step.start()]) if step else []
        if before_step and before_step[-1] in ("tại", "ở"):
            before_step.pop()
        matches = []
        for row in rows:
            cited_here = row["version_id"] in cited
            if cited_only and not cited_here:
                continue
            topic = row["topic"].casefold()
            topic_words = WORD_TOKEN.findall(topic)
            # A shortened subject must end at the step locator. Never infer it
            # merely because an exact article happens to cite the same step.
            step_match = (
                cited_here
                and not cited_only
                and any(
                    before_step[-length:] == topic_words[:length]
                    for length in range(2, len(topic_words))
                )
            )
            if (
                row["version_id"] in located
                or re.search(r"(?<!\w)" + re.escape(topic) + r"(?!\w)", question)
                or step_match
                or (cited_here and set(topic_words) <= words)
            ):
                matches.append(row)
        if not matches:
            return [], None
        # Resolve the same scope, conditions, precedence and time rules as other legal answers.
        ids = list(dict.fromkeys(row["unit_id"] for row in matches))
        resolved = await self._resolve_candidates(
            release,
            HybridSearchInput(query=original_question, as_of=as_of),
            budget,
            {"assignments": [(row["unit_id"], row["version_id"]) for row in rows]},
            ids,
            {},
            set(ids),
            event_date,
            as_of_source,
            user_context,
            state_facts=state_facts,
            excluded_state_facts=excluded_state_facts,
        )
        active = {
            item.resolution.selected_version_id
            for item in resolved.resolutions
            if item.resolution.status in ("ACTIVE", "TRANSITION_APPLIED")
        }
        required = dict(resolved.required_companions)
        independent: dict[str, set[str]] = {}
        if policy := resolved.regulation_resolution:
            for rule in policy.applied_precedence:
                key = rule.winner_version_id
                required[key] = (*required.get(key, ()), rule.superseded_version_id)
            # Only preserve a separate assignment sentence when the disputed
            # value is demonstrably a monetary amount in another sentence.
            for item in resolved.resolutions:
                unit = item.applicability_input
                if not (
                    unit
                    and unit.norm_value
                    and item.evidence
                    and unit.version_id in policy.conflicting_version_ids
                ):
                    continue
                sentences = re.split(r"(?<=[.!?])\s+", item.evidence.quote)
                disputed_value = re.sub(r"[. ,]", "", unit.norm_value)
                amounts = re.findall(
                    r"\b(\d[\d., ]*)\s*(?:đồng|vnđ|vnd|đ)\b", item.evidence.quote.casefold()
                )
                if any(re.sub(r"[. ,]", "", amount) == disputed_value for amount in amounts):
                    # "khoản" can introduce a sum or a legal locator. Check
                    # monetary conditions before stripping locator numbers.
                    independent[unit.version_id] = {
                        sentence
                        for sentence in sentences
                        if not re.search(
                            r"\d\s*(?:đồng(?!\s+thời\b)|vnđ|vnd|đ|triệu|nghìn|ngàn|tỷ|tỉ)\b",
                            sentence.casefold(),
                        )
                        and disputed_value not in re.findall(r"\b\d+\b", sentence)
                        and not re.search(
                            r"\d",
                            re.sub(
                                r"\b(?:bước|mẫu|phòng|điều|khoản)\s+(?:số\s+)?\d+[a-z]?\b",
                                "",
                                sentence.casefold(),
                            ),
                        )
                    }
            active &= set(policy.selected_version_ids) | independent.keys()
        evidence = {ev.version_id: ev for ev in resolved.evidences}
        results = []
        for row in matches:
            ev = evidence.get(row["version_id"])
            if (
                ev is not None
                and ev.version_id in active
                and (
                    ev.version_id not in independent
                    or row["assignment"] in independent[ev.version_id]
                )
                and (not numbers or (ev.doc_number or "").casefold() in numbers)
                and (not labels or ev.unit_path.casefold() in labels)
                and ev.fragment_id == row["fragment_id"]
                and row["assignment"] in ev.quote
                and row["name"] in ev.quote
            ):
                companions = required.get(ev.version_id, ())
                if all(key in evidence for key in companions):
                    results.append(
                        Assignment(
                            row["org_id"],
                            row["name"],
                            ev,
                            tuple(evidence[key] for key in companions),
                        )
                    )
        return results, resolved

    async def read_versions(
        self,
        release: GraphRelease,
        *,
        version_ids: tuple[str, ...],
        as_of: date,
        budget: Budget,
        event_date: date | None = None,
        as_of_source: AsOfSource = "question_date",
    ) -> dict[str, tuple[EvidenceItem, bool]]:
        args = ReadVersionsInput(version_ids=version_ids, as_of=as_of)
        driver = self._driver(release)
        release_id = str(release.release_id)
        version_rows, dossiers = await self._read(
            budget,
            lambda timeout: queries.read_versions_temporal(
                driver,
                release_id=release_id,
                version_ids=list(args.version_ids),
                as_of=args.as_of.isoformat(),
                timeout=timeout,
            ),
        )

        unit_resolutions: dict[str, TemporalResolution] = {}
        for dossier in dossiers:
            uid = str(dossier["unit_id"])
            if uid in unit_resolutions:
                continue
            unit_input, _ = _dossier_to_temporal_input(dossier)
            unit_resolutions[uid] = resolve_unit_version(
                unit_input,
                question_date=args.as_of,
                explicit_as_of=args.as_of if as_of_source == "explicit_as_of" else None,
                event_date=event_date,
            )

        result: dict[str, tuple[EvidenceItem, bool]] = {}
        for row in version_rows:
            ev = _row_to_evidence(row, release_id)
            res = unit_resolutions.get(ev.unit_id)
            active = (
                res is not None
                and res.status in ("ACTIVE", "UNVERIFIED_MERGE", "TRANSITION_APPLIED")
                and res.selected_version_id == ev.version_id
            )
            result[ev.version_id] = (ev, active)
        return result
