"""Conceptual intake only. External snapshot encoding belongs to the adapter."""

import re
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import date
from pathlib import Path
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StringConstraints,
    ValidationError,
    field_validator,
)

from ctu_assistant import files
from ctu_assistant.registry import Exclusion, IntakeError, OmittedReference, PublicMetadata, Report

type Decoder = Callable[[bytes, str], Sequence[object]]
type Text = Annotated[str, StringConstraints(pattern=r"\S")]


class Amendment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    document: Text
    unit: Text
    verified: StrictBool


class Unit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: Text
    page: int = Field(gt=0, strict=True)
    location: Text
    key: Text | None = None
    number: Text | None = None
    offset: int | None = Field(default=None, ge=0, strict=True)
    amends: Amendment | None = None


class Document(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: Text
    kind: Text
    number: Text | None
    title: Text
    promulgated_by: Text | None = None
    effective_clause: Text | None = None
    inherit_clause: Text | None = None
    issuer: Text
    issued: date
    effective_from: date | None
    effective_to: date | None = None
    units: list[Unit] = Field(min_length=1)
    method: Text
    source_hash: str = Field(pattern="^[0-9a-f]{64}$")
    references: list[Text] = []
    distribution: str
    publish_metadata: StrictBool

    @field_validator("issued", "effective_from", "effective_to", mode="before")
    @classmethod
    def legal_date(cls, value: object) -> object:
        # Never infer a legal date from a Unix timestamp.
        if isinstance(value, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
            return value
        if value is None or isinstance(value, date):
            return value
        raise ValueError


def exclusion(index: int, record: dict[str, object]) -> Exclusion:
    metadata = None
    number, title = record.get("number"), record.get("title")
    if (
        record.get("publish_metadata") is True
        and isinstance(number, str)
        and isinstance(title, str)
        and "\x00" not in number
        and "\x00" not in title
    ):
        metadata = PublicMetadata(number=number, title=title)
    return Exclusion(
        record=index,
        reason="restricted" if record.get("distribution") == "restricted" else "unknown",
        metadata=metadata,
    )


def validate(
    root: Path,
    digest: str,
    version: str,
    decode: Decoder,
    *,
    documents: dict[int, Document] | None = None,
) -> Report:
    report = Report()
    try:
        records = decode(files.read(root, digest), version)
    except (OSError, ValueError):
        report.errors.append(IntakeError(record=None, field="manifest", code="invalid_manifest"))
        return report

    # References are checked against the original manifest. Exclusion is not a source error.
    keyed = [r for r in records if isinstance(r, dict) and isinstance(r.get("key"), str)]
    keys = Counter(r["key"] for r in keyed)
    permitted = {r["key"] for r in keyed if r.get("distribution") == "all"}
    for index, record in enumerate(records, 1):
        if not isinstance(record, dict):
            report.errors.append(IntakeError(record=index, field="record", code="invalid"))
            continue
        if record.get("distribution") != "all":
            report.excluded.append(exclusion(index, record))
            continue
        try:
            doc = Document.model_validate(record)
        except ValidationError as exc:
            for error in exc.errors(include_input=False):
                field = str(error["loc"][0])
                report.errors.append(
                    IntakeError(
                        record=index,
                        field=field if field in Document.model_fields else "record",
                        code="missing" if error["type"] == "missing" else "invalid",
                    )
                )
            continue
        if keys[doc.key] > 1:
            report.errors.append(IntakeError(record=index, field="key", code="duplicate"))
        if not doc.promulgated_by:
            for required in ("number", "effective_from"):
                if getattr(doc, required) is None:
                    report.errors.append(IntakeError(record=index, field=required, code="missing"))
        if doc.effective_to and doc.effective_from and doc.effective_from > doc.effective_to:
            report.errors.append(
                IntakeError(record=index, field="effective_to", code="reversed_period")
            )
        for position, ref in enumerate(doc.references, 1):
            if ref not in keys:
                report.errors.append(
                    IntakeError(record=index, field="references", code="broken_reference")
                )
            elif ref not in permitted:
                report.omitted_references.append(OmittedReference(record=index, position=position))
        try:
            files.read(root, doc.source_hash)
        except (OSError, ValueError) as exc:
            code = "hash_mismatch" if isinstance(exc, ValueError) else "file_unavailable"
            report.errors.append(IntakeError(record=index, field="source_hash", code=code))
        report.accepted.append(index)
        if documents is not None:
            documents[index] = doc
    if report.errors:
        report.accepted.clear()
        if documents is not None:
            documents.clear()
    return report
