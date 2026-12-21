# Teste de ponta a ponta do painel (navegador real, backend simulado)

`mock-backend.mjs` reproduz o formato da API e as regras de visibilidade da v3.2 (Leitor não vê restritos, duplicatas,
quarentena nem documentos em revisão). `e2e.mjs` dirige um Chromium: login, menu por perfil, tela de Auditoria
(filtro e paginação), documentos, drawer com PDF e campos extraídos, redirecionamento de rotas protegidas.

```bash
cd frontend && npm ci && npm run build
cd e2e && npm init -y && npm i puppeteer-core @sparticuz/chromium      # Chromium vem dentro do pacote npm
node mock-backend.mjs ../dist &                                        # sobe em :8099 servindo o build
node e2e.mjs                                                           # BASE=http://host:porta para testar via nginx
```
Isto testa o **frontend**. As regras de acesso do backend real são testadas por `mvn verify`.
