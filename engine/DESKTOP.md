# DocFlow Motor — painel desktop (agente local)

O motor roda **no computador do cliente**, vigiando a pasta onde o scanner
grava os PDFs, faz o OCR local e envia os eventos ao backend (local ou na
nuvem). O painel desktop configura e opera esse agente sem terminal.

## Rodar sem empacotar

```bash
pip install -r requirements.txt   # Tesseract e Poppler instalados no sistema
python desktop.py
```

Na janela: escolha a **pasta vigiada**, informe a **URL do backend**, a
**chave do agente** (a mesma `DOCFLOW_AGENT_KEY` do backend) e o **idioma
do OCR** (`por`, `por+eng`, `eng`…). Depois **Salvar e iniciar motor**.
O log do motor aparece na própria janela; **Parar motor** encerra o agente.

A configuração fica no `config.yaml` ao lado do painel/executável.
Pasta vigiada (`input_dir`) e idioma do OCR (`ocr_language`) são
**sobrescritas locais**: vencem a configuração remota só neste computador.
Categorias, retenção e as demais pastas continuam vindo do painel web —
o backend segue sendo a fonte da verdade do restante.

> Não versione `config.yaml` com a chave real do agente.

## Gerar o executável (PyInstaller)

```bash
pip install -r requirements.txt pyinstaller
python build_desktop.py
```

Saída em `dist/docflow-motor` (Linux) ou `dist/docflow-motor.exe`
(Windows). O mesmo executável roda o motor com `--engine` (é assim que o
painel inicia o processo filho).

## Limites

- **PyInstaller não faz cross-compile**: o `.exe` precisa ser gerado num
  Windows; o binário Linux, num Linux.
- **Tesseract e Poppler não vão dentro do executável.** No Windows,
  instale o Tesseract-OCR (com o idioma português) e o Poppler; se o
  Tesseract não estiver no PATH, aponte `tesseract_cmd` no `config.yaml`.
- Sem assinatura digital, o Windows SmartScreen pode avisar na primeira
  abertura ("Mais informações" → "Executar assim mesmo").
- O painel não instala serviço: fechou a janela parando o motor, o agente
  para. Para rodar sempre, deixe a janela aberta ou use o `watcher.py`
  como serviço/tarefa agendada.
