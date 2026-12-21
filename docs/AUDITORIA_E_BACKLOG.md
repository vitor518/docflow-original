# DocFlow — auditoria e backlog

> Documento de trabalho para o repositório `docflow-original`, preparado a partir da
> **Auditoria técnica — revisão 2** de 10/12/2026. O documento completo continua
> sendo a referência histórica; este arquivo guarda o estado atual e o que fazer
> daqui para frente, sem repetir as 1.157 linhas da auditoria.

## Estado atual

O DocFlow v3.3.0 é um **piloto sólido, ainda não verificado de ponta a ponta**.
Não é solução implantada nem pronta para uma empresa de 3.000 funcionários.
A direção é **corrigir e evoluir, não reconstruir**.

Já comprovado por execução na auditoria:

- Motor Python: 102 testes aprovados e 1 ignorado; integridade de
  arquivamento/duplicatas corrigida e coberta por testes.
- Frontend: build aprovado e 19 verificações em navegador real, porém com
  backend simulado.
- Nginx: cabeçalhos de segurança e CSP verificados com nginx real.
- Migrações V1, V2 e V3 aplicadas em PostgreSQL 16 limpo.
- Dependências do motor e do frontend de produção sem vulnerabilidades
  conhecidas nas verificações registradas.

Atualização de 20/12/2026:

- O projeto foi achatado na raiz do repositório; README e CI passaram a valer.
- O CI aprovou motor Python e frontend React; o backend Java falhou.
- O `mvn verify` local rodou 36 testes e encontrou 2 falhas:
  1. criação de categoria com keyword em branco/duplicada retornava 400;
  2. heartbeat com `deadLetters=3` não gerava alerta.
- As 2 falhas foram corrigidas e verificadas localmente por Vitor em
  20/12/2026: `mvn verify` com **36 testes, 0 falhas, BUILD SUCCESS**.
  Isso comprova a suíte do backend, sem afirmar deploy ou implantação.

## Próximos passos, em ordem

1. **B0 — Prova de vida do backend**
   - `mvn verify` local verde em 20/12/2026 (36/36); confirmar também no CI.
   - Remover `-DskipTests` do `Dockerfile` quando a suíte estiver estável.
   - Repetir o e2e do frontend com backend real.
   - Fechar a matriz de autorização papel × endpoint × categoria × status.

2. **B1 — Sessão e identidade**
   - F-009: JWT de 8 h em `localStorage`, sem revogação.
   - Implementar `jti`, versão de credencial, access token curto e refresh em
     cookie `httpOnly`.
   - Depois: SSO OIDC/SAML e MFA.

3. **B2 — Operação**
   - F-025/N-11: executar `ops/backup.sh` e uma restauração completa em
     homologação, medindo RPO/RTO.
   - TLS no proxy e nginx sem root.
   - Imutabilidade real de `audit_event`: usuário de aplicação separado do
     dono das tabelas e `REVOKE` de alteração/exclusão.
   - Definir retenção da trilha de auditoria e dos documentos.

4. **B3 — Capacidade**
   - F-018: busca indexada com `tsvector` + GIN. Medição da auditoria:
     `LIKE` levou cerca de 2,3 s em 300 mil documentos; índice levou 0,035 s.
   - F-011: concluir otimização do dashboard além do cache curto.
   - F-028/F-029: SimHash e vazão do motor.
   - Testes de carga com 100, 300 e 500 usuários antes de afirmar capacidade.

5. **B4 — Evolução funcional**
   - Permissões por grupo/categoria.
   - Notificações.
   - Upload manual com varredura de malware.
   - Retenção/descarte por categoria.
   - Múltiplas instâncias com estado compartilhado.

## Achados abertos ou parciais para acompanhar

- **F-009** — sessão JWT sem revogação. Aberto.
- **F-011** — dashboard ainda lê linhas do período; cache ajuda, não resolve tudo.
- **F-012** — backend verificado localmente com `mvn verify` verde em 20/12/2026; falta e2e com backend real e confirmação no CI.
- **F-015** — OCR com limites implementados, sem teste com PDF malicioso real.
- **F-018** — busca `LIKE` sem índice. Aberto e medido.
- **F-019** — administração de usuários em escala, SSO, MFA e paginação.
- **F-020** — estado local ao processo impede múltiplas instâncias.
- **F-021** — corrida em versão de configuração e comandos.
- **F-023/N-03** — tabelas sem expurgo; `audit_event` cresce com leituras.
- **F-024** — observabilidade do backend insuficiente.
- **F-025** — backup/restauração escritos, nunca executados.
- **F-026** — dependências de desenvolvimento, Spring Boot e lockfile Python.
- **F-028** — SimHash linear.
- **F-029** — teto de vazão do motor.
- **F-030** — TLS e nginx sem root pendentes.
- **F-032** — documentação quase consistente; falta `LICENSE`.
- **F-034** — frontend sem testes unitários, bundle grande e acessibilidade
  não auditada.
- **F-035** — retenção só arquiva, não descarta.
- **F-036** — arquivamento sem documento ainda pode ser ignorado em silêncio.
- **N-04/N-05** — comunicar que Leitor vê menos e que busca por conteúdo não
  alcança categorias restritas; confirmar decisão com RH/jurídico.
- **N-06/N-07** — alerta para erro persistente do motor e manter backend sem
  exposição direta, por causa do `X-Forwarded-For`.
- **N-10** — duplicatas antigas podem estar com categoria `GERAL` no banco.

## Critério para dizer que avançou

- Backend verde no Maven e no CI.
- E2E com backend real.
- Backup restaurado de verdade.
- Sessão revogável.
- Busca indexada implementada.
- Carga medida, não estimada.

