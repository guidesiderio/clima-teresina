import { comSinal, escala, marcas, num } from '../lib/dados'
import type { ViesAnual as Linha, ViesPeriodo } from '../lib/reanalise'

interface Props {
  vies: Linha[]
  periodos: ViesPeriodo[]
  anoMudanca: number
  suspeitos: number[]
  diasMinimos?: number
}

const L = 640
const A = 230
const M = { topo: 22, direita: 8, base: 28, esquerda: 38 }

/** Viés anual da máxima (A312 − ERA5): barras para cima quando a estação mede mais quente. */
export function ViesAnual({ vies, periodos, anoMudanca, suspeitos, diasMinimos = 60 }: Props) {
  const anos = vies.filter((v) => v.vies_temp_max !== null && v.dias >= diasMinimos)
  if (!anos.length) return null
  const valores = anos.map((v) => v.vies_temp_max!)
  const limite = Math.max(1.5, ...valores.map(Math.abs)) * 1.1
  const primeiro = anos[0].ano
  const ultimo = anos.at(-1)!.ano
  const x = escala([primeiro - 0.5, ultimo + 0.5], [M.esquerda, L - M.direita])
  const y = escala([-limite, limite], [A - M.base, M.topo])
  const largura = (x(1) - x(0)) * 0.66
  const [antes, depois] = periodos

  return (
    <svg
      className="barras vies"
      viewBox={`0 0 ${L} ${A}`}
      role="img"
      aria-label={`Diferença anual entre a máxima da estação e a do ERA5. ${anos
        .map((v) => `${v.ano}: ${num(v.vies_temp_max, 1)} °C`)
        .join('; ')}.`}
    >
      {marcas(-limite, limite, 4).map((v) => (
        <g key={v} className="grade">
          <line x1={M.esquerda} x2={L - M.direita} y1={y(v)} y2={y(v)} />
          <text x={M.esquerda - 8} y={y(v)} dy="0.32em" textAnchor="end">
            {comSinal(v, Number.isInteger(v) ? 0 : 1)}
          </text>
        </g>
      ))}
      <line className="base" x1={M.esquerda} x2={L - M.direita} y1={y(0)} y2={y(0)} />
      {antes?.vies_temp_max !== null && antes && (
        <line className="media-periodo" x1={x(primeiro - 0.5)} x2={x(anoMudanca - 0.5)} y1={y(antes.vies_temp_max!)} y2={y(antes.vies_temp_max!)} />
      )}
      {depois?.vies_temp_max !== null && depois && (
        <line className="media-periodo" x1={x(anoMudanca - 0.5)} x2={x(ultimo + 0.5)} y1={y(depois.vies_temp_max!)} y2={y(depois.vies_temp_max!)} />
      )}
      <line className="marco" x1={x(anoMudanca - 0.5)} x2={x(anoMudanca - 0.5)} y1={M.topo - 14} y2={A - M.base} />
      <text className="nota-grafico" x={x(anoMudanca - 0.5) + 6} y={M.topo - 4}>
        {anoMudanca}: novas coordenadas
      </text>
      {anos.map((v) => {
        const valor = v.vies_temp_max!
        const suspeito = suspeitos.includes(v.ano)
        const topo = Math.min(y(valor), y(0))
        return (
          <g key={v.ano} className={suspeito ? 'barra-vies suspeito' : 'barra-vies'}>
            <rect x={x(v.ano) - largura / 2} y={topo} width={largura} height={Math.abs(y(valor) - y(0))} />
            {(v.ano % 2 === 0 || v.ano === ultimo) && (
              <text className="eixo-x" x={x(v.ano)} y={A - 9} textAnchor="middle">{`’${String(v.ano).slice(2)}`}</text>
            )}
            <title>{`${v.ano}: estação ${comSinal(valor, 2)} °C em relação ao ERA5 (${v.dias} dias)${suspeito ? ', fora do padrão' : ''}`}</title>
          </g>
        )
      })}
    </svg>
  )
}
