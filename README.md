<p align="center">
  <img src="assets/logo_name.png" alt="DocFlow" width="260">
</p>

<h1 align="center">DocFlow</h1>
<p align="center"><strong>Digitalização inteligente de documentos: do scanner ao arquivo organizado, pesquisável e auditável.</strong></p>

---

O DocFlow monitora uma pasta onde o scanner grava PDFs, **lê o conteúdo** (texto digital ou OCR), **classifica** cada documento por categoria, dá um nome padronizado, arquiva em pastas por categoria/ano/mês, separa **duplicatas** e **arquivos inválidos**, e disponibiliza tudo em um **painel web** com busca por conteúdo, pré-visualização do PDF, revisão de classificações, usuários e perfis de acesso.

## Como funciona

```mermaid
flowchart LR
    S[Scanner] -->|PDF| IN[(Pasta de entrada)]
    IN --> E["Motor (Python)<br/>OCR · classificação · arquivamento"]
    E -->|arquivos| ST[(Armazenamento)]
    E -->|API + chave do agente| B["Backend (Java / Spring Boot)<br/>API REST · JWT · regras"]
    B --- DB[(PostgreSQL)]
    B -->|lê PDFs| ST
    U[Usuários] -->|navegador| F["Frontend (React)"]
    F -->|/api| B
    B -. configuração, categorias e comandos .-> E
```

| Componente | Pasta | Tecnologia | Responsabilidade |
|---|---|---|---|
| **Motor** | [`engine/`](engine) | Python 3.12, Tesseract, watchdog | Observa a pasta, extrai texto, classifica, move arquivos, envia eventos ao backend |
| **Backend** | [`backend/`](backend) | Java 21, Spring Boot 3, JPA, Flyway, PostgreSQL | API, autenticação, perfis, configuração, alertas, download de PDFs |
| **Frontend** | [`frontend/`](frontend) | React 18, TypeScript, Vite, Recharts | Painel web |

> O OCR continua em Python de propósito: é onde está o melhor ecossistema (Tesseract, pdfplumber, Poppler). O backend Java cuida do que é "de empresa": usuários, segurança, regras e dados.

## Funcionalidades

**Processamento**
- Detecta PDF novo (por evento **e** por varredura periódica, que cobre pastas de rede) e espera o scanner terminar de gravar
- Valida o PDF (cabeçalho, tamanho e fim de arquivo — pega arquivos truncados)
- Texto digital primeiro, OCR (Tesseract) só quando necessário
- Classificação por palavras-chave com **pontuação e confiança** (palavra inteira, sem distinção de acento/maiúscula)
- Nome padronizado `AAAA-MM-DD_CATEGORIA_Titulo.pdf`, sem nunca sobrescrever outro arquivo
- Duplicatas (SHA-256) e quarentena para arquivos inválidos
- Arquivamento automático por idade e relatório diário
- **Entrega confiável**: se o backend cair, nada se perde; o envio é retomado na ordem

**Painel web**
- Dashboard em tempo quase real: indicadores, atividade de 14 dias, documentos por categoria, estado do motor, alertas
- Busca por nome **ou conteúdo**, filtros (categoria, status, período, "só para revisar"), pré-visualização e download do PDF
- **Fila de revisão**: documentos sem categoria ou com baixa confiança; reclassificação registra quem fez
- Categorias e palavras-chave editáveis (o motor recarrega sozinho)
- Configurações de pastas, OCR, retenção e alertas
- Usuários com perfis **Administrador**, **Operador** e **Leitor**
- Categorias **restritas** (ex.: RH — LGPD): leitores não veem nem baixam

## Início rápido (Docker)

Pré-requisito: Docker com Compose.

```bash
cp .env.example .env
# edite o .env: defina DB_PASSWORD, DOCFLOW_JWT_SECRET e DOCFLOW_AGENT_KEY
#   openssl rand -base64 48    -> DOCFLOW_JWT_SECRET
#   openssl rand -hex 32       -> DOCFLOW_AGENT_KEY

docker compose up -d --build
```

Abra **http://localhost:8080**. O usuário é `admin`; se você não definiu `DOCFLOW_ADMIN_PASSWORD`, a senha aleatória aparece **uma única vez** no log:

