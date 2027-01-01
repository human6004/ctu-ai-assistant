"""Builder vocabulary and the fields exposed in the read-only graph browser."""

# Keep the order of the published trial-4 schema for existing release fingerprints.
NODES = {
    "Organization": "name",
    "Subject": "name dimension",
    "Function": "text effective_from effective_to",
    "Topic": "name",
    "LegalDocument": "number title kind issuer issued effective_from effective_to",
    "LegalUnit": "kind key",
    "LegalUnitVersion": "label text number effective_from effective_to",
    "LegalEffect": "source_label type scope effective_from effective_to verification_status",
    "TransitionRule": "before effective_from effective_to",
    "SourceFragment": "location page text method",
    "SourceFile": "sha256",
    "Procedure": "key version effective_from effective_to",
    "ProcedureStep": "order text",
    "ExternalReference": "document_number document_title reference_text status",
    "PrecedenceRule": "rule_id strategy description topic",
}

# Directed paths emitted by plan and relations. These describe the mapper, not extra constraints.
LINKS = {
    "ISSUED_BY": "LegalDocument>Organization",
    "APPLIES_TO": "LegalUnitVersion>Organization Subject",
    "BELONGS_TO": "Organization>Organization",
    "HAS_FUNCTION": "Organization>Function",
    "HAS_TOPIC": "LegalUnitVersion Function>Topic",
    "HAS_PRECEDENCE_RULE": "LegalUnitVersion>PrecedenceRule",
    "DELEGATED_BY": "LegalUnitVersion>LegalUnitVersion",
    "COMPLEMENTS": "LegalUnitVersion>LegalUnitVersion",
    "HAS_UNIT": "LegalDocument>LegalUnit",
    "HAS_CHILD": "LegalUnit>LegalUnit",
    "HAS_VERSION": "LegalUnit>LegalUnitVersion",
    "PRODUCES": "LegalDocument LegalEffect>LegalUnitVersion",
    "TERMINATES": "LegalEffect>LegalUnitVersion",
    "SOURCED_FROM": "LegalDocument LegalUnit LegalUnitVersion Organization Subject Function LegalEffect TransitionRule Procedure ProcedureStep ExternalReference PrecedenceRule>SourceFragment",
    "IN_FILE": "SourceFragment>SourceFile",
    "HAS_STEP": "Procedure>ProcedureStep",
    "RESPONSIBLE_FOR": "Organization>ProcedureStep",
    "BASED_ON": "LegalDocument>LegalDocument",
    "CITES": "LegalDocument>LegalDocument ExternalReference",
    "GUIDES": "LegalDocument>LegalDocument",
    "HAS_TRANSITION": "LegalUnitVersion>TransitionRule",
    "CONTINUES": "TransitionRule>LegalUnitVersion",
    "CAUSES": "LegalDocument>LegalEffect",
    "TARGETS": "LegalEffect>LegalDocument LegalUnit",
    "PROMULGATES": "LegalDocument>LegalDocument",
    "EFFECTIVE_BY": "LegalDocument>SourceFragment",
}

SCHEMA = {
    "schema_version": "trial-4",
    "labels": list(NODES),
    "relationships": list(LINKS),
    "constraints": ["entity_id"],
    "analyzer": "standard-no-stop-words",
    "vector": "unit_vector:LegalUnitVersion.embedding:cosine",
    "fulltext": "unit_text:LegalUnitVersion.text",
}

PATHS = [
    (a, kind, b)
    for kind, pair in LINKS.items()
    for a in pair.split(">")[0].split()
    for b in pair.split(">")[1].split()
] + [
    ("Procedure", "SOURCED_FROM", "LegalDocument"),
    ("LegalUnitVersion", "CITES", "LegalUnit"),
    ("LegalUnitVersion", "CITES", "ExternalReference"),
]
