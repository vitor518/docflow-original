---
title: "DocFlow — Auditoria técnica, revisão 2 (estado após as correções)"
lang: pt-BR
---

<div class="capa">

# DocFlow

## Auditoria técnica — revisão 2

**Estado auditado:** DocFlow v3.3.0 (V1 de correção concluída no código + primeira entrega da V2) e DocFlow Desk v1.0.0<br>
**Data:** 10/12/2026<br>
**Base:** relatório original de 01/12/2026 (preservado integralmente no Anexo A) e o trabalho de correção e verificação realizado depois dele.<br>
**Como ler:** a Parte I é o estado **atual**. O Anexo A é o diagnóstico original, mantido como registro histórico; onde ele diverge da Parte I, vale a Parte I.

</div>

<div class="quebra"></div>

# PARTE I — SITUAÇÃO ATUAL

# R1. Resumo executivo

**Veredito curto.** O DocFlow saiu de "piloto com falhas de acesso e integridade" para **"piloto sólido, ainda não verificado de ponta a ponta"**. As falhas mais graves da auditoria original foram corrigidas, e as que dependem apenas do motor, do nginx e do painel foram **verificadas executando o código**. O que impede declarar a V1 concluída é uma única lacuna grande: **o backend Java nunca foi compilado nem testado com o Maven**, e várias correções críticas (inclusive a do P0) vivem nele. Enquanto o `mvn verify` não rodar verde, essas correções são "escritas e revisadas", não "comprovadas".

**Números.** Dos 36 achados da auditoria original:

| Situação | Quantidade |
|---|---:|
| Corrigido e verificado (executado) | 9 |
| Corrigido no código, verificação pendente (quase sempre: depende de executar o backend) | 8 |
| Parcial | 10 |
| Aberto | 9 |
| **Total** | **36** |

**O que agora está comprovado por execução:**

- O defeito de integridade do motor (queda no meio do arquivamento) foi reproduzido, corrigido e coberto por testes. **102 testes do motor passam** (1 ignorado).
- Os cabeçalhos de segurança do nginx: com o nginx real, a configuração antiga não enviava nenhum cabeçalho em `/` e `/assets/`; a nova envia todos, e o painel funciona sob a nova CSP.
- O painel, em um Chromium real e atrás de um nginx real, passou em **19 verificações** (login, menu por perfil, tela de Auditoria com filtro e paginação, documentos, PDF em iframe, campos extraídos, redirecionamento de rotas protegidas), sem erro de console. O backend usado nesse teste foi **simulado**.
- As migrações V1, V2 e V3 aplicam sem erro em um PostgreSQL 16 limpo.
- A classe `LoginAttemptService` (bloqueio de login) foi compilada e executada de verdade: 7 cenários passaram.
- `pip-audit` sem vulnerabilidades no motor; `npm audit --omit=dev` sem vulnerabilidades no painel.

**O que continua não comprovado:** o comportamento do backend com Spring/JPA (inclusive a regra que protege os documentos de RH), o código específico do Windows do DocFlow Desk, o backup e a restauração, e **toda a capacidade para muitos usuários**.

**Nota geral: 5,0 → 5,9 / 10.** Prontidão para 3.000 funcionários: **ainda não pronta**. Prontidão para um piloto controlado em um setor: **sim, assim que o `mvn verify` passar**.

**Próximo passo único mais valioso:** rodar `cd backend && mvn verify`, anotar o resultado e corrigir o que aparecer. Tudo o mais depende disso.

# R2. O que foi feito desde a auditoria original

| Entrega | Conteúdo |
|---|---|
| **DocFlow v3.2.0 (V1 de correção)** | Dos 14 achados P0/P1: 11 corrigidos (F-001 a F-008, F-010, F-013, F-014), 2 parciais (F-011, F-012) e 1 aberto (F-009). Também: organizador removido do motor, auditoria, migrações, nginx, backup/runbook, changelog |
| **DocFlow v3.3.0 (V2, primeira entrega)** | Extração de campos (CNPJ com dígitos verificadores, número da nota, valor total, datas); minimização de dados em categorias restritas; migração V3 |
| **DocFlow Desk v1.0.0** | Organizador de pastas para Windows e Linux, aplicativo à parte (detecção do sistema, simulação por padrão, diário e desfazer, política da empresa) |

**Mudanças de comportamento que o negócio precisa conhecer:**

1. **Leitor vê menos.** Só vê documentos processados/arquivados, de categoria não restrita **e já confirmados**. Documentos em revisão, duplicatas, quarentena e falhas ficam só para Operador e Administrador. Se a fila de revisão for grande, o Leitor passará a ver pouco até os Operadores confirmarem.
2. **Busca por conteúdo não alcança categorias restritas.** O texto delas não é mais enviado ao banco do painel (só nome e metadados).
3. **Operador não tira documento de categoria restrita**; só o Administrador. Categoria restrita com documentos não pode ser excluída.
4. **Login:** o bloqueio por tentativas agora é por usuário+IP, por IP e um freio por usuário; quem digita a senha errada de fora não tranca mais a conta do dono.

# R3. Como esta revisão foi verificada

| Verificação | Ferramenta / ambiente | Resultado |
|---|---|---|
| Suíte do motor | pytest, Python 3.12 | 102 aprovados, 1 ignorado |
| Suíte do DocFlow Desk | pytest, Linux | 85 aprovados |
| Painel no navegador | Chromium 158 headless + nginx 1.24 real + backend **simulado** | 19 de 19 |
| Cabeçalhos HTTP | nginx 1.24 real, configuração antiga e nova | antiga: nenhum cabeçalho em `/` e `/assets/`; nova: todos |
| Migrações | PostgreSQL 16, banco limpo, V1+V2+V3 | aplicadas sem erro |
| Classe de bloqueio de login | JDK 21, compilada e executada com anotações mínimas | 7 de 7 |
| Sintaxe do backend | compilador do JDK, sem as bibliotecas | nenhum erro além de dependências ausentes |
| Dependências | `pip-audit`, `npm audit` | motor limpo; painel limpo em produção |
| Medições no banco | PostgreSQL 16, 300 mil documentos sintéticos, 1 vCPU | ver R6 |

**O que não pôde ser executado** (e por quê):

| Item | Motivo | O que fazer |
|---|---|---|
| Testes do backend (36 escritos) | o Maven Central não é acessível neste ambiente (DNS não resolve) | `cd backend && mvn verify` |
| Código do Windows do Desk | o Wine trava neste ambiente (erro de memória) | subir o Desk num repositório; o CI roda `windows-latest` |
| Backup e restauração | sem Docker neste ambiente | executar `ops/backup.sh` e o roteiro de `ops/RESTAURACAO.md` em homologação |
| Painel com o backend real | depende do backend rodando | subir o `docker compose` e repetir `frontend/e2e/e2e.mjs` |
| Carga de usuários | sem ambiente representativo | plano da seção 10.5 do Anexo A |

# R4. Estado de cada achado

Legenda: **Corrigido e verificado** = o comportamento foi executado e passou. **Corrigido; verificação pendente** = código escrito e revisado, mas depende de executar o backend (ou outra peça indisponível). **Parcial** = parte tratada. **Aberto** = não tratado.

| ID | Achado | Prio. | Situação | Evidência / observação |
|---|--------|:-:|-------|----------------------|
| F-001 | Duplicata/quarentena/falha contornavam a categoria restrita | P0 | **Corrigido; verificação pendente** | Motor: duplicata herda a categoria do original (teste executado). Backend: regra única `DocumentVisibility` (Leitor só vê PROCESSED/ARCHIVED, não restrita e já confirmada). 5 testes de integração escritos, **não executados**. |
| F-002 | Queda entre reservar o hash e mover gerava "duplicata de si mesmo" | P1 | **Corrigido e verificado** | Reserva em dois estados + commit atômico + recuperação na partida. Defeito reproduzido antes; testes de regressão executados (queda simulada em cada etapa). |
| F-003 | Falha após mover deixava arquivo arquivado sem registro | P1 | **Corrigido e verificado** | Registro atômico; se falhar, o arquivo volta à entrada e o hash é liberado. Teste de falha injetada executado. |
| F-004 | Sair/excluir categoria restrita expunha documentos | P1 | **Corrigido; verificação pendente** | Sair de restrita exige ADMIN; categoria restrita com documentos não pode ser excluída; tudo auditado. Testes escritos, não executados. |
| F-005 | Bloqueio de login: negação de serviço e reset por inundação | P1 | **Corrigido; lógica verificada** | Contadores por (usuário+IP), por IP e por usuário; memória limitada sem apagar tudo. **Classe real executada: 7 cenários passaram** (incluindo janela de tempo e inundação de 60 mil chaves). Integração (IP real via nginx) pendente. |
| F-006 | Cabeçalhos de segurança do nginx não valiam em `/` e `/assets/` | P1 | **Corrigido e verificado** | Verificado com nginx real: configuração antiga sem nenhum cabeçalho nessas rotas; nova com todos. Painel testado no Chromium sob a CSP nova sem erros. |
| F-007 | Pillow 11.3.0 com 76 vulnerabilidades | P1 | **Corrigido e verificado** | Pillow 13.0.0; `pip-audit`: nenhuma vulnerabilidade conhecida; suíte do motor passa. |
| F-008 | Sem trilha de auditoria | P1 | **Implementado; verificação pendente** | Tabela `audit_event` (migração aplicada em PostgreSQL 16), serviço, endpoint e tela (verificada no navegador com backend simulado). Código Java não executado. A imutabilidade no banco depende de `REVOKE` manual (documentado). |
| F-009 | JWT de 8 h em `localStorage`, sem revogação | P1 | **Aberto** | Não tratado. A CSP efetiva reduz o risco de roubo por XSS, mas não o elimina. |
| F-010 | Fila de envio: mensagem ruim travava tudo; rejeitadas invisíveis | P1 | **Corrigido e verificado** | Backoff, limite de 12 tentativas, `dead` visível (métrica, heartbeat, alerta), 401/403 sem descarte. Testes executados. Lado do backend (alerta) pendente. |
| F-011 | Dashboard recalculava tudo por requisição | P1 | **Parcial** | Cache curto (10–60 s) e pool configurável (código não executado). A consulta de timeline **ainda lê as linhas do período** (uma vez por minuto). Medido: 0,34 s no banco para 300 mil linhas. |
| F-012 | Backend nunca executado por quem o escreveu | P1 | **Parcial** | Continua sem execução do Maven. 36 testes de backend existem (19 originais + 17 novos); nenhum rodou. A sintaxe de todos os arquivos passa. `Dockerfile` ainda usa `-DskipTests`. |
| F-013 | Rotinas diárias travavam o heartbeat | P1 | **Corrigido (sem teste dedicado)** | Rotinas em thread própria. A suíte inteira passa; não há teste específico de arquivamento longo. |
| F-014 | Confiança do classificador sem significado | P1 | **Corrigido e verificado** | Confiança = fatia × força da evidência; uma palavra solta agora vai para revisão. Testes executados. |
| F-015 | OCR sem tempo limite | P2 | **Parcial** | Tempo limite e limite de pixels implementados e testados com simulação; PDF malicioso real não foi testado. |
| F-016 | Pastas e categorias sem validação | P2 | **Corrigido; verificação parcial** | Regex do `..` executada em Java (13 casos); motor sanitiza nome de categoria (testado). Validação no backend pendente de execução. |
| F-017 | Texto integral de categorias restritas no banco | P2 | **Corrigido e verificado** | Categoria restrita não envia texto nem campos extraídos (testado). Efeito: a busca por conteúdo não encontra RH. |
| F-018 | Busca `LIKE` sem índice | P2 | **Aberto** | **Medido:** 2,3 s com 300 mil documentos. Índice de texto (`tsvector` + GIN) validado no PostgreSQL: 0,035 s. Não implementado no backend. |
| F-019 | Administração de usuários inviável em escala (SSO, MFA, paginação) | P2 | **Aberto** | Não tratado. |
| F-020 | Estado local ao processo (2+ instâncias) | P2 | **Aberto** | Não tratado. |
| F-021 | Corrida em versão de configuração e comandos | P2 | **Aberto** | Não tratado. |
| F-022 | Leitor recebia palavras-chave e categorias restritas | P2 | **Corrigido; verificação pendente** | Resposta reduzida para Leitor; verificada no painel (backend simulado). Backend não executado. |
| F-023 | Tabelas sem expurgo | P2 | **Aberto** | Não tratado. Surge uma tabela nova que cresce: `audit_event` (ver N-03). |
| F-024 | Observabilidade insuficiente | P2 | **Parcial** | Motor: métrica e heartbeat de mensagens mortas. Backend continua sem métricas. |
| F-025 | Sem backup nem runbooks | P2 | **Parcial** | `ops/backup.sh` e `ops/RESTAURACAO.md` escritos; **nunca executados** (sem Docker aqui). |
| F-026 | Dependências desatualizadas | P2 | **Parcial** | Pillow e frontend de produção limpos (`npm audit --omit=dev`: 0). Restam avisos em ferramentas de desenvolvimento (vite/esbuild); Spring Boot não atualizado; sem *lockfile* Python. |
| F-027 | Credenciais de desenvolvimento e senha de banco padrão | P2 | **Corrigido; verificação pendente** | Sem senha padrão; `StartupSafetyCheck` bloqueia perfil `dev` fora do H2. Backend não executado. |
| F-028 | SimHash linear | P2 | **Aberto** | Medido: 0,14 s por documento com 200 mil impressões. Não tratado. |
| F-029 | Teto de vazão por espera de estabilidade | P2 | **Parcial** | Arquivo parado há 10 s ou mais não faz o worker dormir (testado). Fila com reenfileiramento a cada varredura não tratada. |
| F-030 | Compose sem limites, TLS, healthcheck do frontend | P2 | **Parcial** | Limites de recursos e healthcheck adicionados (não executados com Docker). TLS e nginx sem root não tratados. |
| F-031 | ZIP com venv, node_modules, bancos de estado | P3 | **Corrigido** | Pacotes novos gerados sem esses artefatos. |
| F-032 | Documentação divergente | P3 | **Parcial** | Versões unificadas (3.3.0), README do motor reescrito, changelog. Ainda sem `LICENSE`. |
| F-033 | Organizador pessoal dentro do motor | P3 | **Corrigido e verificado** | Removido do motor; virou o DocFlow Desk (85 testes no Linux). |
| F-034 | Frontend sem testes, bundle grande | P3 | **Parcial** | Teste de ponta a ponta em navegador real (19 verificações) adicionado em `frontend/e2e/`. Sem testes unitários; bundle 735 KB; acessibilidade não auditada. |
| F-035 | "Retenção" só arquiva | P3 | **Aberto** | Não tratado. |
| F-036 | Arquivamento sem documento é ignorado em silêncio | P2 | **Aberto** | O cliente do motor passou a repetir 404 de arquivamento, mas o backend ainda responde 200 e ignora; a correção não surte efeito. |

# R5. Novos achados e riscos residuais

Itens descobertos durante o trabalho de correção ou criados por ele. Nenhum é crítico; todos precisam de decisão ou verificação.

