> **Nota (v3.2.0):** este documento é anterior à auditoria técnica. A análise vigente está em `AUDITORIA_TECNICA.pdf` e as
> mudanças da V1 em `../CHANGELOG.md`. Itens aqui sobre o organizador do PC ficaram obsoletos (agora é o DocFlow Desk).

# DocFlow — Análise técnica e roadmap

Este documento tem três partes: **(1)** o que foi encontrado na versão anterior (v2, C#/WPF + Python), **(2)** o que mudou na v3 e o que ainda precisa de atenção, e **(3)** um brainstorm de funcionalidades para as próximas versões, priorizado.

> **Como ler os achados.** Cada achado diz como foi verificado:
> **Reproduzido** = executei o código original e observei o defeito.
> **Lido no código** = identifiquei pela leitura do fonte, sem executar.
> Nada aqui é opinião sobre estilo: são comportamentos que afetam dados, segurança ou operação.

---

## 1. Resumo executivo

A v2 resolvia bem o problema central (receber PDF do scanner, extrair texto, classificar e arquivar), mas tinha **três defeitos que corrompem dados silenciosamente** e uma arquitetura (dois programas escrevendo no mesmo SQLite) que não escala para uso empresarial.

| # | Achado | Gravidade | Verificação | Situação na v3 |
|---|--------|-----------|-------------|----------------|
| F-01 | Documento **perdido** quando dois arquivos geram o mesmo nome | Alta | Reproduzido | Corrigido |
| F-02 | Classificação por substring: "CTE" casa em "CARACTERÍSTICAS" | Alta | Reproduzido | Corrigido |
| F-03 | Registro de hashes perde dados com 2 workers | Alta | Reproduzido | Corrigido |
| F-04 | `ConfigSyncService` sobrescreve o `config.yaml` inteiro | Alta | Lido no código | Eliminado |
| F-05 | Painel mostra "fila" e "alertas" que ninguém alimenta | Média | Lido no código | Corrigido |
| F-06 | Relatório/limpeza diários podem ser pulados | Média | Lido no código | Corrigido |
| F-07 | OCR executado duas vezes por documento | Média | Lido no código | Corrigido |
| F-08 | Parâmetros de leitura do YAML são ignorados | Baixa | Lido no código | Corrigido |
| F-09 | Só detecta arquivo novo por evento; nada na inicialização | Média | Lido no código | Corrigido |
| F-10 | Detecção de duplicata não pega "o mesmo papel escaneado duas vezes" | Média | Raciocínio | **Pendente** (roadmap) |
| F-11 | PDFs escaneados continuam sem camada de texto | Média | Lido no código | **Pendente** (roadmap) |
| F-12 | Heartbeat de reenvio usa `.seconds` (reinicia a cada 24 h) | Baixa | Lido no código | Corrigido |

---

## 2. Arquitetura da v2 (antes)

```
 Scanner ──► pasta Input ──► [Python watcher]
                               │  OCR + classificação
                               ├──► escreve ─► SQLite ◄── lê/escreve ── [C# WPF dashboard]
                               │                                          └─ reescreve config.yaml
                               └──► JSONs locais (hashes, pendentes)
```

Pontos de acoplamento problemáticos: dois processos compartilham um arquivo SQLite; o programa C# **escreve a configuração** que o Python lê; estado importante vive em JSONs soltos; o dashboard só roda em Windows na máquina do motor (sem acesso remoto, sem usuários, sem perfis).

## 3. Achados detalhados

### F-01 — Perda silenciosa de documento por colisão de nome *(Alta · Reproduzido)*
O destino é `AAAA-MM-DD_CATEGORIA_Titulo.pdf` e o arquivo é movido com `shutil.move` sem verificar se o destino existe. Dois documentos da mesma categoria, no mesmo dia, com o mesmo título (comum: "Nota Fiscal ...") geram o mesmo nome.

Reprodução: mover `a.pdf` e depois `b.pdf` para o mesmo caminho deixa **apenas o conteúdo de `b.pdf`**; o documento A desapareceu sem erro nem log. Pior: o hash de A continua registrado como "processado", então uma segunda cópia de A seria tratada como duplicata de um arquivo que não existe mais.

**v3:** `move_unique()` escolhe um nome livre (`_2`, `_3`…) sob lock. Teste: `test_nomes_iguais_ganham_sufixo_em_vez_de_sobrescrever`.

### F-02 — Classificador casa palavras dentro de outras palavras *(Alta · Reproduzido)*
A busca era `palavra in texto`. Resultados observados no código original:

| Texto | Resultado v2 | Correto |
|---|---|---|
| `CARACTERISTICAS TECNICAS DO EQUIPAMENTO` | LOGISTICA (casou `CTE`) | GERAL |
| `LOTEAMENTO RESIDENCIAL - MATRICULA DO IMOVEL` | PRODUCAO (casou `LOTE`) | GERAL |
| `CONTRATO DE TRABALHO - FICHA TECNICA DO CARGO` | PRODUCAO (1ª da lista vence) | RH |

Além disso, a **primeira categoria da lista vence**, mesmo que outra tenha muito mais evidência, e era preciso cadastrar `PRODUCAO` e `PRODUÇÃO` separadamente.

**v3:** casamento por palavra inteira, acentos/caixa normalizados dos dois lados, pontuação (frases longas valem mais; a categoria de maior pontuação vence; empate resolvido por prioridade) e devolve **confiança** e **palavras que casaram**. 26 testes do classificador (a suíte completa do motor tem 50), incluindo estas regressões; fiz um teste de mutação (reintroduzindo o bug) e a suíte falha como deveria.

### F-03 — Corrida no registro de hashes *(Alta · Reproduzido)*
`hashes_processados.json` (e `pendentes.json`) eram lidos, alterados e regravados sem trava, com 2 workers. Em um teste de estresse (2 threads, 150 registros cada) foram **registrados 300 hashes e persistidos 17**. Em produção o ritmo é bem menor, mas o defeito é o mesmo: hashes se perdem e a detecção de duplicatas passa a falhar sem aviso. O mesmo padrão existia na fila de pendentes (documentos não notificados podiam sumir).

**v3:** estado em SQLite (`engine/state.py`) com reserva de hash **atômica** (`INSERT OR IGNORE`). Teste com 30 threads disputando o mesmo hash: exatamente 1 vence. Teste com 50 inserções concorrentes na fila: 50 persistidas.

### F-04 — `ConfigSyncService` apaga a configuração do usuário *(Alta · Lido no código)*
Ao salvar as configurações, o dashboard C# faz `File.WriteAllText` do `config.yaml` **inteiro** a partir de um modelo fixo no código. O modelo contém uma lista reduzida de palavras-chave (ex.: `LOGISTICA` com 3 termos, enquanto o `config.yaml` versionado tinha 9) e valores fixos como `dias_retencao: 30` e `nivel: "INFO"`. Qualquer ajuste manual de palavras-chave era perdido na próxima vez que alguém salvasse algo no painel.

**v3:** a fonte única da verdade é o backend. Categorias e palavras-chave são editadas no painel web, versionadas, e o motor as baixa. O `config.yaml` do motor guarda só o mínimo para conectar.

### F-05 — Funcionalidades "mortas" no dashboard *(Média · Lido no código)*
O dashboard exibia **fila pendente** (`pendentes_fila`) e **alertas não lidos** (tabela `alertas`), mas o motor Python não escreve em nenhum dos dois. Ambos ficavam sempre em zero, passando a falsa impressão de que está tudo bem.

**v3:** a fila real do motor vai no heartbeat; alertas são gerados pelo backend (motor sem sinal, pouco disco, motor reconectado) e exibidos no painel.

### F-06 — Rotinas diárias podem ser puladas *(Média · Lido no código)*
Limpeza e relatório só disparavam se `hour == X and minute == 0`, num laço com `sleep(60)` mais o tempo do trabalho de cada volta. Como o período real fica acima de 60 s, a janela de um minuto pode ser pulada, e não há recuperação se o processo estava parado nesse horário. O controle por "dia do mês" também é zerado a cada reinício.

**v3:** `hora >= X e ainda não rodou hoje`, com a data da última execução persistida. Se a máquina estava desligada às 02:00, roda quando voltar. Na primeira instalação o arquivamento só começa a valer no dia seguinte (para não mover arquivos antigos de surpresa).

### F-07 — OCR duplicado *(Média · Lido no código)*
`extrair_texto()` era chamado para classificar e `extrair_titulo()` chamava a extração **de novo** (inclusive o OCR de todas as páginas, a 300 DPI). Em documentos escaneados o custo era dobrado.

**v3:** uma única passada, limitada às primeiras `maxPages` páginas (não precisa ler 300 páginas para classificar).

### F-08 — Configuração ignorada *(Baixa · Lido no código)*
`tentativas_leitura` e `espera_inicial_segundos` existem no YAML, mas nenhum código os lê. O tempo de espera era fixo.
**v3:** `wait_until_stable` compara tamanho e data de modificação com backoff (2 s, 5 s, 10 s) e considera estável já na primeira comparação igual (antes eram necessários ≥ 7 s por arquivo).

### F-09 — Sem varredura inicial nem `on_moved` *(Média · Lido no código)*
Só `on_created` era tratado. Arquivos que já estavam na pasta quando o motor subiu (queda de energia, reinício) **nunca eram processados**. Scanners que gravam em arquivo temporário e renomeiam no fim também passavam batido. Em compartilhamentos de rede (SMB) os eventos de arquivo são pouco confiáveis.
**v3:** varredura na inicialização + a cada N minutos, e tratamento de `on_moved`.

### F-10 — Duplicata por hash não detecta re-escaneamento *(Média · Raciocínio, pendente)*
O hash (MD5 na v2, SHA-256 na v3) é do **arquivo**. Escanear a mesma folha duas vezes produz arquivos diferentes (ruído do scanner), então o hash não casa. Só pega cópia idêntica do arquivo. O README original sugeria o contrário. Veja "Duplicata por conteúdo" no roadmap.

### F-11 — PDF escaneado sem camada de texto *(Média · Lido no código, pendente)*
O OCR só alimenta a classificação; o PDF arquivado continua sendo apenas imagem, então o usuário não consegue buscar texto dentro dele em um leitor de PDF. Veja "PDF pesquisável" no roadmap. (A v3 já guarda um trecho do texto no banco, o que viabiliza a busca por conteúdo no painel.)

### F-12 — Reenvio com `.seconds` *(Baixa · Lido no código)*
`(agora - ultimo).seconds` ignora dias (volta a zero a cada 24 h). Deveria ser `total_seconds()`. Na v3 o conceito foi substituído por uma outbox.

---

## 4. O que a v3 mudou

- **Backend Java 21 + Spring Boot 3** (JWT, perfis ADMIN/OPERATOR/VIEWER, Flyway, PostgreSQL, Swagger opcional).
- **Frontend React + TypeScript**: dashboard, busca por conteúdo, pré-visualização do PDF, reclassificação, categorias, configurações, usuários, alertas.
- **Motor Python** mantido (OCR/Tesseract não faz sentido em Java), mas agora fala com o backend por API, com **outbox transacional**: se o backend cair, nada se perde e a entrega é retomada na ordem.
- **Fila de revisão**: documentos em `GERAL` ou com confiança < 60% ficam marcados; reclassificar limpa a marca e registra quem fez.
- **Categorias restritas** (LGPD): `RH` vem restrita por padrão; leitores não veem nem baixam.
- **Segurança**: BCrypt, bloqueio por tentativas, chave de agente em tempo constante, proteção contra *path traversal* no download, segredos obrigatórios por variável de ambiente, cabeçalhos/CSP no nginx.

### Decisões e trade-offs conscientes
- **Iniciar/parar o motor pelo painel não existe mais.** O dashboard WPF controlava o processo local; um backend web não pode (e não deve) controlar processos em outra máquina. O motor roda como serviço (Docker, systemd, Windows Service) e o painel envia **comandos** que ele executa no próximo heartbeat (até ~1 min): recarregar configuração, varrer entrada, reprocessar quarentena.
- **O backend precisa enxergar a mesma pasta de dados do motor** (volume Docker ou compartilhamento) para servir os PDFs. Alternativa futura: storage de objetos (S3/MinIO).
- **Número de workers** só muda ao reiniciar o motor.
- **Token no `localStorage`**: simples e funcional; mitigado por CSP, mas cookie `httpOnly` + refresh token é o próximo passo de segurança.

---

## 5. Pendências e dívidas da v3 (honestidade)

| Item | Detalhe |
|---|---|
| **Backend não foi compilado nem testado por quem o escreveu** | O ambiente de desenvolvimento não tinha acesso ao Maven Central. O código passou por revisão estática e há testes prontos (`mvn verify`), mas **a primeira compilação real será a sua**. O CI em `.github/workflows/ci.yml` roda isso a cada push. |
| Front sem teste automatizado | Compila e passa no typecheck; falta Vitest/Testing Library e um E2E (Playwright). |
| Busca textual simples | `LIKE` sem distinção de acento e sem índice. Migrar para `tsvector` + `unaccent` (PostgreSQL) ou OpenSearch. |
| Bloqueio de login em memória | Vale para 1 instância do backend. Para várias, mover para Redis/tabela. |
| Contadores do dashboard | Totais incluem categorias restritas (só o gráfico por categoria as oculta para leitores). |
| Fila morta (*dead letter*) sem tela | Mensagens rejeitadas em definitivo ficam só no SQLite do motor. |
| Dedupe só local ao motor | Com vários motores (filiais), o hash precisa ser consultado no backend. |
| Relógio do documento | `processedAt` vem do relógio do motor. |
| Bundle do front ~714 KB | Carregar rotas e gráficos sob demanda (`React.lazy`). |

---

## 6. Brainstorm de funcionalidades

Legenda: **Impacto** (A/M/B) · **Esforço** (P/M/G). Em negrito, as que eu faria primeiro.

### 6.1 Qualidade da classificação e extração
| Ideia | Por quê | Imp. | Esf. |
|---|---|---|---|
| **Extração de campos** (CNPJ, nº da NF, valor, data, chave de acesso de 44 dígitos) com validação por dígito verificador | Transforma PDF em dado pesquisável ("todas as NFs do fornecedor X em setembro") | A | M |
| **Simulador de regras**: colar um texto e ver categoria/pontuação; e "reprocessar histórico" antes de salvar uma regra | Hoje ajustar palavra-chave é no escuro | A | P |
| **Aprendizado com as correções**: a reclassificação manual já é registrada; treinar um classificador (TF-IDF + regressão logística) e usar como segunda opinião | Fecha o ciclo de melhoria sem editar regra à mão | A | M |
| Pré-processamento de imagem (correção de inclinação, rotação automática por OSD, remoção de ruído) | Melhora o OCR de scans ruins | M | M |
| Classificação assistida por LLM só para casos de baixa confiança (de preferência **modelo local**, por LGPD) | Resolve ambiguidades que regra não resolve | M | M |
| Separação de lote (vários documentos num PDF) por página separadora/código de barras | Comum em scanner de alto volume | M | G |

### 6.2 Duplicatas e PDF
| Ideia | Por quê | Imp. | Esf. |
|---|---|---|---|
| **Duplicata por conteúdo** (SimHash/MinHash do texto extraído) + comparação lado a lado | Resolve F-10 | A | M |
| **PDF pesquisável** (camada de texto via OCRmyPDF, PDF/A) | Resolve F-11; Ctrl+F no PDF e melhor arquivamento | A | M |
| Remover páginas em branco; compressão | Economiza disco | B | P |

### 6.3 Ingestão e integrações
| Ideia | Por quê | Imp. | Esf. |
|---|---|---|---|
| **Upload manual na web** (arrastar e soltar) | Nem todo documento passa pelo scanner | A | M |
| **Webhooks / API de saída** ao concluir (ERP, Protheus/TOTVS, SAP) | Integra com o resto da empresa | A | M |
| Caixa de e-mail (IMAP) como fonte (NF-e, boletos) | Muito documento já chega por e-mail | M | M |
| Casar **XML da NF-e** com o PDF (DANFE) e conferir valores | Auditoria fiscal automática | M | M |
| Storage S3/MinIO/Azure Blob; conectores SharePoint/Drive | Tira a dependência de pasta compartilhada | M | G |

### 6.4 Gestão documental e fluxo
| Ideia | Por quê | Imp. | Esf. |
|---|---|---|---|
| **Ações em lote** (reclassificar/exportar vários) | Produtividade na fila de revisão | A | P |
| **Busca de verdade** (tsvector + unaccent, destaque do trecho encontrado) | Busca é o motivo de existir do sistema | A | M |
| Tags e metadados customizados por categoria (campos obrigatórios) | Cada área tem seus campos | M | M |
| **Workflow de aprovação** (ex.: NF → conferência → aprovada) com prazos e notificação | Sai de "arquivo" e vira processo | M | G |
| Política de retenção **por categoria** + bloqueio legal + descarte com aprovação | Temporalidade documental | M | M |
| Assinatura digital ICP-Brasil / carimbo do tempo; verificação | Valor jurídico | M | G |
| Versionamento e comentários | Colaboração | B | M |

### 6.5 Segurança, LGPD e governança
| Ideia | Por quê | Imp. | Esf. |
|---|---|---|---|
| **Trilha de auditoria** (quem viu, baixou, reclassificou, alterou configuração) | Exigência corporativa e de LGPD | A | M |
| **SSO** (OIDC/SAML — Entra ID, Google, Keycloak) e MFA | Empresas não querem mais um login | A | M |
| Permissão por categoria/grupo (hoje é "restrita sim/não") | RBAC mais fino | M | M |
| Detecção e mascaramento de dados pessoais (CPF/RG) na visualização | Minimização de dados | M | M |
| Antivírus (ClamAV) na entrada; criptografia dos PDFs em repouso | Defesa em profundidade | M | M |
| Cookie `httpOnly` + refresh token; rate limit distribuído | Fecha a pendência do token | M | P |

### 6.6 Operação e escala
| Ideia | Por quê | Imp. | Esf. |
|---|---|---|---|
| **Métricas Prometheus + Grafana** (docs/min, latência de OCR, fila, erros) e logs JSON | Operar sem adivinhar | A | P |
| **Vários motores** (filiais/scanners) com identidade própria e fila (RabbitMQ/Redis Streams) | Escala horizontal | M | G |
| Notificações por e-mail/Teams/Slack/WhatsApp para alertas | O alerta precisa chegar a quem age | M | P |
| Relatórios agendados (PDF/Excel) e exportação CSV | Gestão pede números | M | P |
| Atualizações em tempo real (SSE) no lugar de polling | UX e menos carga | B | P |

### 6.7 Experiência de uso
- Captura por **câmera do celular** (PWA) com recorte automático — "scanner no bolso".
- Modo escuro, atalhos de teclado, i18n (pt/en/es).
- Visualizador com destaque das palavras que casaram com a categoria.

### 6.8 Para se inspirar (projetos semelhantes)
**Paperless-ngx** (pasta de consumo, OCR, correspondentes/tags com classificador treinável, busca em texto completo), **Mayan EDMS** (workflows e ACL), **Docspell**, **Nextcloud**. Para extração de campos em nuvem: serviços de documento inteligente dos grandes provedores (Document AI, Textract, Form Recognizer) — avaliar o impacto de LGPD antes de enviar documentos para fora.

---

## 7. Roadmap sugerido

**v3.1 — Estabilizar e dar visibilidade** *(2–3 semanas)*
Compilar/rodar `mvn verify` e corrigir o que aparecer · CI verde · simulador de regras · ações em lote · métricas Prometheus · trilha de auditoria · notificação de alertas por e-mail/Teams · cookie `httpOnly`.

**v3.2 — Valor sobre o dado** *(1–2 meses)*
Extração de campos (CNPJ/NF/valor) · busca com tsvector · upload manual · webhooks · PDF pesquisável (OCRmyPDF) · duplicata por conteúdo.

**v4 — Empresa de verdade** *(trimestre)*
SSO + MFA · permissões por grupo · workflow de aprovação · múltiplos motores com fila · storage S3 · aprendizado com correções.
