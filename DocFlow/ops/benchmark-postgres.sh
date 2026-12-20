#!/usr/bin/env bash
# Mede, em um PostgreSQL real, a busca por conteúdo e as consultas do dashboard com N documentos sintéticos.
# Uso: PGPASSWORD=... ./ops/benchmark-postgres.sh <host> <usuario> <banco> [N=300000]
# Rode em ambiente de TESTE (cria linhas sintéticas na tabela document!).
set -euo pipefail
H=${1:?host}; U=${2:?usuario}; D=${3:?banco}; N=${4:-300000}
P="psql -h $H -U $U -d $D -At -q"
$P -c "INSERT INTO category(id,name,description,color,priority,restricted,system_category) VALUES (1,'GERAL','','#000',999,false,true) ON CONFLICT DO NOTHING;"
$P -c "INSERT INTO document(event_id,original_name,file_name,relative_path,category_id,status,sha256,size_bytes,page_count,ocr_used,confidence,matched_keywords,text_excerpt,needs_review,note,processed_at,created_at,updated_at)
SELECT md5('bench'||g::text),'scan'||g||'.pdf','f'||g||'.pdf','bench/'||g||'.pdf',1,'PROCESSED',md5(g::text),1000,1,false,0.9,'',
repeat('nota fiscal fornecedor '||(g%5000)||' valor total chave de acesso ', 20)||CASE WHEN g%100000=7 THEN ' palavra-rara-xyz' ELSE '' END,
false,'',now()-((g%1000000)||' seconds')::interval,now(),now() FROM generate_series(1,$N) g;"
$P -c "ANALYZE document"
t(){ s=$(date +%s.%N); $P -c "$1" >/dev/null; e=$(date +%s.%N); printf "%-55s %6.2f s\n" "$2" "$(echo "$e - $s" | bc)"; }
t "select count(*) from document where lower(text_excerpt) like '%palavra-rara-xyz%'" "busca LIKE (como o backend faz hoje)"
t "select processed_at,status from document where processed_at >= now()-interval '14 days'" "dashboard: todas as linhas de 14 dias"
t "select status,count(*) from document group by status" "contagem por status"
echo "Remova os dados de teste: DELETE FROM document WHERE event_id LIKE md5('bench%')... (ou recrie o banco de teste)"
