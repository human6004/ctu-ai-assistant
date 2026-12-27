"""Ticket 20 · operational contacts via the public run stream and saved messages."""

from datetime import date

import psycopg
from api import test_applicability_conflict as fixture
from neo4j import Driver

infra = fixture.infra
active_release_and_accounts = fixture.active_release_and_accounts


def seed_contacts(
    owner: str,
    release_id: str,
    org_id: str,
    *,
    topics: tuple[str, ...] = (),
    fields: dict[str, tuple[str, str | None]] | None = None,
) -> None:
    """Operational fixture only. The graph and verified projection stay immutable."""
    with psycopg.connect(owner) as db:
        for topic in topics:
            db.execute(
                """INSERT INTO app.topic_contacts (release_id, topic, org_id)
                   VALUES (%s, %s, %s)
                   ON CONFLICT (release_id, topic) DO UPDATE SET org_id=excluded.org_id""",
                (release_id, topic, org_id),
            )
        for field, (value, source) in (fields or {}).items():
            db.execute(
                """INSERT INTO app.organization_contacts (release_id, org_id, field, value, source_ref)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (release_id, org_id, field)
                   DO UPDATE SET value=excluded.value, source_ref=excluded.source_ref""",
                (release_id, org_id, field, value, source),
            )


def test_assignment_keeps_the_required_general_and_unit_provisions(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    with fixture.make_client(
        owner, model=None, embeddings=None, graphs=drivers, clock=lambda: date(2026, 3, 15)
    ) as web:
        fixture.login_account(web, "user_cntt@example.org")
        _, _, events, messages, _ = fixture.ask_and_read(
            web, "Đơn vị nào phụ trách cấp thiết bị thực hành?"
        )
    assert events[-1]["status"] == "ANSWERED", events[-1]
    assert messages[-1]["contact_guidance"]["units"][0]["org_id"] == "CNTT"
    assert {c["quote"] for c in messages[-1]["citations"]} == {
        fixture.CTU_GEN_GV,
        fixture.CNTT_SUP_GV,
    }
    assert "hồ sơ tài khoản" in messages[-1]["text"]


def test_no_assignment_or_topic_does_not_reuse_account_unit(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    with fixture.make_client(
        owner,
        model=fixture.ScriptedChatModel(),
        embeddings=fixture.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        fixture.login_account(web, "user_local@example.org")
        _, _, events, messages, _ = fixture.ask_and_read(web, "Đơn vị nào phụ trách học bổng?")
    result = events[-1]
    assert result["event"] == "run.completed"
    assert result["contact_guidance"] == {"kind": "unknown", "units": []}
    assert result["status"] == "ABSTAINED"
    assert messages[-1]["contact_guidance"] == result["contact_guidance"]
    assert "Tổ dự án chưa xác minh" not in str(events)
    assert messages[-1]["citations"] == []


def test_configured_topic_is_only_a_suggestion_and_saved_with_sourced_fields(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, _ = active_release_and_accounts
    seed_contacts(
        owner,
        release_id,
        "KT",
        topics=("Bồi dưỡng",),
        fields={
            "phone": ("0292 000 0020", "fixture:directory#kt"),
            "email": ("unknown@example.org", None),
            "address": ("Khu thử", "fixture:directory#kt"),
        },
    )
    with fixture.make_client(
        owner,
        model=fixture.ScriptedChatModel(),
        embeddings=fixture.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        fixture.login_account(web, "user_local@example.org")
        cid, _, events, messages, _ = fixture.ask_and_read(web, "Đơn vị nào phụ trách bồi dưỡng?")
        result = events[-1]
        assert result["status"] == "ABSTAINED"
        expected = {
            "kind": "suggested",
            "units": [
                {
                    "org_id": "KT",
                    "name": "Khoa Kinh tế",
                    "claim_ids": [],
                    "phone": "0292 000 0020",
                    "email": None,
                    "address": "Khu thử",
                }
            ],
        }
        assert result["contact_guidance"] == expected
        assert messages[-1]["contact_guidance"] == expected
        assert messages[-1]["claims"] == messages[-1]["citations"] == []
        assert "unknown@example.org" not in str(events)
        seed_contacts(owner, release_id, "CNTT", topics=("Bồi dưỡng",))
        reopened = web.get(f"conversations/{cid}/messages").json()
        assert reopened[-1]["contact_guidance"] == expected
        _, _, current, _, _ = fixture.ask_and_read(web, "Đơn vị nào phụ trách bồi dưỡng?")
        assert current[-1]["contact_guidance"]["units"][0]["name"] == "Khoa Công nghệ Thông tin"


def test_topic_must_match_a_single_specific_phrase_in_the_pinned_projection(
    infra: tuple[str, dict[str, Driver]],
    active_release_and_accounts: tuple[str, dict[str, str]],
) -> None:
    owner, drivers = infra
    release_id, _ = active_release_and_accounts
    seed_contacts(owner, release_id, "CTU", topics=("Hội thảo", "Nghiên cứu"))
    seed_contacts(owner, release_id, "CNTT", topics=("Hội thảo khoa học",))
    seed_contacts(owner, release_id, "account-only", topics=("Văn thư",))
    with psycopg.connect(owner) as db:
        other = db.execute(
            """INSERT INTO app.build_jobs (snapshot_id, snapshot_hash, target, version, state, staging)
               SELECT snapshot_id, snapshot_hash, 'neo4j-green', version, 'Retired', staging
               FROM app.build_jobs WHERE release_id=%s RETURNING release_id""",
            (release_id,),
        ).fetchone()
        assert other
    seed_contacts(
        owner,
        str(other[0]),
        "CNTT",
        topics=("Thực tập",),
        fields={"email": ("retired@example.org", "fixture:old")},
    )
    with fixture.make_client(
        owner,
        model=fixture.ScriptedChatModel(),
        embeddings=fixture.ControlledEmbeddings(),
        graphs=drivers,
        clock=lambda: date(2026, 3, 15),
    ) as web:
        fixture.login_account(web, "user_local@example.org")
        _, _, events, _, _ = fixture.ask_and_read(web, "Đơn vị nào phụ trách HỘI THẢO khoa học?")
        guidance = events[-1]["contact_guidance"]
        assert guidance["kind"] == "suggested"
        assert [u["org_id"] for u in guidance["units"]] == ["CNTT"]
        assert "retired@example.org" not in str(events)
        for phrase in ("hội thảo khoa học, nghiên cứu", "văn thư", "thực tập", "hội thảomẫu"):
            _, _, events, _, _ = fixture.ask_and_read(web, f"Đơn vị nào phụ trách {phrase}?")
            assert events[-1]["contact_guidance"] == {"kind": "unknown", "units": []}
