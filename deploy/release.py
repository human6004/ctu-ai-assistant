"""Run one release operation via the local HTTPS API. Sign in on the Web first for consent."""

import argparse
import getpass
import json
import os
import ssl
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("action", choices=("build", "status", "approve", "activate", "rollback"))
parser.add_argument("id", type=UUID)
parser.add_argument("--replace-backup", type=UUID, help="Xác nhận dùng lại đích của bản dự phòng này")
parser.add_argument("--email", default=os.getenv("ADMIN_EMAIL", "admin@example.org"))
args = parser.parse_args()
origin = f"https://localhost:{int(os.getenv('CTU_PORT', '8443'))}"
directory = Path(__file__).parent / os.getenv("CTU_SECRET_DIR", "../.secrets")
tls = ssl.create_default_context(cafile=str(directory / "ctu-local.crt"))
headers = {"Origin": origin, "X-CTU-Client": "web", "Content-Type": "application/json"}


def request(path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = Request(origin + "/api/v1/" + path, data=data, headers=headers)
    try:
        with urlopen(req, context=tls, timeout=75) as response:
            return json.load(response)
    except HTTPError as exc:
        raise SystemExit(f"HTTP {exc.code} · " + json.load(exc).get("detail", "Lỗi API")) from None


password = getpass.getpass("Mật khẩu (Enter để dùng admin_password khởi tạo): ")
if not password:
    password = (directory / "admin_password").read_text().strip()
headers["Authorization"] = (
    "Bearer " + request("auth/login", {"email": args.email, "password": password})["access_token"]
)
if args.action == "build":
    build = {"snapshot_id": str(args.id)}
    if args.replace_backup:
        build["replace_backup"] = str(args.replace_backup)
    result = request("releases/jobs", build)
elif args.action == "status":
    result = request(f"releases/jobs/{args.id}")
else:
    result = request(f"releases/{args.id}/{args.action}", {})
staging = result.get("staging") or {}
print(
    json.dumps(
        {
            **result,
            "staging": {
                k: staging.get(k)
                for k in (
                    "release_id",
                    "snapshot_hash",
                    "embedding",
                    "embedded",
                    "reused",
                    "verification",
                    "diff",
                    "graph_hash",
                )
            },
        },
        indent=2,
        ensure_ascii=False,
    )
)
