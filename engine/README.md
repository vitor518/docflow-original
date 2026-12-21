# DocFlow Engine (motor)

Processa os PDFs do scanner: valida, extrai texto (digital ou OCR), classifica, renomeia, arquiva, separa duplicatas e
quarentena, e envia cada evento ao backend (com fila local confiável).

```bash
pip install -r requirements.txt          # Windows/Linux; Tesseract e Poppler no sistema
python watcher.py                        # variáveis: DOCFLOW_BACKEND_URL, DOCFLOW_AGENT_KEY, DOCFLOW_DATA_ROOT...
python desktop.py                        # painel desktop: pasta vigiada, backend, chave, OCR, iniciar/parar (ver DESKTOP.md)
python -m pytest tests -q                # suíte do motor
python simular.py --help                 # simulador de regras (antes/depois de editar palavras-chave)
python reprocessar.py                    # reprocessa a quarentena
```

## Garantias (v3.2)

- **Reserva do hash em dois estados** (`claimed` → `committed`) e **commit atômico** (hash, evento local e mensagem ao
  backend na mesma transação SQLite). Uma queda no meio não gera "duplicata de si mesmo" nem arquivo sem registro: na
  partida o motor recupera reservas antigas (`Pipeline.recover_stale_claims`).
- **Duplicata herda a categoria do original** (se o original é restrito, a cópia também é).
- **Fila de envio**: mensagem com erro vai para espera crescente e não trava as demais; após 12 tentativas vai para
  `dead` (métrica `docflow_outbox_dead` e campo `deadLetters` no heartbeat). 401/403 acionam alarme sem descartar nada.
- **OCR com limites**: tempo máximo por etapa e limite de pixels por página.
- **Rotinas diárias em thread própria**: arquivamento longo não atrasa heartbeat nem entrega.
- Confiança do classificador = fatia da melhor categoria × força da evidência (1 palavra solta vai para revisão).

## Estado local

`engine_state.db` (SQLite) guarda hashes, impressões digitais, fila e eventos. Faça backup junto com os PDFs
(`ops/backup.sh`). Estado antigo é migrado automaticamente.

## Observação

O organizador de arquivos do computador do usuário não faz parte do motor. Veja o projeto **DocFlow Desk**.
