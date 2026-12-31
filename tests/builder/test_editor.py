import json
from hashlib import sha256
from pathlib import Path
from uuid import UUID

import psycopg
from fakes.models import Embeddings
from fastapi.testclient import TestClient
from fixtures.builder import ask_with_history, graph_stack, login, make_client, worker_dsn
from psycopg.types.json import Jsonb

from ctu_assistant import files, worker
from ctu_assistant.builder import plan, verify, writer


def test_manifest_and_schema(tmp_path: Path) -> None:
    graph = plan.GraphPlan()
    doc = graph.node("LegalDocument", "1", 1, title="Cũ")
    baseline = {"active_release": "old", "manifest_hash": graph.manifest(tmp_path)}
    graph.nodes[doc]["props"]["title"] = "Mới"
    assert verify.diff(tmp_path, graph, baseline)["changed_nodes"] == [doc]
    assert "HAS_CONDITION" not in writer.SCHEMA["relationships"]


def test_editor(owner: str, web: TestClient, tmp_path: Path) -> None:
    web.app.state.source_root = tmp_path  # type: ignore[attr-defined]
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.build_settings(version) VALUES ('manual-v1')")
    login(web, "USER")
    assert web.get("knowledge").status_code == 403
    assert (
        web.post(
            "knowledge/upload", content=b"bad", headers={"content-type": "application/pdf"}
        ).status_code
        == 403
    )
    login(web, "LEGAL_OFFICER")
    assert (
        web.post(
            "knowledge/upload", content=b"bad", headers={"content-type": "application/pdf"}
        ).status_code
        == 422
    )
    pdf = Path("tests/fixtures/text.pdf").read_bytes()
    result = web.post("knowledge/upload", content=pdf, headers={"content-type": "application/pdf"})
    assert result.status_code == 200, result.text
    doc = result.json()
    url = "knowledge/documents/" + doc["id"]
    assert (
        web.post(
            "knowledge/upload", content=pdf, headers={"content-type": "application/pdf"}
        ).status_code
        == 409
    )
    assert web.post("knowledge/prepare", json={}).status_code == 409
    body = doc["content"]
    assert body["units"][0]["text"].startswith("Article")
    body.update(
        number="1/CTU",
        title="Quy định",
        issuer="CTU",
        issued="2020-01-01",
        effective_from="2021-01-01",
    )
    update = {"revision": doc["revision"], "content": body}
    edited = web.post(url, json=update)
    assert edited.status_code == 200, edited.text
    assert web.post(url, json=update).status_code == 409
    revision = edited.json()["revision"]
    assert (
        web.post(url + "/approve", json={"revision": doc["revision"], "public": True}).status_code
        == 409
    )
    assert (
        web.post(url + "/approve", json={"revision": revision, "public": False}).status_code == 422
    )
    assert (
        web.post(url + "/approve", json={"revision": revision, "public": True}).status_code == 200
    )
    body["title"] = "Nháp chưa đối chiếu"
    draft = web.post(url, json={"revision": revision, "content": body}).json()
    assert not draft["approved"] and draft["sequence"] == 3
    assert web.post("knowledge/prepare", json={}).status_code == 202
    with psycopg.connect(owner) as db:
        row = db.execute("SELECT snapshot_hash FROM app.build_jobs").fetchone()
        assert row
        data = files.read(tmp_path, row[0])
        assert json.loads(data)[0]["title"] == "Quy định"
        assert worker.manual(data, "manual-v1")
    assert web.post("knowledge/prepare", json={}).status_code == 409
    assert len(web.get(url).json()["history"]) == 3
    assert web.get(url, params={"revision": revision}).json()["content"]["title"] == "Quy định"


