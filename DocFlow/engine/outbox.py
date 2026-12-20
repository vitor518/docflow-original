"""
outbox.py — Entrega confiável ao backend
=========================================
Padrão "transactional outbox": toda mensagem é gravada primeiro no SQLite
local e só depois enviada. Se o backend estiver fora, nada se perde; o
envio é retomado quando ele voltar, na ordem original.

Uma mensagem que falha sozinha (erro 5xx) entra em espera com intervalo crescente e NÃO trava as
demais; depois de várias tentativas vai para "dead" (contada em métrica e no heartbeat, e pode ser
reenfileirada com `requeue_dead`). Falha de rede ou de chave interrompe o ciclo sem descartar nada.
"""

from __future__ import annotations

import logging
import threading

from api_client import AUTH, NETWORK, OK, REJECT, BackendClient
from metrics import METRICS
from state import StateStore

log = logging.getLogger("docflow.outbox")


class Outbox:
    def __init__(self, state: StateStore, client: BackendClient):
        self._state = state
        self._client = client
        self._flush_lock = threading.Lock()
        self.auth_failing = False
        METRICS.gauge("docflow_outbox_dead", self._state.dead_count)

    def submit(self, kind: str, payload: dict) -> None:
        self._state.enqueue(kind, payload)
        self.flush()

    def flush(self) -> int:
        """Envia o que está pendente e pronto. Retorna quantos enviou."""
        if not self._flush_lock.acquire(blocking=False):
            return 0  # outra thread já está enviando
        sent = 0
        try:
            for item in self._state.pending(100):
                result, detail = self._client.send(item["kind"], item["payload"])
                if result == OK:
                    self._state.mark_sent(item["id"])
                    self.auth_failing = False
                    sent += 1
                elif result == REJECT:
                    self._state.mark_dead(item["id"], detail)
                    METRICS.inc("docflow_outbox_rejected_total", kind=item["kind"])
                elif result == NETWORK:
                    break                      # sem rede: não adianta tentar as outras agora
                elif result == AUTH:
                    self.auth_failing = True
                    break                      # chave errada vale para todas; nada é descartado
                else:                          # RETRY: problema só desta mensagem; as demais seguem
                    if self._state.mark_attempt(item["id"], detail):
                        log.error("Mensagem %s desistida após várias tentativas (%s). Veja `dead` no estado.",
                                  item["id"], detail)
            if sent:
                log.info("%d mensagem(ns) entregue(s) ao backend.", sent)
            return sent
        finally:
            self._flush_lock.release()
