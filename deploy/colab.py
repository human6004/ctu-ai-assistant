"""Interactive WSL terminal. Attach only, never allocate or terminate a runtime."""

import argparse
import getpass
import json
import logging
import os
import re
import subprocess
import tempfile
from contextlib import contextmanager, suppress
from pathlib import Path


class SessionError(RuntimeError):
    pass


def free_t4(sessions, balance):
    if len(sessions) != 1 or balance != 0 or sessions[0].accelerator.value != "T4":
        raise SessionError("Cần đúng một phiên T4 miễn phí trên tài khoản OAuth.")
    return sessions[0]


def select_kernel(kernels, vm, previous):
    if len(kernels) != 1 or kernels[0]["execution_state"] != "idle":
        raise SessionError("Cần một kernel đang rảnh. Kiểm tra ô tải model.")
    kid = kernels[0]["id"]
    if not kid or previous and previous != (vm.endpoint, kid):
        raise SessionError("Phiên hoặc kernel đã đổi. Hãy khởi động lại từ terminal.")
    return kid


class Session:
    def __init__(self, marker, model):
        self.marker = marker
        self.model = model
        self.rt = None
        self.previous = None

    def close(self):
        rt, self.rt = self.rt, None
        if rt:
            with suppress(Exception):
                rt.stop(shutdown_kernel=False)

    def execute(self, expr, timeout=60):
        if not self.rt:
            raise SessionError("Chưa kết nối.")
        try:
            code = "print('CTU:'+__import__('json').dumps(" + expr + "))"
            outputs = self.rt.execute_code(code, timeout=timeout)
            if any(o["output_type"] == "error" for o in outputs):
                raise SessionError("Kernel báo lỗi. Kiểm tra GPU, model và XGrammar.")
            stdout = "".join(o["text"] for o in outputs if o.get("name") == "stdout")
            (line,) = [s[4:] for s in stdout.splitlines() if s.startswith("CTU:")]
            return json.loads(line)
        except BaseException:
            self.close()
            raise

    def identity(self):
        return (
            f"globals().get('_ctu_lab_marker')=={self.marker!r} and llm_id=={self.model!r}"
            " and llm.name_or_path==llm_id and tok.name_or_path==llm_id and str(llm.device)=='cuda:0'"
        )

    def connect(self, client):
        import requests
        from colab_cli.runtime import ColabRuntime

        self.close()
        vm = free_t4(
            client.list_assignments(), client.get_consumption_user_info().paid_compute_units_balance
        )
        conn = vm.runtime_proxy_info
        if not conn.url.startswith("https://"):
            raise SessionError("Cần HTTPS.")
        with requests.Session() as rest:
            rest.trust_env = False
            headers = {
                "X-Colab-Runtime-Proxy-Token": conn.token,
                "X-Colab-Client-Agent": "colab-cli",
            }
            r = rest.get(
                conn.url.rstrip("/") + "/api/kernels",
                headers=headers,
                allow_redirects=False,
                timeout=20,
            )
            r.raise_for_status()
            kid = select_kernel(r.json(), vm, self.previous)
        self.rt = ColabRuntime(conn.url, conn.token, kernel_id=kid)
        if self.execute(self.identity()) is not True:
            self.close()
            raise SessionError("Sai notebook hoặc model.")
        src = Path(__file__).with_name("colab_gpu.py").read_text(encoding="utf-8-sig")
        init = (
            "_ctu_gpu=dict(llm=llm,tok=tok)\nexec("
            + repr(src)
            + ",_ctu_gpu)\n_ctu_gpu['infer']=_ctu_gpu['setup'](tok,llm)"
        )
        self.execute(f"exec({init!r}) or True", 180)
        self.previous = (vm.endpoint, kid)

    def ask(self, request):
        guard = self.identity() + " and _ctu_gpu['llm'] is llm and _ctu_gpu['tok'] is tok"
        raw = self.execute(f"_ctu_gpu['infer']({request!r}) if {guard} else None")
        if not isinstance(raw, str):
            self.close()
            raise SessionError("Notebook hoặc model đã đổi.")
        return raw


@contextmanager
def authorized():
    logging.disable(logging.CRITICAL)
    os.environ.update(
        PYTHON_KEYRING_BACKEND="keyring.backends.null.Keyring",
        COLAB_CLI_ASSIGN_RETRIES="0",
        COLAB_CLI_REQUEST_TIMEOUT="200",
    )
    with tempfile.TemporaryDirectory() as home:
        os.environ["HOME"] = home
        from colab_cli import auth
        from colab_cli.client import Client, Prod

        base = "https://www.googleapis.com/auth/"
        scopes = ["openid", base + "userinfo.email", base + "colaboratory"]
        auth.PUBLIC_SCOPES = scopes
        auth.LEGACY_TOKEN_PATH = str(Path(home) / "token.json")
        auth.input = getpass.getpass
        with auth.get_credentials() as session:
            session.trust_env = False
            creds = session.credentials
            granted = set(creds.granted_scopes or creds.scopes or [])
            if scopes[-1] not in granted or not granted.issubset(scopes):
                raise SessionError("Quyền OAuth không phù hợp.")
            yield Client(Prod(), session)


def console(session, client, container):
    command = [
        "docker.exe",
        "exec",
        "-i",
        container,
        "python",
        "-B",
        "-m",
        "ctu_assistant.ai.colab",
        session.model,
    ]
    with subprocess.Popen(
        command,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        text=True,
        encoding="utf-8",
    ) as child:
        try:
            for line in child.stdout:
                data = json.loads(line)
                if "choices" in data:
                    for i, question in enumerate(data["choices"], 1):
                        print(i, question)
                    while True:
                        choice = input("Số câu hỏi, /reconnect hoặc /exit > ").strip()
                        if choice == "/exit":
                            return
                        if choice == "/reconnect":
                            session.connect(client)
                            print("Đã nối lại cùng kernel.")
                        elif choice.isdecimal() and 1 <= int(choice) <= len(data["choices"]):
                            print(int(choice), file=child.stdin, flush=True)
                            break
                elif "request" in data:
                    raw = session.ask(data["request"])
                    print(json.dumps({"raw": raw}), file=child.stdin, flush=True)
                else:
                    print(data["status"], data["result"], *data["sources"], sep="\n")
            raise SessionError(
                "Kiểm tra container API, release công khai, AI_PUBLIC_INPUTS và embedding."
            )
        finally:
            child.stdin.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("container", help="Tên container API đang chạy")
    parser.add_argument("model", help="Hugging Face model ID khớp với ô tải model")
    args = parser.parse_args()
    marker = input("Mã nhận diện ô tạm (16 ký tự hex) > ").strip()
    if (
        not re.fullmatch("[0-9a-f]{16}", marker)
        or not re.fullmatch(r"[\w.-]+/[\w.-]+", args.model)
        or not re.fullmatch(r"[\w][\w.-]*", args.container)
    ):
        parser.error("Sai marker, model hoặc tên container")
    session = Session(marker, args.model)
    try:
        with authorized() as client:
            session.connect(client)
            print("Đã khớp phiên T4, notebook và model. Chỉ chọn dữ liệu công khai.")
            console(session, client, args.container)
    except (Exception, KeyboardInterrupt) as exc:  # noqa: BLE001 - redact OAuth and Jupyter errors.
        print(str(exc) if isinstance(exc, SessionError) else type(exc).__name__)
        raise SystemExit(
            "Phiên dừng. Lượt cuối có thể vẫn chạy. Đợi kernel rảnh rồi nối lại, không tự gửi lại."
        ) from None
    finally:
        session.close()


if __name__ == "__main__":
    main()
