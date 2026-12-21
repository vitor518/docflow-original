"""
desktop.py — Painel desktop do motor DocFlow (agente local)
=============================================================
    python desktop.py

Janela simples (Tkinter, sem dependência pesada) para configurar e operar
o motor neste computador:

- pasta vigiada (onde o scanner grava os PDFs);
- URL do backend e chave do agente;
- idioma do OCR (por, eng, por+eng, spa...);
- iniciar/parar o motor, status e log ao vivo.

A configuração é gravada no config.yaml ao lado deste arquivo (ou do
executável). Pasta vigiada e idioma do OCR viram sobrescritas locais
(input_dir / ocr_language): vencem a configuração remota só neste PC.
Categorias, retenção e demais pastas continuam vindo do painel web.

A chave do agente nunca é exibida no log nem impressa na tela depois de
salva (campo mascarado). Não versione config.yaml com a chave real.

Empacotamento: veja build_desktop.py / DESKTOP.md (PyInstaller).
O executável gerado aceita `--engine` para rodar só o motor, sem janela;
é assim que o painel inicia o processo filho quando está empacotado.
"""

from __future__ import annotations

import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

import yaml

OCR_LANGUAGES = ["por", "por+eng", "eng", "spa", "por+spa"]


def base_dir() -> Path:
    if getattr(sys, "frozen", False):  # executável PyInstaller
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def config_path() -> Path:
    return Path(os.environ.get("DOCFLOW_CONFIG", base_dir() / "config.yaml"))


def load_config(path: Path | None = None) -> dict:
    path = path or config_path()
    if not path.exists():
        return {}
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except yaml.YAMLError:
        return {}


def save_config(values: dict, path: Path | None = None) -> Path:
    """Mescla os valores no config.yaml preservando as demais chaves."""
    path = path or config_path()
    cfg = load_config(path)
    for key, value in values.items():
        if value in (None, ""):
            cfg.pop(key, None)
        else:
            cfg[key] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False), encoding="utf-8")
    tmp.replace(path)
    try:  # a chave do agente fica neste arquivo: restringe onde der
        os.chmod(path, 0o600)
    except OSError:
        pass
    return path


def engine_command() -> list[str]:
    """Comando do processo filho do motor (empacotado ou via Python)."""
    if getattr(sys, "frozen", False):
        return [sys.executable, "--engine"]
    return [sys.executable, str(base_dir() / "watcher.py")]


def validate(backend_url: str, agent_key: str, input_dir: str) -> str | None:
    """Retorna mensagem de erro ou None se estiver tudo certo."""
    if not backend_url.startswith(("http://", "https://")):
        return "URL do backend precisa começar com http:// ou https://"
    if not agent_key or agent_key == "change-me":
        return "Informe a chave do agente (a mesma do backend)."
    if not input_dir:
        return "Escolha a pasta vigiada (onde o scanner grava os PDFs)."
    return None


class EngineProcess:
    """Controla o motor como processo filho e entrega o log por fila."""

    def __init__(self, on_line, on_exit):
        self._proc: subprocess.Popen | None = None
        self._on_line = on_line
        self._on_exit = on_exit

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    def start(self) -> None:
        if self.running:
            return
        env = dict(os.environ, DOCFLOW_CONFIG=str(config_path()), PYTHONUNBUFFERED="1")
        kwargs = {}
        if os.name == "nt":  # sem janela de console no Windows
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        self._proc = subprocess.Popen(
            engine_command(), cwd=str(base_dir()), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace", **kwargs)
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self) -> None:
        proc = self._proc
        assert proc is not None and proc.stdout is not None
        for line in proc.stdout:
            self._on_line(line.rstrip())
        proc.wait()
        self._on_exit(proc.returncode)

    def stop(self) -> None:
        if not self.running:
            return
        self._proc.terminate()
        try:
            self._proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._proc.kill()


