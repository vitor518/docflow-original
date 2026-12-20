#!/usr/bin/env bash
# Backup do DocFlow: PostgreSQL + PDFs + estado do motor. Rode pelo cron/agendador do servidor.
# Uso:  ./ops/backup.sh /caminho/dos/backups        (precisa de docker compose e do .env na pasta atual)
set -euo pipefail
DEST="${1:?informe a pasta de destino do backup}"
STAMP="$(date +%Y%m%d-%H%M%S)"
OUT="$DEST/docflow-$STAMP"
mkdir -p "$OUT"

echo "[1/3] Banco de dados..."
docker compose exec -T db pg_dump -U docflow -d docflow -Fc > "$OUT/db.dump"

echo "[2/3] PDFs (volume de dados)..."
docker compose run --rm --no-deps -T -v "$OUT":/backup --entrypoint sh engine -c \
  'tar czf /backup/data.tar.gz -C /data . ' 

echo "[3/3] Estado do motor (hashes e fila)..."
docker compose run --rm --no-deps -T -v "$OUT":/backup --entrypoint sh engine -c \
  'tar czf /backup/engine_state.tar.gz -C /state . '

( cd "$OUT" && sha256sum * > SHA256SUMS )
echo "Backup concluído em $OUT"
echo "LEMBRETE: um backup só vale depois de restaurado em teste. Veja ops/RESTAURACAO.md"
