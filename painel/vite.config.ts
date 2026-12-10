/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig, loadEnv, type Plugin } from 'vite'

// Em desenvolvimento, serve /api/recentes com a mesma função da Vercel, lendo DATABASE_URL
// do .env da raiz do repositório. Em produção quem responde é a Vercel.
function apiLocal(): Plugin {
  return {
    name: 'api-local',
    apply: 'serve',
    configureServer(server) {
      const env = loadEnv('development', '..', '')
      if (env.DATABASE_URL) process.env.DATABASE_URL ??= env.DATABASE_URL
      server.middlewares.use('/api/recentes', async (_req, res) => {
        const modulo = await server.ssrLoadModule('/api/recentes.ts')
        const resposta: Response = await modulo.GET()
        res.statusCode = resposta.status
        res.setHeader('Content-Type', 'application/json; charset=utf-8')
        res.end(await resposta.text())
      })
    },
  }
}

export default defineConfig({
  plugins: [react(), apiLocal()],
  test: {
    include: ['src/**/*.test.ts'],
  },
})
