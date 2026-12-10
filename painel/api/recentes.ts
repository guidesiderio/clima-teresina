// Função da Vercel: últimas leituras da coleta contínua (OpenWeatherMap → Neon).
// A conexão usa DATABASE_URL, configurada só no servidor; o navegador nunca vê a URL.
import { neon } from '@neondatabase/serverless'

const HORAS = 72

export async function GET(): Promise<Response> {
  const url = process.env.DATABASE_URL
  if (!url) {
    return Response.json({ erro: 'banco não configurado' }, { status: 503 })
  }
  try {
    const sql = neon(url)
    const leituras = await sql.query(
      `select observado_em, temperatura_c, sensacao_termica_c, umidade_pct, descricao,
              vento_velocidade_ms
         from clima_teresina.leituras
        where observado_em >= now() - make_interval(hours => $1)
        order by observado_em`,
      [HORAS],
    )
    const [ultima] = await sql.query(
      `select max(observado_em) as ultima, count(*)::int as total from clima_teresina.leituras`,
    )
    return Response.json(
      { horas: HORAS, leituras, ultima: ultima?.ultima ?? null, total: ultima?.total ?? 0 },
      { headers: { 'Cache-Control': 'public, s-maxage=600, stale-while-revalidate=3000' } },
    )
  } catch (erro) {
    console.error('falha ao consultar o Neon', erro instanceof Error ? erro.name : 'desconhecido')
    return Response.json({ erro: 'falha ao consultar o banco' }, { status: 502 })
  }
}
