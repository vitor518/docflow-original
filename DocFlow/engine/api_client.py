"""
api_client.py — Comunicação com o backend Java
===============================================
Autenticação por chave de agente (cabeçalho X-Agent-Key). O resultado de
cada envio é classificado em três casos:

  OK        — backend confirmou
  RETRY     — esta mensagem falhou (5xx, 429, 404 de arquivamento): fica na fila com espera crescente
  NETWORK   — backend inacessível: nada será enviado agora; tenta de novo no próximo ciclo
  AUTH      — 401/403: a chave do agente está errada. Alarme alto; nada é descartado
  REJECT    — o backend recusou o conteúdo (4xx de validação): reenviar não adianta
"""

from __future__ import annotations

import logging

import requests

log = logging.getLogger("docflow.api")

OK, RETRY, NETWORK, AUTH, REJECT = "ok", "retry", "network", "auth", "reject"

_ENDPOINTS = {"document": "documents", "archive": "archive"}


class BackendClient:
    def __init__(self, base_url: str, agent_key: str, timeout: float = 10.0):
        self._base = base_url.rstrip("/")
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({"X-Agent-Key": agent_key})

    def _url(self, path: str) -> str:
        return f"{self._base}/api/agent/{path}"

    def get_config(self) -> dict:
        resp = self._session.get(self._url("config"), timeout=self._timeout)
        resp.raise_for_status()
        return resp.json()

    def heartbeat(self, payload: dict) -> dict | None:
        try:
            resp = self._session.post(self._url("heartbeat"), json=payload, timeout=self._timeout)
            if resp.status_code == 200:
                return resp.json()
            log.warning("Heartbeat recusado (HTTP %s).", resp.status_code)
        except requests.RequestException as exc:
            log.warning("Heartbeat falhou: %s", exc)
        return None

    def send(self, kind: str, payload: dict) -> tuple[str, str]:
        """Devolve (resultado, detalhe)."""
        url = self._url(_ENDPOINTS[kind])
        try:
            resp = self._session.post(url, json=payload, timeout=self._timeout)
        except requests.RequestException as exc:
            log.warning("Backend inacessível (%s) — mantendo na fila.", exc.__class__.__name__)
            return NETWORK, exc.__class__.__name__
        code = resp.status_code
        if code in (200, 201, 204):
            return OK, ""
        if code in (401, 403):
            log.error("O backend recusou a chave do agente (HTTP %s). Confira DOCFLOW_AGENT_KEY. "
                      "Nada está sendo descartado: as mensagens ficam na fila.", code)
            return AUTH, f"HTTP {code}"
        if code == 409 and kind == "document":
            # eventId já registrado: a entrega anterior deu certo mas a confirmação se perdeu
            log.warning("Backend já tinha este documento (HTTP 409); tratado como entregue.")
            return OK, "ja_registrado"
        if kind == "archive" and code == 404:
            # o documento ainda pode estar na fila à frente (ou em espera por falha): tenta de novo mais tarde
            return RETRY, "documento ainda não existe no backend"
        if code in (400, 404, 409, 422):
            log.error("Backend rejeitou %s (HTTP %s): %s", kind, code, resp.text[:200])
            return REJECT, f"HTTP {code}: {resp.text[:150]}"
        log.warning("Backend respondeu HTTP %s para %s — mantendo na fila.", code, kind)
        return RETRY, f"HTTP {code}"
