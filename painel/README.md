# Painel

Vite + React + TypeScript. Lê `public/dados/metricas.json` (gerado por
`uv run clima-teresina metricas` na raiz) e a função `api/recentes.ts` (Vercel), que consulta
as leituras recentes no Neon com `DATABASE_URL`.

```bash
npm install
npm run dev      # http://localhost:5173 (a /api/recentes local lê o .env da raiz)
npm test         # Vitest
npm run lint     # oxlint
npm run build
```
