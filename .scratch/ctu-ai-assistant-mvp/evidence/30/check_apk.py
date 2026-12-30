"""Run on the disposable CTU30 emulator and ctu30-test-v2 stack only, from the repo root."""

import json
import secrets
import subprocess
import sys
from pathlib import Path

from argon2 import PasswordHasher

ADB = ["adb", "-P", "5057", "-s", "emulator-5580"]
APP = "vn.edu.ctu.assistant"
RUNNER = APP + ".test/androidx.test.runner.AndroidJUnitRunner"


def run(command: list[str], data: bytes = b"") -> bytes:
    result = subprocess.run(command, input=data, capture_output=True)
    if result.returncode:
        raise SystemExit(f"{command[0]} failed ({result.returncode})")
    return result.stdout


def provision(port: int, role: str) -> None:
    password = secrets.token_urlsafe(24)
    email = secrets.token_hex(8) + "@example.org"
    hashed = PasswordHasher().hash(password)
    sql = f"""INSERT INTO app.users (email, password_hash, role)
              VALUES ('{email}', '{hashed}', '{role}');"""
    run(["docker", "compose", "-p", f"ctu30-test-v2-{port}", "-f", "deploy/compose.yaml",
         "exec", "-T", "postgres", "psql", "-U", "postgres", "-d", "ctu", "-v", "ON_ERROR_STOP=1"],
        sql.encode())
    data = json.dumps({
        "email": email, "password": password, "origin": f"https://localhost:{port}",
        "leave": "--leave" in sys.argv, "fault": role == "USER", "interrupt": role == "ADMIN",
    })
    run([*ADB, "shell", "-T", f"run-as {APP} sh -c 'mkdir -p files && cat > files/check30'"], data.encode())


def main() -> None:
    port = int(sys.argv[1])
    if port not in (11443, 12443) or run([*ADB, "emu", "avd", "name"]).splitlines()[0] != b"CTU30":
        raise SystemExit("Wrong stack or AVD")
    if not Path(f".secrets/apk-{port}/admin_password").is_file():
        raise SystemExit("Missing disposable stack")
    for role in [arg for arg in sys.argv[2:] if arg != "--leave"] or ["USER", "LEGAL_OFFICER", "ADMIN"]:
        if role not in {"USER", "LEGAL_OFFICER", "ADMIN"}:
            raise SystemExit("Unknown role")
        provision(port, role)
        result = run([*ADB, "shell", "am", "instrument", "-w", RUNNER])
        if b"OK (3 tests)" not in result:
            for line in result.decode(errors="replace").splitlines():
                if "SessionTest.java:" in line or "java.lang.AssertionError" in line or "Tests run:" in line:
                    print(line[:120])
            raise SystemExit(f"{role} failed")
        print(role, "OK (3 tests)")


if __name__ == "__main__":
    main()
