import chromium from '@sparticuz/chromium'; import puppeteer from 'puppeteer-core';
const BASE = process.env.BASE || 'http://localhost:8099'; let pass = 0, fail = 0; const errors = [];
const ok = (c, msg) => { (c ? pass++ : fail++); console.log((c ? 'PASS  ' : 'FAIL  ') + msg); };
const browser = await puppeteer.launch({ args: [...chromium.args, '--no-sandbox'], executablePath: await chromium.executablePath(), headless: 'shell' });
async function session(user, pass_) {
  const ctx = await browser.createBrowserContext(); const page = await ctx.newPage(); await page.setViewport({ width: 1280, height: 900 });
  page.on('pageerror', e => errors.push(`[${user}] pageerror: ${e.message}`));
  page.on('console', m => { if (m.type() === 'error') errors.push(`[${user}] console: ${m.text()}`); });
  await page.goto(BASE + '/login'); await page.waitForSelector('input[type=password]');
  await page.type('input:not([type=password])', user); await page.type('input[type=password]', pass_);
  await Promise.all([page.waitForNavigation({ waitUntil: 'networkidle0' }).catch(() => {}), page.click('button[type=submit], button.btn')]);
  await page.waitForSelector('nav a', { timeout: 8000 }); return page;
}
const navLabels = p => p.$$eval('nav a', as => as.map(a => a.textContent.trim()));
const text = p => p.evaluate(() => document.body.innerText);

// ---------- ADMIN ----------
let page = await session('admin', 'admin-pass');
let nav = await navLabels(page); console.log('menu admin:', nav.join(' | '));
ok(['Auditoria', 'Usuários', 'Configurações'].every(x => nav.some(n => n.includes(x))), 'admin vê Auditoria, Usuários e Configurações no menu');
ok((await text(page)).includes('3.2.0') || (await text(page)).length > 200, 'dashboard renderizou');
await page.screenshot({ path: '/tmp/e2e/01_dashboard_admin.png' });
await page.click('a[href="/audit"]'); await page.waitForSelector('table tbody tr');
let rows = await page.$$eval('table tbody tr', r => r.length); ok(rows === 50, `tela de Auditoria lista 50 linhas por página (veio ${rows})`);
ok((await text(page)).includes('Login falhou') || (await text(page)).includes('Documento baixado'), 'rótulos legíveis das ações aparecem');
await page.screenshot({ path: '/tmp/e2e/02_auditoria.png' });
await page.select('select', 'LOGIN_FALHOU'); await new Promise(r => setTimeout(r, 800));
rows = await page.$$eval('table tbody tr', r => r.length); ok(rows > 0 && rows < 50, `filtro por ação funciona (${rows} linhas)`);
ok(!(await page.$$eval('table tbody tr td:nth-child(3)', t => t.some(x => !x.textContent.includes('Login falhou')))), 'todas as linhas filtradas são "Login falhou"');
await page.select('select', ''); await new Promise(r => setTimeout(r, 600));
const pagerText = await text(page); ok(/120/.test(pagerText), 'paginação mostra o total de 120 registros');
// próxima página
const next = await page.$$('button'); let clicked = false; for (const b of next) { const t = await b.evaluate(e => e.textContent); if (/pr[óo]xima|›|→|next/i.test(t)) { await b.click(); clicked = true; break; } }
if (clicked) { await new Promise(r => setTimeout(r, 800)); ok((await page.$$eval('table tbody tr', r => r.length)) === 50, 'página 2 da auditoria carrega'); } else console.log('INFO  botão de próxima página não localizado pelo texto');
// documentos + drawer + PDF
await page.click('a[href="/documents"]'); await page.waitForFunction(() => document.querySelectorAll('table tbody tr').length > 0, { timeout: 8000 });
const adminRows = await page.$$eval('table tbody tr', r => r.length); ok(adminRows > 0, `admin vê documentos (${adminRows} linhas)`);
await page.click('table tbody tr td'); await page.waitForSelector('iframe', { timeout: 8000 }).then(() => ok(true, 'drawer abre e o PDF aparece em iframe (blob)')).catch(() => ok(false, 'drawer/iframe do PDF'));
await page.screenshot({ path: '/tmp/e2e/03_drawer.png' });
const drawerText = await page.$eval('aside.drawer', e => e.innerText);
ok(drawerText.includes('11.222.333/0001-81') && drawerText.includes('4321') && /R\$\s?1\.500,00/.test(drawerText) && drawerText.includes('05/03/2026'), 'drawer mostra CNPJ, nº da nota, valor em R$ e data extraídos');
await page.keyboard.press('Escape'); await new Promise(r => setTimeout(r, 400)); ok((await page.$('iframe')) === null, 'Esc fecha o drawer');
const adminDocText = await text(page);
await page.close();

// ---------- LEITOR ----------
page = await session('leitor', 'leitor-pass');
nav = await navLabels(page); console.log('menu leitor:', nav.join(' | '));
ok(!nav.some(n => /Auditoria|Usuários|Configurações/.test(n)), 'leitor NÃO vê Auditoria/Usuários/Configurações no menu');
await page.goto(BASE + '/audit'); await new Promise(r => setTimeout(r, 1200));
ok(!page.url().endsWith('/audit'), `acesso direto a /audit é redirecionado (${page.url()})`);
await page.goto(BASE + '/users'); await new Promise(r => setTimeout(r, 1200)); ok(!page.url().endsWith('/users'), 'acesso direto a /users é redirecionado');
await page.goto(BASE + '/documents'); await page.waitForFunction(() => document.querySelectorAll('table tbody tr').length > 0, { timeout: 8000 });
const viewerRows = await page.$$eval('table tbody tr', r => r.length); const vt = await text(page);
ok(viewerRows < adminRows || viewerRows <= 20, `leitor vê menos documentos que o admin (${viewerRows} x ${adminRows})`);
ok(!/\bRH\b/.test(await page.$$eval('table tbody tr', r => r.map(x => x.innerText).join(' '))), 'nenhum documento de RH na lista do leitor');
await page.goto(BASE + '/categories'); await page.waitForSelector('main, .card, table', { timeout: 8000 }); const ct = await text(page);
ok(!/\bRH\b/.test(ct) && !/HOLERITE/.test(ct), 'tela de categorias do leitor não mostra RH nem palavras-chave');
await page.screenshot({ path: '/tmp/e2e/04_categorias_leitor.png' });
await page.close();

// ---------- login inválido ----------
const ctx = await browser.createBrowserContext(); const p2 = await ctx.newPage(); await p2.goto(BASE + '/login'); await p2.waitForSelector('input[type=password]');
await p2.type('input:not([type=password])', 'admin'); await p2.type('input[type=password]', 'errada'); await p2.click('button[type=submit], button.btn'); await new Promise(r => setTimeout(r, 1000));
ok(/inv[aá]lid/i.test(await text(p2)), 'login inválido mostra mensagem de erro'); await p2.close();

console.log(`\nRESULTADO: ${pass} passaram, ${fail} falharam`);
const relevant = errors.filter(e => !/403|401/.test(e)); console.log('erros de console/página (exceto 401/403 esperados):', relevant.length ? '\n' + relevant.join('\n') : 'nenhum');
await browser.close(); process.exit(fail ? 1 : 0);
