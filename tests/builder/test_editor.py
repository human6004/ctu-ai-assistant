import base64
import json
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import psycopg
import pytest
from fakes.models import Embeddings
from fastapi.testclient import TestClient
from fixtures.builder import ask_with_history, graph_stack, login, make_client, worker_dsn
from psycopg.types.json import Jsonb

from ctu_assistant import files, worker
from ctu_assistant.builder import plan, verify
from ctu_assistant.graph.schema import PATHS, SCHEMA


def test_editor(owner: str, web: TestClient, tmp_path: Path) -> None:
    web.app.state.source_root = tmp_path  # type: ignore[attr-defined]
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.build_settings(version) VALUES ('manual-v1')")
    login(web, "USER")
    assert web.get("knowledge").status_code == 403
    assert web.get(f"knowledge/dossiers/{uuid4()}").status_code == 403
    assert web.get("knowledge/schema").status_code == 403
    assert web.get("knowledge/progress").status_code == 403
    assert web.get(f"knowledge/releases/{uuid4()}/revisions").status_code == 403
    assert web.get(f"knowledge/graph/{uuid4()}").status_code == 403
    assert (
        web.post(
            "knowledge/upload", content=b"bad", headers={"content-type": "application/pdf"}
        ).status_code
        == 403
    )
    login(web, "LEGAL_OFFICER")
    schema = web.get("knowledge/schema").json()
    assert list(schema["nodes"]) == SCHEMA["labels"]
    assert list(schema["links"]) == SCHEMA["relationships"]
    assert web.get(f"knowledge/graph/{uuid4()}").status_code == 404
    assert (
        web.post(
            "knowledge/upload", content=b"bad", headers={"content-type": "application/pdf"}
        ).status_code
        == 422
    )
    pdf = Path("tests/fixtures/text.pdf").read_bytes()
    result = web.post("knowledge/upload", content=pdf, headers={"content-type": "application/pdf"})
    assert result.status_code == 202, result.text
    assert worker.import_once(worker_dsn(owner), tmp_path)
    doc = web.get("knowledge/documents/" + result.json()["id"]).json()
    url = "knowledge/documents/" + doc["id"]
    assert (
        web.post(
            "knowledge/upload", content=pdf, headers={"content-type": "application/pdf"}
        ).status_code
        == 409
    )
    package = web.get(url + "/export", params={"revision": doc["revision"]}).json()
    assert package["sha256"] == sha256(pdf).hexdigest()
    package["sha256"] = "0" * 64
    assert (
        web.post(
            "knowledge/upload",
            content=json.dumps(package).encode(),
            headers={"content-type": "application/octet-stream"},
        ).status_code
        == 422
    )
    source = pdf + b"\n"
    package.update(source=base64.b64encode(source).decode(), sha256=sha256(source).hexdigest())
    headers = {"content-type": "application/octet-stream"}
    bad = web.post("knowledge/upload", content=b"%PDF-bad", headers=headers).json()["id"]
    package["content"]["units"][0]["page"] = 2
    wrong = web.post("knowledge/upload", content=json.dumps(package).encode(), headers=headers)
    assert wrong.status_code == 202
    assert worker.import_once(worker_dsn(owner), tmp_path)
    assert worker.import_once(worker_dsn(owner), tmp_path)
    failed = web.get("knowledge").json()["imports"]
    assert len(failed) == 2 and all(f["state"] == "failed" for f in failed)
    package["content"]["units"][0]["page"] = 1
    second = web.post("knowledge/upload", content=json.dumps(package).encode(), headers=headers)
    assert second.status_code == 202 and second.json()["id"] == wrong.json()["id"]
    assert worker.import_once(worker_dsn(owner), tmp_path)
    assert web.get("knowledge").json()["imports"][0]["state"] == "failed"
    assert web.post(f"knowledge/imports/{bad}/retry").status_code == 200
    assert web.post(f"knowledge/imports/{bad}/retry").status_code == 409
    assert worker.import_once(worker_dsn(owner), tmp_path)
    url2 = "knowledge/documents/" + second.json()["id"]
    imported = web.get(url2).json()
    assert imported["content"] == package["content"] and not imported["approved"]
    package["content"]["title"] = "Nhập lại"
    package["content"]["units"][0]["text"] = "Thời hạn mới là 15 ngày."
    reimport = web.post(
        "knowledge/upload",
        params={"revision": imported["revision"]},
        content=json.dumps(package).encode(),
        headers=headers,
    )
    assert reimport.status_code == 202 and reimport.json()["sequence"] == 2
    assert (
        web.post(
            "knowledge/upload",
            params={"revision": imported["revision"]},
            content=json.dumps(package).encode(),
            headers=headers,
        ).status_code
        == 409
    )
    imported = reimport.json()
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
    amended = imported["content"]
    amended.update(
        number="2/CTU",
        issuer="CTU",
        title="Sửa đổi",
        issued="2022-01-01",
        effective_from="2022-01-01",
        relations=[
            {
                "source": 0,
                "target": doc["id"],
                "target_revision": revision,
                "target_unit": 0,
                "label": "Sửa đổi",
                "replaces_text": True,
            }
        ],
    )
    for confirmed in (False, True):
        amended["relations"][0]["confirmed"] = confirmed
        imported = web.post(
            url2, json={"revision": imported["revision"], "content": amended}
        ).json()
        review = web.post(
            url2 + "/approve", json={"revision": imported["revision"], "public": True}
        )
        assert review.status_code == (200 if confirmed else 422), review.text
    assert web.post("knowledge/prepare", json={}).status_code == 202
    with psycopg.connect(owner) as db:
        row = db.execute("SELECT snapshot_hash FROM app.build_jobs").fetchone()
        assert row
        data = files.read(tmp_path, row[0])
        from ctu_assistant.builder.intake import Document

        snapshot = worker.manual(data, "manual-v1")
        documents = {n: Document.model_validate(d) for n, d in enumerate(snapshot)}
        assert {d.title for d in documents.values()} == {"Quy định", "Sửa đổi"}
        graph = plan.build(tmp_path, documents)
        assert not graph.pending
        assert graph.nodes[graph.versions[doc["id"], "0"]]["props"]["effective_to"] == "2022-01-01"
        assert (
            graph.nodes[graph.versions[imported["id"], "0"]]["props"]["text"]
            == "Thời hạn mới là 15 ngày."
        )
    assert web.post("knowledge/prepare", json={}).status_code == 409
    assert len(web.get(url).json()["history"]) == 3
    assert web.get(url, params={"revision": revision}).json()["content"]["title"] == "Quy định"

    # A later correction must not silently retarget an already reviewed amendment.
    body["units"][0]["text"] = "Nội dung đích đã đổi."
    assert web.post(url, json={"revision": draft["revision"], "content": body}).status_code == 422
    assert web.post(
        url,
        json={"revision": draft["revision"], "pages": [body["units"][0]["text"]], "analyze": True},
    ).is_success
    assert worker.import_once(worker_dsn(owner), tmp_path)
    changed = web.post(
        url, json={"revision": web.get(url).json()["revision"], "content": body}
    ).json()
    assert (
        web.post(
            url + "/approve", json={"revision": changed["revision"], "public": True}
        ).status_code
        == 200
    )
    conflict = web.post("knowledge/prepare", json={})
    assert conflict.status_code == 409 and "2/CTU" in conflict.text, conflict.text
    assert web.post(
        url, json={"revision": changed["revision"], "pages": ["## Sửa tiếp"]}
    ).is_success
    library = web.get("knowledge").json()
    row = next(d for d in library["documents"] if d["id"] == doc["id"])
    assert row["markdown_edit"] > row["accepted_sequence"]
    release = library["jobs"][0]["release_id"]
    for path in ("knowledge/prepare", f"releases/{release}/approve"):
        blocked = web.post(path, json={})
        assert blocked.status_code == 409 and "Markdown" in blocked.text, blocked.text


