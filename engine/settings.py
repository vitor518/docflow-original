"""
settings.py — Configuração do motor
====================================
Duas camadas:

1. **Bootstrap** (local): onde está o backend, a chave do agente e onde ficam
   os dados. Vem de variáveis de ambiente ou do config.yaml. É o mínimo
   para o motor conseguir "ligar".
2. **Configuração remota**: pastas, OCR, retenção e — principalmente — as
   categorias e palavras-chave. Vem do backend (editável no painel web),
   é guardada em cache local e usada se o backend cair.

Assim o painel é a fonte única da verdade e o config.yaml nunca mais é
sobrescrito por outro programa (era o que o antigo ConfigSyncService fazia,
apagando palavras-chave).
"""

from __future__ import annotations

import json
import logging
import os
import sys
import threading
from dataclasses import dataclass, replace
from pathlib import Path

import yaml

from classifier import Classifier

log = logging.getLogger("docflow.settings")


def _base_dir() -> Path:
    if getattr(sys, "frozen", False):  # executável gerado por Nuitka/PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


BASE_DIR = _base_dir()
PLACEHOLDER_KEY = "change-me"


# ── Bootstrap ────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Bootstrap:
    backend_url: str
    agent_key: str
    data_root: Path
    state_dir: Path
    tesseract_cmd: str
    log_level: str
    request_timeout: float
    metrics_port: int = 0            # 0 = desligado
    metrics_host: str = "127.0.0.1"
    # Sobrescritas locais opcionais do painel desktop. Quando preenchidas,
    # vencem a configuração remota só neste computador (pasta do scanner e
    # idioma do OCR são decisões locais; categorias continuam no backend).
    input_dir_override: Path | None = None
    ocr_language_override: str = ""


def load_bootstrap(path: Path | None = None) -> Bootstrap:
    cfg_path = Path(path or os.environ.get("DOCFLOW_CONFIG", BASE_DIR / "config.yaml"))
    raw: dict = {}
    if cfg_path.exists():
        try:
            with open(cfg_path, encoding="utf-8") as f:
                raw = yaml.safe_load(f) or {}
        except yaml.YAMLError as exc:
            raise SystemExit(f"config.yaml com sintaxe inválida: {exc}")

    def pick(key: str, env: str, default: str) -> str:
        return str(os.environ.get(env) or raw.get(key) or default)

    return Bootstrap(
        backend_url=pick("backend_url", "DOCFLOW_BACKEND_URL", "http://localhost:8080").rstrip("/"),
        agent_key=pick("agent_key", "DOCFLOW_AGENT_KEY", PLACEHOLDER_KEY),
        data_root=Path(pick("data_root", "DOCFLOW_DATA_ROOT", "./data")).expanduser().resolve(),
        state_dir=Path(pick("state_dir", "DOCFLOW_STATE_DIR", "./state")).expanduser().resolve(),
        tesseract_cmd=pick("tesseract_cmd", "DOCFLOW_TESSERACT_CMD", ""),
        log_level=pick("log_level", "DOCFLOW_LOG_LEVEL", "INFO").upper(),
        request_timeout=float(pick("request_timeout", "DOCFLOW_REQUEST_TIMEOUT", "10")),
        metrics_port=int(pick("metrics_port", "DOCFLOW_METRICS_PORT", "0")),
        metrics_host=pick("metrics_host", "DOCFLOW_METRICS_HOST", "127.0.0.1"),
        input_dir_override=(Path(pick("input_dir", "DOCFLOW_INPUT_DIR", "")).expanduser().resolve()
                            if pick("input_dir", "DOCFLOW_INPUT_DIR", "") else None),
        ocr_language_override=pick("ocr_language", "DOCFLOW_OCR_LANGUAGE", "").strip(),
    )


# ── Configuração remota ──────────────────────────────────────────────────────
def _folder(root: Path, value: str) -> Path:
    """Caminho absoluto fica como está (ex.: \\\\servidor\\scans); relativo vai sob data_root."""
    p = Path(value)
    return p if p.is_absolute() else root / p


