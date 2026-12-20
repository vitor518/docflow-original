"""
reporter.py — Relatório diário em texto
========================================
Gera o resumo do dia anterior a partir do histórico local (events). Como o
histórico fica no SQLite, o relatório sobrevive a reinícios do motor — a
versão anterior contava só os eventos desde a última inicialização.
"""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime
from pathlib import Path

from settings import RuntimeConfig
from state import StateStore

log = logging.getLogger("docflow.reporter")


def write_daily_report(cfg: RuntimeConfig, state: StateStore, day: str, pending_outbox: int) -> Path:
    events = state.events_for_day(day)
    ok = [e for e in events if e["status"] == "PROCESSED"]
    dup = [e for e in events if e["status"] == "DUPLICATE"]
    bad = [e for e in events if e["status"] in ("QUARANTINE", "FAILED")]
    by_category = Counter(e["category"] for e in ok)

    lines = [
        "=" * 60,
        "  DocFlow — Relatório Diário",
        f"  Data de referência: {day}",
        "=" * 60,
        "",
        f"  Documentos processados : {len(ok)}",
        f"  Quarentena / falhas    : {len(bad)}",
        f"  Duplicatas detectadas  : {len(dup)}",
        f"  Pendentes de envio     : {pending_outbox}",
        "",
        "── Por categoria " + "─" * 41,
    ]
    if by_category:
        lines += [f"  {cat or 'GERAL':<20} {qtd} documento(s)" for cat, qtd in by_category.most_common()]
    else:
        lines.append("  Nenhum documento processado.")
    if bad:
        lines += ["", "── Quarentena / falhas " + "─" * 35]
        for e in bad:
            lines += [f"  [{e['ts']}] {e['name']}", f"           Motivo: {e['note']}"]
    lines += ["", "=" * 60, f"  Gerado em: {datetime.now():%d/%m/%Y %H:%M:%S}", "=" * 60]

    cfg.reports_dir.mkdir(parents=True, exist_ok=True)
    target = cfg.reports_dir / f"relatorio_{day}.txt"
    target.write_text("\n".join(lines), encoding="utf-8")
    log.info("Relatório gerado: %s", target)
    return target