def test_exact_pdf_and_old_source_after_update(tmp_path: Path) -> None:
    embedder = Embeddings()
    pdf = Path("tests/fixtures/text.pdf").read_bytes()
    original = "Article 1. Public test."
    edited = "Article 1. Restricted test."
    with (
        graph_stack(dual=True) as (owner, _, graphs),
        make_client(
            owner, model=None, embeddings=embedder, graphs=graphs, source_root=tmp_path
        ) as web,
    ):
        with psycopg.connect(owner) as db:
            db.execute(
                "INSERT INTO app.build_settings(version,embedding) VALUES ('manual-v1',%s)",
                (Jsonb(embedder.profile.model_dump()),),
            )
        login(web)
        doc = web.post(
            "knowledge/upload", content=pdf, headers={"content-type": "application/pdf"}
        ).json()
        url = "knowledge/documents/" + doc["id"]
        body = doc["content"]
        body.update(
            number="01/2026/QĐ-ĐHCT",
            title="Quy định",
            issuer="CTU",
            issued="2026-01-01",
            effective_from="2026-01-02",
        )
        dsn = worker_dsn(owner)
        for text in (edited, original):
            body["units"][0].update(location="Điều 1", text=text)
            doc = web.post(url, json={"revision": doc["revision"], "content": body}).json()
            assert (
                web.post(
                    url + "/approve", json={"revision": doc["revision"], "public": True}
                ).status_code
                == 200
            )
            job = UUID(web.post("knowledge/prepare", json={}).json()["job_id"])
            assert worker.run_once(dsn, tmp_path, worker.manual)
            assert worker.stage(dsn, tmp_path, worker.manual, job, graphs, embedder)
            assert worker.verify_release(dsn, tmp_path, worker.manual, job, graphs)
            release = web.get(f"releases/jobs/{job}").json()["staging"]["release_id"]
            assert web.post(f"releases/{release}/approve").status_code == 200
            assert web.post(f"releases/{release}/activate").status_code == 200
            cid, run, events, messages, _ = ask_with_history(
                web, "Trích nguyên văn Điều 1 của văn bản 01/2026/QĐ-ĐHCT"
            )
            answer = messages[-1]
            assert answer["status"] == "ANSWERED", answer["text"]
            assert answer["text"] == next(e["text"] for e in events if e["event"] == "answer.delta")
            assert answer["text"].startswith("Nguyên văn PDF")
            assert answer["text"].count(original) == 1
            citation = answer["citations"][0]
            assert citation["quote"] == text
            if text == edited:
                assert answer["text"].index(original) < answer["text"].index("Bản trích đã duyệt")
                assert edited in answer["text"]
                old_path = f"runs/{run}/sources/{citation['source']['fragment_id']}"
                old_chat = f"conversations/{cid}/messages"
                old_text = answer["text"]
                image = web.get(old_path + "/image").json()
                assert image.startswith("iVBOR")
        assert web.get(old_chat).json()[-1]["text"] == old_text
        assert web.get(old_path).json() == edited
        assert web.get(old_path + "/image").json() == image
        (tmp_path / sha256(pdf).hexdigest()).write_bytes(b"changed")
        assert web.get(old_path + "/image").status_code == 503
        _, _, _, fallback, _ = ask_with_history(
            web, "Trích nguyên văn Điều 1 của văn bản 01/2026/QĐ-ĐHCT"
        )
        assert fallback[-1]["text"].startswith("Bản trích đã duyệt")
        assert "Nguyên văn PDF" not in fallback[-1]["text"]


def test_printed_metadata_is_a_suggestion_not_an_effective_date() -> None:
    from ctu_assistant.backend.knowledge import extracted_content

    content = extracted_content(
        [
            {
                "text": "Số: 12/QĐ-CTU   Cần Thơ, ngày 05 tháng 02 năm 2025\nQUYẾT ĐỊNH\nVề việc tổ chức hội nghị",
                "page": 1,
                "location": "Trang 1",
            }
        ]
    )
    assert content.number == "12/QĐ-CTU"
    assert str(content.issued) == "2025-02-05"
    assert content.title == "Về việc tổ chức hội nghị"
    assert content.effective_from is None


def test_reviewed_document_links_keep_source_and_explicit_period(tmp_path: Path) -> None:
    from uuid import uuid4

    from ctu_assistant.backend.knowledge import Content, record
    from ctu_assistant.builder.intake import Document

    ids = [uuid4() for _ in range(3)]
    records = []
    for i, key in enumerate(ids):
        content = Content.model_validate(
            {
                "number": f"{i}/CTU",
                "title": f"Văn bản {i}",
                "issuer": "CTU",
                "issued": "2024-01-01",
                "effective_from": f"202{4 + i}-01-01",
                "units": [{"location": "Điều 1", "page": 1, "text": f"Nội dung {i}"}],
                "relations": []
                if i != 1
                else [
                    {"source": 0, "label": "Thay thế", "target": ids[0]},
                    {"source": 0, "label": "Ban hành kèm theo", "target": ids[2]},
                ],
            }
        )
        records.append(record(tmp_path, key, content))
    raw = worker.manual(json.dumps(records).encode(), "manual-v1")
    graph = plan.build(tmp_path, {i: Document.model_validate(r) for i, r in enumerate(raw)})
    assert not graph.pending
    (attached,) = [e for e in graph.edges.values() if e["kind"] == "PROMULGATES"]
    assert attached["props"]["fragment"] in graph.nodes
    assert graph.nodes[attached["end"]]["props"]["effective_from"] == "2026-01-01"
    (effect,) = [n["props"] for n in graph.nodes.values() if n["label"] == "LegalEffect"]
    assert (effect["type"], effect["scope"], effect["effective_from"]) == (
        "REPLACE",
        "DOCUMENT",
        "2025-01-01",
    )