```bash
docker compose logs backend | grep -A4 "Usuário administrador"
```

Para testar, copie um PDF para a pasta de entrada do volume (`/data/Input_Scanner` dentro do container do motor):

```bash
docker compose cp meu-documento.pdf engine:/data/Input_Scanner/
docker compose logs -f engine
```

> Para o scanner gravar direto no servidor, aponte `DOCFLOW_DATA_DIR` para uma pasta do host (veja `.env.example`) ou configure a pasta de entrada como caminho absoluto em **Configurações**.

## Desenvolvimento local (sem Docker)

Requisitos: Java 21, Maven 3.9+, Node 22, Python 3.12, Tesseract (idioma `por`) e Poppler.

Use **uma pasta de dados compartilhada** entre backend e motor:

```bash
export DOCFLOW_DATA=$HOME/docflow-data        # PowerShell: $env:DOCFLOW_DATA="$HOME\docflow-data"
mkdir -p "$DOCFLOW_DATA"
```

**1. Backend** (perfil `dev`: banco H2 em arquivo, segredos de desenvolvimento, Swagger em `/swagger-ui.html`)
```bash
cd backend
DOCFLOW_STORAGE_ROOT=$DOCFLOW_DATA mvn spring-boot:run -Dspring-boot.run.profiles=dev
# login: admin / admin123  (somente no perfil dev)
```

**2. Frontend** (proxy de `/api` para `localhost:8080`)
```bash
cd frontend
npm install
npm run dev          # http://localhost:5173
```

**3. Motor**
```bash
cd engine
sudo apt install -y tesseract-ocr tesseract-ocr-por poppler-utils && \
python3 -m venv .venv && \
source .venv/bin/activate && \
pip install -r requirements.txt && \
mkdir -p ~/docflow-data && \
DOCFLOW_BACKEND_URL=http://localhost:8080 \
DOCFLOW_AGENT_KEY=dev-agent-key \
DOCFLOW_DATA_ROOT=$HOME/docflow-data \
python watcher.py
```

