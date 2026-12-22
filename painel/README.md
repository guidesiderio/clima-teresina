# Painel

Vite + React + TypeScript. Lê os agregados de `public/dados/`
(`metricas.json`, `reanalise.json` e `convencional.json`, gerados na raiz pelos comandos
`metricas`, `reanalise` e `convencional` de `uv run clima-teresina`) e a função `api/recentes.ts` (Vercel), que consulta
as leituras recentes no Neon com `DATABASE_URL`.

```bash
npm ci
npm run dev      # http://localhost:5173 (a /api/recentes local lê o .env da raiz)
npm test         # Vitest
npm run lint     # oxlint
npm run build
```
