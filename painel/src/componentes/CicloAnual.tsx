import { MESES_CURTOS, escala, marcas, num, type Metricas } from '../lib/dados'

const L = 640
const A = 300
const M = { topo: 18, direita: 14, base: 30, esquerda: 40 }

/** Normal de cada mês (faixa entre a mínima e a máxima médias) com o ano mais recente por cima. */
export function CicloAnual({ m, ano }: { m: Metricas; ano: number }) {
  const clima = [...m.climatologia_mensal].sort((a, b) => a.mes - b.mes)
  const doAno = m.mensal.filter((l) => l.ano === ano && l.mes_valido && l.temp_max_media !== null)
  const todos = [
    ...clima.flatMap((c) => [c.temp_max_media, c.temp_min_media]),
    ...doAno.flatMap((l) => [l.temp_max_media!, l.temp_min_media ?? l.temp_max_media!]),
  ]
  const yMin = Math.floor(Math.min(...todos) - 1)
  const yMax = Math.ceil(Math.max(...todos) + 1)
  const x = escala([0.5, 12.5], [M.esquerda, L - M.direita])
  const y = escala([yMin, yMax], [A - M.base, M.topo])
  const faixa =
    clima.map((c) => `${x(c.mes)},${y(c.temp_max_media)}`).join(' ') +
    ' ' +
    [...clima].reverse().map((c) => `${x(c.mes)},${y(c.temp_min_media)}`).join(' ')

  return (
    <svg className="ciclo" viewBox={`0 0 ${L} ${A}`} role="img" aria-label={`Máxima e mínima médias de cada mês: a faixa é o normal de todos os anos válidos; os pontos são ${ano}.`}>
      {marcas(yMin, yMax, 5).map((v) => (
        <g key={v} className="grade">
          <line x1={M.esquerda} x2={L - M.direita} y1={y(v)} y2={y(v)} />
          <text x={M.esquerda - 8} y={y(v)} dy="0.32em" textAnchor="end">
            {num(v, 0)}°
          </text>
        </g>
      ))}
      {MESES_CURTOS.map((mes, i) => (
        <text key={mes} className="eixo-x" x={x(i + 1)} y={A - 8} textAnchor="middle">
          {mes}
        </text>
      ))}
      <polygon className="faixa-normal" points={faixa} />
      <polyline className="normal max" fill="none" points={clima.map((c) => `${x(c.mes)},${y(c.temp_max_media)}`).join(' ')} />
      <polyline className="normal min" fill="none" points={clima.map((c) => `${x(c.mes)},${y(c.temp_min_media)}`).join(' ')} />
      {doAno.map((l) => (
        <g key={l.mes}>
          <line className="haste" x1={x(l.mes)} x2={x(l.mes)} y1={y(l.temp_max_media!)} y2={y(l.temp_min_media ?? l.temp_max_media!)} />
          <circle className="ano max" cx={x(l.mes)} cy={y(l.temp_max_media!)} r={5}>
            <title>{`${MESES_CURTOS[l.mes - 1]}/${ano}: máxima média ${num(l.temp_max_media)} °C`}</title>
          </circle>
          {l.temp_min_media !== null && (
            <circle className="ano min" cx={x(l.mes)} cy={y(l.temp_min_media)} r={5}>
              <title>{`${MESES_CURTOS[l.mes - 1]}/${ano}: mínima média ${num(l.temp_min_media)} °C`}</title>
            </circle>
          )}
        </g>
      ))}
    </svg>
  )
}
