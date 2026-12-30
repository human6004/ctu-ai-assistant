"""Inspect the shipped layers, including files deleted by a later layer."""

import json
import re
import subprocess
import tarfile
from tempfile import TemporaryFile

import pytest

UNSAFE_PATH = re.compile(
    r"(^|/)(tests?|fixtures?|fakes?|snapshots?|\.secrets|\.env|pg_password|api_password|"
    r"admin_password|message_key|session_key)([./_-]|$)|\.(sample|snapshot|fixture)\.|\.(pem|key|map)$",
    re.IGNORECASE,
)
MARKERS = (
    "CTU06-ONLY-IN-TESTS",
    "test-model:call",
    "UNSAFE_DRAFT",
    "Dữ liệu mẫu",
    "Khoa Kỹ thuật (mẫu)",
    "01/QĐ-MẪU",
    "CC-04",
    "req-gr06-act",
    "giangvien@example.org",
)
SECRET = re.compile(
    rb"-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----|"
    rb"\b(?:\w+_)?(?i:password|api_key|api_token|secret|message_key|session_key)\b[\"']?\s*[:=]\s*[\"'][^\"']+|"
    rb"\b(?:\w+_)?(?:PASSWORD|API_KEY|API_TOKEN|SECRET|MESSAGE_KEY|SESSION_KEY)=[^\"'\s]+"
)


def check_file(name: str, data: bytes) -> None:
    # Avoid assertion rewriting that would print the secret in the CI log.
    if UNSAFE_PATH.search(name) or SECRET.search(data) or any(m.encode() in data for m in MARKERS):
        raise AssertionError(f"unsafe file or metadata: {name}")


def check_layer(files: tarfile.TarFile) -> None:
    for item in files:
        # Third-party Python packages and system binaries contain their own tests and keys.
        if not item.isfile() or item.name.startswith(
            ("usr/lib/", "usr/local/", "usr/bin/", "app/.venv/")
        ):
            continue
        content = files.extractfile(item)
        assert content
        check_file(item.name, content.read())


@pytest.mark.parametrize("target", ["api", "proxy"])
def test_production_image(target: str) -> None:
    image = subprocess.check_output(
        ["docker", "build", "--quiet", "--target", target, "-f", "deploy/Dockerfile", "."],
        text=True,
    ).strip()
    with TemporaryFile() as archive:
        subprocess.run(["docker", "image", "save", image], stdout=archive, check=True)
        archive.seek(0)
        with tarfile.open(fileobj=archive) as bundle:
            manifest = bundle.extractfile("manifest.json")
            assert manifest
            (entry,) = json.load(manifest)
            config = bundle.extractfile(entry["Config"])
            assert config
            check_file("config", config.read())
            for layer in entry["Layers"]:
                blob = bundle.extractfile(layer)
                assert blob
                with tarfile.open(fileobj=blob, mode="r|*") as files:
                    check_layer(files)


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("app/fixtures/a.json", b"{}"),
        ("app/src/ctu_assistant/fake_adapter.py", b"class Adapter: pass"),
        ("srv/snapshot-test.json", b"{}"),
        ("srv/config.js", b'const API_TOKEN = "dummy"'),
        ("test/service.py", b"test-model:call"),
        ("srv/assets/index.js", b"req-gr06-act"),
        ("srv/release.snapshot.json", b"{}"),
        ("app/.secrets/message_key", b"dummy"),
        ("app/src/session_key", b"dummy"),
        ("config", b'SESSION_KEY="dummy"'),
        ("app/src/.env.local", b""),
        ("config", b'{"Env":["API_KEY=dummy"]}'),
        ("app/src/ctu_assistant/config.py", b'API_PASSWORD = "dummy"'),
        ("app/src/settings.py", b'MESSAGE_KEY="dummy"'),
        ("srv/client.json", b'{"API_KEY":"dummy"}'),
        ("srv/bundle.js", b'const password="dummy-value"'),
    ],
)
def test_reject_test_data_and_secrets(name: str, data: bytes) -> None:
    with pytest.raises(AssertionError, match="unsafe"):
        check_file(name, data)