| ID | Tipo | Descrição | Ação |
|---|---|---|---|
| N-01 | Defeito encontrado e corrigido | Um teste do backend chamava um construtor não público; o `mvn verify` teria falhado ao compilar. Descoberto ao executar a classe de verdade. | Corrigido (construtor público) |
| N-02 | Defeito encontrado e corrigido | O DocFlow Desk guardava a lista de arquivos abertos entre varreduras; em modo contínuo ele ignoraria arquivos que já tinham sido fechados (ou moveria arquivos que foram abertos depois). Pego pelos testes. | Corrigido (a lista é relida a cada plano) |
| N-03 | Risco novo | A auditoria registra visualização e download. Cada leitura de documento agora grava uma linha em `audit_event` e usa transação de escrita. A tabela cresce com o uso e a escrita entra no caminho de leitura. | Medir em carga; definir retenção/particionamento de `audit_event` |
| N-04 | Risco de adoção | O Leitor deixa de ver documentos em revisão. Quem hoje usa o painel como Leitor pode achar que "sumiram documentos". | Comunicar; avaliar mensagem na tela ("N documentos aguardam confirmação") |
| N-05 | Decisão de negócio | Busca por conteúdo não alcança categorias restritas (minimização). | Confirmar com RH/jurídico; alternativa: guardar texto criptografado |
| N-06 | Risco residual | Se o motor não conseguir gravar o resultado de forma persistente (ex.: disco do estado cheio), o arquivo volta à entrada e é tentado de novo a cada varredura, sem alerta específico. | Alerta de erro repetido no motor |
| N-07 | Dependência de topologia | O IP do cliente (bloqueio de login e auditoria) vem de `X-Forwarded-For`, aceito só de proxies internos. É seguro enquanto o backend não for exposto diretamente (o Compose não expõe). | Manter a porta do backend fechada |
| N-08 | Versões principais trocadas | Pillow 11→13 e react-router 6→7 foram validados por build e testes, não por uso real com o backend. | Repetir o e2e com o backend real |
| N-09 | Limite da CSP | A CSP ainda precisa de `style-src 'unsafe-inline'` (estilos inline do React e dos gráficos). Não é a política mais estrita possível. | Avaliar *nonces* na V2 |
| N-10 | Dados antigos | Duplicatas registradas antes da v3.2 ficam com a categoria `GERAL` no banco (a categoria original delas é desconhecida). Ficam ocultas ao Leitor pelo status, mas não foram migradas. | Script de migração opcional |
| N-11 | Imutabilidade da auditoria | A aplicação só insere em `audit_event`, mas, se o usuário do banco for dono da tabela, ele ainda pode apagar linhas. A trava real é o `REVOKE` descrito em `ops/RESTAURACAO.md`, que é um passo manual. | Usar usuário de aplicação separado do dono das tabelas |

# R6. Medições realizadas

Todas em PostgreSQL 16, com **300.000 documentos sintéticos** (≈ 1,5 KB de texto cada; tabela de 720 MB), em um ambiente de **1 vCPU**. São ordens de grandeza, não metas de produção.

| Medição | Resultado | Leitura |
|---|---:|---|
| Busca por conteúdo, `LIKE '%q%'` (como o backend faz hoje) | **2,3 s** (leitura repetida: 2,27 s) | Varredura sequencial. Cresce linearmente: ≈ 7–8 s com 1 milhão, acima da meta de 1,5 s |
| Busca com `tsvector` + índice GIN | **0,035 s** | ≈ 65 vezes mais rápida. Custo: 63 s para criar a coluna e o índice; índice de 27 MB |
| Dashboard antigo: todas as linhas de 14 dias | 0,34 s no banco, **300.000 linhas** transferidas | O custo real está em materializar essas linhas na aplicação a cada consulta |
| Dashboard com `GROUP BY` | 0,41 s no banco, ~28 linhas | No banco não é mais rápido; ganha-se em tráfego e memória. **O ganho principal vem do cache**, já implementado |
| Contagem por status (indicadores) | 0,23 s | Cinco contagens por consulta: justifica o cache de 10 s |
| Motor, PDF digital, 2 workers | 0,96 doc/s | Limitado pela espera de estabilidade do arquivo (antes da correção F-029) |
| Motor, PDF escaneado (OCR, 300 DPI, 1 página), 2 workers | 0,26 doc/s | CPU compartilhada |
| `nearest_fingerprint` com 200 mil impressões | 0,14 s por documento | Linear |

**Observação metodológica.** A diferença de semântica da busca importa: `tsvector` busca palavras inteiras, o `LIKE` busca trechos. A V2 deve decidir se aceita essa diferença (a maioria dos usuários procura palavras ou números) e manter um fallback por nome de arquivo.

# R7. Capacidade para uma empresa de 3.000 funcionários

> **Declaração obrigatória, inalterada:** a capacidade para 3.000 funcionários, ou para qualquer número de usuários simultâneos, **continua NÃO COMPROVADA**. Nenhum teste de carga foi executado e o backend não foi executado sob carga.

O que mudou desde o relatório original:

- **Reduzido (por implementação, não comprovado por teste):** a carga do painel sobre o banco. Os indicadores (resumo, linha do tempo, por categoria) passam a ser calculados uma vez por intervalo e compartilhados entre os usuários, em vez de uma vez por usuário. O pool de conexões deixou de ser o padrão de 10 e é configurável (padrão 20).
- **Medido pela primeira vez:** busca por conteúdo e consultas do dashboard em 300 mil documentos (R6). A busca atual não atende a meta de 1,5 s acima de algumas centenas de milhares de documentos.
- **Aumentado:** o caminho de leitura passa a gravar auditoria (N-03).
- **Inalterado:** motor único, estado local do motor, sem múltiplas instâncias do backend, sem testes de carga.

| Cenário | Situação |
|---|---|
| 3.000 cadastrados | Cabe. Falta administração em escala (SSO, importação, paginação de usuários) |
| 100 simultâneos | Provavelmente atendido após a correção do cache, **mas não medido** |
| 300 a 500 simultâneos | Incerto: depende de pool, índices e do custo da auditoria nas leituras. Medir |
| 1.000 a 3.000 simultâneos | Improvável sem cache compartilhado, SSE e múltiplas instâncias (V2/V4) |
| Volume de documentos | 1 milhão de documentos exige a busca indexada (R6) antes de qualquer outra otimização |

O plano de testes de carga do Anexo A (seção 10.5) continua válido e é o passo que falta para trocar "não comprovada" por números.

# R8. Segurança — situação atual por categoria

| Categoria | Antes | Agora |
|---|---|---|
| Broken Access Control | P0: restrição contornável por status; exclusão de categoria; sem trava para Operador | Corrigido no código (regra única de visibilidade, ADMIN para sair de restrita, bloqueio de exclusão). **Verificação pendente (backend)** |
| Autenticação | Bloqueio de login falho | Corrigido; lógica executada (7 cenários) |
| Sessão | JWT 8 h em `localStorage`, sem revogação | **Aberto** (F-009) |
| Cabeçalhos / CSP | Não valiam onde a SPA é servida | **Verificado** com nginx real e navegador |
| Auditoria | Inexistente | Implementada; imutabilidade no banco depende de passo manual |
| Dependências | Pillow com 76 CVEs; painel com 5 avisos | Motor limpo; painel limpo em produção; restam avisos de ferramentas de desenvolvimento |
| Exposição de dados | Texto de RH no banco; categorias e palavras-chave visíveis ao Leitor | Corrigido (motor testado; resposta reduzida ao Leitor verificada no painel) |
| Segredos/configuração | Senha de banco padrão; perfil `dev` | Corrigido no código; verificação pendente |
| Rate limiting geral | Só login | Inalterado: sem limitação nos demais endpoints |
| MFA / SSO | Ausentes | Ausentes (V2) |

# R9. Governança e proteção de dados (LGPD)

| Requisito | Antes | Agora |
|---|---|---|
| Rastreabilidade (quem fez, quando, de onde) | Ausente | Implementada: login (sucesso, falha, bloqueio), visualização, download, reclassificação (inclusive negada), usuários, categorias, configurações, trocas de senha |
| Trilha resistente a alteração | Ausente | Aplicação só insere; **trava no banco é passo manual** (N-11) |
| Minimização | Texto integral de todos os documentos | Categorias restritas: nenhum texto nem campo extraído no banco do painel |
| Controle de acesso por categoria | Booleano, contornável | Regra única, sem os contornos conhecidos; **sem permissão por grupo ainda** (V2) |
| Retenção e descarte | Só arquivamento por idade | Inalterado |
| Direitos do titular | Ausente | Inalterado |
| Criptografia em repouso | Ausente | Inalterada |

**Antes de ampliar o uso, o DPO/jurídico deve revisar:** a política de retenção, o prazo de guarda da própria auditoria (que contém IP e usuário), e se a ausência de texto de RH na busca atende à necessidade do setor.

# R10. Arquitetura: o que se confirmou

A recomendação central do original se manteve: **corrigir e evoluir, não reconstruir**. O trabalho de correção a confirmou: os defeitos eram de regra de negócio e operação, resolvidos sem trocar nenhuma tecnologia. As cinco mudanças evolutivas recomendadas continuam válidas, agora com evidência:

| Mudança | Situação |
|---|---|
| Abstração de armazenamento (`DocumentStore`) | Não iniciada |
| Tabela de jobs/eventos no PostgreSQL e identidade por motor | Não iniciada |
| Busca `tsvector` + GIN | **Validada em PostgreSQL** (65× mais rápida); não implementada no backend |
| Cache curto para indicadores | **Implementado** (não executado); SSE é o passo seguinte |
| TLS, observabilidade, backup testado | Backup e runbook escritos; TLS e observabilidade não |

O DocFlow Desk confirmou a separação: o organizador não precisa do DocFlow e o DocFlow não precisa dele. A única ligação é opcional e por pasta.

# R11. Custos operacionais

Sem alteração em relação ao Anexo A (seção 15): continuam valendo o dimensionamento conceitual e a lista de variáveis a levantar. Dois fatos novos entram nessa conta: (i) a busca indexada reduz a necessidade de CPU de banco com acervos grandes, evitando um serviço de busca dedicado por mais tempo; (ii) a auditoria de leitura adiciona gravação, o que pesa no dimensionamento de disco e backup do banco. Nenhum preço foi inventado.

# R12. Avaliação de maturidade — antes e depois

| Dimensão | Antes | Agora | O que mudou |
|---|:-:|:-:|---|
| Arquitetura | 6,5 | 7,0 | Organizador separado; commit atômico no motor; regra única de visibilidade |
| Organização do código | 7,0 | 7,5 | Código fora de escopo removido; módulos novos pequenos e testados |
| Segurança | 4,0 | 6,0 | P0 e vários P1 corrigidos e/ou verificados; JWT/localStorage, SSO e MFA abertos; backend sem verificação |
| Qualidade da implementação | 6,5 | 7,0 | Janelas de integridade fechadas e testadas |
| Funcionalidade | 6,0 | 6,5 | Auditoria, campos extraídos, Desk; faltam SSO, busca indexada, permissões por grupo |
| Banco de dados | 5,0 | 5,5 | Migrações verificadas em PostgreSQL; sem índice de texto, sem expurgo |
| Desempenho | 4,0 | 4,5 | Primeiras medições reais; cache implementado, não medido sob carga |
| Escalabilidade | 3,5 | 3,5 | Sem mudança estrutural |
| Testes | 5,5 | 6,5 | Motor reforçado, e2e em navegador, execução parcial do backend; **backend ainda não roda no Maven** |
| Documentação | 6,0 | 7,0 | Versões unificadas, README do motor, changelog, runbook; falta licença |
| Infraestrutura | 4,0 | 4,5 | Limites de recursos e healthcheck; sem TLS, sem backup executado |
| Observabilidade | 3,0 | 3,5 | Mensagens mortas visíveis; backend sem métricas |
| Governança | 3,0 | 5,0 | Trilha de auditoria; faltam retenção, titular, criptografia |
| Experiência do usuário | 6,5 | 7,0 | **Verificada em navegador real**; falta acessibilidade auditada |
| Manutenibilidade | 7,0 | 7,5 | Menos código fora de escopo, testes de regressão por ID |
| Confiabilidade | 4,5 | 6,0 | Fila resiliente, recuperação após queda; backend sem prova de execução |

**Nota geral: 5,9 / 10** (média simples; antes 5,0 já ponderada). **Principais pontos fortes agora:** motor testado e resiliente; trilha de auditoria; verificações reais de nginx, banco e navegador. **Principais fragilidades agora:** backend nunca executado no Maven; capacidade não medida; sessão (JWT) e identidade (SSO/MFA) abertas; backup/restauração nunca executados. **Prontidão:** piloto controlado, sim, após `mvn verify`; empresa de 3.000 funcionários, não.

# R13. Roadmap atualizado

## V1 — Consolidação técnica: critérios de conclusão (seção 21 do Anexo A)

| # | Critério | Situação |
|---|---|---|
| C1 | Nenhum P0/P1 aberto | **Não atendido:** F-009 aberto; F-011 e F-012 parciais; os demais corrigidos, vários com verificação pendente |
| C2 | `mvn verify`, `pytest` e `npm run build` verdes | **Parcial:** `pytest` e `npm run build` verdes; `mvn verify` nunca executado |
| C3 | Matriz de autorização automatizada | **Parcial:** 13 testes de integração novos escritos (não executados); matriz completa papel × endpoint × categoria × status ainda não existe |
| C4 | Trilha de auditoria imutável | **Parcial:** implementada; imutabilidade no banco é passo manual |
| C5 | Cabeçalhos em todas as rotas, com TLS | **Parcial:** cabeçalhos verificados; TLS não implementado |
| C6 | Scans sem altas/críticas | **Parcial:** dependências limpas; scan de imagem de contêiner não feito |
| C7 | Injeção de falha no motor sem perda | **Atendido** |
| C8 | Backup e restauração testados | **Não atendido:** scripts escritos, não executados |
| C9 | Métricas e alertas ativos | **Parcial** |
| C10 | Carga de 300 usuários dentro das metas | **Não atendido** |
| C11 | Documentação consistente e licença | **Quase:** falta `LICENSE` |
| C12 | Organizador pessoal removido do motor | **Atendido** |

**Conclusão:** dos 12 critérios, **2 estão atendidos, 7 parciais e 3 não atendidos**. A V1 só deve ser declarada concluída com C1, C2, C3, C8 e C10 fechados.

## V2 — o que já entrou e o que falta

| Item | Situação |
|---|---|
| Campos extraídos (CNPJ, nota, valor, datas) | **Entregue** (motor testado; backend pendente) |
| Minimização em categorias restritas | **Entregue** |
| Busca indexada (`tsvector`) | Validada no banco; **a implementar** |
| SSO (OIDC/SAML) e MFA | A fazer |
| Permissão por grupo/categoria | A fazer |
| Notificações por e-mail/Teams | A fazer |
| Upload manual com varredura de malware | A fazer |
| Retenção/descarte por categoria | A fazer |
| Múltiplas instâncias do backend (estado compartilhado) | A fazer |

V3 (aprendizado com correções, PDF pesquisável, workflows simples) e V4 (multiunidade, API pública) permanecem como no Anexo A, sem alteração.

# R14. Plano para fechar o que falta

Na ordem de dependência. Os blocos B1 e B2 originais estão concluídos no código.

| Bloco | Conteúdo | Critério de aceitação |
|---|---|---|
| **B0 — Prova de vida do backend** (1 a 3 dias) | `mvn verify`; corrigir o que aparecer; incluir `-DskipTests` fora do `Dockerfile`; publicar o relatório de testes | 36 testes do backend aprovados em CI |
| **B1 — Sessão** | F-009: `jti` e versão de credencial; *access token* curto com *refresh* em cookie `httpOnly` | Token antigo recusado após troca de senha |
| **B2 — Operação** | Executar `ops/backup.sh` e uma restauração completa; TLS no proxy; `REVOKE` na auditoria com usuário separado | Restauração demonstrada com RPO/RTO medidos |
| **B3 — Capacidade** | Subir homologação com PostgreSQL; rodar k6/Locust (100, 300, 500 usuários); medir o custo da auditoria de leitura | Metas da seção 10.6 do Anexo A com resultados reais |
| **B4 — V2** | Busca `tsvector`, SSO/MFA, permissões por grupo, notificações | Critérios da V2 do Anexo A |
| **B5 — Windows** | Rodar o CI do Desk em `windows-latest`; validar pastas conhecidas, arquivo em uso, OneDrive e `schtasks` | CI verde e teste manual em 1 máquina |

# R15. O que você precisa rodar (comandos)

```bash
# 1) O mais importante: backend
cd backend && mvn verify

# 2) Motor e Desk
cd engine && pip install -r requirements-dev.txt && python -m pytest tests -q
cd docflow-desk && pip install -e ".[dev]" && pytest

# 3) Painel + teste em navegador (backend simulado)
cd frontend && npm ci && npm run build        # depois, veja frontend/e2e/README.md

# 4) Banco: medir busca e dashboard no SEU PostgreSQL de teste
PGPASSWORD=... ./ops/benchmark-postgres.sh <host> <usuario> <banco> 300000

# 5) Backup e restauração (homologação)
./ops/backup.sh /caminho/dos/backups        # depois siga ops/RESTAURACAO.md
```

# R16. Conclusão técnica da revisão

