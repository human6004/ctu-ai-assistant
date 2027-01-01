"""Only one completed exchange crosses the reporting boundary."""

import json
from datetime import datetime
from pathlib import Path
from secrets import token_bytes
from uuid import UUID, uuid4

import psycopg
from api.test_follow_up import ask, conversation
from api.test_long_term_memory import Local, eventually, local_web, memories
from fixtures import builder
from psycopg import sql

from ctu_assistant.ai import public
from ctu_assistant.ai.long_term import Candidate, replay_deletions

owner = builder.owner
KEY = token_bytes(32)


def test_review_is_scoped_and_never_exposes_chat(owner: str) -> None:
    with local_web(owner, Local(), KEY) as web, psycopg.connect(owner) as db:
        builder.login(web, "USER")
        cid = conversation(web)
        ask(web, cid, "Tin nhắn riêng ở lượt trước.")
        run, _ = ask(web, cid, "Xin chào")
        path = f"runs/{run}/feedback"
        note = "Ghi chú riêng cho người duyệt"
        body = {"reason": "citation", "note": note}
        assert web.post(path, json=body | {"answer": "spoof"}).status_code == 422
        assert web.post(path, json={"reason": "invalid"}).status_code == 422
        for reason in ("citation", "inaccurate", "system", "other"):
            assert web.post(path, json=body | {"reason": reason}).status_code == 204
        assert web.get("feedback").status_code == 403
        messages = f"conversations/{cid}/messages"
        rows = web.get(messages).json()
        assert rows[-1]["feedback_status"] == "new"
        assert all(not line.get("feedback_status") for line in rows[:-1])
        assert note not in str(rows)
        stored = db.execute("SELECT note FROM app.feedback WHERE run_id=%s", (run,)).fetchall()
        assert len(stored) == 4 and all(note.encode() not in row[0] for row in stored)
        builder.login(web, "ADMIN")
        assert web.get(messages).status_code == 404
        assert web.post(path, json=body).status_code == 404
        reports = {r["reason"]: r["feedback_id"] for r in web.get("feedback").json()}
        assert set(reports) == {"citation", "inaccurate", "system", "other"}
        assert web.get(f"feedback/{reports['system']}").status_code == 200
        builder.login(web, "LEGAL_OFFICER")
        visible = web.get("feedback").json()
        assert {r["reason"] for r in visible} == {"citation", "inaccurate"}
        assert all("note" not in r and "question" not in r for r in visible)
        hidden = f"feedback/{reports['system']}"
        assert web.get(hidden).status_code == 404
        assert web.get(hidden + "/sources/unknown").status_code == 404
        assert web.patch(hidden, json={"status": "resolved"}).status_code == 404
        detail = f"feedback/{reports['citation']}"
        result = web.get(detail).json()
        assert result["question"] == "Xin chào" and result["answer"]
        assert result["status"] == "new" and result["note"] == note
        assert result["citations"] == [] and result["release_id"] is None
        assert all(value not in str(result) for value in ("Tin nhắn riêng", cid, run, "user_id"))
        assert web.patch(detail, json={"status": "wrong"}).status_code == 422
        for status in ("processing", "resolved"):
            assert web.patch(detail, json={"status": status}).status_code == 204
            assert web.get(detail).json()["status"] == status
        assert db.execute(
            """SELECT count(*) FROM app.audit_log WHERE action='review_feedback'
               AND result='success' AND target=%s""",
            (reports["citation"],),
        ).fetchone() == (2,)
        assert note not in str(db.execute("SELECT * FROM app.audit_log").fetchall())
        builder.login(web, "USER")
        assert web.get(messages).json()[-1]["feedback_status"] == "new"
        builder.login(web, "ADMIN")
        assert (
            web.patch(f"feedback/{reports['other']}", json={"status": "resolved"}).status_code
            == 204
        )
        builder.login(web, "USER")
        assert web.get(messages).json()[-1]["feedback_status"] == "resolved"
        assert web.get(detail).status_code == 403
        assert web.patch(detail, json={"status": "new"}).status_code == 403