@dataclass(frozen=True)
class RuntimeConfig:
    version: int
    input_dir: Path
    storage_dir: Path
    archive_dir: Path
    quarantine_dir: Path
    duplicates_dir: Path
    reports_dir: Path
    retention_days: int
    cleanup_hour: int
    report_hour: int
    disk_alert_gb: float
    title_words: int
    ocr_language: str
    ocr_dpi: int
    ocr_max_pages: int
    min_text_chars: int
    min_file_bytes: int
    workers: int
    rescan_minutes: int
    classifier: Classifier

    @staticmethod
    def from_dict(data: dict, data_root: Path) -> "RuntimeConfig":
        folders = data["folders"]
        ocr = data.get("ocr", {})
        proc = data.get("processing", {})
        ret = data.get("retention", {})
        return RuntimeConfig(
            version=int(data.get("version", 0)),
            input_dir=_folder(data_root, folders["input"]),
            storage_dir=_folder(data_root, folders["storage"]),
            archive_dir=_folder(data_root, folders["archive"]),
            quarantine_dir=_folder(data_root, folders["quarantine"]),
            duplicates_dir=_folder(data_root, folders["duplicates"]),
            reports_dir=_folder(data_root, folders["reports"]),
            retention_days=int(ret.get("days", 90)),
            cleanup_hour=int(ret.get("cleanupHour", 2)),
            report_hour=int(data.get("reportHour", 8)),
            disk_alert_gb=float(data.get("diskAlertGb", 5)),
            title_words=int(proc.get("titleWords", 3)),
            ocr_language=str(ocr.get("language", "por")),
            ocr_dpi=int(ocr.get("dpi", 300)),
            ocr_max_pages=int(ocr.get("maxPages", 5)),
            min_text_chars=int(ocr.get("minTextChars", 20)),
            min_file_bytes=int(proc.get("minFileBytes", 1024)),
            workers=int(proc.get("workers", 2)),
            rescan_minutes=int(proc.get("rescanMinutes", 5)),
            classifier=Classifier(data.get("categories", [])),
        )

    def ensure_folders(self) -> None:
        for p in (self.input_dir, self.storage_dir, self.archive_dir, self.quarantine_dir,
                  self.duplicates_dir, self.reports_dir):
            p.mkdir(parents=True, exist_ok=True)


class ConfigManager:
    """Mantém um snapshot imutável da configuração, trocado de forma atômica."""

    def __init__(self, bootstrap: Bootstrap, client):
        self._bootstrap = bootstrap
        self._client = client
        self._cache_file = bootstrap.state_dir / "remote_config.json"
        self._current: RuntimeConfig | None = None
        self._lock = threading.Lock()

    @property
    def current(self) -> RuntimeConfig | None:
        return self._current

    def _apply_local_overrides(self, cfg: RuntimeConfig) -> RuntimeConfig:
        changes = {}
        if self._bootstrap.input_dir_override is not None:
            changes["input_dir"] = self._bootstrap.input_dir_override
        if self._bootstrap.ocr_language_override:
            changes["ocr_language"] = self._bootstrap.ocr_language_override
        return replace(cfg, **changes) if changes else cfg

    def refresh(self) -> bool:
        """Busca no backend. Retorna True se obteve uma configuração nova."""
        try:
            data = self._client.get_config()
            cfg = self._apply_local_overrides(RuntimeConfig.from_dict(data, self._bootstrap.data_root))
        except Exception as exc:  # rede, JSON inválido, campo faltando...
            log.warning("Não foi possível obter a configuração do backend: %s", exc)
            return False
        self._cache_file.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._cache_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self._cache_file)  # gravação atômica
        with self._lock:
            changed = self._current is None or cfg.version != self._current.version
            self._current = cfg
        if changed:
            log.info("Configuração carregada (versão %s, %d categorias).", cfg.version,
                     len(cfg.classifier.category_names) - 1)
        return True

    def load_cache(self) -> bool:
        try:
            data = json.loads(self._cache_file.read_text(encoding="utf-8"))
            cfg = self._apply_local_overrides(RuntimeConfig.from_dict(data, self._bootstrap.data_root))
        except (OSError, ValueError, KeyError):
            return False
        with self._lock:
            self._current = cfg
        log.warning("Usando configuração em cache (versão %s) — backend indisponível.", cfg.version)
        return True
