"""
metrics.py — Métricas no formato Prometheus (opcional)
=======================================================
Desligado por padrão. Para ligar: DOCFLOW_METRICS_PORT=9108 (ou `metrics_port` no config.yaml).
Escuta só em 127.0.0.1, a menos que você defina DOCFLOW_METRICS_HOST. Sem dependências extras.

    curl http://127.0.0.1:9108/metrics
"""

from __future__ import annotations

import http.server
import logging
import threading
from typing import Callable

log = logging.getLogger("docflow.metrics")


def _esc(value: str) -> str:
    return str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _labels(labels: dict) -> str:
    if not labels:
        return ""
    return "{" + ",".join(f'{k}="{_esc(v)}"' for k, v in sorted(labels.items())) + "}"


class Metrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._counters: dict[tuple, float] = {}
        self._sums: dict[tuple, list[float]] = {}  # (nome, labels) -> [soma, contagem]
        self._gauges: dict[str, Callable[[], float]] = {}
        self._help: dict[str, str] = {}

    def describe(self, name: str, text: str) -> None:
        self._help[name] = text

    def inc(self, name: str, value: float = 1, **labels) -> None:
        key = (name, tuple(sorted(labels.items())))
        with self._lock:
            self._counters[key] = self._counters.get(key, 0.0) + value

    def observe(self, name: str, value: float, **labels) -> None:
        key = (name, tuple(sorted(labels.items())))
        with self._lock:
            acc = self._sums.setdefault(key, [0.0, 0.0])
            acc[0] += value
            acc[1] += 1

    def gauge(self, name: str, fn: Callable[[], float]) -> None:
        self._gauges[name] = fn

    def reset(self) -> None:
        with self._lock:
            self._counters.clear()
            self._sums.clear()
            self._gauges.clear()

    def render(self) -> str:
        lines: list[str] = []
        with self._lock:
            counters, sums = dict(self._counters), {k: list(v) for k, v in self._sums.items()}
        seen: set[str] = set()

        def header(name: str, kind: str) -> None:
            if name not in seen:
                seen.add(name)
                if name in self._help:
                    lines.append(f"# HELP {name} {self._help[name]}")
                lines.append(f"# TYPE {name} {kind}")

        for (name, labels), value in sorted(counters.items()):
            header(name, "counter")
            lines.append(f"{name}{_labels(dict(labels))} {value:g}")
        for (name, labels), (total, count) in sorted(sums.items()):
            header(name, "summary")
            lines.append(f"{name}_sum{_labels(dict(labels))} {total:g}")
            lines.append(f"{name}_count{_labels(dict(labels))} {count:g}")
        for name, fn in sorted(self._gauges.items()):
            try:
                value = float(fn())
            except Exception:  # um gauge quebrado não pode derrubar o /metrics
                continue
            header(name, "gauge")
            lines.append(f"{name} {value:g}")
        return "\n".join(lines) + "\n"

    def serve(self, port: int, host: str = "127.0.0.1") -> http.server.ThreadingHTTPServer:
        metrics = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                if self.path.split("?")[0] != "/metrics":
                    self.send_response(404)
                    self.end_headers()
                    return
                body = metrics.render().encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain; version=0.0.4; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        server = http.server.ThreadingHTTPServer((host, port), Handler)
        threading.Thread(target=server.serve_forever, daemon=True, name="metrics").start()
        log.info("Métricas em http://%s:%d/metrics", host, server.server_address[1])
        return server


METRICS = Metrics()
METRICS.describe("docflow_documents_total", "Documentos processados, por status")
METRICS.describe("docflow_ocr_seconds", "Tempo gasto na extração de texto/OCR")
METRICS.describe("docflow_outbox_dead", "Mensagens ao backend desistidas ou rejeitadas (exigem atenção)")
METRICS.describe("docflow_outbox_rejected_total", "Mensagens rejeitadas pelo backend, por tipo")