A auditoria original encontrou um bom motor, uma API enxuta e três famílias de problema: acesso contornável, integridade do motor e operação ausente. As duas primeiras foram, na prática, resolvidas, e o que pôde ser executado confirmou isso, inclusive com evidências incômodas (o nginx antigo realmente não enviava os cabeçalhos; a falha de integridade realmente reproduzia). A terceira, a operação, avançou menos: há scripts e roteiros, mas nenhum foi executado.

O risco que sobra tem nome: **o backend nunca rodou no Maven**. Não há motivo para pânico (a sintaxe passa, a lógica mais delicada foi executada isoladamente e as migrações aplicam em um PostgreSQL real), mas também não há direito de afirmar que está pronto. O caminho curto é: `mvn verify`, corrigir, repetir o e2e com o backend real, executar o backup uma vez, e só então medir carga. Depois disso, SSO/MFA e a busca indexada são os dois itens da V2 de maior retorno.

**Respostas diretas às perguntas do escopo, atualizadas:**

- **O que corrigir agora?** Rodar `mvn verify`; F-009 (sessão); executar backup/restauração; busca indexada (F-018).
- **O que falta para 3.000 funcionários?** Backend verificado, testes de carga, SSO/MFA, busca indexada, múltiplas instâncias, retenção e governança de dados.
- **Como garantir que não trava sob carga?** Cache (feito), índices e busca indexada, pool dimensionado, **e medir** com k6/Locust.
- **Reconstruir?** Não. Evoluir.

<div class="quebra"></div>

# ANEXO A — RELATÓRIO ORIGINAL (01/12/2026)

> **Registro histórico.** O texto abaixo é o diagnóstico original, sem alterações, escrito antes das correções. Onde divergir da Parte I (por exemplo, "Pillow com 76 vulnerabilidades", "F-001 aberto", notas de maturidade), vale a Parte I. A numeração das seções e dos achados (F-001 a F-036) é a mesma usada na Parte I.


# 1. Resumo executivo

**Veredito curto.** O DocFlow é um projeto bem-intencionado, com uma boa base de engenharia no motor de processamento e algumas decisões de arquitetura acertadas, mas **ainda não está pronto para operar como sistema corporativo de uma empresa de 3.000 funcionários**. Hoje ele é um bom piloto para um setor ou uma unidade. Entre ele e o uso corporativo existem falhas de controle de acesso, integridade e governança que precisam ser corrigidas antes de qualquer ampliação, e uma capacidade que simplesmente **não foi medida**.

**O que está bom (com evidência):**

- O motor Python é a parte mais madura. Tem outbox transacional, reserva atômica de hash, movimentação sem sobrescrita, classificador por palavra inteira e uma suíte de testes de verdade: **127 testes passaram e 1 foi ignorado** quando executei a suíte em ambiente isolado.
- O backend tem escolhas sólidas: BCrypt com custo 12, comparação em tempo constante da chave do agente, JWT com usuário reconsultado a cada requisição, proteção contra *path traversal* no download, Flyway com `ddl-auto: validate`, `open-in-view: false`, paginação limitada, erros sem vazamento de pilha e ingestão idempotente por `eventId`.
- Os contêineres rodam sem root, há *healthchecks*, o banco não é exposto no Compose e os segredos obrigatórios derrubam a subida do backend quando faltam.
- O frontend compila limpo (`tsc` + `vite build`) e não tem sinks de XSS (nenhum `dangerouslySetInnerHTML`).

**O que mais preocupa:**

1. **Categoria restrita (RH/LGPD) pode ser contornada pelo próprio fluxo do sistema.** Duplicatas, quarentena e falhas são registradas como categoria `GERAL` (não restrita), e o backend serve o PDF desses registros a qualquer perfil, inclusive o Leitor (F-001). Além disso, remover uma categoria restrita move seus documentos para `GERAL` e os expõe (F-004).
2. **Integridade:** reproduzi um cenário em que uma queda do processo entre a reserva do hash e a movimentação faz o documento ser tratado como "duplicata de si mesmo" e ir para a pasta de duplicatas (F-002).
3. **Não existe trilha de auditoria.** Não dá para dizer quem baixou, quem reclassificou antes de quem, nem o que mudou (F-008).
4. **Capacidade não comprovada.** Nenhum teste de carga existe. A leitura do código mostra um modelo de consumo que escala mal (varredura em memória do dashboard, polling constante, busca `LIKE` sem índice, motor único) (F-011, F-018, F-020).
5. **O backend nunca foi executado por um pipeline que eu pudesse verificar.** O próprio documento do projeto admite que ele não foi compilado por quem o escreveu; há classes compiladas em `target/`, mas nenhum relatório de testes. Meu ambiente não alcança o Maven Central, então **não consegui compilar nem rodar os 19 testes do backend** (F-012).
6. **Dependência com CVEs conhecidas e travada por faixa:** o Pillow 11.3.0 aparece com 76 vulnerabilidades em `pip-audit`, e o `requirements.txt` impede atualizar (`<12`) (F-007).

**Nota geral: 5,0 / 10.** Maturidade: *protótipo avançado / piloto*. Prontidão para uso empresarial: **não pronto**. A distância até o padrão desejado é grande em governança, observabilidade e capacidade, e moderada em código.

**Recomendação principal.** Não reconstruir. A arquitetura (motor + API + painel, com outbox) é adequada ao problema, e corrigir é mais barato e menos arriscado do que reescrever. O plano da seção 20 organiza o trabalho em seis blocos, começando por seis correções emergenciais que cabem em poucas semanas.

## 1.1 Como ler as classificações

| Rótulo | Significado |
|---|---|
| **Confirmado (executado)** | Reproduzi o comportamento rodando código. |
| **Confirmado (lido)** | O comportamento decorre de forma inequívoca do código lido, mas não executei (em geral porque o backend não roda neste ambiente). |
| **Provável** | Decorre do código, mas depende de condição de ambiente que não pude reproduzir. |
| **Risco potencial / Hipótese** | Plausível, sem evidência direta. Está marcado como tal e **não** é tratado como falha. |

# 2. Apresentação do DocFlow

O DocFlow digitaliza e organiza documentos de scanner. Um motor Python observa uma pasta de entrada, valida o PDF, extrai texto (digital ou OCR com Tesseract), classifica por palavras-chave, renomeia, arquiva em `categoria/ano/mês`, separa duplicatas e arquivos inválidos e envia cada evento a um backend Java. O backend guarda metadados e um trecho do texto no PostgreSQL, serve o PDF para pré-visualização/download e expõe uma API REST. Um painel React mostra indicadores, busca, fila de revisão, categorias, configurações e usuários com três perfis (Administrador, Operador, Leitor).

```
Scanner -> Pasta de entrada -> Motor (Python: OCR, classificação, arquivamento)
                                   | arquivos (volume/compartilhamento)      | API + X-Agent-Key
                                   v                                         v
                              Armazenamento  <--- leitura (somente) --- Backend (Spring Boot) --- PostgreSQL
                                                                              ^
                                                              /api (nginx)    |
                                                              Painel React ---+
```

**Escala do código** (sem `node_modules`, `.venv`, `target`): backend com 58 arquivos Java de produção (≈ 94 KB) e 19 testes (3 classes); motor com 23 módulos Python e 8 arquivos de teste; frontend com ≈ 2.000 linhas TypeScript/CSS e nenhum teste.

# 3. Tecnologias identificadas

| Camada | Tecnologia | Versão / observação |
|---|---|---|
| Backend | Java 21, Spring Boot 3.3.5, Spring Security, Spring Data JPA, Bean Validation, Actuator | Boot 3.3.x é uma linha de 2024; **verificar o status de suporte** antes de produção |
| Auth | JWT HS256 (jjwt 0.12.6), BCrypt(12) | Token único, sem refresh/revogação |
| Banco | PostgreSQL 16 (produção), H2 (dev e testes), Flyway | Testes **não** rodam em PostgreSQL |
| API docs | springdoc 2.6.0 | Desligado por padrão |
| Frontend | React 18.3, TypeScript 5.6, Vite 5.4, TanStack Query 5, axios, recharts, react-router 6 | Bundle ≈ 714 KB (209 KB gzip), sem *code splitting* |
| Motor | Python 3.12, watchdog, pdfplumber, pdf2image, pytesseract, Pillow, requests, PyYAML, SQLite | Tesseract e Poppler no sistema |
| Infra | Docker Compose, nginx 1.27-alpine, GitHub Actions | Sem TLS, sem orquestração, sem *deploy* |
| Dependências externas | Nenhum serviço de terceiros em tempo de execução | Reduz superfície (não há SSRF nem chaves de terceiros) |

# 4. Estrutura do projeto e inventário de análise

O ZIP contém, além do código, **artefatos que não deveriam estar lá**: `engine/.venv` (102 MB), `frontend/node_modules` (166 MB), `backend/target`, `__pycache__`, o banco H2 de desenvolvimento, os bancos SQLite de estado do motor e um log. Os metadados de compilação em `target/` revelam o caminho do computador do desenvolvedor, e o `.gitignore` do projeto já lista quase tudo isso, então o ZIP foi gerado a partir de uma pasta de trabalho e não de um `git archive` (F-031).

**Inventário do que foi examinado (todos os itens abaixo foram lidos integralmente):**

| Área | Examinado | Observação |
|---|---|---|
| Raiz | README, `.env.example`, `docker-compose.yml`, `.gitignore`, `ci.yml`, `docs/ANALISE_E_ROADMAP.md` | Sem `LICENSE` |
| Backend | `pom.xml`, Dockerfile, `application*.yml`, migração V1, 4 pacotes (config, security, domain, repository), 16 arquivos de serviço/exceção, 10 controllers, 9 arquivos de DTO, 3 classes de teste | Não compilado/executado aqui |
| Motor | 23 módulos Python (app, pipeline, classifier, ocr, validators, state, outbox, api_client, retention, reporter, metrics, fingerprint, hasher, paths, settings, organizer\*, simular, reprocessar), Dockerfile, YAMLs, READMEs, testes | Suíte executada: 127 aprovados, 1 ignorado |
| Frontend | `nginx.conf`, Dockerfile, `package.json`, `vite.config.ts`, cliente HTTP, autenticação, rotas, `Layout`, `Dashboard`, `Documents`, `DocumentDrawer`, `Settings`, `UsersPage`, `Login` | `Categories`, `KeywordInput`, `Modal`, `Toast`, `ui`, `format`, `styles.css` foram varridos por padrões de risco, mas não lidos linha a linha |
| Dados no ZIP | Estado do motor (SQLite, JSON de configuração, log) e H2 | Inspecionados apenas em modo leitura e saneados |

**Limitações desta auditoria**, declaradas por exigência do escopo:

- O backend **não foi compilado nem testado** (sem acesso ao Maven Central). Todo achado de backend é "confirmado (lido)" ou "provável".
- O PostgreSQL **não foi exercitado**; não medi planos de execução.
- O nginx não pôde ser instalado, então os cabeçalhos HTTP **não foram verificados em execução** (F-006 é "confirmado (lido)" pela semântica documentada do nginx).
- A interface **não foi aberta em navegador**; a avaliação de UX vem do código.
- **Nenhum teste de carga foi executado.** Os números de vazão do motor vêm de um ambiente de 1 vCPU e 4 GB e servem só como ordem de grandeza.
- Não havia histórico `.git`, volumes reais de documentos nem informações sobre o número de scanners ou setores.

# 5. Diagnóstico arquitetural

## 5.1 O que a arquitetura faz bem

- **Separação certa de responsabilidades.** OCR em Python, regras de negócio e segurança em Java, painel em React. A justificativa dada no README (ecossistema Tesseract/pdfplumber) é correta.
- **Outbox no motor** (`state.py`, `outbox.py`) com ingestão idempotente no backend (`event_id` único). É o padrão certo para o par motor/API e evita perda quando o backend cai.
- **Configuração com fonte única de verdade** no backend, baixada pelo motor com cache local e atualização por versão. Elimina o defeito F-04 da versão anterior.
- **Backend sem estado de sessão** (JWT), o que o deixa pronto para múltiplas instâncias, com as exceções listadas abaixo.
- **Camadas coerentes** (`web` → `service` → `repository` → `domain`) e DTOs como *records*, sem *mass assignment*.

## 5.2 Limitações e pontos únicos de falha

| # | Limitação | Evidência | Consequência |
|---|---|---|---|
| A1 | **Acoplamento por sistema de arquivos compartilhado.** O backend lê o mesmo volume em que o motor grava. | `docker-compose.yml` (volume `:ro` no backend), `DocumentService.file()` | Impede separar máquinas sem NFS/SMB; sem versionamento, sem controle de integridade, sem criptografia em repouso |
| A2 | **Motor único por desenho.** `engine_state` e `app_settings` têm linha única; hashes e fila ficam em SQLite local do motor. | `V1__init.sql`, `EngineState.SINGLETON_ID`, `state.py` | Filiais/múltiplos scanners exigiriam redesenho; duplicata só é detectada dentro de um motor |
| A3 | **Estado em memória no backend** (bloqueio de login) e `@Scheduled` sem trava distribuída. | `LoginAttemptService`, `EngineWatchdog` | Com 2+ instâncias o bloqueio é por instância e alertas se duplicam |
| A4 | **Controle de acesso derivado da classificação automática.** O que é "restrito" depende de o classificador acertar a categoria. | `DocumentService.findAllowed`, `DocumentSpecs` | Erro de classificação vira exposição de dado pessoal (ver F-001, F-014) |
| A5 | **Processo único faz tudo no motor** (varredura, heartbeat, entrega da outbox, rotinas diárias, organizador) no mesmo laço. | `app.py` `run()`/`_daily_jobs()` | Uma rotina longa atrasa heartbeat e entrega (F-013) |
| A6 | **Sem camada de cache/eventos.** O painel faz *polling* e o backend recalcula tudo a cada requisição. | `Layout.tsx`, `Dashboard.tsx`, `DashboardService` | Carga proporcional ao número de abas abertas (F-011) |

## 5.3 Qualidade estrutural (SOLID, acoplamento, testabilidade)

- **Boa:** serviços pequenos, injeção por construtor, sem dependências circulares, exceções de domínio mapeadas em um único `ApiExceptionHandler`.
- **Média:** `DocumentIngestService` mistura regra de reprocessamento, resolução de categoria e persistência; `EngineService` acumula configuração, heartbeat, comandos e detecção de queda (4 responsabilidades). Aceitável hoje, a separar antes de crescer.
- **Fraca:** `organizer.py` (526 linhas), `organizer_config.py` (301) e `organizar.py` (177) somam mais que o dobro do `pipeline.py` (213) e não têm relação com o domínio do produto (F-033). Comandos do painel trafegam como texto separado por vírgula em uma coluna (`pending_commands`).
- **Testabilidade:** no motor é ótima (injeção de relógio, `sleep`, `open_paths_fn`, backend falso em HTTP real). No backend é razoável (um teste de integração de ponta a ponta), mas cobre poucos cenários de permissão (ver 8.2).

## 5.4 Arquitetura recomendada (evolutiva, sem reconstrução)

A recomendação é **manter o monólito modular em Java + motor + painel** e investir em cinco mudanças pontuais, todas justificáveis tecnicamente e financeiramente:

| Mudança | Por quê | Por que **não** algo mais pesado |
|---|---|---|
| 1. Abstração de armazenamento (`DocumentStore`) com implementação em disco hoje e S3/MinIO depois | Desacopla backend e motor, permite criptografia em repouso, evita volume compartilhado | Não precisa de CDN nem de serviço de arquivos dedicado |
| 2. Tabela de **jobs/eventos no PostgreSQL** (com `FOR UPDATE SKIP LOCKED`) e identidade por motor (`engine_id`) | Permite múltiplos motores e visibilidade de falhas, sem novo componente | RabbitMQ/Kafka só se justificam acima de dezenas de milhares de docs/dia |
| 3. Busca com `tsvector` + `unaccent` + índice GIN no PostgreSQL | Resolve a busca de texto sem novo serviço | OpenSearch só se surgirem requisitos de relevância/analítica que o Postgres não cubra |
| 4. Cache curto (Caffeine, 10–15 s) para indicadores e, depois, SSE no lugar de *polling* | Reduz a carga do dashboard em uma ordem de grandeza | Redis só quando houver 2+ instâncias e necessidade real de estado compartilhado |
| 5. Proxy reverso com TLS, observabilidade (Prometheus/Grafana) e rotina de backup testada | Requisitos operacionais básicos ausentes hoje | Kubernetes não se justifica: 2 instâncias do backend atrás de um balanceador atendem 3.000 funcionários |

