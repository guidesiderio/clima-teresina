import { useEffect, useState } from 'react'
import { comSinal, escala, horaLocal, num, resumirRecentes, type Leitura, type Metricas } from '../lib/dados'

interface RespostaApi {
  horas: number
  leituras: Leitura[]
  ultima: string | null
  total: number
}

type Estado = { tipo: 'carregando' } | { tipo: 'erro' } | { tipo: 'ok'; dados: RespostaApi; recebidoEm: number }

export function Agora({ m }: { m: Metricas }) {
  const [estado, setEstado] = useState<Estado>({ tipo: 'carregando' })

  useEffect(() => {
    let vivo = true
    fetch('/api/recentes')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then((dados: RespostaApi) => vivo && setEstado({ tipo: 'ok', dados, recebidoEm: Date.now() }))
      .catch(() => vivo && setEstado({ tipo: 'erro' }))
    return () => {
      vivo = false
    }
  }, [])

  if (estado.tipo === 'carregando') return <p className="agora-aviso mono">consultando a coleta contínua…</p>
  if (estado.tipo === 'erro')
    return <p className="agora-aviso mono">A coleta contínua está fora do ar agora. O histórico acima não depende dela.</p>

  const { dados, recebidoEm } = estado
  const resumo = resumirRecentes(dados.leituras, m, new Date(recebidoEm))
  if (!resumo) {
    return (
      <p className="agora-aviso mono">
        Nenhuma leitura nas últimas {dados.horas} horas
        {dados.ultima ? ` (a última é de ${horaLocal(dados.ultima)})` : ''}.
      </p>
    )
  }
  const { atual } = resumo
  const diferenca = resumo.normalMax !== null ? resumo.maxima24h - resumo.normalMax : null

  return (
    <div className="agora">
      <div className="agora-numero">
        <span className="agora-temp">
          {num(atual.temperatura_c)}
          <small>°C</small>
        </span>
        <span className="agora-desc">{atual.descricao}</span>
        <span className="mono agora-hora">às {horaLocal(atual.observado_em)} (horário de Teresina)</span>
      </div>
      <dl className="agora-fatos">
        <div>
          <dt>sensação</dt>
          <dd>{num(atual.sensacao_termica_c)} °C</dd>
        </div>
        <div>
          <dt>umidade</dt>
          <dd>{num(atual.umidade_pct, 0)}%</dd>
        </div>
        <div>
          <dt>máx. / mín. em 24 h</dt>
          <dd>
            {num(resumo.maxima24h)} / {num(resumo.minima24h)} °C
          </dd>
        </div>
        <div>
          <dt>normal do mês (INMET)</dt>
          <dd>
            {num(resumo.normalMax)} / {num(resumo.normalMin)} °C
            {diferenca !== null && dados.leituras.length >= 12 && (
              <em className={diferenca > 0 ? 'quente' : 'frio'}> máx. {comSinal(diferenca)}</em>
            )}
          </dd>
        </div>
      </dl>
      <Faixa leituras={dados.leituras} horas={dados.horas} fim={recebidoEm} />
      <p className="mono agora-rodape">
        {dados.total} leituras desde setembro de 2026 · OpenWeatherMap, agendada de hora em hora no GitHub Actions, que pula boa parte das execuções (há horas e dias sem leitura). A API
        mede o centro da cidade com modelo e estações próprias, não o termômetro do INMET: compare tendências, não décimos.
      </p>
    </div>
  )
}

function Faixa({ leituras, horas, fim }: { leituras: Leitura[]; horas: number; fim: number }) {
  if (leituras.length < 2) return null
  const L = 640
  const A = 90
  const inicio = fim - horas * 3600 * 1000
  const temps = leituras.map((l) => l.temperatura_c)
  const x = escala([inicio, fim], [4, L - 4])
  const y = escala([Math.min(...temps) - 1, Math.max(...temps) + 1], [A - 6, 6])
  const pontos = leituras.map((l) => [x(new Date(l.observado_em).getTime()), y(l.temperatura_c)] as const)
  return (
    <svg className="agora-faixa" viewBox={`0 0 ${L} ${A}`} role="img" aria-label={`Temperatura nas últimas ${horas} horas`}>
      <polyline fill="none" points={pontos.map((p) => p.join(',')).join(' ')} />
      {pontos.map(([px, py], i) => (
        <circle key={i} cx={px} cy={py} r={2.2}>
          <title>{`${horaLocal(leituras[i].observado_em)}: ${num(leituras[i].temperatura_c)} °C`}</title>
        </circle>
      ))}
      <text x={4} y={A - 2} className="eixo-x">
        −{horas} h
      </text>
      <text x={L - 4} y={A - 2} className="eixo-x" textAnchor="end">
        agora
      </text>
    </svg>
  )
}
