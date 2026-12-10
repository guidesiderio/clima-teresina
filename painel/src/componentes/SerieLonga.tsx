import { comSinal, escala, marcas, num, retaTendencia, type Tendencia } from '../lib/dados'

interface Ponto {
  ano: number
  valor: number | null
}

interface Props {
  titulo: string
  era5: Ponto[]
  estacao: Ponto[]
  tendencia: Tendencia | null | undefined
  cor: string
  inicioSatelites?: number
}

const L = 640
const A = 270
const M = { topo: 16, direita: 10, base: 26, esquerda: 38 }

/** Média anual do ERA5 desde 1940 (linha), anos válidos da A312 (losangos) e a tendência longa. */
export function SerieLonga({ titulo, era5, estacao, tendencia, cor, inicioSatelites = 1979 }: Props) {
  const validos = [...era5, ...estacao].map((p) => p.valor).filter((v): v is number => v !== null)
  if (!era5.length || !validos.length) return null
  const folga = (Math.max(...validos) - Math.min(...validos)) * 0.08 || 1
  const yMin = Math.min(...validos) - folga
  const yMax = Math.max(...validos) + folga
  const anoInicial = era5[0].ano
  const anoFinal = Math.max(era5.at(-1)!.ano, ...estacao.map((p) => p.ano))
  const x = escala([anoInicial - 0.5, anoFinal + 0.5], [M.esquerda, L - M.direita])
  const y = escala([yMin, yMax], [A - M.base, M.topo])
  const reta = retaTendencia(tendencia)
  const linha = era5
    .filter((p) => p.valor !== null)
    .map((p) => `${x(p.ano)},${y(p.valor!)}`)
    .join(' ')
  const anosEixo = marcas(anoInicial, anoFinal, 5).filter((v) => Number.isInteger(v) && v % 10 === 0)
  const r = 4.2

  return (
    <figure className="painel-anual serie-longa">
      <figcaption>
        <span className="painel-titulo">{titulo}</span>
        {tendencia && (
          <span className="painel-tendencia mono">
            ERA5 desde {Math.round(tendencia.x_inicio)}: {comSinal(tendencia.inclinacao_por_decada, 2)} °C/década
            <span className="ic">
              {' '}
              · IC 95% {comSinal(tendencia.ic95_inferior, 2)} a {comSinal(tendencia.ic95_superior, 2)}
            </span>
          </span>
        )}
      </figcaption>
      <svg viewBox={`0 0 ${L} ${A}`} role="img" aria-label={`${titulo}: reanálise ERA5 de ${anoInicial} a ${era5.at(-1)!.ano} e anos completos da estação A312.`}>
        <rect
          className="pre-satelite"
          x={x(anoInicial - 0.5)}
          y={M.topo}
          width={x(inicioSatelites - 0.5) - x(anoInicial - 0.5)}
          height={A - M.base - M.topo}
        />
        <text className="nota-grafico" x={x(anoInicial - 0.5) + 6} y={M.topo + 13}>
          antes dos satélites: menos confiável
        </text>
        {marcas(yMin, yMax, 4).map((v) => (
          <g key={v} className="grade">
            <line x1={M.esquerda} x2={L - M.direita} y1={y(v)} y2={y(v)} />
            <text x={M.esquerda - 8} y={y(v)} dy="0.32em" textAnchor="end">
              {num(v, Number.isInteger(v) ? 0 : 1)}
            </text>
          </g>
        ))}
        {anosEixo.map((v) => (
          <text key={v} className="eixo-x" x={x(v)} y={A - 8} textAnchor="middle">
            {v}
          </text>
        ))}
        <polyline className="serie serie-era5" fill="none" stroke={cor} points={linha} />
        {reta.length === 2 && (
          <line className="tendencia" x1={x(reta[0][0])} y1={y(reta[0][1])} x2={x(reta[1][0])} y2={y(reta[1][1])} stroke="var(--tinta)" />
        )}
        {era5
          .filter((p) => p.valor !== null)
          .map((p) => (
            <circle key={p.ano} className="alvo" cx={x(p.ano)} cy={y(p.valor!)} r={5} fill="transparent">
              <title>{`${p.ano}, ERA5: ${num(p.valor, 2)} °C`}</title>
            </circle>
          ))}
        {estacao
          .filter((p) => p.valor !== null)
          .map((p) => (
            <rect
              key={p.ano}
              className="losango"
              x={x(p.ano) - r}
              y={y(p.valor!) - r}
              width={r * 2}
              height={r * 2}
              transform={`rotate(45 ${x(p.ano)} ${y(p.valor!)})`}
              stroke={cor}
            >
              <title>{`${p.ano}, estação A312: ${num(p.valor, 2)} °C`}</title>
            </rect>
          ))}
      </svg>
    </figure>
  )
}