**Reconstruir do zero é pior que corrigir**: o motor tem 127 testes e resolve defeitos reais já documentados; o backend tem ≈ 100 KB de código limpo. Os problemas abaixo são de regra de negócio e operação, não de tecnologia escolhida.

# 6. Auditoria de segurança

## 6.1 Resumo por categoria OWASP

| Categoria | Resultado | Base |
|---|---|---|
| SQL Injection | **Sem achado** | Apenas JPQL parametrizado e *Specifications*; nenhuma `nativeQuery`; `LIKE` com escape (`DocumentSpecs.escapeLike`) |
| XSS | **Sem achado direto** | React escapa; nenhum `innerHTML`. Mitigação de CSP **não vale** na prática (F-006) |
| CSRF | Não aplicável hoje | Bearer em cabeçalho, sem cookies. Muda se migrar para cookie `httpOnly` |
| SSRF | **Sem achado** | O backend não faz requisições de saída |
| IDOR/BOLA | **Parcial** | Documento por ID checa restrição de categoria; ver F-001 para o contorno por status |
| Path Traversal | **Mitigado** | `DocumentService.file()` normaliza e exige `startsWith(root)`; não resolve *symlinks* (risco baixo, só o motor grava) |
| Command Injection | **Sem achado** | O motor não monta comandos de shell; chama bibliotecas |
| Mass Assignment / Deserialização | **Sem achado** | DTOs imutáveis, sem desserialização polimórfica |
| Broken Access Control | **Achados** | F-001, F-004, F-022 |
| Upload inseguro | Não aplicável | Não há upload pela web (a ingestão é por pasta). Passa a ser crítico se o upload manual do roadmap for criado |
| Rate limiting | **Insuficiente** | Só o login tem limitação, e ela é falha (F-005) |
| Exposição de dados | **Achados** | F-017, F-022, F-027 |
| Falhas de configuração | **Achados** | F-006, F-027, F-030 |
| Dependências vulneráveis | **Achados** | F-007, F-026 |

## 6.2 Achados de segurança

Os achados abaixo seguem o formato exigido (identificação, local, evidência, descrição, impacto, probabilidade, gravidade, correção, validação). As fichas completas com dependências, riscos de implementação e critérios de conclusão estão na seção 16.

**F-001 · P0 · Contorno de categoria restrita por status de documento** *(confirmado — lido)*

- **Local:** `engine/pipeline.py:154-161` (`_duplicate` envia `category=GENERAL`), `pipeline.py:163-178` (quarentena/falha também sem categoria), `backend/.../DocumentService.java:86-92` (`findAllowed` só olha `category.isRestricted()`), `DocumentSpecs.java:50-52`, `DocumentService.file()`.
- **Evidência:** o registro de duplicata nasce com categoria `GERAL`, que é a categoria de sistema, **sempre não restrita**. O arquivo físico é o PDF integral (por exemplo, um holerite escaneado duas vezes). A listagem do Leitor filtra apenas por `category.restricted = false`; a rota `/api/documents/{id}/file` serve qualquer arquivo sob a raiz de dados.
- **Impacto:** um Leitor consegue listar e baixar o conteúdo integral de documentos de RH que foram escaneados mais de uma vez, ou que caíram em quarentena. É dado pessoal (potencialmente sensível, LGPD art. 5º, II e 11).
- **Probabilidade:** média a alta (re-escaneamento de um mesmo papel é comum). **Gravidade:** alta.
- **Correção:** a restrição deve ser **herdada do original**. Para duplicatas, o motor deve informar a categoria do documento original (guardar a categoria no registro de `hashes`) ou o backend deve resolver o original por `sha256`. Para quarentena/falha, tratar como restrito por padrão (negar a Leitores até serem classificados). Em paralelo, o backend deve negar `GET .../file` a Leitores para qualquer status diferente de `PROCESSED`/`ARCHIVED` de categoria não restrita.
- **Validação:** teste de integração: ingerir RH → ingerir duplicata do mesmo `sha256` → Leitor deve receber 403 em listagem, detalhe e arquivo; repetir para `QUARANTINE`.

**F-004 · P1 · Remover ou "desrestringir" uma categoria expõe documentos** *(confirmado — lido)*

- **Local:** `CategoryService.java:68-79` (`delete` move documentos para `GERAL` e os marca para revisão), `CategoryService.update` (`restricted` pode ser desligado) e `DocumentService.reclassify` (qualquer Operador move qualquer documento para qualquer categoria).
- **Impacto:** exclusão acidental da categoria `RH`, ou reclassificação por um Operador, torna os documentos visíveis a Leitores **sem nenhum registro** de quem fez, quando ou de onde vieram. Para o Operador, mover para fora de `RH` não exige perfil de RH.
- **Correção:** (a) impedir a exclusão de categoria restrita com documentos (exigir reatribuição explícita a outra categoria restrita); (b) exigir perfil ADMIN para sair de/entrar em categoria restrita; (c) registrar tudo na trilha de auditoria (F-008).
- **Validação:** testes de integração das três regras; revisão manual do log de auditoria.

**F-005 · P1 · Bloqueio de login é um vetor de negação de serviço e pode ser contornado** *(confirmado — lido)*

- **Local:** `LoginAttemptService.java:39-48` e `AuthService.java:37-46`.
- **Evidência:** a chave é só o `username` (comentário no código explica que IP seria forjável). Consequências: (1) qualquer pessoa pode bloquear **qualquer** conta, inclusive a do administrador, enviando 5 senhas erradas a cada 10 minutos; (2) `recordFailure` executa `failures.clear()` quando há mais de 10.000 chaves, então um atacante que enviar ≈ 10.001 logins com usuários inventados **zera todos os bloqueios** e volta a testar senhas de uma conta real sem limite.
- **Impacto:** a proteção contra força bruta falha exatamente sob ataque, e a disponibilidade do administrador depende da boa vontade de qualquer um que alcance a tela de login.
- **Correção:** limitar por par (usuário, IP de origem confiável) **e** por IP, com atraso progressivo; usar `X-Forwarded-For` apenas do proxy confiável configurado (nginx); trocar o `clear()` por expulsão do mais antigo (LRU); persistir o contador em tabela/Redis quando houver 2+ instâncias; permitir ao ADMIN desbloquear.
- **Validação:** teste unitário (inundar 10.001 chaves não pode liberar o alvo) e teste de integração do atraso progressivo.

**F-006 · P1 · Cabeçalhos de segurança do nginx não valem nas rotas que servem a aplicação** *(confirmado — lido; não executado)*

- **Local:** `frontend/nginx.conf:12-15` (cabeçalhos no nível `server`), `28-31` e `34-37` (os blocos `location /assets/` e `location /` declaram `add_header Cache-Control`).
- **Evidência:** no nginx, `add_header` só é herdado quando o nível atual **não** define nenhum `add_header`. Como `location /` e `location /assets/` definem, perdem `Content-Security-Policy`, `X-Content-Type-Options`, `X-Frame-Options` e `Referrer-Policy`. Só `/api/` os mantém. O README afirma que o nginx entrega CSP e cabeçalhos; para o HTML e os scripts isso não é verdade.
- **Impacto:** sem CSP, qualquer XSS futuro (ou dependência comprometida) pode ler o JWT do `localStorage`. A mitigação central mencionada na documentação não existe onde importa.
- **Correção:** repetir os cabeçalhos em cada `location` (ou usar um `include security-headers.conf`), adicionar HSTS quando houver TLS, `Permissions-Policy`, e `Cache-Control: no-store` nas respostas de `/api/`.
- **Validação:** `curl -sI` em `/`, `/assets/*.js` e `/api/*` conferindo os 4 cabeçalhos; teste automatizado no CI.

**F-007 · P1 · Pillow 11.3.0 com 76 vulnerabilidades conhecidas e atualização bloqueada** *(confirmado — executado)*

- **Local:** `engine/requirements.txt` (`Pillow>=10.3,<12`); o `.venv` do ZIP também traz 11.3.0.
- **Evidência:** `pip-audit` contra o `requirements.txt` listou 76 avisos para `pillow 11.3.0`, com correção a partir de 12.1.1 / 12.2.0 / 12.3.0 / 13.0.0. É a única dependência Python vulnerável entre 16 pacotes analisados.
- **Impacto:** o motor passa imagens derivadas de PDFs **não confiáveis** (scanner, e-mail, USB) pelo Pillow. A exploração depende de quais *codecs* são acionados por `pdf2image`/`pytesseract`; **a exploração concreta não foi demonstrada**, mas manter a biblioteca com dezenas de CVEs em um processo que processa arquivos de origem externa é risco injustificável.
- **Correção:** relaxar o teto (`<14`), reexecutar os 127 testes e fixar versões com *lockfile* (`pip-compile` ou `uv`), com `pip-audit` no CI.
- **Validação:** `pip-audit` limpo; suíte do motor verde.

**F-008 · P1 · Ausência de trilha de auditoria** *(confirmado — lido)*

- **Local:** não há tabela de auditoria em `V1__init.sql`. O único rastro de ação humana é `document.reclassified_by` (só o **último** usuário, sem data nem categoria anterior). Downloads, visualizações, criações de usuário, mudanças de perfil, de categoria e de configuração **não deixam registro**.
- **Impacto:** impossível responder "quem viu este holerite?" ou "quem tirou este documento do RH?". Para LGPD (art. 37, registro das operações) e para qualquer auditoria interna isso é requisito, não melhoria.
- **Correção:** tabela `audit_event` somente-inserção (quem, quando, ação, alvo, antes/depois, IP, resultado), preenchida por um *aspect* nos serviços, com revogação de `UPDATE/DELETE` ao usuário da aplicação e *hash chaining* opcional. Logs operacionais **não** substituem isso.
- **Validação:** teste que percorre cada operação sensível e confere o evento; tentativa de `UPDATE` na tabela deve falhar.

**F-009 · P1 · Sessão: JWT no `localStorage`, sem revogação e sem invalidar em troca de senha** *(confirmado — lido)*

- **Local:** `frontend/src/api/client.ts:4-10`, `JwtService.java` (apenas `sub`, `iat`, `exp`; 480 min), `AuthService.changePassword`, `UserService.resetPassword`.
- **Evidência:** o token vale 8 h e não carrega versão de credencial. Trocar ou redefinir a senha **não invalida** tokens existentes; só desativar o usuário o faz (porque o filtro consulta o banco). O token em `localStorage` é legível por qualquer script na origem, o que reforça o impacto de F-006.
- **Correção:** adicionar `jti` e `credentials_version` ao token (e à tabela de usuário), reduzir a vida do *access token* para 15–30 min com *refresh token* em cookie `httpOnly; Secure; SameSite=Strict`, e botão "encerrar todas as sessões".
- **Validação:** teste: token emitido antes da troca de senha recebe 401 depois.

**F-022 · P2 · Lista de categorias (com palavras-chave e flag `restricted`) é visível a qualquer perfil** *(confirmado — lido)*

`CategoryController.list()` não tem `@PreAuthorize`, e a tela de Categorias não é restrita por papel. Um Leitor vê que existe a categoria `RH`, suas palavras-chave e quais categorias são restritas. É vazamento de metadados; baixo impacto isolado, mas ajuda a mapear o que é sensível.

**F-027 · P2 · Credenciais e dados de desenvolvimento embarcados** *(confirmado — lido)*

`application-dev.yml` (dentro do JAR) traz senha de administrador, segredo JWT e chave do agente de desenvolvimento; basta `SPRING_PROFILES_ACTIVE=dev` em produção para o sistema subir com credenciais conhecidas e documentadas no README. `application.yml` ainda define `docflow` como senha de banco padrão, e o `config.yaml` do motor usa `change-me` como chave (apenas um aviso é emitido). O ZIP também carrega o banco H2 de desenvolvimento, que contém um *hash* BCrypt. **Nenhum segredo real foi encontrado** na varredura; as credenciais acima são de desenvolvimento e não são reproduzidas neste relatório. Correção: remover os padrões fracos (falhar ao subir sem valor), bloquear o perfil `dev` quando `DB_URL` apontar para PostgreSQL, e rotacionar qualquer credencial que tenha sido usada fora do ambiente local.

## 6.3 Segurança operacional e integrações

- **Integração motor ↔ backend:** chave única, estática e compartilhada (`X-Agent-Key`), sem rotação, sem identidade por motor, sem limite de tentativas e em HTTP simples dentro da rede Docker. Aceitável em rede fechada; insuficiente com motores em filiais. Recomenda-se TLS (ou mTLS), chave por motor com rotação e *rate limit* no `/api/agent/**`.
- **Webhooks, APIs externas:** não existem.
- **Logs:** o `DataSeeder` escreve a senha gerada do administrador no log (por desenho, uma vez). Rotacione-a no primeiro acesso e não centralize esse log sem mascaramento.
- **Backup/recuperação:** não há nada no repositório (nem script, nem documentação). Ver seção 13.
- **Dependências do frontend (`npm audit`):** 5 vulnerabilidades (3 altas): `vite` (<= 6.4.3, ferramenta de desenvolvimento), `react-router`/`react-router-dom` (redirecionamento aberto e ReDoS), `follow-redirects` e `esbuild`. A aplicabilidade é **baixa** neste projeto (SPA sem SSR; `follow-redirects` só atua no adaptador Node do axios, não no navegador), mas devem ser atualizadas por higiene (F-026).
- **Proteção de dados:** o trecho de texto de até 4.000 caracteres de **todos** os documentos, inclusive RH, é gravado em texto puro no PostgreSQL, e o nome do arquivo é montado a partir das primeiras palavras do conteúdo (`ocr.build_title`), podendo carregar nomes de pessoas. Há retenção por arquivamento por idade, mas **nenhum descarte** nem política por categoria (F-017, F-035).


# 7. Auditoria funcional e regras de negócio

## 7.1 O que está realmente implementado

Confirmei no código (não na documentação) as funcionalidades abaixo. A coluna "Observação" aponta onde a promessa do README é maior que a implementação.

| Funcionalidade | Estado | Observação |
|---|---|---|
| Detecção de PDF por evento + varredura + `on_moved` | Implementado | `app.py:57-72, 212-222`; a varredura reenfileira arquivos já em fila (ver F-029) |
| Validação de PDF (cabeçalho, tamanho, `%%EOF`) | Implementado | `validators.py`; não detecta PDF malicioso nem criptografado (ver F-015) |
| Texto digital → OCR | Implementado | `ocr.py`; sem *timeout* |
| Classificação com pontuação e confiança | Implementado, com falha de semântica | A "confiança" é a **fatia** da pontuação, não evidência absoluta (F-014) |
| Duplicata exata (SHA-256) | Implementado | Restrita ao estado local de um motor |
| Duplicata por conteúdo (SimHash) | Implementado como **marcação** | Só marca para revisão; custo linear (F-028) |
| Outbox confiável | Implementado | Bloqueio por mensagem "venenosa" (F-010) |
| Arquivamento por idade + relatório diário | Implementado | Usa `mtime` do arquivo; não há descarte (F-035) |
| Fila de revisão e reclassificação | Implementado | Sem histórico, sem ações em lote, sem permissão por categoria |
| Categorias restritas (LGPD) | Implementado **com contornos** | F-001, F-004 |
| Busca por nome/conteúdo | Implementado | `LIKE %q%` sobre `TEXT`, sem índice, sem destaque (F-018) |
| Usuários e perfis | Implementado | Sem paginação, sem SSO/MFA, sem política de senha além de 8 caracteres |
| Alertas (motor offline, pouco disco) | Implementado | Só no painel; nada chega por e-mail/Teams |
| Comandos do painel ao motor | Implementado | Latência de até ~1 min (heartbeat); `workers` só muda reiniciando |
| Métricas Prometheus | Implementado no **motor**, **desligado por padrão** | O backend não expõe métricas (só `health,info`) |
| Simulador de regras | Implementado como **CLI** (`simular.py`) | Não está no painel, ao contrário do que o roadmap sugere |
| Organizador de arquivos do PC | Implementado | **Fora de escopo do produto** (F-033) |

**Não implementado, apesar de aparecer no roadmap ou em expectativas razoáveis:** upload manual, webhooks, extração de campos, PDF pesquisável, SSO/MFA, trilha de auditoria, ações em lote, e-mail/Teams para alertas, tela de mensagens rejeitadas (*dead letter*), relatórios exportáveis.

