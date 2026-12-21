# Restauração e runbooks mínimos

Metas iniciais (ajuste com a área de negócio): **RPO ≤ 15 min** (backup do banco a cada 15 min ou WAL/PITR) e **RTO ≤ 1 h**.
Um backup só conta depois de **restaurado em um ambiente de teste, todo mês**.

## Restaurar em um ambiente novo
1. `docker compose down` (se existir) e suba só o banco: `docker compose up -d db`.
2. Banco: `docker compose exec -T db pg_restore -U docflow -d docflow --clean --if-exists < backup/db.dump`
3. PDFs: `docker compose run --rm --no-deps -v $PWD/backup:/backup --entrypoint sh engine -c 'tar xzf /backup/data.tar.gz -C /data'`
4. Estado do motor: o mesmo comando com `engine_state.tar.gz` e destino `/state`.
5. `docker compose up -d` e confira: painel abre, um documento antigo abre o PDF, o motor aparece online.
6. Anote o tempo total (isso é o seu RTO real) e a idade do backup (RPO real).

## Trilha de auditoria imutável no banco
A aplicação só insere em `audit_event`. Reforce no banco (usuário da aplicação sem UPDATE/DELETE):
```sql
REVOKE UPDATE, DELETE, TRUNCATE ON audit_event FROM docflow;   -- ajuste o nome do usuário
```
(Se o usuário da aplicação também é dono das tabelas, crie um usuário separado só para a aplicação.)

## Incidentes frequentes
| Sintoma | Onde olhar | Ação |
|---|---|---|
| Alerta "motor parou de responder" | `docker compose logs engine`; heartbeat no painel | reiniciar o motor; se for disco cheio, liberar espaço |
| Alerta "chave do agente incorreta" | `DOCFLOW_AGENT_KEY` no motor e no backend | igualar as chaves; nada foi perdido, a fila retoma sozinha |
| Alerta "mensagens rejeitadas ou desistidas" | log do motor (`Backend rejeitou ...`) e tabela `outbox` (status `dead`) em `engine_state.db` | corrigir a causa e reenfileirar (`StateStore.requeue_dead`) |
| Documentos não chegam ao painel | fila do motor (`pendingQueue`), saúde do backend | verificar rede/chave; a fila entrega na ordem quando voltar |
