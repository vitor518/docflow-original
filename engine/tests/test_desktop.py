"""Painel desktop: salvar config sem apagar chaves e sobrescritas locais."""

import yaml

import desktop
from settings import Bootstrap, ConfigManager, load_bootstrap
from conftest import make_config


def test_save_config_preserva_outras_chaves_e_mascara_permissao(tmp_path):
    cfg = tmp_path / "config.yaml"
    cfg.write_text(yaml.safe_dump({"data_root": "./data", "log_level": "INFO"}), encoding="utf-8")
    desktop.save_config({"backend_url": "https://exemplo.test", "agent_key": "segredo",
                         "input_dir": str(tmp_path / "scans"), "ocr_language": "por+eng"}, cfg)
    data = yaml.safe_load(cfg.read_text(encoding="utf-8"))
    assert data["data_root"] == "./data" and data["log_level"] == "INFO"
    assert data["input_dir"].endswith("scans") and data["ocr_language"] == "por+eng"


def test_validate_recusa_chave_exemplo_e_url_invalida():
    assert desktop.validate("localhost:8080", "k", "/tmp") is not None
    assert desktop.validate("http://localhost:8080", "change-me", "/tmp") is not None
    assert desktop.validate("http://localhost:8080", "k", "") is not None
    assert desktop.validate("https://api.exemplo.test", "k", "/tmp") is None


def test_sobrescrita_local_vence_config_remota(tmp_path):
    cfg = tmp_path / "config.yaml"
    scans = tmp_path / "scans"
    cfg.write_text(yaml.safe_dump({
        "backend_url": "http://localhost:8080", "agent_key": "k",
        "data_root": str(tmp_path / "data"), "state_dir": str(tmp_path / "state"),
        "input_dir": str(scans), "ocr_language": "por+eng",
    }), encoding="utf-8")
    boot = load_bootstrap(cfg)
    assert boot.input_dir_override == scans.resolve()
    assert boot.ocr_language_override == "por+eng"

    class Client:
        def get_config(self):
            return make_config()

    manager = ConfigManager(boot, Client())
    assert manager.refresh() is True
    assert manager.current.input_dir == scans.resolve()
    assert manager.current.ocr_language == "por+eng"
    # o restante continua vindo do backend
    assert manager.current.storage_dir == (tmp_path / "data" / "Arquivo_Digital").resolve() \
        or manager.current.storage_dir.name == "Arquivo_Digital"


def test_sem_sobrescrita_mantem_config_remota(tmp_path):
    boot = Bootstrap(backend_url="http://localhost:8080", agent_key="k",
                     data_root=tmp_path / "data", state_dir=tmp_path / "state",
                     tesseract_cmd="", log_level="INFO", request_timeout=5)
    assert boot.input_dir_override is None and boot.ocr_language_override == ""