## 7.2 Regras de negócio e inconsistências confirmadas

1. **Duplicata vira `GERAL`** e, por isso, perde a restrição (F-001).
2. **Documento "duplicata de si mesmo" após queda** (F-002; reproduzido, seção 7.3).
3. **Falha entre mover e reportar deixa arquivo órfão** (F-003). Em `pipeline.py:131-152`, depois de `move_unique` o código atualiza o estado e chama `_report`. Se qualquer etapa lançar exceção, `process()` cai em `_quarantine`, que retorna sem fazer nada porque o caminho original já não existe (`pipeline.py:163-167`). O PDF fica arquivado, mas **nenhum evento chega ao backend** e o hash permanece reservado. *Confirmado (lido).*
4. **Mensagens rejeitadas somem sem alerta.** `api_client.send` classifica 400/404/409/422 como `REJECT`; o outbox as marca `dead` e segue. Não existe tela, métrica nem alerta (F-010). Um evento de arquivamento recebido antes de o documento existir é **ignorado em silêncio** (`DocumentIngestService.archive`, `ifPresent`).
5. **Confiança sem significado absoluto.** Medi: o texto "…segue a ferias coletivas…" é classificado como `RH` com **confiança 1,0** com uma única palavra casada; só documentos que casam várias categorias caem abaixo do limiar de 0,6. Na prática a fila de revisão só enxerga ambiguidade entre categorias, não fraqueza de evidência (F-014).
6. **"Retenção" é só arquivamento.** O job move arquivos mais velhos que `retention_days` para o arquivo morto; nada é descartado, não há bloqueio legal nem prazo por categoria (F-035).
7. **Categoria renomeada ou removida não renomeia/move arquivos em disco**, e as pastas continuam com o nome antigo. O registro no banco aponta para o caminho correto, então funciona, mas a organização física diverge da lógica.
8. **Concorrência nas configurações:** `SettingsService` incrementa `version` por leitura-modificação-escrita sem `@Version`; duas edições simultâneas podem gerar o mesmo número e o motor deixa de recarregar. `EngineService.queueCommand` e `heartbeat` disputam o mesmo texto CSV de comandos (F-021). Baixo impacto com um único administrador; real com vários.

## 7.3 Experimentos executados (motor, ambiente isolado)

Todos usaram o código original do motor, um backend falso em HTTP real e PDFs gerados na hora.

| # | Experimento | Resultado |
|---|---|---|
| E1 | Reservar o hash e "matar o processo" antes de mover; reprocessar o mesmo arquivo | O arquivo foi enviado ao backend como `DUPLICATE` com a nota "Duplicata de scan1.pdf" (ele mesmo) e foi parar em `Duplicatas/` |
| E2 | Classificar texto com uma só palavra-chave | Categoria `RH`, confiança 1,0 |
| E3 | Uma mensagem com HTTP 500 persistente na frente de cinco mensagens boas | Após 3 ciclos: 0 entregues, 6 pendentes; a tentativa da mensagem ruim cresce sem limite |
| E4 | `nearest_fingerprint` com 200.000 impressões | 0,14 s por documento, sob o *lock* global do estado |
| E5 | 20 PDFs digitais, 2 workers (1 vCPU) | 20,8 s → **0,96 doc/s** (≈ 3.460/h) |
| E6 | 20 PDFs digitais, 8 workers (1 vCPU) | 6,8 s → 2,96 doc/s; 3 dos 20 ficaram na outbox à espera do próximo ciclo (o `flush` não é bloqueante) |
| E7 | 6 PDFs escaneados de 1 página, OCR a 300 DPI (idioma `eng`), 2 workers | 23,4 s → **0,26 doc/s** (≈ 920/h), com 1 vCPU compartilhada |

**Como interpretar.** E1–E3 são **defeitos confirmados**. E4–E7 são **medições de um ambiente fraco** (1 vCPU, sem rede) e **não** representam a capacidade de produção; servem para mostrar que o teto de 0,5 doc/s por *worker* em PDFs digitais vem da espera de estabilidade de arquivo (mínimo de 2 s por arquivo em `validators.wait_until_stable`), e não da CPU.

# 8. Qualidade do código e engenharia

## 8.1 Pontos fortes

- Código legível e comentado com a **razão** das decisões (ex.: comentários sobre o que era o defeito F-0x da versão anterior). Raro e valioso.
- Tipagem em todo o frontend e no motor (`from __future__ import annotations`, *dataclasses*), *records* no Java.
- Tratamento de erro centralizado no backend (`ApiExceptionHandler`) sem vazar mensagens internas.
- Funções curtas no backend; no motor, `Pipeline._run` (≈ 75 linhas) é a mais longa e ainda legível.
- Testes do motor testam **comportamento**, inclusive condições de corrida (30 *threads* disputando um hash) e teste de conservação no organizador.

## 8.2 Fragilidades

| Item | Evidência | Efeito |
|---|---|---|
| Backend com poucos testes de autorização | 14 testes de integração; não cobrem OPERADOR, exclusão de categoria restrita, duplicata restrita, download real, bloqueio de login pelo serviço, caminhos fora da raiz | Os achados F-001/F-004/F-005 passariam despercebidos pela suíte atual |
| Testes do backend rodam em H2, produção em PostgreSQL | `application-test.yml` | Diferenças de SQL, `lower()` em `TEXT`, plano de consulta e concorrência não são exercitadas |
| Nenhum teste no frontend | `package.json` sem *runner* | Regressões de permissão na interface passam sem alerta |
| Sem análise estática, formatação ou cobertura | `ci.yml` só roda testes e *build* | Sem SAST, sem scanner de dependências, sem lint |
| Padrão de estado "linha única" repetido (`engine_state`, `app_settings`) | `V1__init.sql` | Amarra a evolução a um único motor |
| Comandos serializados em CSV em coluna de 500 caracteres | `EngineState.pendingCommands` | Frágil e sem trilha |
| Código fora de escopo | `organizer*.py`, `organizar.py`, `tools/gerar_bagunca.py`, `simular.py` | Superfície de manutenção sem relação com o domínio (F-033) |

## 8.3 Estratégia de testes recomendada

| Camada | O que fazer | Ferramentas sugeridas |
|---|---|---|
| Unitário | Regras puras (classificador, `escapeLike`, política de senha, regras de restrição) | JUnit 5, pytest |
| Integração do backend | **PostgreSQL real** em contêiner nos testes (Testcontainers) em vez de H2 | Testcontainers, Spring Boot Test |
| Contrato motor ↔ backend | Mesmo conjunto de payloads usado pelo motor de teste e pelo `IngestRequest` | JSON Schema compartilhado |
| API e **autorização** | Matriz papel × endpoint × categoria × status (inclui DUPLICATE/QUARANTINE) | MockMvc parametrizado |
| Funcional/E2E | Login, busca, reclassificação, download por perfil | Playwright |
| Regressão | Cada defeito corrigido ganha um teste nomeado pelo ID (F-0xx) | — |
| Segurança | `pip-audit`, `npm audit`, OWASP Dependency-Check, Semgrep/CodeQL, ZAP em ambiente de testes | GitHub Actions |
| Carga e concorrência | Ver seção 10.5 | k6, Locust |
| Recuperação | Matar motor/backend/banco durante processamento e conferir ausência de perda ou duplicidade | Scripts de caos controlado em ambiente isolado |

**Fluxos que precisam obrigatoriamente de teste automatizado antes de produção:** acesso por perfil a documento restrito (todos os status), login/bloqueio, ingestão idempotente sob reenvio concorrente, recuperação após queda entre reserva de hash e movimentação, entrega da outbox com mensagem rejeitada, e restauração de backup.

**Observação sobre cobertura:** não medi cobertura percentual e ela não seria um bom critério aqui. O motor tem testes bons e o backend tem poucos; o que importa é a matriz de autorização acima.

# 9. Desempenho, confiabilidade e eficiência

Separo explicitamente o que foi **identificado por inspeção** do que é **hipótese** e do que foi **medido**.

## 9.1 Identificado por inspeção (estrutural)

- **F-011 (P1) Dashboard recalcula tudo a cada requisição e lê linhas em memória.** `DocumentRepository.findTimelinePoints` devolve **cada documento** dos últimos N dias (id de data e status) e o Java conta em memória (`DashboardService.timeline`). O cabeçalho de 14 dias roda uma vez por minuto por painel aberto. O `summary` executa 5 contagens por status mais uma contagem de alertas e a leitura do motor, a cada 15 s por painel. *A agregação deveria ser `GROUP BY date_trunc(...)` no banco, com cache curto.*
- **JWT consulta o banco em toda requisição** (`JwtAuthenticationFilter`: `users.findByUsername`). É uma escolha de segurança correta (desativar vale na hora), mas soma 1 consulta a cada chamada; com cache de 30–60 s por usuário o efeito seria praticamente igual.
- **Sem configuração de pool.** `application.yml` não define Hikari; vale o padrão do Spring Boot (10 conexões). Não há limite de threads nem de tamanho de corpo configurados.
- **Busca `LIKE '%q%'` com `lower()` sobre `text_excerpt` (TEXT) e dois nomes** (`DocumentSpecs`), sem índice aplicável: varredura sequencial. Ordenação por qualquer propriedade da entidade é aceita pelo `Pageable`, incluindo `textExcerpt` (F-018).
- **OCR sem *timeout*:** `pytesseract.image_to_string` e `pdf2image.convert_from_path` são chamados sem limite de tempo nem de memória (`ocr.py:107-111`). Um PDF patológico pode prender um *worker* indefinidamente; com 2 *workers* padrão, dois arquivos assim param o motor (F-015, **risco potencial**, não reproduzido).
- **Rotinas diárias bloqueiam o laço principal.** `Engine.run()` chama `_daily_jobs()` no mesmo laço do *heartbeat* e do `outbox.flush()`. `run_cleanup` percorre toda a árvore e faz `outbox.submit` (uma requisição HTTP) por arquivo movido. Em um arquivo grande, o *heartbeat* pode ficar parado por mais que `engine-offline-after-minutes` (5 min), gerando alerta falso de "motor parou" (F-013, estrutural; tempo não medido).
- **`wait_until_stable` ocupa o *worker*** por no mínimo 2 s por arquivo e até 17 s; o `ThreadPoolExecutor` tem fila ilimitada e a varredura periódica reenfileira os mesmos arquivos (o `_inflight` só protege o que está em execução) (F-029).
- **Estado do motor:** uma nova conexão SQLite por operação, com `PRAGMA journal_mode=WAL` a cada vez, serializada por um `RLock` global. Ok para dezenas de documentos por minuto; é um teto para volumes altos. As tabelas `events` e `fingerprints` e as linhas `dead` da outbox crescem sem limpeza.
- **Tabelas que crescem sem limite no backend:** `alert` (sem expurgo) e `document` (sem particionamento nem arquivamento).

## 9.2 Hipóteses (não medidas)

- O Tesseract já usa vários *threads* internamente; combinar com N *workers* pode causar sobrecarga de CPU. Recomenda-se medir com `OMP_THREAD_LIMIT=1` e N = número de vCPUs.
- Um único backend aguenta, sem problemas, até algumas dezenas de usuários ativos com o padrão atual. Acima disso, o gargalo provável é o pool de 10 conexões somado ao *polling* (seção 10.2).

## 9.3 Medido

Apenas o que está na seção 7.3 (E4–E7), em 1 vCPU. **Nenhuma medição do backend foi possível.**

# 10. Capacidade empresarial: referência de 3.000 funcionários

> **Declaração obrigatória.** A capacidade do DocFlow para 3.000 funcionários, ou para qualquer quantidade de usuários simultâneos, está **NÃO COMPROVADA**. Não existe teste de carga no repositório e eu não consegui executar o backend. O que segue é um **modelo** baseado na leitura do código, com hipóteses explícitas, e um **plano de testes** para comprovar ou refutar.

## 10.1 Distinções que importam

| Conceito | Como tratar aqui |
|---|---|
| **Cadastrados** (≤ 3.000) | Cabe com folga: tabela `app_user` pequena. O problema é de **administração** (sem importação em massa, sem SSO, listagem sem paginação em `GET /api/users`) |
| **Ativos por dia** | Hipótese a calibrar: a maioria dos funcionários **não** usa um painel de gestão documental; usuários típicos são RH, fiscal, logística, qualidade e administradores |
| **Simultâneos** | Hipótese de trabalho: 3–5% dos cadastrados no pico (90–150) e 10–15% como cenário estressado (300–450). Calibrar com *logs* reais do primeiro setor piloto |

Os cenários pedidos (100, 300, 500, 1.000 e 3.000 simultâneos) são tratados como **cenários de teste**, sendo 1.000 e 3.000 estresse extremo.

## 10.2 Modelo de carga do painel (somente *polling*, usuário ocioso com o painel aberto)

Cálculo a partir do código: `Layout` consulta `engine/status` a cada 15 s e `alerts` a cada 30 s; o `Dashboard` consulta `summary` a cada 15 s, `timeline` e `by-category` a cada 60 s. Isso dá **12 requisições por minuto por usuário** (≈ 0,2 req/s), cada uma com ao menos 1 consulta de usuário (filtro JWT).

| Usuários com painel aberto | Requisições/s (só polling) | Consultas SQL/s (estimativa) |
|---:|---:|---:|
| 100 | ≈ 20 | ≈ 77 |
| 300 | ≈ 60 | ≈ 230 |
| 500 | ≈ 100 | ≈ 385 |
| 1.000 | ≈ 200 | ≈ 770 |
| 3.000 | ≈ 600 | ≈ 2.300 |

A estimativa de ≈ 46 consultas por usuário por minuto soma: `summary` ×4 (7 consultas + usuário), `timeline` ×1, `by-category` ×1, `engine/status` ×4, `alerts` ×2. **Não inclui** buscas, downloads, reclassificações nem a varredura em memória do histórico de 14 dias. O `react-query` só atualiza com a aba em primeiro plano (padrão), o que alivia, mas não elimina.

**Leitura do modelo.** Para 100–300 usuários o ritmo é administrável **se** o pool e a consulta de *timeline* forem ajustados. Para 1.000+ o desenho atual (sem cache, pool padrão de 10 conexões, agregação em memória) é, no mínimo, de alto risco. A correção é barata (cache de 10–15 s + `GROUP BY` + SSE), por isso é prioridade V1.

## 10.3 Banco de dados

| Ponto | Avaliação |
|---|---|
| Modelagem | Simples e coerente; integridade referencial presente; **sem** auditoria, **sem** histórico de classificação, **sem** tabela de motores/jobs |
| Índices | Existem em `processed_at`, `status`, `category_id`, `relative_path`, `sha256`. **Faltam:** índice composto para as consultas de listagem (`status, processed_at`), índice parcial para `needs_review`, índice de texto (GIN) e `UNIQUE` em `sha256` quando a regra permitir |
| Paginação | Presente e limitada a 100 por página (`max-page-size`); `COUNT(*)` por requisição em tabela grande é custoso |
| N+1 | Não identifiquei N+1 relevante: `ManyToOne` eager de categoria é limitado ao número de categorias |
| Transações/concorrência | Ingestão idempotente, mas `findByEventId` + `save` sem tratamento da corrida (a violação de unicidade vira 409, e o motor trata 409 como definitiva; ver F-010) |
| Pool | Padrão (10); precisa ser dimensionado e monitorado |
| Migrações | Flyway com `ddl-auto: validate`: ótimo. Só existe a V1 |
| Backup/recuperação | Inexistente no projeto |
| Crescimento | `text_excerpt` ≤ 4.000 caracteres por documento (o DTO aceita 20.000): ≈ 4 GB por milhão de documentos só de texto; o PDF em disco é o grosso do armazenamento |

## 10.4 Processamento e automações

| Aspecto | Situação |
|---|---|
| Execuções simultâneas | Pool de *threads* configurável (1–16), só altera ao reiniciar |
| Idempotência | Boa no envio (eventId); frágil na janela reserva-de-hash/movimentação (F-002, F-003) |
| Retentativas | Ilimitadas, sem *backoff* e com bloqueio da fila inteira por mensagem ruim (F-010) |
| Cancelamento/priorização | Inexistentes |
| Recuperação de interrompidos | A varredura reprocessa arquivos na entrada, mas a quebra entre claim/move gera duplicata falsa (F-002) |
| Isolamento da aplicação principal | **Bom**: o OCR está em outro processo; operações pesadas não bloqueiam a API |
| Vazão medida | 0,96 doc/s (digital, 2 *workers*) e 0,26 doc/s (OCR, 1 vCPU) **no ambiente de teste fraco**. Em hardware real, calibrar |