def main() -> int:
    if "--engine" in sys.argv:  # modo motor (usado pelo executável empacotado)
        from watcher import main as engine_main
        engine_main()
        return 0

    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    cfg = load_config()
    lines: queue.Queue[str] = queue.Queue()
    events: queue.Queue[tuple[str, object]] = queue.Queue()

    root = tk.Tk()
    root.title("DocFlow — Motor (agente local)")
    root.minsize(680, 520)

    frm = ttk.Frame(root, padding=12)
    frm.pack(fill="both", expand=True)
    frm.columnconfigure(1, weight=1)

    def row(r, label, widget):
        ttk.Label(frm, text=label).grid(row=r, column=0, sticky="w", pady=3)
        widget.grid(row=r, column=1, sticky="ew", pady=3, padx=(8, 0))
        return widget

    input_var = tk.StringVar(value=str(cfg.get("input_dir", "")))
    input_entry = row(0, "Pasta vigiada", ttk.Entry(frm, textvariable=input_var))
    ttk.Button(frm, text="Escolher…", command=lambda: input_var.set(
        filedialog.askdirectory(title="Pasta onde o scanner grava os PDFs") or input_var.get())
    ).grid(row=0, column=2, padx=(8, 0))

    url_var = tk.StringVar(value=str(cfg.get("backend_url", "http://localhost:8080")))
    row(1, "URL do backend", ttk.Entry(frm, textvariable=url_var))

    key_var = tk.StringVar(value=str(cfg.get("agent_key", "")))
    row(2, "Chave do agente", ttk.Entry(frm, textvariable=key_var, show="•"))

    lang_var = tk.StringVar(value=str(cfg.get("ocr_language", "por")))
    row(3, "Idioma do OCR", ttk.Combobox(frm, textvariable=lang_var, values=OCR_LANGUAGES))

    status_var = tk.StringVar(value="Motor parado")
    ttk.Label(frm, textvariable=status_var, font=("", 10, "bold")).grid(
        row=4, column=0, columnspan=3, sticky="w", pady=(10, 4))

    log_box = tk.Text(frm, height=16, state="disabled", wrap="word")
    log_box.grid(row=5, column=0, columnspan=3, sticky="nsew")
    frm.rowconfigure(5, weight=1)
    scroll = ttk.Scrollbar(frm, orient="vertical", command=log_box.yview)
    scroll.grid(row=5, column=3, sticky="ns")
    log_box.configure(yscrollcommand=scroll.set)

    def append_log(text: str) -> None:
        log_box.configure(state="normal")
        log_box.insert("end", text + "\n")
        log_box.see("end")
        log_box.configure(state="disabled")

    engine = EngineProcess(
        on_line=lambda line: lines.put(line),
        on_exit=lambda code: events.put(("exit", code)))

    def refresh_buttons():
        start_btn.configure(state="disabled" if engine.running else "normal")
        stop_btn.configure(state="normal" if engine.running else "disabled")
        status_var.set("Motor rodando" if engine.running else "Motor parado")

    def collect_and_save() -> bool:
        err = validate(url_var.get().strip(), key_var.get().strip(), input_var.get().strip())
        if err:
            messagebox.showerror("DocFlow", err)
            return False
        Path(input_var.get().strip()).mkdir(parents=True, exist_ok=True)
        save_config({
            "backend_url": url_var.get().strip().rstrip("/"),
            "agent_key": key_var.get().strip(),
            "input_dir": str(Path(input_var.get().strip()).expanduser().resolve()),
            "ocr_language": lang_var.get().strip() or "por",
        })
        append_log("Configuração salva em " + str(config_path()))
        return True

    def on_start():
        if collect_and_save():
            engine.start()
            append_log("Motor iniciado. Aguardando PDFs na pasta vigiada…")
            refresh_buttons()

    def on_stop():
        append_log("Parando o motor…")
        threading.Thread(target=lambda: (engine.stop(), events.put(("stopped", None))),
                         daemon=True).start()

    def on_close():
        if engine.running and not messagebox.askyesno(
                "DocFlow", "O motor está rodando. Parar e fechar?"):
            return
        engine.stop()
        root.destroy()

    btns = ttk.Frame(frm)
    btns.grid(row=6, column=0, columnspan=3, sticky="w", pady=(10, 0))
    start_btn = ttk.Button(btns, text="Salvar e iniciar motor", command=on_start)
    start_btn.pack(side="left")
    stop_btn = ttk.Button(btns, text="Parar motor", command=on_stop)
    stop_btn.pack(side="left", padx=8)
    ttk.Button(btns, text="Só salvar", command=collect_and_save).pack(side="left")

    ttk.Label(frm, text="Categorias e demais pastas continuam no painel web. "
                        "Pasta vigiada e idioma do OCR valem só neste computador.",
              wraplength=640).grid(row=7, column=0, columnspan=3, sticky="w", pady=(8, 0))

    def poll():
        while not lines.empty():
            append_log(lines.get_nowait())
        while not events.empty():
            kind, payload = events.get_nowait()
            if kind == "exit":
                append_log(f"Motor encerrado (código {payload}).")
            refresh_buttons()
        root.after(200, poll)

    root.protocol("WM_DELETE_WINDOW", on_close)
    refresh_buttons()
    append_log("Pronto. Confira a pasta, a URL e a chave, depois inicie o motor.")
    root.after(200, poll)
    root.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
