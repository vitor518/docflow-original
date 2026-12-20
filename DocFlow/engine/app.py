"""
app.py — Orquestração do motor
===============================
Liga as peças: observador de pasta, pool de workers, varredura periódica,
heartbeat para o backend, entrega da outbox e rotinas diárias.
"""

from __future__ import annotations

import logging
import logging.handlers
import os
import signal
import socket
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

import ocr
import validators
from api_client import BackendClient
from metrics import METRICS
from outbox import Outbox
from pipeline import Pipeline
from reporter import write_daily_report
from retention import run_cleanup
from settings import BASE_DIR, PLACEHOLDER_KEY, Bootstrap, ConfigManager
from state import StateStore
from version import __version__

log = logging.getLogger("docflow.engine")

TICK_SECONDS = 30
HEARTBEAT_SECONDS = 60


def configure_logging(bootstrap: Bootstrap) -> None:
    log_dir = bootstrap.state_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.TimedRotatingFileHandler(
        log_dir / "engine.log", when="midnight", backupCount=30, encoding="utf-8")
    logging.basicConfig(
        level=getattr(logging, bootstrap.log_level, logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
        handlers=[file_handler, logging.StreamHandler()],
        force=True,
    )


class _PdfHandler(FileSystemEventHandler):
    def __init__(self, submit):
        self._submit = submit

    def _maybe(self, path: str) -> None:
        if path.lower().endswith(".pdf"):
            self._submit(path)

    def on_created(self, event):
        if not event.is_directory:
            self._maybe(event.src_path)

    def on_moved(self, event):
        # muitos scanners gravam em arquivo temporário e renomeiam no final
        if not event.is_directory:
            self._maybe(event.dest_path)


class Engine:
    def __init__(self, bootstrap: Bootstrap):
        self.bootstrap = bootstrap
        self.stop_event = threading.Event()
        self.state = StateStore(bootstrap.state_dir / "engine_state.db")
        self.client = BackendClient(bootstrap.backend_url, bootstrap.agent_key, bootstrap.request_timeout)
        self.cfgm = ConfigManager(bootstrap, self.client)
        self.outbox = Outbox(self.state, self.client)
        self.pipeline = Pipeline(self.cfgm, self.state, self.outbox, bootstrap.data_root)
        self._executor: ThreadPoolExecutor | None = None
        self._observer: Observer | None = None
        self._watched: Path | None = None
        self._jobs_thread: threading.Thread | None = None
        self._metrics_server = None
        ocr.configure_tesseract(bootstrap.tesseract_cmd)

    # ── ciclo de vida ────────────────────────────────────────────────────────
    def start(self) -> bool:
        if self.bootstrap.agent_key == PLACEHOLDER_KEY:
            log.warning("agent_key ainda é o valor de exemplo — configure DOCFLOW_AGENT_KEY.")
        if not self._wait_for_config():
            return False
        cfg = self.cfgm.current
        cfg.ensure_folders()
        self._executor = ThreadPoolExecutor(max_workers=cfg.workers, thread_name_prefix="worker")
        self._start_observer()
        self._start_extras()
        log.info("=" * 60)
        log.info("  DocFlow Engine %s", __version__)
        log.info("  Backend     : %s", self.bootstrap.backend_url)
        log.info("  Monitorando : %s", cfg.input_dir)
        log.info("  Armazenando : %s", cfg.storage_dir)
        log.info("  Workers     : %d", cfg.workers)
        log.info("=" * 60)
        self.state.reset_backoff()
        self.pipeline.recover_stale_claims(cfg.input_dir)
        self.scan_input()
        self._jobs_thread = threading.Thread(target=self._jobs_loop, name="docflow-jobs", daemon=True)
        self._jobs_thread.start()
        return True

    def run(self) -> None:
        if not self.start():
            return
        last_heartbeat = 0.0
        last_scan = time.monotonic()
        try:
            while not self.stop_event.is_set():
                cfg = self.cfgm.current
                now = time.monotonic()
                if now - last_heartbeat >= HEARTBEAT_SECONDS:
                    self._heartbeat()
                    last_heartbeat = now
                self.outbox.flush()
                if now - last_scan >= cfg.rescan_minutes * 60:
                    self.scan_input()
                    last_scan = now
                self.stop_event.wait(TICK_SECONDS)
        finally:
            self.stop()

    def stop(self) -> None:
        log.info("Encerrando DocFlow Engine...")
        self.stop_event.set()
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)
        if self._jobs_thread:
            self._jobs_thread.join(timeout=5)
        if self._metrics_server:
            self._metrics_server.shutdown()
        if self._executor:
            self._executor.shutdown(wait=True, cancel_futures=True)
        self.outbox.flush()
        log.info("Encerrado.")

    def install_signal_handlers(self) -> None:
        for sig in (signal.SIGINT, signal.SIGTERM):
            signal.signal(sig, lambda *_: self.stop_event.set())

    # ── recursos opcionais: métricas ─────────────────────
    def _start_extras(self) -> None:
        b = self.bootstrap
        METRICS.gauge("docflow_outbox_pending", self.state.pending_count)
        if b.metrics_port > 0:
            try:
                self._metrics_server = METRICS.serve(b.metrics_port, b.metrics_host)
            except OSError as exc:
                log.error("Não foi possível abrir a porta de métricas %s: %s", b.metrics_port, exc)

    # ── configuração ─────────────────────────────────────────────────────────
    def _wait_for_config(self) -> bool:
        delay = 2.0
        while not self.stop_event.is_set():
            if self.cfgm.refresh() or self.cfgm.load_cache():
                return True
            log.warning("Aguardando o backend para obter a configuração (nova tentativa em %.0fs)...", delay)
            self.stop_event.wait(delay)
            delay = min(delay * 2, 60)
        return False

    def reload_config(self) -> None:
        if self.cfgm.refresh():
            self.cfgm.current.ensure_folders()
            if self._watched != self.cfgm.current.input_dir:
                log.info("Pasta de entrada mudou — reiniciando o observador.")
                self._start_observer()
                self.scan_input()

    # ── observador / varredura ───────────────────────────────────────────────
    def _start_observer(self) -> None:
        if self._observer:
            self._observer.stop()
            self._observer.join(timeout=5)
        cfg = self.cfgm.current
        self._observer = Observer()
        self._observer.schedule(_PdfHandler(self.submit), path=str(cfg.input_dir), recursive=False)
        self._observer.start()
        self._watched = cfg.input_dir

    def submit(self, path: str) -> None:
        if self._executor and not self.stop_event.is_set():
            self._executor.submit(self.pipeline.process, path)

    def scan_input(self) -> None:
        """
        Pega o que o observador perdeu: arquivos que já estavam na pasta quando o motor
        subiu e os de compartilhamentos de rede (SMB), onde eventos de arquivo são pouco confiáveis.
        """
        cfg = self.cfgm.current
        pdfs = self.pipeline.list_pdfs(cfg.input_dir)
        if pdfs:
            log.info("Varredura: %d PDF(s) na pasta de entrada.", len(pdfs))
        for pdf in pdfs:
            self.submit(pdf)

    def reprocess_quarantine(self) -> int:
        cfg = self.cfgm.current
        pdfs = self.pipeline.list_pdfs(cfg.quarantine_dir)
        log.info("Reprocessando %d arquivo(s) da quarentena.", len(pdfs))
        for pdf in pdfs:
            self.submit(pdf)
        return len(pdfs)

    # ── heartbeat / comandos ─────────────────────────────────────────────────
    def _heartbeat(self) -> None:
        cfg = self.cfgm.current
        free = validators.free_disk_gb(str(cfg.storage_dir))
        try:  # prova de vida local, usada pelo healthcheck do Docker
            (self.bootstrap.state_dir / "heartbeat.txt").write_text(datetime.now().isoformat(), encoding="utf-8")
        except OSError:
            pass
        reply = self.client.heartbeat({
            "version": __version__,
            "hostname": socket.gethostname(),
            "pendingQueue": self.state.pending_count(),
            "deadLetters": self.state.dead_count(),
            "authFailing": self.outbox.auth_failing,
            "diskFreeGb": round(free, 1) if free is not None else None,
        })
        if not reply:
            return
        if reply.get("configVersion") not in (None, cfg.version):
            self.reload_config()
        for command in reply.get("commands", []):
            self._run_command(command)

    def _run_command(self, command: str) -> None:
        log.info("Comando recebido do painel: %s", command)
        if command == "RELOAD_CONFIG":
            self.reload_config()
        elif command == "REPROCESS_QUARANTINE":
            self.reprocess_quarantine()
        elif command == "RESCAN_INPUT":
            self.scan_input()
        else:
            log.warning("Comando desconhecido ignorado: %s", command)

    # ── rotinas diárias (em thread própria: uma varredura longa não atrasa heartbeat nem entrega) ──
    def _jobs_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                self._daily_jobs()
            except Exception:
                log.exception("Erro nas rotinas diárias (serão tentadas de novo)")
            self.stop_event.wait(TICK_SECONDS)

    def _daily_jobs(self) -> None:
        cfg = self.cfgm.current
        now = datetime.now()
        today = date.today().isoformat()

        if now.hour >= cfg.cleanup_hour and self.state.get("last_cleanup") != today:
            if self.state.get("last_cleanup") is None:
                log.info("Primeira execução: arquivamento começa a valer a partir de amanhã.")
            else:
                run_cleanup(cfg, self.outbox, self.bootstrap.data_root)
            self.state.set("last_cleanup", today)

        if now.hour >= cfg.report_hour and self.state.get("last_report") != today:
            yesterday = (date.today() - timedelta(days=1)).isoformat()
            write_daily_report(cfg, self.state, yesterday, self.state.pending_count())
            self.state.set("last_report", today)