**Ordem de grandeza (hipótese a validar):** com N *workers* e ~2–3 s de espera/validação por arquivo digital e ~4–8 s de OCR por página em CPU de servidor, 5 *workers* teriam teto aproximado entre 5.000 e 20.000 documentos digitais por dia por motor, e bem menos com documentos escaneados volumosos. O volume real de documentos/dia da empresa é a variável que decide se um motor basta; **ela precisa ser levantada**.

## 10.5 Plano de testes de carga (a executar em ambiente isolado, com dados sintéticos)

| Teste | Objetivo | Cenário | Critério |
|---|---|---|---|
| Carga | Comportamento esperado | 100, 300 e 500 usuários simulados com a mistura: 60% navegação/painel, 25% busca, 10% download, 5% reclassificação | Metas da seção 10.6 |
| Estresse | Achar o limite | 1.000 → 3.000 usuários virtuais, subindo em degraus | Degradação gradual, sem erro em cascata |
| Pico | Início de expediente | 0 → 500 usuários em 60 s | Sem erros 5xx; recuperação em minutos |
| Resistência | Vazamento de recursos | 300 usuários por 8–24 h | Memória e conexões estáveis |
| Concorrência | Integridade | 50 reclassificações simultâneas do mesmo documento; ingestão do mesmo `eventId` por 20 clientes; criação concorrente de categorias | Nenhuma perda/duplicidade |
| Recuperação | Falha controlada | Derrubar backend, banco e motor durante carga | Zero operação confirmada perdida; retomada automática |
| Lote | Ingestão massiva | 10.000 PDFs sintéticos (digitais e escaneados) na entrada | Vazão e latência por documento, fila limpa ao final |

Ferramentas: **k6** (cenários HTTP e metas como *thresholds* no CI), **Locust** (comportamento de usuário) e, para o motor, um gerador de PDFs (o repositório já tem `tests/pdfs.py` como ponto de partida). Banco **PostgreSQL real**, mesma versão da produção, com volume inicial de 1–5 milhões de linhas para a busca.

## 10.6 Metas de desempenho (desejadas, **não comprovadas**)

| Indicador | Meta desejada | Situação |
|---|---|---|
| Consultas comuns (listagem, detalhe, dashboard) | P95 ≤ 500 ms | Não medido |
| Escritas comuns (reclassificar, categorias, usuários) | P95 ≤ 1 s | Não medido |
| Busca por conteúdo | P95 ≤ 1,5 s em 1M docs (com índice de texto) | Não medido; hoje esperada pior sem índice |
| Taxa de erro sob carga esperada | < 0,1% | Não medido |
| Disponibilidade mensal | 99,9% (≈ 43 min de indisponibilidade/mês) | Inviável com instância única, sem *failover* e sem backups testados |
| Perda de operações confirmadas | Zero | Há janelas de perda/mistura (F-002, F-003, F-010) |
| Processamento de documento (digital) | P95 ≤ 60 s da chegada à disponibilidade no painel | A calibrar; o ciclo da outbox leva até 30 s |
| Processamento de documento (OCR) | P95 a definir por página/DPI | A calibrar em hardware real |
| RPO / RTO | RPO ≤ 15 min, RTO ≤ 1 h | Não existe estratégia hoje |

## 10.7 Disponibilidade e recuperação

| Falha | Comportamento atual |
|---|---|
| Reinício do motor | Retoma: varredura inicial, outbox em SQLite. **Exceção:** F-002 |
| Backend fora | Boa: outbox acumula e retoma. Porém `401/403` (chave errada) também fica em fila infinita |
| Banco fora | Backend falha nas requisições; o motor segue guardando na outbox |
| Perda do volume de estado do motor (`docflow_engine_state`) | Perde hashes e outbox: duplicatas deixam de ser detectadas e eventos não enviados se perdem |
| Perda do volume de dados | Perda dos PDFs; **não há backup definido** |
| Falha de OCR | Documento marcado com nota; vai para `GERAL` |
| Backend único | Ponto único de falha; sem balanceador |
| Alertas externos | Inexistentes: só o painel |

## 10.8 Crescimento futuro (5.000, 10.000, 20.000)

| Escala | Impacto principal | Ação preventiva |
|---|---|---|
| 5.000 | Pool/polling e administração de usuários | Cache + SSE, índices, importação de usuários/SSO |
| 10.000 | Tabela `document` na casa de milhões, busca, volume de disco | Busca `tsvector`, particionamento por mês, armazenamento de objetos, 2 instâncias do backend, réplica de leitura |
| 20.000 | Vários scanners/unidades, volume de jobs | Múltiplos motores com identidade própria e fila em Postgres; revisar OpenSearch se a busca exigir |

## 10.9 Conclusão da seção

- **Capacidade atual identificável:** adequada a um piloto (dezenas de usuários, um motor, volume baixo/médio). **Não comprovada** para 100 usuários simultâneos ou mais.
- **Gargalos prováveis:** agregação em memória do dashboard, *polling*, pool padrão, busca sem índice, motor único, espera de estabilidade por arquivo.
- **Riscos:** F-001, F-002, F-003, F-010, F-011, F-013, F-020.
- **Necessidades de infraestrutura:** ver seção 15.
- **Roadmap de escalabilidade:** V1 (cache/índices/pool/medição), V2 (busca, SSO, múltiplas instâncias), V4 (multi-motor/multi-unidade).

# 11. Escalabilidade (resumo técnico)

| Dimensão | Hoje | Limite identificado |
|---|---|---|
| Horizontal (backend) | Quase stateless | Bloqueio de login em memória, agendador sem trava; resolvíveis em dias |
| Vertical (motor) | Até 16 *workers* por processo | CPU/OCR e fila ilimitada; precisa de limites e métricas |
| Armazenamento de documentos | Volume único compartilhado | Sem versionamento, sem criptografia, sem replicação; migrar para abstração de storage |
| Banco | PostgreSQL único | Sem réplica, sem particionamento, sem backup definido |
| Cache | Nenhum | Dashboard e usuário autenticado são candidatos óbvios |
| Containers | Compose em um host | Sem limites de CPU/memória, sem políticas de reinício além de `unless-stopped` |

# 12. Experiência do usuário e interface

Avaliação feita **pelo código** (não abri a interface em navegador). Para o uso diário de setores diferentes:

**Pontos positivos.** Navegação enxuta (5 telas), filtros persistidos na URL (`useSearchParams`, o que permite compartilhar buscas), *debounce* de 350 ms na busca, `keepPreviousData` na paginação, pré-visualização do PDF em painel lateral sem sair da lista, mensagens de erro traduzidas (`errorMessage`), estados de carregamento e vazios tratados, fechamento por Esc, `role="dialog"` e `aria-label` no *drawer*.

**Oportunidades com justificativa de produtividade/erro** (não estéticas):

| Oportunidade | Por quê |
|---|---|
| **Ações em lote** na fila de revisão (selecionar vários e reclassificar) | Hoje cada documento exige abrir o painel e aplicar um a um; é o fluxo repetitivo que mais consome tempo |
| **Mostrar *por que* foi classificado** (palavras casadas já existem na resposta) e **destacar o trecho** na busca | Acelera a decisão do revisor e a confiança na busca |
| **Confirmar ações destrutivas ou de impacto de acesso** (excluir categoria, trocar `restricted`, reclassificar para fora de restrita) com resumo do efeito | Reduz erros de alto impacto (F-004) |
| **Filtrar a lista de categorias** exibida a cada perfil | Evita vazamento de metadados (F-022) e ruído |
| **Paginação, busca e filtro na tela de Usuários**; importação em lote | Inviável administrar milhares de contas sem isso |
| **Tela de mensagens rejeitadas / fila do motor** | Torna visível o que hoje é invisível (F-010) |
| **Acessibilidade:** gerenciamento de foco no *drawer*, contraste e teclado verificados com ferramenta (axe/Lighthouse) | **Não avaliado em execução**; recomenda-se auditoria antes de uso corporativo amplo |
| **Bundle de 714 KB** em uma peça | `React.lazy` por rota; só relevante em redes lentas |

# 13. Infraestrutura, DevOps e observabilidade

| Área | Situação | Lacuna |
|---|---|---|
| Ambientes | Desenvolvimento (H2/Vite) e "produção" via Compose | Não há homologação; mesma imagem sem parâmetros por ambiente |
| Segredos | Variáveis de ambiente; Compose exige as obrigatórias | Sem gestor de segredos, sem rotação, `.env` em disco |
| Contêineres | Usuário sem privilégio (UID 10001), *healthchecks* no backend e motor, `depends_on` com condição | `nginx` roda como root; sem *healthcheck* no frontend; imagens sem *digest* fixo; sem limites de recursos; backend empacota com `-DskipTests` |
| CI | GitHub Actions executa testes (motor, backend, `npm run build`) | Sem lint, SAST, scan de dependências/imagens, cobertura, publicação de imagem, deploy, nem *rollback*; **a confiança no CI do backend é inexistente até ele ter rodado verde pelo menos uma vez** |
| Observabilidade | Logs em texto; motor com métricas opcionais (desligadas) | Backend sem métricas (apenas `health,info`), sem logs estruturados, sem *correlation id*, sem alertas externos, sem painéis; **monitorar** fila da outbox, mensagens `dead`, latência de OCR, conexões do pool, idade do último heartbeat |
| Continuidade | Nenhuma | Sem backup do PostgreSQL, do volume de PDFs e do estado do motor; sem *runbooks*; sem teste de restauração |
| TLS | Ausente (README manda usar proxy reverso) | Obrigatório para uso corporativo; credenciais e tokens hoje trafegam em HTTP puro |

**O que implementar para administrar profissionalmente:** TLS e proxy reverso; backups automáticos com **teste mensal de restauração**; Prometheus + Grafana + alertas (e-mail/Teams); logs JSON centralizados; esteira com SAST/dependências/imagens; imagens versionadas com *digest*; *runbooks* de incidente (motor offline, disco cheio, fila travada, perda de banco).

# 14. Governança e proteção de dados

| Requisito | Situação | Comentário |
|---|---|---|
| Papéis e permissões | 3 papéis fixos; restrição por categoria é booleana | Insuficiente para "Operador de RH vê RH, Operador fiscal não": faltam grupos/permissões por categoria |
| Menor privilégio | Parcial | Operador reclassifica **qualquer** documento (F-004) |
| Rastreabilidade | **Ausente** (F-008) | Ver F-008 |
| Histórico de alterações | Só o último `reclassified_by` | Sem valor anterior, sem data |
| Trilha resistente a alteração | Ausente | Recomendar tabela somente-inserção e exportação periódica para armazenamento imutável |
| Retenção/descarte | Só arquivamento por idade (F-035) | Falta tabela de temporalidade por categoria, bloqueio legal e descarte com aprovação |
| Exportação/direitos do titular | Ausente | Sem como localizar todos os documentos de uma pessoa (LGPD art. 18) nem registrar atendimento |
| Minimização | Fraca | Trecho de texto integral de 4.000 caracteres para todas as categorias; nomes de arquivo derivados do conteúdo (F-017) |
| Segregação | Só por flag em categoria | Ver A4/F-001 |
| Integridade documental | SHA-256 registrado | Sem verificação periódica, sem carimbo de tempo, sem assinatura |
| Criptografia em repouso | Ausente (declarado no README) | Necessário para categorias sensíveis |
| Logs operacionais × auditoria de negócio | Apenas logs operacionais | Devem ser separados |

Em termos de LGPD: o sistema processa potencialmente **dados pessoais e sensíveis** (holerites, atestados médicos) e deve ter, no mínimo: controle de acesso sem contornos, registro das operações, retenção definida, minimização do texto indexado e criptografia. **Estes requisitos não estão atendidos hoje.** Recomenda-se a revisão do DPO/jurídico antes da ampliação.

# 15. Custos operacionais e viabilidade

**Não há dados suficientes para estimar custos reais, e não inventarei preços.** Apresento o dimensionamento conceitual e as variáveis que precisam ser levantadas.

## 15.1 Dimensionamento conceitual

| Perfil | Topologia sugerida | Observações |
|---|---|---|
| **Pequena operação** (piloto de um setor, dezenas de usuários) | 1 servidor (ou VM) com Compose: PostgreSQL, backend, nginx, motor; disco para PDFs; backup diário para outro local; TLS | O que o projeto suporta hoje, **após** as correções P0/P1 |
| **Intermediária** (várias áreas, centenas de usuários) | VM de aplicação (backend + nginx), **PostgreSQL separado com backup**, VM/serviço de motor com CPU dedicada, armazenamento de arquivos separado, monitoramento | Cache + índices + pool dimensionado |
| **3.000 funcionários** | 2 instâncias do backend atrás de um balanceador, PostgreSQL gerenciado com *standby* e backup/PITR, 2+ motores (ou 1 motor com mais *workers*, conforme volume), armazenamento de objetos ou NAS redundante, Prometheus/Grafana, logs centralizados | Dimensionamento final **depende do volume diário** e do % de escaneados |
| **10.000 funcionários** | Mais instâncias, réplica de leitura, particionamento de `document`, busca dedicada se o Postgres não bastar, múltiplos motores por unidade, fila persistente | Revisar necessidade de multiempresa/multiunidade |

## 15.2 Variáveis a levantar para estimar custo real

Documentos por dia e por mês (digitais × escaneados); páginas médias; tamanho médio do PDF; retenção (anos); número de scanners/unidades; usuários ativos por dia e simultâneos no pico; exigência de disponibilidade (SLA) e de recuperação (RPO/RTO); nuvem × *on-premises*; custos de licença de banco/Backup/monitoramento já existentes na empresa; horas de operação disponíveis (custo de pessoal tende a superar o de servidor neste porte).

## 15.3 Comparação de alternativas com impacto de custo

| Decisão | Opção simples | Opção pesada | Recomendação |
|---|---|---|---|
| Busca | PostgreSQL `tsvector` + `unaccent` | OpenSearch/Elasticsearch | Simples até haver evidência de limite; evita cluster extra e seu custo operacional |
| Fila | Tabela de jobs no PostgreSQL | RabbitMQ/Kafka | Simples; migrar só com volumes muito maiores |
| Orquestração | Compose + 2 VMs/instâncias | Kubernetes | Compose/VMs: custo de equipe e plataforma de K8s não se paga neste porte |
| OCR | Tesseract local | Serviço de documentos em nuvem | Local por LGPD e custo; avaliar nuvem apenas para extração de campos, após análise de privacidade |
| Autenticação | SSO corporativo (OIDC/SAML) | Gerir 3.000 contas locais | **SSO**: reduz custo de administração e risco |


# 16. Lista completa de correções

Convenções: **Evidência** usa os rótulos da seção 1.1 (*exec* = executado, *lido* = confirmado por leitura, *prov.* = provável, *pot.* = risco potencial). Arquivos do backend ficam sob `backend/src/main/java/com/docflow/`. Correções obrigatórias estão separadas de funcionalidades opcionais, que ficam no roadmap.

## P0 — Emergencial

| ID | Problema | Arquivo / localização | Evidência | Impacto | Solução |
|---|---|---|---|---|---|
| **F-001** | Duplicata, quarentena e falha entram como `GERAL` e deixam de ser restritas; o PDF é servido a Leitores | `engine/pipeline.py:154-178`; `service/DocumentService.java:86-92`; `service/DocumentSpecs.java:50-52` | lido | Exposição de dado pessoal (RH) ao perfil menos privilegiado | Herdar a restrição do original (categoria no registro de hash); negar por padrão quando categoria desconhecida; negar `/file` a Leitores fora de `PROCESSED/ARCHIVED` não restritos |

## P1 — Alta prioridade

