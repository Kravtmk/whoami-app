"""Маленький HTTP-сервер для Kubernetes и Prometheus: /healthz, /readyz, /metrics."""

import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from prometheus_client import CONTENT_TYPE_LATEST, generate_latest


class State:
    """Готовность обновляет основной цикл бота."""

    polling = False
    api_ok = False


class _Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802 — имя из stdlib
        if self.path == "/healthz":
            self._send(200, b'{"status":"ok"}', "application/json")
        elif self.path == "/readyz":
            ready = State.polling and State.api_ok
            body = (
                b'{"status":"ready"}'
                if ready
                else f'{{"status":"not ready","polling":{str(State.polling).lower()},'
                f'"api":{str(State.api_ok).lower()}}}'.encode()
            )
            self._send(200 if ready else 503, body, "application/json")
        elif self.path == "/metrics":
            self._send(200, generate_latest(), CONTENT_TYPE_LATEST)
        else:
            self._send(404, b"not found", "text/plain")

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:  # пробы не засоряют логи
        pass


def start_health_server(port: int) -> ThreadingHTTPServer:
    server = ThreadingHTTPServer(("0.0.0.0", port), _Handler)  # noqa: S104 — слушаем внутри пода
    threading.Thread(target=server.serve_forever, daemon=True, name="health").start()
    return server
