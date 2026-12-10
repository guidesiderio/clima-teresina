import { escala, marcas, num, comSinal, retaTendencia, type Tendencia } from '../lib/dados'

interface Ponto {
  ano: number
  valor: number | null
}

interface Props {
  titulo: string
  pontos: Ponto[]
  tendencia?: Tendencia | null
  cor: string
  unidade: string
  casas?: number
  anoInicial: number
  anoFinal: number
  destaque?: number
}

const L = 420
const A = 230
const M = { topo: 14, direita: 10, base: 26, esquerda: 36 }

/** Série anual com pontos, linha quebrada nas lacunas e a reta de tendência tracejada. */
export function PainelAnual({ titulo, pontos, tendencia, cor, unidade, casas = 1, anoInicial, anoFinal, destaque }: Props) {
  const valores = pontos.map((p) => p.valor).filter((v): v is number => v !== null)
  if (!valores.length) return null
  const folga = (Math.max(...valores) - Math.min(...valores)) * 0.2 || 1
  const yMin = Math.min(...valores) - folga
  const yMax = Math.max(...valores) + folga
  const x = escala([anoInicial - 0.5, anoFinal + 0.5], [M.esquerda, L - M.direita])
  const y = escala([yMin, yMax], [A - M.base, M.topo])
  const trechos: Ponto[][] = []
  let atual: Ponto[] = []
  for (const p of pontos) {
    if (p.valor === null) {
      if (atual.length) trechos.push(atual)
      atual = []
    } else atual.push(p)
  }
  if (atual.length) trechos.push(atual)
  const reta = retaTendencia(tendencia)
  const lacunas = pontos.filter((p) => p.valor === null && p.ano >= anoInicial && p.ano <= anoFinal)

  return (
    <figure className="painel-anual">
      <figcaption>
        <span className="painel-titulo">{titulo}</span>
        {tendencia && (
          <span className="painel-tendencia mono">
            tendência {comSinal(tendencia.inclinacao_por_decada, casas)} {unidade}/década
            <span className="ic"> · IC 95% {comSinal(tendencia.ic95_inferior, casas)} a {comSinal(tendencia.ic95_superior, casas)}</span>
          </span>
        )}
      </figcaption>
      <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label={`${titulo}, de ${anoInicial} a ${anoFinal}.`}>
        {lacunas.map((p) => (
          <rect key={p.ano} className="lacuna" x={x(p.ano - 0.5)} y={M.topo} width={x(1) - x(0)} height={A - M.base - M.topo} />
        ))}
        {marcas(yMin, yMax, 4).map((v) => (
          <g key={v} className="grade">
            <line x1={M.esquerda} x2={L - M.direita} y1={y(v)} y2={y(v)} />
            <text x={M.esquerda - 8} y={y(v)} dy="0.32em" textAnchor="end">
              {num(v, Number.isInteger(v) ? 0 : 1)}
            </text>
          </g>
        ))}
        {marcas(anoInicial, anoFinal, 4)
          .filter((v) => Number.isInteger(v))
          .map((v) => (
            <text key={v} className="eixo-x" x={x(v)} y={A - 8} textAnchor="middle">
              {v}
            </text>
          ))}
        {reta.length === 2 && (
          <line
            className="tendencia"
            x1={x(reta[0][0])}
            y1={y(reta[0][1])}
            x2={x(reta[1][0])}
            y2={y(reta[1][1])}
            stroke={cor}
          />
        )}
        {trechos.map((t, i) => (
          <polyline
            key={i}
            className="serie"
            fill="none"
            stroke={cor}
            points={t.map((p) => `${x(p.ano)},${y(p.valor!)}`).join(' ')}
          />
        ))}
        {pontos
          .filter((p) => p.valor !== null)
          .map((p) => (
            <circle
              key={p.ano}
              className={p.ano === destaque ? 'ponto destaque' : 'ponto'}
              cx={x(p.ano)}
              cy={y(p.valor!)}
              r={p.ano === destaque ? 5.5 : 3.6}
              fill={p.ano === destaque ? cor : 'var(--papel)'}
              stroke={cor}
            >
              <title>{`${p.ano}: ${num(p.valor, casas)} ${unidade}`}</title>
            </circle>
          ))}
      </svg>
    </figure>
  )
}