| ID | Problema | Arquivo / localização | Evidência | Impacto | Solução |
|---|---|---|---|---|---|
| **F-002** | Hash reservado antes de mover: queda entre as duas etapas faz o arquivo virar "duplicata de si mesmo" | `engine/pipeline.py:127-136`; `state.py:77-91` | **exec (E1)** | Documento fora do fluxo, sem classificação; relatório e painel incorretos | Reserva em dois estados (`claimed` → `committed`) e reconciliação na partida; marcar `claimed` antigo sem arquivo de destino como retomável |
| **F-003** | Falha após mover e antes de reportar deixa arquivo arquivado sem evento ao backend | `engine/pipeline.py:131-152`, `163-167` | lido | Documento invisível no painel; hash "queimado" | Gravar a intenção na outbox **antes** de mover (ou numa transação SQLite única com o claim), e reconciliar na partida arquivos sem evento |
| **F-004** | Excluir ou desrestringir categoria restrita expõe documentos; Operador reclassifica qualquer documento sem trava | `service/CategoryService.java:49-79`; `service/DocumentService.java:60-68` | lido | Exposição e alteração de acesso sem registro | Bloquear exclusão de categoria restrita com documentos; mudanças de restrição e saída de categoria restrita só por ADMIN; auditar |
| **F-005** | Bloqueio de login por usuário: DoS contra qualquer conta e "reset" ao passar de 10.000 chaves | `service/LoginAttemptService.java:39-48`; `service/AuthService.java:37-46` | lido | Força bruta liberada sob ataque; conta de admin bloqueável por terceiros | Limites por (usuário, IP confiável) e por IP, atraso progressivo, expulsão LRU, desbloqueio por ADMIN, persistência se houver 2+ instâncias |
| **F-006** | Cabeçalhos de segurança (CSP etc.) não se aplicam em `/` e `/assets/` | `frontend/nginx.conf:12-15` vs `28-37` | lido | Sem CSP onde a SPA é servida; JWT em `localStorage` exposto a XSS futuro | `include` dos cabeçalhos em todas as `location`; HSTS com TLS; `no-store` na API |
| **F-007** | Pillow 11.3.0 com 76 vulnerabilidades e teto `<12` | `engine/requirements.txt`; `pip-audit` | **exec** | Processamento de arquivos de origem externa com biblioteca vulnerável | Subir para versão corrigida, fixar *lockfile*, `pip-audit` no CI |
| **F-008** | Sem trilha de auditoria | `db/migration/V1__init.sql` (ausência) | lido | Impossível rastrear acesso/alteração; descumpre exigência de registro da LGPD | Tabela `audit_event` somente-inserção + aspect nos serviços + permissões de banco restritas |
| **F-009** | JWT de 8 h em `localStorage`, sem revogação e sem invalidar em troca de senha | `frontend/src/api/client.ts`; `security/JwtService.java`; `AuthService.changePassword` | lido | Sessão roubada continua válida após troca de senha | `jti` + versão de credencial; *access* curto + *refresh* `httpOnly`; encerrar sessões |
| **F-010** | Outbox: mensagem com erro persistente bloqueia a fila; mensagens rejeitadas somem; 401/403 reenviam para sempre | `engine/outbox.py:30-50`; `api_client.py:50-63` | **exec (E3)**; lido | Documentos param de chegar ao painel sem aviso | Limite de tentativas com *backoff*, *dead letter* visível (métrica, alerta e tela), alerta imediato em 401/403, 409 de `eventId` repetido tratado como sucesso |
| **F-011** | Dashboard lê todas as linhas do período em memória e há *polling* sem cache | `repository/DocumentRepository.java:55`; `service/DashboardService.java:56-82`; `Layout.tsx`, `Dashboard.tsx` | lido | Carga cresce com documentos × usuários; risco de saturar pool de 10 conexões | `GROUP BY` no banco, cache de 10–15 s, cache do usuário no filtro JWT, SSE/intervalo maior, pool dimensionado |
| **F-012** | Backend sem evidência de execução: nunca compilado por quem o escreveu (admitido), `target/` sem relatórios de teste, imagem empacotada com `-DskipTests` | `docs/ANALISE_E_ROADMAP.md §5`; `backend/Dockerfile`; `backend/target` | lido | Qualquer afirmação sobre o backend é não verificada | Rodar `mvn verify` no CI, tornar o *build* da imagem dependente dele, publicar relatório de testes |
| **F-013** | Rotinas diárias (arquivamento, relatório) rodam no laço do *heartbeat* | `engine/app.py:112-130, 265-280`; `retention.py` | lido (tempo não medido) | Alerta falso de "motor offline" e atraso na entrega durante arquivamento | Mover rotinas para *thread* própria; `outbox` em lote para eventos de arquivamento |
| **F-014** | "Confiança" é fatia relativa; uma palavra-chave dá 1,0; acesso restrito depende do acerto da classificação | `engine/classifier.py:96-109`; `pipeline.py:140` | **exec (E2)** | Fila de revisão não enxerga evidência fraca; erro vira exposição | Confiança composta (evidência absoluta + margem sobre a 2ª categoria); limiar mínimo de pontos; categorias restritas exigem confirmação humana antes de qualquer visibilidade |

## P2 — Prioridade intermediária

| ID | Problema | Local | Evidência | Impacto | Solução | Critério de conclusão |
|---|---|---|---|---|---|---|
| F-015 | OCR/conversão sem *timeout* ou limite de memória/páginas decodificadas | `engine/ocr.py:60-115` | pot. | Um PDF patológico trava um *worker* | `timeout` no Tesseract/Poppler, limite de pixels, subprocesso isolado | PDF malformado de teste não excede o limite de tempo |
| F-016 | Pastas do painel sem validação; categoria vinda do backend usada como segmento de caminho no motor | `web/dto/SettingsDto.java`; `engine/settings.py:86-90`; `pipeline.py:124` | lido | Administrador (ou backend comprometido) pode apontar o motor para caminhos arbitrários | Validar contra raiz permitida e `..`; sanear nomes de categoria no motor | Teste com `../` e caminho absoluto fora da lista recusado |
| F-017 | Texto de até 4.000 caracteres em claro para todas as categorias; nomes de arquivo derivados do conteúdo | `pipeline.py:151`; `ocr.build_title` | lido | Dado pessoal em banco e nome de arquivo; amplia impacto de F-001 | Não indexar/guardar texto em categorias restritas (ou criptografar); título neutro para essas categorias | Categoria restrita sem `text_excerpt` legível |
| F-018 | Busca `LIKE %q%` em `TEXT` sem índice; ordenação por qualquer propriedade | `service/DocumentSpecs.java:28-33`; `DocumentController` | prov. | Latência degrada com milhões de linhas | `tsvector` + `unaccent` + GIN; lista branca de colunas de ordenação | P95 da busca dentro da meta em 1M de linhas |
| F-019 | Administração de usuários inviável em escala: lista sem paginação, sem importação, sem SSO/MFA, senha só com mínimo de 8 | `UserController.list`; `UserDtos`; `UsersPage.tsx` | lido | Custo operacional e risco de credenciais fracas | OIDC/SAML, política de senha, MFA para ADMIN, paginação/busca, importação CSV | Login via SSO; ADMIN com MFA |
| F-020 | Estado local ao processo: bloqueio de login, `@Scheduled` sem trava, `engine_state` único, hashes no SQLite do motor | `LoginAttemptService`; `EngineWatchdog`; `V1__init.sql`; `state.py` | lido | Impede 2+ backends e múltiplos motores | ShedLock (ou tabela), contador de login compartilhado, tabela `engine` e dedupe consultando o backend | 2 instâncias do backend sem alertas duplicados |
| F-021 | `version` de configuração e `pending_commands` com leitura-modificação-escrita | `SettingsService.java:52,59-64`; `EngineService.java:94-125` | lido | Perda de comando ou versão repetida em edições simultâneas | `@Version`/`UPDATE … SET version = version + 1`; tabela de comandos | Teste concorrente sem perda |
| F-022 | `GET /api/categories` expõe palavras-chave e `restricted` a todos os perfis | `web/CategoryController.java:23-26` | lido | Mapa de áreas sensíveis | Resposta reduzida para Leitor | Leitor não vê palavras-chave |
| F-023 | Tabelas sem expurgo: `alert`, `events`, `fingerprints`, outbox `dead` | `AlertService`; `state.py` | lido | Crescimento ilimitado | Política de retenção por tabela e *job* de limpeza | Tamanho estável em teste de resistência |
| F-024 | Observabilidade insuficiente: backend sem métricas, logs em texto, motor sem métricas por padrão | `application.yml` (`health,info`); `metrics.py` | lido | Operação às cegas | Micrometer + Prometheus; logs JSON; painéis e alertas | Painéis com fila, erros, latência, pool, idade do heartbeat |
| F-025 | Sem backup, restauração, RPO/RTO ou *runbooks* | repositório | lido | Perda definitiva possível | Backups do PostgreSQL, do volume de PDFs e do estado do motor; teste de restauração mensal | Restauração completa demonstrada |
| F-026 | Dependências e imagens desatualizadas/sem *lockfile* de Python; `npm audit` com 5 achados | `pom.xml`; `requirements.txt`; `package.json` | **exec** (npm/pip) | Superfície evitável | Atualizar Spring Boot/react-router/vite/axios; Dependabot/Renovate; fixar *digests* | Scans do CI sem altas |
| F-027 | Perfil `dev` no JAR com credenciais conhecidas; senha de banco padrão; chave `change-me`; banco H2 no ZIP | `application-dev.yml`; `application.yml`; `engine/config.yaml` | lido | Subida acidental com credenciais conhecidas | Recusar padrões fracos; impedir `dev` com PostgreSQL; remover dados do pacote | Subida falha com valores padrão |
| F-028 | `nearest_fingerprint` lê todas as impressões a cada documento sob *lock* global | `state.py:114-123` | **exec (E4: 0,14 s a 200 mil)** | Cresce linearmente com o acervo | Índice por *bandas* (LSH) ou comparação no PostgreSQL | Tempo por documento estável em 1M |
| F-029 | `wait_until_stable` ≥ 2 s por arquivo e fila sem limite, com reenfileiramento a cada varredura | `validators.py:25-48`; `app.py:208-222` | **exec (E5)** | Teto de vazão artificial e memória crescente | Verificar estabilidade sem ocupar *worker* (mtime mínimo); deduplicar fila | 10.000 arquivos sem fila duplicada |
| F-030 | Compose sem limites de recursos, TLS, *healthcheck* no frontend, nginx root | `docker-compose.yml`; `frontend/Dockerfile` | lido | Consumo descontrolado; exposição em HTTP | Limites, TLS, `nginx-unprivileged`, *healthcheck* | Verificações de configuração no CI |
| F-036 | Evento de arquivamento sem documento correspondente é ignorado em silêncio | `service/DocumentIngestService.java:68-74` | lido | Divergência entre disco e banco | Responder 404 (para entrar em *dead letter* visível) e reconciliação periódica | Divergência detectada em relatório |

## P3 — Baixa prioridade

| ID | Problema | Local | Evidência | Solução |
|---|---|---|---|---|
| F-031 | ZIP com `.venv`, `node_modules`, `target`, `__pycache__`, bancos de estado e H2, log e caminho local do desenvolvedor | raiz do ZIP | **exec** | Gerar pacotes por `git archive`; manter `.gitignore`/`.dockerignore` |
| F-032 | Documentação divergente: README diz 50 testes (a suíte tem 128: 127 passam, 1 ignorado); `engine/README.md` é cópia do README raiz com logo quebrado; versões 3.0.0 (backend/frontend) × 3.1.0 (motor); sem `LICENSE` | README; `engine/README.md`; `pom.xml`; `version.py` | **exec** | Unificar versão, escrever README do motor, adicionar licença |
| F-033 | Organizador de arquivos pessoais embutido no motor corporativo, ativo por padrão em instalações sem Docker (em simulação) | `engine/organizer*.py`, `organizar.py`, `organizer.yaml`, `app.py:162-176` | lido | **Remover do motor** e manter como projeto separado; no mínimo, desativar por padrão e documentar |
| F-034 | Frontend sem testes, bundle único de 714 KB, acessibilidade não auditada | `frontend/` | **exec** (build) | Vitest + Playwright, `React.lazy`, auditoria axe |
| F-035 | "Retenção" só arquiva por `mtime`; não há descarte nem política por categoria | `engine/retention.py` | lido | Tabela de temporalidade por categoria, bloqueio legal, descarte com aprovação (V2) |

**Fichas dos itens P0/P1 (dependências, riscos, testes e critério de conclusão)**

| ID | Dependências | Riscos de implementação / regressões | Testes necessários | Critério de conclusão |
|---|---|---|---|---|
| F-001 | F-014 (classificação); F-008 (auditar) | Mudar contrato do payload (motor ↔ backend); duplicatas antigas precisam de migração de dados | Integração por perfil × status; migração em base de teste | Leitor recebe 403 em listagem/detalhe/arquivo para qualquer status ligado a categoria restrita |
| F-002 | — | Alterar o esquema do SQLite do motor (migração local) | Teste que simula `kill -9` entre cada etapa | Reprocessar após queda nunca gera falso `DUPLICATE` |
| F-003 | F-002 | Mudança de ordem pode duplicar eventos; já é idempotente por `eventId` | Teste de falha injetada em cada etapa | Todo arquivo movido tem evento na outbox |
| F-004 | F-008 | Fluxos existentes de administradores mudam | Matriz de permissões; exclusão com/sem documentos | Operações bloqueadas/permitidas conforme regra e auditadas |
| F-005 | F-006 (IP confiável) | Bloquear usuários legítimos atrás de NAT | Teste de inundação e de atraso progressivo | 10.001 chaves não liberam alvo; admin não é bloqueável por terceiros |
| F-006 | — | Quebrar carregamento de *assets* com CSP rígido | `curl -I` por rota; navegação manual | 4 cabeçalhos presentes em `/`, `/assets/*`, `/api/*` |
| F-007 | — | Mudança de comportamento do Pillow | 127 testes do motor + OCR real | `pip-audit` sem altas/críticas |
| F-008 | — | Volume de escrita; PII em eventos | Percorrer todas as ações sensíveis | Evento por ação; `UPDATE/DELETE` negado |
| F-009 | F-006 | Migrar o front para cookie exige proteção CSRF | Token antigo recusado após troca de senha | Revogação efetiva; expiração curta |
| F-010 | F-024 | Reprocessar mensagens mortas antigas | Mensagem venenosa não bloqueia fila; alerta em 401/403 | Fila flui; tela mostra rejeitadas |
| F-011 | — | Dados do cache levemente defasados | k6: 300 usuários, P95 ≤ 500 ms | Meta atingida com pool monitorado |
| F-012 | — | Testes podem revelar defeitos novos | `mvn verify` verde no CI | Relatório de testes publicado em todo PR |
| F-013 | — | Concorrência com a outbox | Arquivamento de 100 mil arquivos sem *heartbeat* atrasado | Heartbeat estável durante rotinas |
| F-014 | — | Mudar limiares altera comportamento de revisão | Conjunto rotulado de documentos | Precisão/revocação medidas; restritas sempre revisadas |

# 17. Roadmap de evolução

O roadmap abaixo respeita o propósito do produto (digitalizar, classificar, arquivar, buscar e **auditar** documentos). Funcionalidades que exigem mudar o propósito estão em "ficam fora".

## V1 — Consolidação técnica (base confiável)

| Campo | Conteúdo |
|---|---|
| **Objetivo** | Fechar P0/P1, comprovar o backend e medir capacidade |
| **Problemas resolvidos** | F-001 a F-014, parte de F-015, F-024 (métricas mínimas), F-025, F-027, F-031 a F-033 |
| **Funcionalidades** | Auditoria de negócio; fila de mensagens rejeitadas visível; ações em lote de revisão; TLS e cabeçalhos |
| **Melhorias técnicas** | `mvn verify` e Testcontainers (PostgreSQL) no CI, *lockfiles*, cache do dashboard, `GROUP BY`, índices, pool dimensionado, backup e restauração testados, primeiros testes de carga (100–300 usuários) |
| **Justificativa de negócio** | Sem isto o sistema não pode custodiar documentos de RH nem ser auditado |
| **Complexidade** | Média |
| **Dependências** | Ambiente de homologação com PostgreSQL, definição de volumes e de DPO |
| **Riscos** | Descobrir novos defeitos ao rodar o backend pela primeira vez; migração de dados de duplicatas antigas |
| **Esforço relativo** | **G** (equipe pequena: aproximadamente 6–10 semanas, estimativa a validar após levantamento) |
| **Critérios de conclusão** | Seção 21 (itens C1–C12) |
| **Fica fora** | Novas integrações, IA, multiempresa, upload manual |