def test_exact_pdf_and_old_source_after_update(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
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
        assert worker.import_once(worker_dsn(owner), tmp_path)
        doc = web.get(url).json()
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
            assert web.post(
                url, json={"revision": doc["revision"], "pages": [text], "analyze": True}
            ).is_success
            assert worker.import_once(dsn, tmp_path)
            doc = web.get(url).json()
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
            graph_url = f"knowledge/graph/{release}"
            if text == edited:
                first_url = graph_url

                def offline(*args: object, **kwargs: object) -> None:
                    raise ValueError from TimeoutError("PRIVATE_GRAPH_DETAIL")

                state = web.app.state  # type: ignore[attr-defined]
                browse = state.browse
                try:
                    state.browse = offline
                    error = web.get(graph_url, params={"q": "PRIVATE_QUERY"})
                finally:
                    state.browse = browse
                assert error.status_code == 503
                assert "graph_read_failed" in caplog.text and "TimeoutError" in caplog.text
                assert "PRIVATE_" not in caplog.text + error.text
            response = web.get(graph_url, params={"q": text, "document": doc["id"]})
            assert response.status_code == 200, response.headers["X-Request-ID"]
            simple = response.json()
            assert simple["center"]["label"] == "LegalUnit"
            assert simple["center"]["title"] == "Điều 1"
            assert simple["center"]["owner"] == body["number"]
            assert simple["center"]["props"]["text"] == text
            assert simple["source"]["revision"] == doc["revision"]
            assert [(e["kind"], e["outgoing"]) for e in simple["edges"]] == [("HAS_UNIT", False)]
            assert simple["totals"]["versions"] == 1
            view = web.get(
                graph_url,
                params={
                    "document": doc["id"],
                    "q": "Điều 1",
                    "label": "LegalUnitVersion",
                    "simple": False,
                },
            ).json()
            assert view["totals"]["documents"] == view["totals"]["units"] == 1
            assert view["center"]["props"]["text"] == text
            assert view["source"]["revision"] == doc["revision"] and view["source"]["unit"] == 0
            assert "embedding" not in str(view)
            related = web.get(
                graph_url,
                params={"focus": view["center"]["id"], "kind": "HAS_VERSION", "simple": False},
            ).json()
            assert related["hits"] == []
            assert [e["kind"] for e in related["edges"]] == ["HAS_VERSION"]
            assert web.post(f"releases/{release}/approve").status_code == 200
            if text == edited:
                with psycopg.connect(owner) as db:
                    db.execute("""UPDATE app.build_settings SET embedding =
                        embedding || '{"model_id":"different"}'::jsonb""")
                assert web.post(f"releases/{release}/activate").status_code == 409
                assert web.get("knowledge").json()["jobs"][0]["incompatible"]
                with psycopg.connect(owner) as db:
                    db.execute(
                        "UPDATE app.build_settings SET embedding=%s",
                        (Jsonb(embedder.profile.model_dump()),),
                    )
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
                assert (
                    web.post(f"runs/{run}/feedback", json={"reason": "citation"}).status_code == 204
                )
                report = web.get("feedback").json()[0]["feedback_id"]
                source = f"feedback/{report}/sources/{citation['source']['fragment_id']}"
                revision = doc["revision"]
        assert web.get(first_url).status_code == 404
        assert web.get(source).json() == {
            "document_id": doc["id"],
            "revision": revision,
            "image": image,
        }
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
        jobs = web.get("knowledge").json()["jobs"]
        backup = next(j["release_id"] for j in jobs if j["state"] == "Retired")
        assert all(j["revisions"] is None for j in jobs if j["state"] == "Retired")
        assert web.get(f"knowledge/releases/{backup}/revisions").json()
        progress = web.get("knowledge/progress").json()
        assert "documents" not in progress and "jobs" in progress
        with psycopg.connect(owner) as db:
            db.execute("""UPDATE app.build_settings SET embedding =
                embedding || '{"model_id":"different"}'::jsonb""")
        assert web.post("knowledge/prepare", json={"replace_backup": backup}).status_code == 202


def test_document_draft_preserves_blocks_and_checks_model_references() -> None:
    from ctu_assistant.ingestion import Suggestion, assemble

    target = uuid4()
    text = [
        "Số: 12/QĐ-CTU   Cần Thơ, ngày 05 tháng 02 năm 2025",
        "QUYẾT ĐỊNH",
        "Về việc tổ chức hội nghị",
        "Điều 1. Sửa đổi Điều 5 của 1/QĐ-CTU",
        "Giữ nguyên hàng này.",
        "Phụ lục I. Lịch",
    ]
    blocks = [
        {"page": 1 if i < 5 else 2, "text": t, "bounds": [0, i / 10, 1, (i + 1) / 10]}
        for i, t in enumerate(text)
    ]
    proposal = Suggestion.model_validate(
        {
            "number": "12/QĐ-CTU",
            "category": text[1],
            "title": text[2],
            "issuer": "Bịa",
            "issued": "2025-02-05",
            "effective_from": "2027-02-05",
            "headings": [{"source": 3, "location": "Điều 1"}, {"source": -1, "location": "Điều 9"}],
            "relations": [
                {"source": 3, "label": "Sửa đổi", "location": "Điều 5", "number": "1/QĐ-CTU"},
                {"source": 0, "label": "Căn cứ", "location": "", "number": "99"},
            ],
        }
    )
    targets = [
        {"document_id": target, "number": "1/QĐ-CTU", "units": [{"key": "2", "location": "Điều 5"}]}
    ]
    draft, boxes, check = assemble(blocks, [(0, 5, proposal)], targets)
    assert check and not draft.issuer and draft.effective_from is None
    assert draft.number == "12/QĐ-CTU" and str(draft.issued) == "2025-02-05"
    assert draft.title == text[2] and draft.category == text[1]
    assert "\n".join(u.text for u in draft.units) == "\n".join(text)
    assert [u.location for u in draft.units] == ["Trang 1", "Điều 1", "Trang 2"]
    assert boxes[1] == [0, 0.3, 1, 0.5] and draft.units[-1].page == 2
    (link,) = draft.relations
    assert (link.source, link.target, link.target_unit) == (1, target, 2)
    assert not link.confirmed and not link.replaces_text
    for candidates in (
        [],
        [*targets, dict(targets[0], document_id=uuid4())],
        [dict(targets[0], units=[])],
    ):
        unresolved, _, warning = assemble(blocks, [(0, 5, proposal)], candidates)
        assert warning and not unresolved.relations
        assert unresolved.pending[0].number == "1/QĐ-CTU"
    raw, regions, _ = assemble(blocks, [], [])
    assert not raw.number and not raw.relations
    assert [u.text for u in raw.units] == text and regions == [b["bounds"] for b in blocks]


def test_reviewed_document_links_keep_source_and_explicit_period(tmp_path: Path) -> None:
    from ctu_assistant.backend.knowledge import record
    from ctu_assistant.builder.intake import Document
    from ctu_assistant.ingestion import Content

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
                "units": [
                    {"location": "Điều 1", "page": 1, "text": f"Nội dung {i}"},
                    {"location": "Điều 2", "page": 1, "text": "Chưa đủ căn cứ", "held": True},
                    {"location": "Khoản 1", "page": 1, "text": "Mục phụ thuộc"},
                ],
                "relations": []
                if i != 1
                else [
                    {"confirmed": True, "source": 0, "label": "Thay thế", "target": ids[0]},
                    {
                        "confirmed": True,
                        "source": 0,
                        "label": "Ban hành kèm theo",
                        "target": ids[2],
                    },
                ],
            }
        )
        records.append(record(tmp_path, key, content))
        assert len(records[-1]["units"]) == 1
        assert files.read(tmp_path, records[-1]["source_hash"]).decode().strip() == f"Nội dung {i}"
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

    assert {kind for _, kind, _ in PATHS} == set(SCHEMA["relationships"])
    for edge in graph.edges.values():
        start, end = graph.nodes[edge["start"]], graph.nodes[edge["end"]]
        assert (start["label"], edge["kind"], end["label"]) in PATHS
    assert "HAS_CONDITION" not in SCHEMA["relationships"]
    baseline = {"active_release": "old", "manifest_hash": graph.manifest(tmp_path)}
    doc = next(key for key, n in graph.nodes.items() if n["label"] == "LegalDocument")
    graph.nodes[doc]["props"]["title"] = "Mới"
    assert verify.diff(tmp_path, graph, baseline)["changed_nodes"] == [doc]


