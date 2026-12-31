"""The in-process interface between conversations and the AI runtime."""

from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, NotRequired, Protocol, TypedDict
from uuid import UUID

from psycopg import Connection
from psycopg.rows import DictRow
from pydantic import BaseModel, ConfigDict, Field

from ctu_assistant.models import EmbeddingProfile

type Status = Literal["ANSWERED", "PARTIAL", "CLARIFY", "ABSTAINED", "UNAVAILABLE"]
type PolicyAction = Literal[
    "UNAVAILABLE", "ABSTAIN", "CLARIFY", "RETRIEVE_MORE", "PARTIAL", "ANSWER"
]
type Stage = Literal[
    "queued", "understanding", "retrieving", "checking_validity", "generating", "verifying"
]


class Claim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    claim_id: str
    kind: Literal["quote", "summary"]
    text: str
    evidence_refs: list[str]


class CitationDocument(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    doc_id: str
    number: str | None = None
    title: str
    issuer: str


class CitationVersion(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    version_id: str
    valid_from: str
    valid_to: str | None = None


class CitationSource(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    fragment_id: str
    page: int
    offset: int
    length: int
    sha256: str


class Citation(BaseModel):
    """System-assembled citation from read-back evidence. Real unit_path structure stays TBD."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    claim_id: str
    document: CitationDocument
    unit_id: str
    unit_path: str
    chapter: str | None = None
    parent_article: str | None = None
    version: CitationVersion
    quote: str
    source_ref: str
    source: CitationSource
    note: str | None = None


class ContactUnit(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    org_id: str
    name: str
    claim_ids: list[str]
    phone: str | None = None
    email: str | None = None
    address: str | None = None


class ContactGuidance(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    kind: Literal["assigned", "suggested", "unknown"]
    units: list[ContactUnit]


class RunTrace(BaseModel):
    """Technical telemetry only — never stores question, answer, quote text, or user PII."""

    model_config = ConfigDict(frozen=True, extra="forbid")
    route_path: str | None = None
    as_of_source: str | None = None
    temporal_rules_version: str | None = None
    applicability_rules_version: str | None = None
    conflict_rules_version: str | None = None
    reasoning_rule_ids: list[str] = Field(default_factory=list)
    used_assumption_sources: list[str] = Field(default_factory=list)
    channels_used: list[str] = Field(default_factory=list)
    allowlist_version: str | None = None
    fulltext_variant: str | None = None
    structured_conditions_enabled: bool = False
    reranker_enabled: bool = False
    reranker_used: bool = False
    reranker_fallback: bool = False
    retrieval_iterations: int = 0
    tool_calls: int = 0
    model_calls: int = 0
    regenerations: int = 0
    candidates_by_channel: dict[str, int] = Field(default_factory=dict)
    fused_unit_count: int = 0
    evidence_count: int = 0
    budget_exhausted: str | None = None


@dataclass(frozen=True)
class UserContext:
    user_id: UUID
    org_id: str | None = None
    position: str | None = None
    # Unverified profile hints. Never use these as a legal org_id or legal evidence.
    account_unit_id: UUID | None = None
    account_unit_name: str | None = None
    form_of_address: Literal["Anh/Chị", "Thầy/Cô", "Trung tính"] = "Anh/Chị"


@dataclass(frozen=True)
class GraphRelease:
    release_id: UUID
    target: str
    embedding: EmbeddingProfile


class PreviousTurn(TypedDict):
    run_id: str
    message_id: str
    as_of: str
    as_of_source: str | None
    question: str
    replies: list[tuple[str, str, list[str]]]
    documents: list[str]
    source_units: NotRequired[list[str]]


@dataclass(frozen=True)
class Run:
    request_id: str
    run_id: UUID
    conversation_id: UUID
    user_context: UserContext
    question: str
    as_of: date
    release: GraphRelease | None = None
    submission_date: date | None = None
    as_of_source: Literal["explicit_as_of", "event_date", "question_date"] = "question_date"

    @property
    def thread_id(self) -> UUID:
        return self.conversation_id


@dataclass(frozen=True)
class Answer:
    text: str
    status: Status
    model_profile: str
    reason: str | None = None
    question_standalone: str | None = None
    claims: tuple[Claim, ...] = ()
    citations: tuple[Citation, ...] = ()
    policy_version: str | None = None
    policy_action: PolicyAction | None = None
    trace: RunTrace | None = None
    contact_guidance: ContactGuidance | None = None
    personal_sources: tuple[bool, ...] = ()
    allow_contact_suggestion: bool = False
    evidence_version_ids: frozenset[str] = frozenset()
    as_of: date | None = None


@dataclass(frozen=True)
class ClarificationRequest:
    question: str
    missing_facts: tuple[str, ...]
    options: tuple[str, ...] = ()
    model_profile: str = "ctu-templates-v1"
    reason: str = "missing_fact"
    citations: tuple[Citation, ...] = ()
    policy_version: str | None = None
    policy_action: PolicyAction = "CLARIFY"
    trace: RunTrace | None = None
    as_of: date | None = None


type MemoryKey = Literal["role", "unit", "presentation", "topic"]


class MemoryItem(BaseModel):
    id: UUID
    key: MemoryKey
    value: str
    conversation_id: UUID
    message_id: UUID
    updated_at: datetime


class PersonalMemory(Protocol):
    def list_items(self, owner: UUID) -> list[MemoryItem]: ...

    def delete(
        self, db: Connection[DictRow], owner: UUID, target: UUID | None, guard: Callable[[], None]
    ) -> bool: ...

    def delete_conversation(
        self, db: Connection[DictRow], owner: UUID, conversation_id: UUID, guard: Callable[[], None]
    ) -> None: ...

    async def remember(self, run: Run, source: UUID, sent: datetime, text: str) -> None: ...


class Assistant(Protocol):
    memories: PersonalMemory | None

    def explicit_as_of(self, text: str) -> date | None: ...

    def resolve_dates(
        self, text: str, *, question_date: date
    ) -> tuple[date, date | None, Literal["explicit_as_of", "event_date", "question_date"]]: ...

    def start_run(self, run: Run) -> AsyncIterator[Stage | ClarificationRequest | Answer]: ...

    def resume_run(
        self, run: Run, reply: str
    ) -> AsyncIterator[Stage | ClarificationRequest | Answer]: ...

    async def has_pending_clarification(self, thread_id: UUID, run_id: UUID) -> bool: ...

    def cancel_run(self, run_id: UUID) -> None: ...
