# Changelog

## 3.3.0 — V2, primeira entrega: campos extraídos e minimização de dados

- **Extração de campos** no motor (`engine/fields.py`): CNPJ (com dígitos verificadores), número da nota, valor total e datas
  válidas. Conservador: sem certeza, não devolve nada. Não extrai CPF nem dados pessoais. Aparece no detalhe do documento
  e entra na busca. (Migração `V3__campos_extraidos.sql`, aditiva.)
- **Minimização (F-017)**: documentos de **categoria restrita** (RH etc.) não enviam mais texto nem campos extraídos ao
  banco do painel. Consequência: a busca por conteúdo não encontra o texto de documentos restritos (só nome e metadados).
- O motor recebe a flag `restricted` de cada categoria pela configuração do backend.

### Como esta versão foi verificada
Motor: 102 testes aprovados (1 ignorado). Painel: build limpo e 19 verificações em navegador real (Chromium) atrás de um
nginx real. Banco: migrações V1+V2+V3 aplicadas em PostgreSQL 16 limpo. Backend Java: classe `LoginAttemptService` executada
de verdade (7 cenários); o restante do backend (Spring/JPA) **não pôde ser compilado onde foi escrito** (sem acesso ao
Maven Central): rode `mvn verify`.

## 3.2.0 — versão de correção (V1 da auditoria técnica)

Mudança de **comportamento** que você precisa conhecer: o perfil **Leitor** passa a ver apenas documentos com
status processado/arquivado, de categoria não restrita **e já confirmados** (fora da fila de revisão). Documentos
em revisão, duplicatas, quarentena e falhas ficam visíveis só para Operador e Administrador.

### Segurança e acesso
- F-001 Duplicata herda a categoria (e a restrição) do original; backend aplica a regra única `DocumentVisibility`.
- F-004 Sair de categoria restrita exige Administrador; categoria restrita com documentos não pode ser excluída.
- F-005 Bloqueio de login por (usuário+IP), por IP e freio de emergência por usuário; memória limitada sem "zerar tudo".
- F-006 Cabeçalhos de segurança (CSP etc.) valem em todas as rotas do nginx; `X-Forwarded-For` não é mais forjável.
- F-007 Pillow 13 (pip-audit sem vulnerabilidades); frontend com `npm audit --omit=dev` limpo (react-router 7).
- F-008 Trilha de auditoria (`audit_event`, tela **Auditoria** para administradores).
- F-016 Pastas das configurações recusam `..`; categoria insegura vinda do backend cai em GERAL no motor.
- F-022 Leitor não recebe palavras-chave nem categorias restritas.
- F-027 Sem senha padrão de banco; perfil `dev` bloqueado fora do H2.

### Integridade e confiabilidade do motor
- F-002/F-003 Reserva de hash em dois estados, commit atômico e recuperação na partida.
- F-010 Fila de envio com backoff, limite de tentativas, mensagens "dead" visíveis, alarme de chave errada.
- F-013 Rotinas diárias em thread própria.
- F-014 Confiança com força de evidência (uma palavra só vai para revisão).
- F-015 OCR com tempo limite e limite de pixels. F-029 Arquivo parado não faz o worker dormir.

### Desempenho
- F-011 Cache curto (10–60 s) de indicadores do dashboard; pool de conexões configurável; índice `(status, processed_at)`.

### Operação
- `ops/backup.sh`, `ops/RESTAURACAO.md`; compose com limites de recursos e healthcheck do frontend; CI com `pip-audit`
  e `npm audit`.
- O organizador de arquivos do PC saiu do motor (agora é o **DocFlow Desk**, projeto separado).

### Banco
- Migração `V2__auditoria_e_endurecimento.sql` (aditiva). Faça backup antes de atualizar.

### Não incluído nesta versão (ver relatório de auditoria)
SSO/MFA, busca com índice de texto, múltiplas instâncias do backend, criptografia em repouso, retenção por categoria,
testes de carga. A capacidade para milhares de usuários **continua não comprovada**.
