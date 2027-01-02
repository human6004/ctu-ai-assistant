"""Sao lưu nguội stack AI. Khôi phục vào volume mới, chưa mở API."""

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tarfile
from pathlib import Path

VOLUMES = ("pgdata", "sources", "blue", "green", "certs", "deletions")
FILES = (
    "pg_password",
    "api_password",
    "admin_password",
    "message_key",
    "session_key",
    "model_key",
    "blue_auth",
    "green_auth",
    "builder_password",
    "ai.env",
)
IMAGE = "postgres:17.11-bookworm"


def docker(*args: str) -> str:
    return subprocess.check_output(["docker", *args], encoding="utf-8").strip()


def digest(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("folder", type=Path)
    parser.add_argument("secrets", type=Path)
    parser.add_argument("--restore", type=Path, metavar="LATEST_MEMORY_JSONL")
    args = parser.parse_args()
    project, root, keys = args.project, args.folder.resolve(), args.secrets.resolve()
    if not re.fullmatch("[a-z0-9][a-z0-9_-]*", project):
        parser.error("Tên project không hợp lệ.")
    repo = Path(__file__).resolve().parents[1]
    if root.is_relative_to(repo) or any((p / ".git").exists() for p in root.parents):
        parser.error("Lưu bản sao ngoài repository.")
    volumes = set(docker("volume", "ls", "-q").splitlines())
    prefix = project + "_"
    files = [root / name for name in FILES] + [root / (v + ".tgz") for v in VOLUMES]
    manifest = root / "sha256.json"
    if args.restore:
        prefix += "daily_"
        if (
            not project.startswith("ctu-restore-")
            or keys.exists()
            or keys.parent != repo / ".secrets"
            or any(v.startswith(project + "_") for v in volumes)
            or docker("ps", "-aq", "--filter", f"label=com.docker.compose.project={project}")
        ):
            parser.error("Cần project ctu-restore-* và thư mục khóa hoàn toàn mới.")
        if json.loads(manifest.read_text()) != {p.name: digest(p) for p in files}:
            parser.error("Bản sao không khớp manifest.")
        latest = args.restore.read_bytes()
        if latest and not latest.endswith(b"\n"):
            parser.error("Nhật ký xóa chưa ghi xong.")
        with tarfile.open(root / "deletions.tgz") as archive:
            saved = archive.extractfile("./memory.jsonl")
            if saved is None or not latest.startswith(saved.read()):
                parser.error("Nhật ký không kế thừa bản sao.")
        keys.mkdir(mode=0o700, parents=True)
        for name in FILES:
            shutil.copy2(root / name, keys / name)
    else:
        services = ("postgres", "neo4j-blue", "neo4j-green", "api", "proxy", "worker", "setup")
        containers = docker(
            "inspect",
            "--format",
            "{{.State.Status}} {{.State.ExitCode}} {{json .Mounts}}",
            *(f"{project}-{s}-1" for s in services),
        )
        mounted = []
        for service, line in zip(services, containers.splitlines(), strict=True):
            status, code, mounts = line.split(" ", 2)
            if status != "exited" or (
                service in ("postgres", "neo4j-blue", "neo4j-green") and code != "0"
            ):
                parser.error(f"{service} chưa dừng sạch, không thể sao lưu.")
            mounted.extend(json.loads(mounts))
        names = {m["Name"] for m in mounted if m["Type"] == "volume"}
        if prefix + "daily_pgdata" in names:
            prefix += "daily_"
        for v in VOLUMES:
            name = prefix + v
            if (
                name not in names
                or name not in volumes
                or docker("ps", "-q", "--filter", f"volume={name}")
            ):
                parser.error(f"Thiếu volume hoặc còn đang chạy: {name}")
        secrets = {Path(m["Source"]).resolve() for m in mounted if m["Type"] == "bind"}
        if any(keys / name not in secrets for name in FILES if name != "ai.env"):
            parser.error("Sai thư mục khóa.")
        root.mkdir(mode=0o700)
        for name in FILES:
            shutil.copy2(keys / name, root / name)

    for volume in VOLUMES:
        name = prefix + volume
        archive = root / (volume + ".tgz")
        run = ["docker", "run", "--rm", "--network", "none", "-i", "-v"]
        if args.restore:
            docker("volume", "create", name)
            with archive.open("rb") as data:
                subprocess.run(
                    [*run, name + ":/copy", IMAGE, "tar", "xzf", "-", "-C", "/copy"],
                    stdin=data,
                    check=True,
                )
        else:
            with archive.open("xb") as data:
                subprocess.run(
                    [*run, name + ":/copy:ro", IMAGE, "tar", "czf", "-", "-C", "/copy", "."],
                    stdout=data,
                    check=True,
                )
    if args.restore:
        journal = prefix + "deletions:/copy"
        subprocess.run(
            [*run, journal, IMAGE, "sh", "-c", "cat > /copy/memory.jsonl"], input=latest, check=True
        )
        print("Đã nạp bản sao. Chạy migration và replay trước khi mở API.")
    else:
        manifest.write_text(json.dumps({p.name: digest(p) for p in files}, indent=2))
        print("Đã lưu 6 volume và cấu hình. Bảo vệ thư mục như khóa máy chủ.")


if __name__ == "__main__":
    main()
