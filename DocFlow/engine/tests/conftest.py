import http.server
import json
import sys
import threading
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

CATEGORIES = [
    {"name": "PRODUCAO", "priority": 10, "keywords": [
        "ORDEM DE PRODUCAO", "O.P.", "OP", "LOTE", "FICHA TECNICA", "CHAO DE FABRICA"]},
    {"name": "FISCAL", "priority": 20, "keywords": [
        "NOTA FISCAL", "NF-E", "DANFE", "FATURAMENTO", "CHAVE DE ACESSO", "BASE DE CALCULO"]},
    {"name": "LOGISTICA", "priority": 30, "keywords": [
        "ROMANEIO", "CONHECIMENTO DE TRANSPORTE", "CT-E", "CTE", "DESPACHO", "TRANSPORTADORA"]},
    {"name": "RH", "priority": 40, "restricted": True, "keywords": [
        "ADMISSAO", "DEMISSAO", "HOLERITE", "CONTRACHEQUE", "FOLHA DE PAGAMENTO",
        "CONTRATO DE TRABALHO", "ATESTADO MEDICO", "FERIAS", "INSS", "FGTS"]},
    {"name": "QUALIDADE", "priority": 50, "keywords": [
        "LAUDO", "CERTIFICADO DE QUALIDADE", "INSPECAO DE QUALIDADE", "NAO CONFORMIDADE"]},
]


def make_config(version=1, categories=None):
    return {
        "version": version,
        "folders": {"input": "Input", "storage": "Arquivo_Digital", "archive": "Arquivo_Morto",
                    "quarantine": "Quarentena", "duplicates": "Duplicatas", "reports": "Relatorios"},
        "ocr": {"language": "por", "dpi": 200, "maxPages": 2, "minTextChars": 20},
        "processing": {"workers": 2, "minFileBytes": 200, "rescanMinutes": 5, "titleWords": 3},
        "retention": {"days": 90, "cleanupHour": 2},
        "reportHour": 8,
        "diskAlertGb": 0.001,
        "categories": CATEGORIES if categories is None else categories,
    }


class MockBackend:
    """Backend falso: guarda o que o motor envia e permite simular indisponibilidade."""

    def __init__(self):
        self.documents, self.archives, self.heartbeats = [], [], []
        self.config = make_config()
        self.fail_with = None  # ex.: 503 para simular backend com problema
        self.commands = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _reply(self, code, body=None):
                data = json.dumps(body or {}).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def _authorized(self):
                if self.headers.get("X-Agent-Key") != "test-key":
                    self._reply(401, {"error": "unauthorized"})
                    return False
                return True

            def do_GET(self):
                if not self._authorized():
                    return
                if self.path == "/api/agent/config":
                    self._reply(200, outer.config)
                else:
                    self._reply(404)

            def do_POST(self):
                if not self._authorized():
                    return
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length) or b"{}")
                if outer.fail_with:
                    return self._reply(outer.fail_with)
                if self.path == "/api/agent/documents":
                    outer.documents.append(body)
                    self._reply(201, {"id": len(outer.documents)})
                elif self.path == "/api/agent/archive":
                    outer.archives.append(body)
                    self._reply(200)
                elif self.path == "/api/agent/heartbeat":
                    outer.heartbeats.append(body)
                    cmds, outer.commands = outer.commands, []
                    self._reply(200, {"configVersion": outer.config["version"], "commands": cmds})
                else:
                    self._reply(404)

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


@pytest.fixture
def backend():
    b = MockBackend()
    yield b
    b.stop()