## V2 — Maturidade funcional e profissionalização

| Campo | Conteúdo |
|---|---|
| **Objetivo** | Tornar o produto administrável em escala e útil no dia a dia |
| **Problemas resolvidos** | F-016 a F-023, F-026, F-028 a F-030, F-034 a F-036 |
| **Funcionalidades** | SSO (OIDC/SAML) e MFA; permissões por grupo/categoria; busca de verdade (`tsvector`, destaque); upload manual com varredura de malware; notificações por e-mail/Teams; relatórios exportáveis; retenção/descarte por categoria com bloqueio legal; extração de campos (CNPJ, NF, valor) com validação |
| **Melhorias técnicas** | Armazenamento abstrato (S3/MinIO ou NAS), 2 instâncias do backend, SSE, tabela de jobs e identidade por motor, observabilidade completa, testes E2E |
| **Justificativa** | Reduz trabalho manual (revisão, busca), custo de administração (SSO) e risco jurídico (retenção/auditoria) |
| **Complexidade** | Alta |
| **Dependências** | V1 concluída; decisão sobre provedor de identidade da empresa |
| **Riscos** | Upload web amplia a superfície de ataque (exige validação rigorosa); mudança de armazenamento |
| **Esforço relativo** | **G/GG** |
| **Critérios de conclusão** | 500 usuários simultâneos dentro das metas; SSO ativo; restauração de backup demonstrada; auditoria exportável |
| **Fica fora** | Workflow de aprovação genérico, IA generativa, multiempresa |

## V3 — Expansão e inteligência

| Campo | Conteúdo |
|---|---|
| **Objetivo** | Aumentar valor sobre o dado, **onde houver problema medido** |
| **Funcionalidades** | Aprendizado com as correções humanas (classificador supervisionado como segunda opinião, **modelo local**); PDF pesquisável (camada de texto); duplicata por conteúdo com comparação lado a lado; workflows simples de aprovação por categoria (ex.: NF → conferência); indicadores gerenciais; webhooks/API de saída para ERP |
| **Problemas resolvidos** | Taxa de revisão manual, busca dentro do PDF, integração com sistemas da empresa |
| **IA: quando faz sentido** | Só com taxa de erro de classificação medida no V1/V2 e custo de revisão que justifique; modelos locais por LGPD; avaliar precisão em conjunto rotulado antes de ligar |
| **Complexidade / esforço** | Alta / **G** |
| **Dependências** | Dados de correção acumulados; V2 |
| **Riscos** | IA classificar errado categorias restritas (mitigação: nunca alterar visibilidade sem confirmação humana); custo computacional |
| **Fica fora** | Resumo/geração de texto sobre documentos sem requisito claro |

## V4 — Escalabilidade e expansão estratégica

| Campo | Conteúdo |
|---|---|
| **Objetivo** | Operar várias unidades/empresas e crescer sem reconstrução |
| **Funcionalidades** | Múltiplos motores com fila e dedupe global; multiunidade/multiempresa (separação de dados); API pública documentada; alta disponibilidade (réplica, *failover*); administração avançada |
| **SaaS** | **Não é obrigatório.** Só faz sentido se houver decisão comercial de vender a terceiros; para uso interno, multiunidade basta |
| **Complexidade / esforço** | Muito alta / **GG** |
| **Riscos** | Isolamento de dados entre empresas (testes de vazamento entre locatários), custo de suporte |
| **Fica fora** | Marketplace, personalização de processo arbitrária por cliente |

# 18. Oportunidades de evolução do produto

| Funcionalidade | Problema resolvido | Público | Benefício | Complexidade | Prioridade | Versão | Classificação |
|---|---|---|---|---|---|---|---|
| Auditoria de negócio exportável | "Quem viu/alterou?" | Jurídico, RH, auditoria | Conformidade LGPD | M | Crítica | V1 | Melhoria técnica / estratégica |
| Ações em lote na revisão | Reclassificar um a um | Operadores | Horas economizadas por semana | P | Alta | V1 | Melhoria operacional |
| Tela de rejeitadas/fila do motor | Falhas invisíveis | Admin/TI | Confiança operacional | P | Alta | V1 | Melhoria operacional |
| Simulador de regras no painel | Ajustar palavras às cegas | Admin | Menos erro de classificação | P | Média | V2 | Evolução natural |
| SSO/MFA | Gerir 3.000 contas | TI | Segurança e custo | M | Alta | V2 | Funcionalidade estratégica |
| Permissão por grupo/categoria | RBAC fino | RH, Fiscal | Segregação real | M | Alta | V2 | Evolução natural |
| Busca com destaque (`tsvector`) | Encontrar o documento certo | Todos | Principal valor do produto | M | Alta | V2 | Evolução natural |
| Upload manual com antivírus | Documentos que não passam pelo scanner | Todos | Cobertura | M | Média | V2 | Evolução natural |
| Notificação (e-mail/Teams) de alertas | Alerta que ninguém vê | TI | Resposta rápida | P | Média | V2 | Melhoria operacional |
| Retenção por categoria + bloqueio legal | Temporalidade documental | Jurídico | Conformidade | M | Alta | V2 | Funcionalidade estratégica |
| Extração de campos (CNPJ, NF, valor) | PDF → dado pesquisável | Fiscal | Automação de conferência | M | Média | V2/V3 | Funcionalidade estratégica |
| PDF pesquisável (OCRmyPDF) | Ctrl+F no arquivo | Todos | Qualidade do arquivo | M | Média | V3 | Evolução natural |
| Aprendizado com correções | Erros recorrentes | Operadores | Menos revisão | M | Média | V3 | Funcionalidade estratégica |
| Workflow de aprovação genérico | Vira plataforma de processos | — | — | G | Baixa | — | **Possível desvio de escopo** |
| Organizador de arquivos do PC | Pessoal | Desenvolvedor | Nenhum para a empresa | — | — | Remover | **Possível desvio de escopo** |

# 19. Avaliação de maturidade

Notas de 0 a 10. Onde não houve evidência suficiente, isso está dito e a nota é **provisória**.

| Dimensão | Nota | Justificativa técnica |
|---|:-:|---|
| Arquitetura | 6,5 | Separação certa (motor/API/painel), outbox e idempotência; limita-se por volume compartilhado, motor único, acoplamento classificação→acesso |
| Organização do código | 7,0 | Pacotes claros, nomes consistentes, comentários úteis; o código do organizador pessoal polui o motor |
| Segurança | 4,0 | Boas bases (BCrypt, chave em tempo constante, *path traversal*), mas contorno de restrição (P0), bloqueio de login falho, CSP ineficaz, sem auditoria, dependência vulnerável |
| Qualidade da implementação | 6,5 | Motor sólido; janelas de integridade (F-002/003/010) e backend não verificado |
| Funcionalidade | 6,0 | Núcleo funciona e é útil; faltam recursos de empresa (SSO, lote, busca forte, auditoria, retenção) |
| Banco de dados | 5,0 | Modelagem simples e coerente, Flyway; faltam índices de apoio, auditoria, particionamento, backup; testado só em H2 |
| Desempenho | 4,0 *(provisória)* | Sem medições do backend; estrutura de consumo ineficiente (F-011, F-018) |
| Escalabilidade | 3,5 *(provisória)* | Motor único, sem cache, estado local; não comprovada |
| Testes | 5,5 | Motor excelente (127 passando); backend com 19 testes não executados aqui; frontend sem testes |
| Documentação | 6,0 | README e roadmap honestos e detalhados; divergências (50 vs 128 testes, versões, README do motor duplicado) |
| Infraestrutura | 4,0 | Compose razoável; sem TLS, backups, limites, deploy, *runbooks* |
| Observabilidade | 3,0 | Logs em texto; métricas só no motor e desligadas |
| Governança | 3,0 | Sem auditoria, retenção, direitos do titular, RBAC fino |
| Experiência do usuário | 6,5 *(pelo código)* | Interface enxuta e coerente; falta lote, destaque, confirmações; acessibilidade não auditada |
| Manutenibilidade | 7,0 | Código curto e legível; testes do motor protegem mudanças |
| Confiabilidade | 4,5 | Outbox e retomada boas; janelas de perda/duplicidade e fila bloqueável |

**Nota geral: 5,0 / 10** (média simples ≈ 5,2, ajustada para baixo pelo peso de segurança e governança para um sistema que guarda dados de RH).

- **Principais pontos fortes:** motor testado e bem pensado; idempotência e outbox; documentação honesta sobre limitações; escolhas básicas de segurança acertadas.
- **Principais fragilidades:** controle de acesso contornável; ausência de auditoria; capacidade e backend não comprovados; operação (backup/TLS/observabilidade) inexistente.
- **Riscos:** exposição de dados pessoais; perda/mistura silenciosa de documentos; indisponibilidade sob carga; dependência de um motor e uma instância.
- **Maturidade atual:** protótipo avançado / piloto.
- **Prontidão para uso empresarial (3.000 funcionários):** **não pronto.**
- **Distância até o padrão desejado:** V1 completa e comprovada por testes e medições, depois V2 parcial (SSO, busca, auditoria exportável, múltiplas instâncias).

# 20. Plano de execução e validação

## 20.1 Ordem de dependência (blocos)

| Bloco | Conteúdo | Atividades | Ponto de validação |
|---|---|---|---|
| **B0 — Prova de vida** (1 semana) | Rodar o backend pela primeira vez, CI verde, relatório de testes, PostgreSQL em contêiner nos testes | A0.1 `mvn verify` no CI; A0.2 Testcontainers; A0.3 corrigir falhas encontradas | CI verde; 19 testes executados |
| **B1 — Emergência** (1–2 semanas) | F-001, F-004, F-005, F-006, F-007 | A1.1–A1.5 (uma por achado, cada uma com o teste nomeado) | Testes de regressão por ID verdes; revisão de segurança dos 5 itens |
| **B2 — Integridade do motor** (2 semanas) | F-002, F-003, F-010, F-013, F-014 | A2.1–A2.5 | Teste de injeção de falha em cada etapa; E1–E3 passam a "sem defeito" |
| **B3 — Governança** (2–3 semanas) | F-008, F-009, F-022, F-017, parte de F-035 | A3.1–A3.5 | Auditoria cobrindo 100% das operações sensíveis; revisão do DPO |
| **B4 — Operação** (2 semanas) | TLS, backups com restauração, observabilidade, limites de recursos, F-024/025/026/027/030/031/032/033 | A4.1–A4.8 | Restauração completa demonstrada; painéis e alertas ativos |
| **B5 — Capacidade** (2 semanas) | F-011, F-018, F-029; testes k6/Locust (100, 300, 500) | A5.1–A5.6 | Metas da seção 10.6 atingidas e **documentadas** (resultado real, não projeção) |

**Estrutura de cada atividade:** identificador (ex.: A1.2 = F-004), descrição, prioridade, arquivos (seção 16), dependências, complexidade, resultado esperado, testes, critério de aceitação. Os campos já estão detalhados nas fichas da seção 16; o gerenciador de tarefas da equipe deve ter um item por ID F-0xx com esses campos.

## 20.2 O que prova que uma alteração está concluída

Escrever o código **não** conclui nenhuma alteração. Cada item só é fechado com: teste de regressão automatizado que falharia antes da correção; suíte completa verde; ausência de regressões nas funcionalidades existentes; verificação de segurança (teste de autorização ou *scan*); evidência de integridade (para dados); e, quando aplicável, medição de desempenho comparada à linha de base.

## 20.3 Versionamento, *branches*, *commits* e releases

- **Trunk-based** com `main` protegida; ramos curtos `fix/F-001-restricao-duplicata`, `feat/…`, `chore/…`; PR obrigatório com CI verde e revisão por pessoa diferente do autor; *squash merge*.
- **Conventional Commits** referenciando o ID (`fix(engine): herda restrição em duplicatas (F-001)`).
- **SemVer** com *tags* `vX.Y.Z`; V1 = `3.2.x` → `4.0.0` ao concluir a consolidação (a versão atual está inconsistente: 3.0.0/3.1.0).
- **Migrações de banco no padrão *expand/contract*** (adicionar, migrar, remover), nunca destrutivas em um único *release*.
- **Imagens por commit e por tag**, *deploy* de homologação automático e de produção com aprovação; *rollback* por imagem anterior e banco compatível.
- **Sinalizadores de funcionalidade** para recursos de risco (upload manual, IA).

# 21. Critérios de aprovação

A V1 é considerada **tecnicamente consolidada** quando **todos** os itens abaixo forem verdadeiros e verificáveis:

| # | Critério | Como verificar |
|---|---|---|
| C1 | Nenhum achado P0/P1 aberto | Lista da seção 16 com todos fechados, cada um com teste de regressão |
| C2 | `mvn verify`, `pytest` e `npm run build` verdes no CI em PostgreSQL real | Pipeline com relatório publicado |
| C3 | Matriz de autorização automatizada (papel × endpoint × categoria × status) | Suíte de testes; Leitor sem acesso a restritas em todos os status |
| C4 | Trilha de auditoria cobrindo todas as operações sensíveis, imutável ao usuário da aplicação | Teste e inspeção de permissões do banco |
| C5 | Cabeçalhos de segurança presentes em todas as rotas, com TLS ativo | `curl -I` automatizado |
| C6 | `pip-audit`, `npm audit` e *scan* de imagem sem altas/críticas | Etapa de CI |
| C7 | Teste de injeção de falha no motor sem perda nem duplicata falsa | Suíte de recuperação |
| C8 | Backup completo e **restauração testada** com RPO/RTO medidos | Relatório do exercício |
| C9 | Métricas e alertas ativos (fila, rejeitadas, pool, latência, heartbeat) | Painel e teste de alerta |
| C10 | Teste de carga com 300 usuários simulados atingindo P95 ≤ 500 ms (leituras) e ≤ 1 s (escritas) e erro < 0,1% | Relatório k6 com resultados reais |
| C11 | Documentação consistente (versões, README do motor, runbooks) e licença | Revisão |
| C12 | Organizador pessoal removido do motor | Código e imagem |

A **capacidade para 3.000 funcionários** só poderá ser afirmada após os testes da seção 10.5 em 500 usuários simultâneos (e estresse até 1.000) com as metas atingidas e registradas. Até lá, a resposta correta é "não comprovada".

# 22. Conclusão técnica

O DocFlow resolve um problema real e o faz com uma arquitetura que vale a pena manter. O motor mostra cuidado de engenharia (e os testes provam isso). O que falta não é talento, é **fechamento**: transformar decisões acertadas em garantias verificáveis. Hoje, o sistema acredita que seu controle de acesso é seguro porque a classificação vai acertar, o backend não foi provado por uma execução registrada, e a capacidade é uma esperança.

Respondendo às perguntas do escopo, de forma direta:

- **O que temos?** Um piloto funcional, com bom motor, API e painel enxutos.
- **O que funciona bem?** Pipeline de ingestão, outbox/idempotência, classificação por palavra inteira, perfis básicos, segredos obrigatórios, *path traversal* mitigado.
- **O que está inadequado?** Restrição de acesso contornável, ausência de auditoria, bloqueio de login falho, cabeçalhos de segurança inefetivos, backup/TLS/observabilidade inexistentes.
- **O que corrigir já?** F-001, F-004, F-005, F-006, F-007 e, no motor, F-002/F-003/F-010.
- **O que reconstruir?** Nada. **Evoluir** o armazenamento (abstração), o estado de jobs e a busca, mantendo a arquitetura.
- **O que falta para 3.000 funcionários?** V1 completa, SSO, busca indexada, múltiplas instâncias, testes de carga reais e governança de dados.
- **Como garantir que não trava sob carga?** Cache, agregação no banco, pool e limites dimensionados, e **medir** com k6/Locust conforme a seção 10.5.
- **Como controlar custos?** Manter PostgreSQL + Compose/VMs, evitar Kubernetes/OpenSearch/fila externa enquanto não houver evidência, e adotar SSO para reduzir custo de administração.

**Primeiros passos recomendados (nesta ordem):** (1) rodar `mvn verify` e registrar o resultado; (2) corrigir F-001 e F-004 e criar a matriz de autorização; (3) corrigir F-005/F-006/F-007; (4) levantar o volume real de documentos e usuários; (5) executar os testes da seção 10.5 em homologação.

*Fim do relatório.*
