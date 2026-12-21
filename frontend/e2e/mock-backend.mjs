// Backend SIMULADO só para testar o painel no navegador. Reproduz as regras de visibilidade da v3.2 e os formatos da API.
import http from 'node:http'; import fs from 'node:fs'; import path from 'node:path';
const DIST = process.argv[2]; const PORT = 8099;
const cats = [
  { id: 1, name: 'GERAL', description: '', color: '#64748b', priority: 999, restricted: false, systemCategory: true, keywords: [] },
  { id: 2, name: 'FISCAL', description: '', color: '#2563eb', priority: 20, restricted: false, systemCategory: false, keywords: ['NOTA FISCAL', 'DANFE'] },
  { id: 3, name: 'RH', description: '', color: '#dc2626', priority: 10, restricted: true, systemCategory: false, keywords: ['HOLERITE', 'FGTS'] },
];
const docs = []; const statuses = ['PROCESSED','PROCESSED','PROCESSED','DUPLICATE','QUARANTINE','PROCESSED'];
for (let i = 1; i <= 60; i++) { const c = cats[i % 3]; docs.push({ id: i, fileName: `2026-12-0${1 + i % 5}_${c.name}_Doc_${i}.pdf`, originalName: `scan${i}.pdf`, categoryId: c.id, categoryName: c.name, categoryColor: c.color, categoryRestricted: c.restricted, status: statuses[i % 6], sizeBytes: 120000 + i, pageCount: 2, ocrUsed: i % 4 === 0, confidence: 0.9, matchedKeywords: 'NOTA', needsReview: i % 7 === 0, note: '', reclassifiedBy: null, processedAt: new Date(Date.now() - i * 3600e3).toISOString(), textExcerpt: `conteudo do documento ${i}`, extractedFields: JSON.stringify({ cnpj: ['11.222.333/0001-81'], numero_nota: '4321', valor_total: '1500.00', datas: ['2026-03-05'] }) }); }
const visibleToViewer = d => ['PROCESSED','ARCHIVED'].includes(d.status) && !d.categoryRestricted && !d.needsReview;
const audit = []; const actions = ['LOGIN','LOGIN_FALHOU','DOCUMENTO_BAIXADO','DOCUMENTO_RECLASSIFICADO','CATEGORIA_ALTERADA'];
for (let i = 1; i <= 120; i++) audit.push({ id: 1000 - i, occurredAt: new Date(Date.now() - i * 60e3).toISOString(), actor: i % 3 ? 'admin' : 'ana', action: actions[i % 5], targetType: 'document', targetId: String(i), details: 'RH -> FISCAL', ip: '10.0.0.' + (i % 20), success: i % 5 !== 1 });
const PDF = Buffer.from('%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 200 100]>>endobj\ntrailer<</Root 1 0 R>>\n%%EOF');
const users = { admin: { pass: 'admin-pass', role: 'ADMIN', id: 1, fullName: 'Administrador' }, leitor: { pass: 'leitor-pass', role: 'VIEWER', id: 2, fullName: 'Leitor' } };
const who = req => { const t = (req.headers.authorization || '').replace('Bearer ', ''); const u = users[t]; return u ? { username: t, ...u } : null; };
const json = (res, code, obj) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(obj)); };
const mime = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml', '.png': 'image/png' };
export const requests = [];
http.createServer((req, res) => {
  const url = new URL(req.url, 'http://x'); const p = url.pathname;
  if (!p.startsWith('/api/')) { let f = path.join(DIST, p === '/' ? 'index.html' : p); if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) f = path.join(DIST, 'index.html'); res.writeHead(200, { 'content-type': mime[path.extname(f)] || 'application/octet-stream' }); return res.end(fs.readFileSync(f)); }
  let body = ''; req.on('data', c => body += c); req.on('end', () => {
    requests.push(`${req.method} ${p}`); console.log(`${req.method} ${p}${url.search}`);
    if (p === '/api/auth/login') { const b = JSON.parse(body || '{}'); const u = users[b.username]; if (!u || u.pass !== b.password) return json(res, 401, { status: 401, error: 'Credenciais inválidas' }); return json(res, 200, { token: b.username, expiresAt: new Date(Date.now() + 8 * 3600e3).toISOString(), user: { id: u.id, username: b.username, fullName: u.fullName, role: u.role } }); }
    const me = who(req); if (!me) return json(res, 401, { status: 401, error: 'Não autenticado' });
    const viewer = me.role === 'VIEWER';
    if (p === '/api/auth/me') return json(res, 200, { id: me.id, username: me.username, fullName: me.fullName, role: me.role });
    if (p === '/api/categories') return json(res, 200, viewer ? cats.filter(c => !c.restricted).map(c => ({ ...c, keywords: [] })) : cats);
    if (p === '/api/documents' && req.method === 'GET') { let l = docs.filter(d => !viewer || visibleToViewer(d)); const q = url.searchParams.get('q'); if (q) l = l.filter(d => (d.fileName + d.textExcerpt).toLowerCase().includes(q.toLowerCase())); const st = url.searchParams.get('status'); if (st) l = l.filter(d => d.status === st); const size = +(url.searchParams.get('size') || 20), page = +(url.searchParams.get('page') || 0); return json(res, 200, { content: l.slice(page * size, page * size + size), page, size, totalElements: l.length, totalPages: Math.max(1, Math.ceil(l.length / size)) }); }
    let m = p.match(/^\/api\/documents\/(\d+)(\/file)?$/); if (m) { const d = docs.find(x => x.id === +m[1]); if (!d) return json(res, 404, { message: 'nf' }); if (viewer && !visibleToViewer(d)) return json(res, 403, { status: 403, error: 'Documento não disponível para o seu perfil' }); if (m[2]) { res.writeHead(200, { 'content-type': 'application/pdf' }); return res.end(PDF); } return json(res, 200, d); }
    if (p === '/api/dashboard/summary') return json(res, 200, { totalProcessed: 40, todayProcessed: 5, failures: 3, duplicates: 4, needsReview: 6, unreadAlerts: 1, engine: { online: true, lastHeartbeat: new Date().toISOString(), version: '3.2.0', hostname: 'srv', pendingQueue: 0, diskFreeGb: 80, deadLetters: 2, authFailing: false } });
    if (p === '/api/dashboard/timeline') return json(res, 200, Array.from({ length: 14 }, (_, i) => ({ date: new Date(Date.now() - (13 - i) * 864e5).toISOString().slice(0, 10), processed: 10 + i, failures: i % 3, duplicates: i % 4 })));
    if (p === '/api/dashboard/by-category') return json(res, 200, cats.filter(c => !viewer || !c.restricted).map(c => ({ name: c.name, color: c.color, total: 10 })));
    if (p === '/api/engine/status') return json(res, 200, { online: true, lastHeartbeat: new Date().toISOString(), version: '3.2.0', hostname: 'srv', pendingQueue: 0, diskFreeGb: 80, deadLetters: 2, authFailing: false });
    if (p === '/api/alerts') return json(res, 200, [{ id: 1, createdAt: new Date().toISOString(), level: 'ERROR', message: '2 mensagem(ns) do motor foram rejeitadas ou desistidas', read: false }]);
    if (p === '/api/alerts/read-all') return json(res, 200, {});
    if (p === '/api/audit') { if (me.role !== 'ADMIN') return json(res, 403, { status: 403, error: 'Acesso negado' }); const a = url.searchParams.get('action'), ac = url.searchParams.get('actor'); let l = audit.filter(e => (!a || e.action === a) && (!ac || e.actor === ac)); const size = +(url.searchParams.get('size') || 50), page = +(url.searchParams.get('page') || 0); return json(res, 200, { content: l.slice(page * size, page * size + size), page, size, totalElements: l.length, totalPages: Math.max(1, Math.ceil(l.length / size)) }); }
    if (p === '/api/users') { if (me.role !== 'ADMIN') return json(res, 403, { status: 403, error: 'Acesso negado' }); return json(res, 200, [{ id: 1, username: 'admin', fullName: 'Administrador', role: 'ADMIN', active: true, lastLoginAt: new Date().toISOString() }]); }
    if (p === '/api/settings') { if (me.role !== 'ADMIN') return json(res, 403, {}); return json(res, 200, { version: 1, inputDir: 'Input_Scanner', storageDir: 'Arquivo_Digital', archiveDir: 'Arquivo_Morto', quarantineDir: 'Quarentena', duplicatesDir: 'Duplicatas', reportsDir: 'Relatorios', retentionDays: 365, cleanupHour: 2, reportHour: 18, diskAlertGb: 5, titleWords: 5, ocrLanguage: 'por', ocrDpi: 300, ocrMaxPages: 5, minTextChars: 50, minFileBytes: 1024, workers: 2, rescanMinutes: 5 }); }
    json(res, 404, { message: 'rota do mock não implementada: ' + p });
  });
}).listen(PORT, () => console.log('mock em ' + PORT));
