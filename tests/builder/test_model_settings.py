import subprocess
from pathlib import Path
from secrets import token_bytes, token_urlsafe
from typing import Any
from uuid import uuid4

import httpx
import psycopg
import pytest
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fixtures.builder import login, make_client, worker_dsn
from psycopg.rows import dict_row

from ctu_assistant import endpoints, model_config, worker

PATH = "admin/models"
URL = "http://localhost:11434/v1"
OTHER = "http://localhost:8111/v1"


def test_admin_models(
    owner: str, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    cipher = AESGCM(token_bytes(32))
    secret = token_urlsafe()
    monkeypatch.setattr(model_config, "cipher", lambda: cipher)
    monkeypatch.setenv("LLM_ACCESS", f"trusted@{URL} trusted@{OTHER}")
    monkeypatch.setenv("EMBEDDING_ACCESS", f"trusted@{URL}")
    monkeypatch.setenv("DOCUMENT_LLM_ACCESS", "")
    monkeypatch.setenv("LLM_BASE_URL", "")
    monkeypatch.setenv("EMBEDDING_BASE_URL", "")
    monkeypatch.setenv("DOCUMENT_LLM_BASE_URL", "")
    posts: list[str] = []

    def post(port: endpoints.Endpoint, path: str, **body: Any) -> dict[str, Any]:
        posts.append(port.url)
        if port.url == OTHER:
            assert not port.key
        if path == "/embeddings":
            return {"model": port.model, "data": [{"index": 0, "embedding": [1, 0]}]}
        if port.model == "broken":
            raise ValueError(secret)
        assert port.key == ("" if port.url == OTHER else secret)
        assert body["reasoning_effort"] == "none"
        if port.model == "no-tools":
            return {"choices": [{"message": {"content": "OK"}}]}
        if "tools" in body:
            assert body["tool_choice"] == "required"
            call = {"type": "function", "function": {"name": "check", "arguments": "{}"}}
            return {"choices": [{"message": {"tool_calls": [call]}}]}
        schema = body["response_format"]["json_schema"]["schema"]
        content = (
            '{"ok":true}' if "ok" in schema["properties"] else '{"headings":[],"relations":[]}'
        )
        return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(endpoints.Endpoint, "post", post)
    with psycopg.connect(owner, row_factory=dict_row) as db:
        db.execute("INSERT INTO app.build_settings(version) VALUES ('manual-v1')")
    with make_client(
        owner, model=None, embeddings=None, graphs={}, model_cipher=cipher, source_root=tmp_path
    ) as web:
        body = {
            "scope": "chat",
            "revision": 0,
            "base_url": URL,
            "model_id": "local",
            "api_key": secret,
            "effort": "none",
        }
        for role in ("USER", "LEGAL_OFFICER"):
            login(web, role)
            assert web.get(PATH).status_code == 403
            assert web.post(PATH + "/check", json=body).status_code == 403
            assert web.post(PATH, json=body).status_code == 403
        login(web)
        assert web.get(PATH).json()["enabled"]
        assert (
            web.post(PATH, json={**body, "base_url": "https://other.example.org"}).status_code
            == 422
        )
        assert (
            web.post(PATH, json={**body, "base_url": "http://localhost:11434/v1?key=x"}).status_code
            == 422
        )
        assert posts == []
        assert web.post(PATH + "/check", json=body).status_code == 204
        assert not web.get(PATH).json()["items"][0]["revision"]
        result = web.post(PATH, json=body)
        assert result.is_success, result.text
        assert secret not in result.text and result.json()["items"][0]["has_key"]
        assert web.post(PATH, json=body).status_code == 409
        assert web.app.state.runs.ai.model.key == secret  # type: ignore[attr-defined]
        body.pop("api_key")
        body["revision"] = 1
        failed = web.post(PATH, json={**body, "model_id": "broken"})
        assert failed.status_code == 422 and secret not in failed.text
        assert web.post(PATH, json={**body, "model_id": "no-tools"}).status_code == 422
        assert web.app.state.runs.ai.model.profile == "local"  # type: ignore[attr-defined]
        assert web.post(PATH, json={**body, "base_url": OTHER}).status_code == 422
        assert OTHER not in posts
        assert web.post(PATH + "/check", json={**body, "base_url": OTHER, "api_key": ""}).is_success
        assert OTHER in posts

        copy = {"scope": "document", "revision": 0, "copy_chat_revision": 1}
        assert web.post(PATH, json=copy).status_code == 422
        monkeypatch.setenv("DOCUMENT_LLM_ACCESS", f"trusted@{URL}")
        assert web.post(PATH, json=copy).is_success
        ocr = {"scope": "ocr", "revision": 0, "language": "vie+eng", "psm": 3}
        assert web.post(PATH, json={**ocr, "psm": 2}).status_code == 422
        with monkeypatch.context() as patch:

            def tesseract(args: list[str], **kwargs: Any) -> subprocess.CompletedProcess[str]:
                assert args[0] == "tesseract"
                if "--list-langs" not in args:
                    assert args[4:7] == ["vie+eng", "--psm", "3"]
                return subprocess.CompletedProcess(args, 0, stdout="vie\neng\n")

            patch.setattr(subprocess, "run", tesseract)
            assert web.post(PATH, json={**ocr, "language": "fra"}).status_code == 422
            assert web.post(PATH, json=ocr).is_success
        posts.clear()
        upload = web.post(
            "knowledge/upload",
            content=Path("tests/fixtures/text.pdf").read_bytes(),
            headers={"content-type": "application/pdf"},
        )
        assert upload.status_code == 202
        assert worker.import_once(worker_dsn(owner), tmp_path) and posts == [URL]
        embedding = {
            "scope": "embedding",
            "revision": 0,
            "base_url": URL,
            "model_id": "vectors",
            "dimension": 2,
        }
        assert web.post(PATH, json={**embedding, "dimension": 3}).status_code == 422
        assert web.post(PATH, json=embedding).is_success
        assert web.app.state.runs.ai.retriever.embeddings.profile.dimension == 2  # type: ignore[attr-defined]
        assert secret not in web.get(PATH).text

    with psycopg.connect(worker_dsn(owner), row_factory=dict_row) as db:
        items = db.execute("SELECT * FROM app.worker_models").fetchall()
        assert {item["scope"] for item in items} == {"document", "embedding", "ocr"}
        assert model_config.current(db, cipher, "ocr", worker=True)[0].psm == 3
        assert model_config.current(db, cipher, "document", worker=True)[0].key == secret
        assert model_config.current(db, cipher, "embedding", worker=True)[0].dimension == 2
    with psycopg.connect(owner, row_factory=dict_row) as db:
        assert all(
            secret.encode() not in row["sealed"]
            for row in db.execute("SELECT * FROM app.model_settings")
        )
        events = db.execute("SELECT * FROM app.audit_log WHERE action='change_config'").fetchall()
        assert len([e for e in events if e["result"] == "success"]) == 4
        assert secret not in str(events) and secret not in caplog.text
        row = db.execute("SELECT embedding FROM app.build_settings").fetchone()
        assert row and row["embedding"]["dimension"] == 2
    monkeypatch.setenv("EMBEDDING_DIMENSION", "obsolete")
    with make_client(owner, model=None, embeddings=None, graphs={}, model_cipher=cipher) as web:
        login(web)
        runtime = web.app.state.runs.ai  # type: ignore[attr-defined]
        assert runtime.model.key == secret and runtime.model.profile == "local"
        assert runtime.retriever.embeddings.profile.dimension == 2


def test_public_probe_does_not_send_text(monkeypatch: pytest.MonkeyPatch) -> None:
    from ctu_assistant.backend.model_settings import probe

    monkeypatch.setenv("LLM_ACCESS", f"public-test@{URL}")
    monkeypatch.setenv("AI_PUBLIC_RELEASE", str(uuid4()))
    monkeypatch.setenv("AI_PUBLIC_INPUTS", '["allowed"]')
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("Unexpected inference"))

    def models(url: str, **options: Any) -> httpx.Response:
        assert (
            url == URL + "/models" and not options["follow_redirects"] and not options["trust_env"]
        )
        return httpx.Response(
            200, json={"data": [{"id": "demo"}]}, request=httpx.Request("GET", url)
        )

    monkeypatch.setattr(httpx, "get", models)
    port = probe("chat", model_config.Config(base_url=URL, model_id="demo", key="synthetic"))
    assert port and not port.allowed(None, "private")