def test_markdown_round_trip_and_reanalysis(
    owner: str, web: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from ctu_assistant import ingestion, pdf

    web.app.state.source_root = tmp_path  # type: ignore[attr-defined]
    with psycopg.connect(owner) as db:
        db.execute(
            "INSERT INTO app.build_settings(version) VALUES ('manual-v1') ON CONFLICT DO NOTHING"
        )
    login(web, "ADMIN")
    data = Path("tests/fixtures/text.pdf").read_bytes() + b"\n% markdown"
    snippet = "<script>bad()</script> ![x](https://example.org) [x](javascript:bad)"
    html = web.post("knowledge/documents/preview", json=snippet).json()
    assert "&lt;script&gt;" in html and "<img" not in html and "href=" not in html
    assert ingestion.plain("1. **Một**\n2. [Hai](https://example.org)") == "1. Một\n2. Hai"
    word = "Đối tượng\tSố ngày\nCán bộ\t15"
    assert ingestion.plain(ingestion.literal(word)) == word
    with pytest.raises(ValueError):
        ingestion.plain("| A | B |\n|---|---|\n| 1 | 2 | 3 |")
    headers = {"content-type": "application/octet-stream"}
    job = web.post("knowledge/upload?auto=false", content=data, headers=headers).json()
    dsn = worker_dsn(owner)
    assert worker.import_once(dsn, tmp_path)
    url = "knowledge/documents/" + job["id"]
    first = web.get(url).json()
    assert first["blocks"][0]["markdown"].startswith("Article")
    # Fill a PDF comment before startxref without changing the object offsets.
    raw = data.replace(b"startxref", b"%" + b" " * (20_000_000 - len(data) - 2) + b"\nstartxref")
    assert len(raw) == 20_000_000
    assert web.post("knowledge/upload", content=raw + b" ", headers=headers).status_code == 413
    package = {
        "source": base64.b64encode(raw).decode(),
        "sha256": sha256(raw).hexdigest(),
        "markdown": "# Bản ngoài\n\n**Nội dung**",
    }
    outside = web.post(
        "knowledge/upload?auto=false", content=json.dumps(package).encode(), headers=headers
    )
    assert outside.status_code == 202, outside.text
    assert worker.import_once(dsn, tmp_path)
    external = web.get("knowledge/documents/" + outside.json()["id"]).json()
    assert external["method"] == "markdown" and external["stale"]
    assert external["content"]["units"][1]["text"] == "Nội dung"
    md = "## Điều 5. **Đúng**\n\n| Mục | Ngày |\n|---|---|\n| A | 10 |"
    draft = web.post(url, json={"revision": first["revision"], "pages": [md]}).json()
    assert draft["stale"] and draft["boxes"][0] == [0, 0, 1, 1]
    assert (
        web.post(url + "/approve", json={"revision": draft["revision"], "public": True}).status_code
        == 409
    )
    assert (
        web.post(
            url, json={"revision": first["revision"], "pages": [md], "analyze": True}
        ).status_code
        == 409
    )
    queued = web.post(url, json={"revision": draft["revision"], "pages": [md], "analyze": True})
    assert queued.is_success and queued.json()["revision"] == draft["revision"]
    assert web.post(url, json={"revision": draft["revision"], "pages": [md]}).status_code == 409

    async def suggest(model: object, pairs: list[tuple[int, str]]) -> ingestion.Suggestion:
        assert pairs == [(b["id"], b["markdown"]) for b in draft["blocks"]]
        return ingestion.Suggestion.model_validate(
            {"headings": [{"source": pairs[0][0], "location": "Điều 5"}], "relations": []}
        )

    monkeypatch.setattr(ingestion, "suggest", suggest)
    monkeypatch.setenv("DOCUMENT_LLM_BASE_URL", "http://localhost:11434/v1")
    monkeypatch.setenv("DOCUMENT_LLM_MODEL", "local")
    monkeypatch.setenv("DOCUMENT_LLM_ACCESS", "trusted@http://localhost:11434/v1")
    monkeypatch.setattr(pdf, "parse", lambda *a, **kw: (_ for _ in ()).throw(AssertionError()))
    assert worker.import_once(dsn, tmp_path)
    result = web.get(url).json()
    assert not result["stale"] and result["revision"] != draft["revision"]
    (unit,) = result["content"]["units"]
    assert unit["location"] == "Điều 5" and unit["text"] == "Điều 5. Đúng\nMục\tNgày\nA\t10"
    assert web.get(url, params={"revision": first["revision"]}).json()["boxes"] == first["boxes"]
    assert result["blocks"][0]["id"] != first["blocks"][0]["id"]
    assert (
        web.post(url, json={"revision": result["revision"], "pages": ["invalid\x00"]}).status_code
        == 422
    )

    async def timeout(*args: object) -> None:
        raise TimeoutError

    monkeypatch.setattr(ingestion, "suggest", timeout)
    assert web.post(
        url, json={"revision": result["revision"], "pages": [md], "analyze": True}
    ).is_success
    assert worker.import_once(dsn, tmp_path)
    failed = web.get(url).json()
    assert failed["note"] and failed["blocks"] == result["blocks"]
    assert (
        not failed["content"]["relations"]
        and failed["content"]["units"][0]["location"] == "Trang 1"
    )


@pytest.mark.parametrize("quota", ["account_limit", "ip_limit"])
def test_knowledge_quota_does_not_lock_profile(
    owner: str, web: TestClient, tmp_path: Path, quota: str
) -> None:
    web.app.state.source_root = tmp_path  # type: ignore[attr-defined]
    with psycopg.connect(owner) as db:
        db.execute(
            "INSERT INTO app.build_settings(version) VALUES ('manual-v1') ON CONFLICT DO NOTHING"
        )
        db.execute("DELETE FROM app.rate_limits")
    login(web)
    setattr(web.app.state.limits, quota, 3)  # type: ignore[attr-defined]
    for _ in range(3):
        assert web.get("knowledge/progress").is_success
    assert web.get("knowledge/progress").status_code == 429
    assert web.get("me").is_success
    assert web.get("me").status_code == 429


def test_dossier_lifecycle(owner: str, web: TestClient, tmp_path: Path) -> None:
    web.app.state.source_root = tmp_path  # type: ignore[attr-defined]
    with psycopg.connect(owner) as db:
        db.execute(
            "INSERT INTO app.build_settings(version) VALUES ('manual-v1') ON CONFLICT DO NOTHING"
        )
    login(web, "ADMIN")
    unit = {"code": "A", "name": "Khoa A"}
    child = {"code": "B", "name": "Khoa B", "parent": "A"}
    key = str(uuid4())
    item = {
        "id": key,
        "external": "ref",
        "title": "Bản thử",
        "applies": ["A", "B"],
        "urls": ["https://example.org/a", "https://example.org/b"],
    }
    for o in (unit, child):
        assert web.post("knowledge/organization", json=o).is_success
    assert web.post("knowledge/dossier", json=dict(item, university_wide=True)).status_code == 422
    assert web.post("knowledge/dossier", json=item).is_success
    assert web.delete("knowledge/organization/A?version=1").status_code == 409
    assert web.post("knowledge/organization", json={"code": "C", "name": "Viện C"}).is_success
    assert web.delete("knowledge/organization/C?version=1").is_success
    result = web.get("knowledge").json()
    assert len(result["dossiers"]) == 1 and all(row["id"] != key for row in result["documents"])
    assert (
        web.post("knowledge/organization", json=dict(unit, version=1, parent="B")).status_code
        == 422
    )
    assert web.post("knowledge/organization", json=dict(child, version=1, name="Viện B")).is_success
    assert web.post(
        "knowledge/organization", json={"code": "D", "name": "Viện D", "active": False}
    ).is_success
    assert web.post("knowledge/dossier", json={"title": "Lỗi", "owner": "D"}).status_code == 422
    login(web, "LEGAL_OFFICER")
    assert web.delete("knowledge/organization/B?version=2").status_code == 403
    assert web.post("knowledge/organization", json=unit).status_code == 403
    assert web.post("knowledge/dossier", json=item).status_code == 409
    assert web.post("knowledge/dossier", json=dict(item, id=str(uuid4()))).status_code == 409
    with psycopg.connect(owner) as db:
        assert not db.execute("SELECT FROM app.revisions WHERE document_id=%s", (key,)).fetchone()
    pending = {"label": "Căn cứ", "number": "123"}
    form = web.post("knowledge/dossier", json={"title": "Mẫu", "links": [pending]}).json()
    target = web.post("knowledge/dossier", json={"title": "Gốc", "number": "123"}).json()
    link = dict(pending, target=target, checked=True)
    body = {"id": form, "version": 1, "title": "Mẫu", "links": [link]}
    assert web.post("knowledge/dossier", json=body).status_code == 422
    link["evidence"] = "Điều 1"
    assert web.post("knowledge/dossier", json=body).is_success
    change = dict(item, version=1, links=[dict(link, label="Hết hiệu lực")])
    assert web.post("knowledge/dossier", json=change).is_success
    moved = web.post(
        "knowledge/move", json={"owner": "B", "versions": {form: 2, key: 1, target: 1}}
    )
    assert moved.is_success and moved.json() == [key]
    assert web.get("knowledge/dossiers/" + form).json()["history"][0]["data"]["owner"] == "B"
    assert web.get("knowledge/dossiers/" + key).json()["history"][0]["data"]["owner"] is None
    impacted = web.get("knowledge/dossiers/" + key).json()["impact"]
    assert [x["id"] for x in impacted] == [form]
    inbound = web.get("knowledge/dossiers/" + target).json()["incoming"]
    assert {x["id"] for x in inbound} == {key, form}
    data = Path("tests/fixtures/text.pdf").read_bytes() + b"\n% dossier"
    versions = []
    for raw in [data, data + b"\n"]:
        response = web.post(
            "knowledge/upload",
            params={"dossier": key},
            content=raw,
            headers={"content-type": "application/octet-stream"},
        )
        assert response.is_success
        assert worker.import_once(worker_dsn(owner), tmp_path)
        versions.append(web.get("knowledge/documents/" + key).json()["revision"])
    assert len(set(versions)) == 2
    for rev, raw in zip(versions, [data, data + b"\n"], strict=True):
        package = web.get("knowledge/documents/" + key + "/export", params={"revision": rev}).json()
        assert package["sha256"] == sha256(raw).hexdigest()

    # The replacement can also be the source of a separately registered CLI snapshot.
    shared = sha256(data + b"\n").hexdigest()
    snapshot = files.store(tmp_path, json.dumps([{"source_hash": shared}]).encode())
    with psycopg.connect(owner) as db:
        db.execute("INSERT INTO app.data_snapshots VALUES(%s,%s)", (uuid4(), snapshot))
    assert web.delete("knowledge/dossiers/" + target + "?version=2").status_code == 409
    assert (
        web.delete(
            "knowledge/dossiers/" + key, params={"revision": versions[0], "version": 2}
        ).status_code
        == 409
    )
    assert web.delete(
        "knowledge/dossiers/" + key, params={"revision": versions[1], "version": 2}
    ).is_success
    assert not (tmp_path / sha256(data).hexdigest()).exists()
    assert files.read(tmp_path, shared) == data + b"\n"
    job = web.post(
        "knowledge/upload?owner=B",
        content=data,
        headers={"content-type": "application/octet-stream"},
    ).json()["id"]
    assert web.post(f"knowledge/imports/{job}/cancel").is_success
    assert not worker.import_once(worker_dsn(owner), tmp_path)
    assert not (tmp_path / sha256(data).hexdigest()).exists()
    assert web.get("knowledge/dossiers/" + job).json()["history"][0]["data"]["owner"] == "B"
    bare = web.post(
        "knowledge/upload", content=data, headers={"content-type": "application/octet-stream"}
    ).json()["id"]
    assert worker.import_once(worker_dsn(owner), tmp_path)
    assert web.post("knowledge/move", json={"owner": "A", "versions": {bare: 0}}).json() == []
    assert web.get("knowledge/dossiers/" + bare).json()["history"][0]["data"]["owner"] == "A"


def test_white_last_page_preserves_original_count() -> None:
    from io import BytesIO

    import pypdfium2 as pdfium  # type: ignore[import-untyped]

    from ctu_assistant import pdf

    stream = BytesIO()
    with pdfium.PdfDocument("tests/fixtures/text.pdf") as source:
        source.new_page(500, 700).close()
        source.save(stream)
    pages, units, scanned = pdf.read(stream.getvalue(), 0, None, None)
    assert pages == 2 and {u["page"] for u in units} == {1} and not scanned
