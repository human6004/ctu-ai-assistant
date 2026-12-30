"""Minimal local HTTP server for CTU OCR & Table Lab (stdlib only)."""

from __future__ import annotations

import base64
import json
import sys
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from extractor import check_vlm_health, process_document  # noqa: E402

STATIC_DIR = HERE / "static"
HOST = "127.0.0.1"
PORT = 8765


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args: object) -> None:
        print(f"[ocr-lab] {self.address_string()} - {fmt % args}")

    def _send_json(self, code: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self) -> dict[str, object]:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0 or length > 80 * 1024 * 1024:
            raise ValueError("Kích thước yêu cầu không hợp lệ (tối đa ~60MB tệp gốc).")
        raw = self.rfile.read(length)
        return json.loads(raw.decode("utf-8"))

    def do_GET(self) -> None:
        if self.path in {"/", "/index.html"}:
            index_file = STATIC_DIR / "index.html"
            if not index_file.exists():
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy static/index.html."})
                return
            body = index_file.read_bytes()
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path == "/api/ping":
            self._send_json(HTTPStatus.OK, {"ok": True, "service": "ctu-ocr-lab"})
            return
        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy đường dẫn."})

    def do_POST(self) -> None:
        try:
            payload = self._read_json()
        except Exception as exc:
            self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
            return

        if self.path == "/api/health-vlm":
            res = check_vlm_health(
                str(payload.get("base_url", "") or ""),
                str(payload.get("api_key", "") or ""),
            )
            self._send_json(HTTPStatus.OK if res.get("ok") else HTTPStatus.BAD_GATEWAY, res)
            return

        if self.path == "/api/process":
            filename = str(payload.get("filename", "") or "").strip()
            b64 = str(payload.get("data_base64", "") or "").strip()
            options = payload.get("options")
            if not filename or not b64:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Thiếu filename hoặc data_base64."})
                return
            if "," in b64 and b64.startswith("data:"):
                b64 = b64.split(",", 1)[1]
            try:
                file_bytes = base64.b64decode(b64)
                result = process_document(file_bytes, filename, options if isinstance(options, dict) else {})
                self._send_json(HTTPStatus.OK, result)
            except Exception as exc:
                self._send_json(HTTPStatus.INTERNAL_SERVER_ERROR, {"error": f"{type(exc).__name__}: {exc}"})
            return

        self._send_json(HTTPStatus.NOT_FOUND, {"error": "Không tìm thấy API."})


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    server = ThreadingHTTPServer((HOST, port), Handler)
    print(f"CTU OCR & Table Lab đang chạy tại: http://{HOST}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nĐã dừng server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