### Motor no Windows (sem Docker)
Instale o [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki) (com o idioma Português) e o [Poppler](https://github.com/oschwartz10612/poppler-windows/releases) (adicione ao `PATH`). Se o Tesseract não estiver no `PATH`, defina `DOCFLOW_TESSERACT_CMD="C:/Program Files/Tesseract-OCR/tesseract.exe"`. Para rodar como serviço, use o Agendador de Tarefas ou o [NSSM](https://nssm.cc/) apontando para `python watcher.py`.

## Configuração

| Variável | Onde | Descrição |
|---|---|---|
| `DOCFLOW_JWT_SECRET` | backend | **Obrigatória.** Segredo dos tokens (≥ 32 caracteres). O backend não sobe sem ele. |
| `DOCFLOW_AGENT_KEY` | backend e motor | **Obrigatória.** Chave que autentica o motor. Precisa ser igual nos dois. |
| `DOCFLOW_ADMIN_USER` / `DOCFLOW_ADMIN_PASSWORD` | backend | Administrador inicial (senha vazia = gerada e escrita no log). |
| `DOCFLOW_STORAGE_ROOT` | backend | Raiz de dados que o backend lê para servir PDFs. **Deve ser a mesma que o motor usa.** |
| `DB_URL`, `DB_USER`, `DB_PASSWORD` | backend | Conexão PostgreSQL. |
| `DOCFLOW_CORS_ORIGINS` | backend | Origens permitidas (só necessário sem o proxy do nginx). |
| `DOCFLOW_TIMEZONE` | backend | Fuso para "hoje" e gráficos (padrão `America/Sao_Paulo`). |
| `DOCFLOW_SWAGGER` | backend | `true` habilita Swagger UI (desligado por padrão). |
| `DOCFLOW_BACKEND_URL` | motor | URL do backend. |
| `DOCFLOW_DATA_ROOT`, `DOCFLOW_STATE_DIR` | motor | Raiz de dados e estado local (SQLite, cache, logs). |
| `DOCFLOW_TESSERACT_CMD` | motor | Caminho do Tesseract, se fora do `PATH`. |

Pastas, OCR, retenção, categorias e palavras-chave **não** estão em variáveis: são editados no painel (**Configurações** e **Categorias**) e o motor os baixa sozinho.

## Perfis de acesso

| Ação | Leitor | Operador | Administrador |
|---|:-:|:-:|:-:|
| Ver dashboard e documentos | ✅ (sem categorias restritas) | ✅ | ✅ |
| Baixar PDFs | ✅ (sem restritas) | ✅ | ✅ |
| Reclassificar documentos | — | ✅ | ✅ |
| Editar categorias, configurações, usuários | — | — | ✅ |
| Enviar comandos ao motor | — | — | ✅ |

## API

Documentação interativa em `/swagger-ui.html` quando `DOCFLOW_SWAGGER=true`. Resumo:

| Grupo | Rotas | Autenticação |
|---|---|---|
| Sessão | `POST /api/auth/login` · `GET /api/auth/me` · `PUT /api/auth/password` | — / Bearer |
| Documentos | `GET /api/documents` (filtros) · `GET /api/documents/{id}` · `GET …/{id}/file` · `PATCH …/{id}/category` | Bearer |
| Categorias | `GET/POST /api/categories` · `PUT/DELETE /api/categories/{id}` | Bearer (escrita: ADMIN) |
| Painel | `GET /api/dashboard/summary` · `/timeline` · `/by-category` · `GET /api/alerts` · `POST /api/alerts/read-all` | Bearer |
| Motor (visão) | `GET /api/engine/status` · `POST /api/engine/commands` | Bearer (comandos: ADMIN) |
| Admin | `GET/PUT /api/settings` · `/api/users…` | ADMIN |
| Agente (motor) | `GET /api/agent/config` · `POST /api/agent/heartbeat` · `/documents` · `/archive` | `X-Agent-Key` |

## Testes

```bash
cd engine   && pip install -r requirements-dev.txt && python -m pytest tests     # 50 testes (inclui OCR real)
cd frontend && npm ci && npm run build                                           # typecheck + build
cd backend  && mvn verify                                                        # unitários + integração (H2)
```

O workflow [`ci.yml`](.github/workflows/ci.yml) roda os três a cada push.

## Estrutura

```
DocFlow/
├── backend/    API Java (Spring Boot)
├── frontend/   Painel React + TypeScript
├── engine/     Motor Python (OCR, classificação, arquivamento)
├── docs/       Análise técnica e roadmap
├── assets/     Logos
├── docker-compose.yml
└── .env.example
```

## Segurança — o que está e o que não está

Incluído: senhas com BCrypt, bloqueio após 5 falhas de login, perfis por papel (verificados a cada requisição, então desativar um usuário vale na hora), chave do agente comparada em tempo constante, proteção contra *path traversal* no download, segredos obrigatórios, backend e motor rodando sem root no contêiner, CSP e cabeçalhos no nginx.

Fora do escopo desta versão (veja o [roadmap](docs/ANALISE_E_ROADMAP.md)): HTTPS (coloque o painel atrás de um proxy reverso com TLS), SSO/MFA, trilha de auditoria, criptografia dos PDFs em repouso. O token de sessão fica no `localStorage`.

## Documentação adicional

- [`docs/ANALISE_E_ROADMAP.md`](docs/ANALISE_E_ROADMAP.md) — análise técnica da versão anterior, decisões, pendências e brainstorm de funcionalidades
- [`engine/README.md`](engine/README.md) — detalhes do motor

## Licença

Defina a licença do projeto antes de publicar (por exemplo, MIT ou Apache-2.0) e adicione o arquivo `LICENSE`.

## Estado e backlog

O DocFlow v3.3.0 é um piloto em evolução, ainda não implantado. Motor,
frontend, migrações, cabeçalhos de segurança e a suíte do backend Java já
foram verificados; falta o e2e com backend real.

Prioridades: repetir o e2e com backend real,
executar backup e restauração, tornar a sessão revogável, implementar busca
indexada e medir carga antes de ampliar o uso.

O backlog detalhado, com os IDs da auditoria técnica, fica em
`docs/AUDITORIA_E_BACKLOG.md`.