def test_delete_with_restore_is_scoped_to_the_owner(owner: str, tmp_path: Path) -> None:
    journal = tmp_path / "memory.jsonl"
    model = Local()
    with (
        local_web(owner, model, KEY, memory_journal=journal) as web,
        psycopg.connect(owner, autocommit=True) as db,
    ):
        who = builder.login(web, "USER")
        keep = conversation(web)
        model.items = [{"key": "presentation", "value": "Ngắn gọn"}]
        ask(web, keep, "Trả lời ngắn gọn. Thời tiết?")
        eventually(lambda: "presentation" in memories(web))
        cid = conversation(web)
        model.items = [{"key": "topic", "value": "Giờ giảng"}]
        run, _ = ask(web, cid, "Tôi theo dõi giờ giảng. Thời tiết?")
        eventually(lambda: "topic" in memories(web))
        assert web.post(f"runs/{run}/feedback", json={"reason": "system"}).status_code == 204
        path = f"conversations/{cid}"
        builder.login(web, "ADMIN")
        assert web.delete(path).status_code == 404
        builder.login(web, "USER")
        assert web.delete(path).status_code == 503
        assert not journal.exists() and web.get(path + "/messages").json()
        journal.touch()
        db.execute("UPDATE app.runs SET draining=true WHERE run_id=%s", (run,))
        assert web.delete(path).status_code == 409
        assert journal.read_bytes() == b""
        db.execute("UPDATE app.runs SET draining=false WHERE run_id=%s", (run,))
        # Copy just the rows the DELETE must erase, including encrypted LangGraph state.
        tables = {
            "app.conversations": ("conversation_id", cid),
            "app.runs": ("conversation_id", cid),
            "app.messages": ("run_id", run),
            "app.feedback": ("run_id", run),
            "ai.checkpoints": ("thread_id", cid),
            "ai.checkpoint_writes": ("thread_id", cid),
            "ai.checkpoint_blobs": ("thread_id", cid),
        }
        for table, (column, value) in tables.items():
            snapshot = sql.SQL("CREATE TEMP TABLE {} AS SELECT * FROM {} WHERE {}=%s").format(
                sql.Identifier("backup_" + table.split(".")[1]),
                sql.Identifier(*table.split(".")),
                sql.Identifier(column),
            )
            assert db.execute(snapshot, (value,)).rowcount > 0
        db.execute("CREATE TEMP TABLE backup_store AS TABLE ai.store")
        assert web.delete(path).status_code == 204
        assert json.loads(journal.read_text()) == {
            "owner": who,
            "conversation_id": cid,
            "scope": "conversation",
        }
        assert web.delete(path).status_code == 404
        # A delayed extractor reaching its write after deletion must not recreate the memory.
        sent = datetime.now().astimezone()
        web.app.state.memories.save(  # type: ignore[attr-defined]
            public.Run(
                str(uuid4()),
                UUID(run),
                UUID(cid),
                public.UserContext(UUID(who)),
                "Thử",
                sent.date(),
            ),
            uuid4(),
            sent,
            [Candidate(key="topic", value="Giờ giảng")],
        )
        for attempt in range(3):
            if attempt:
                replay_deletions(owner, KEY, journal)
            assert web.get(path + "/messages").status_code == 404
            assert web.get(f"runs/{run}/events").status_code == 404
            assert web.get(f"conversations/{keep}/messages").json()
            assert memories(web).keys() == {"presentation"}
            for table, (column, value) in tables.items():
                select = sql.SQL("SELECT 1 FROM {} WHERE {}=%s").format(
                    sql.Identifier(*table.split(".")), sql.Identifier(column)
                )
                assert not db.execute(select, (value,)).fetchone()
            if attempt == 0:
                for table in tables:
                    db.execute(
                        sql.SQL("INSERT INTO {} SELECT * FROM {}").format(
                            sql.Identifier(*table.split(".")),
                            sql.Identifier("backup_" + table.split(".")[1]),
                        )
                    )
                db.execute("TRUNCATE ai.store; INSERT INTO ai.store SELECT * FROM backup_store")
                assert web.get(path + "/messages").json() and "topic" in memories(web)
