"""Read operational contacts for a pinned release, never from account profiles."""

import re
import unicodedata

from ctu_assistant.ai.public import Answer, ContactGuidance, ContactUnit, Run

from .identity import DB


def _normalize(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def contact_guidance(db: DB, run: Run, answer: Answer) -> ContactGuidance | None:
    guidance = answer.contact_guidance
    if guidance is None or run.release is None:
        return guidance
    release_id = run.release.release_id
    units = guidance.units
    if guidance.kind == "unknown":
        if not answer.allow_contact_suggestion:
            return guidance
        question = _normalize(answer.question_standalone or run.question)
        rows = db.execute(
            """SELECT d.topic, o.org_id, o.name FROM app.topic_contacts d
               JOIN app.build_jobs j USING (release_id)
               CROSS JOIN LATERAL jsonb_to_recordset(j.staging->'organizations')
                   AS o(org_id text, name text, effective_from date, effective_to date)
               WHERE d.release_id=%s AND d.org_id=o.org_id
                 AND o.effective_from <= %s
                 AND (o.effective_to IS NULL OR %s < o.effective_to)""",
            (release_id, run.as_of, run.as_of),
        )
        matches = []
        for row in rows:
            topic = _normalize(row["topic"])
            if topic:
                for hit in re.finditer(rf"(?<!\w){re.escape(topic)}(?!\w)", question):
                    matches.append((hit.span(), topic, row["org_id"], row["name"]))
        # A shorter configured topic inside the same phrase is not a second subject.
        specific = {
            (topic, org_id, name)
            for span, topic, org_id, name in matches
            if not any(
                other != span and other[0] <= span[0] and other[1] >= span[1]
                for other, *_ in matches
            )
        }
        if len(specific) != 1:
            return guidance
        _, org_id, name = specific.pop()
        units = [ContactUnit(org_id=org_id, name=name, claim_ids=[])]

    fields: dict[str, dict[str, str]] = {}
    for item in db.execute(
        """SELECT org_id, field, value, source_ref FROM app.organization_contacts
           WHERE release_id=%s AND org_id=ANY(%s)""",
        (release_id, [unit.org_id for unit in units]),
    ):
        if (item["source_ref"] or "").strip() and item["value"].strip():
            fields.setdefault(item["org_id"], {})[item["field"]] = item["value"].strip()
    return ContactGuidance(
        kind="assigned" if guidance.kind == "assigned" else "suggested",
        units=[
            ContactUnit(
                org_id=unit.org_id,
                name=unit.name,
                claim_ids=unit.claim_ids,
                phone=fields.get(unit.org_id, {}).get("phone"),
                email=fields.get(unit.org_id, {}).get("email"),
                address=fields.get(unit.org_id, {}).get("address"),
            )
            for unit in units
        ],
    )
