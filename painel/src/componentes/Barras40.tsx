import { escala, type Anual } from '../lib/dados'

const L = 640
const A = 260
const M = { topo: 28, direita: 8, base: 30, esquerda: 8 }

/** Dias com máxima ≥ 40 °C por ano; anos sem o pico do calor completo aparecem como lacuna. */
export function Barras40({ anual, ultimoAno }: { anual: Anual[]; ultimoAno: number }) {
  const anos = anual.filter((a) => a.ano >= 2005)
  const maximo = Math.max(...anos.map((a) => a.dias_40 ?? 0), 1)
  const x = escala([0, anos.length], [M.esquerda, L - M.direita])
  const y = escala([0, maximo], [A - M.base, M.topo])
  const largura = (x(1) - x(0)) * 0.72

  return (
    <svg
      className="barras"
      viewBox={`0 0 ${L} ${A}`}
      role="img"
      aria-label={`Dias com máxima de 40 °C ou mais por ano. ${anos
        .filter((a) => a.dias_40 !== null)
        .map((a) => `${a.ano}: ${a.dias_40}`)
        .join('; ')}.`}
    >
      <line className="base" x1={M.esquerda} x2={L - M.direita} y1={y(0)} y2={y(0)} />
      {anos.map((a, i) => {
        const cx = x(i + 0.5)
        const rotulo = a.ano % 2 === 0 || a.ano === ultimoAno
        if (a.dias_40 === null) {
          return (
            <g key={a.ano}>
              <rect className="lacuna-curta" x={cx - largura / 2} y={y(0) - 14} width={largura} height={14} />
              {rotulo && <text className="eixo-x" x={cx} y={A - 10} textAnchor="middle">{`’${String(a.ano).slice(2)}`}</text>}
              <title>{`${a.ano}: sem dados suficientes de setembro a novembro`}</title>
            </g>
          )
        }
        const recorde = a.dias_40 === maximo
        return (
          <g key={a.ano} className={recorde ? 'barra recorde' : 'barra'}>
            <rect x={cx - largura / 2} y={y(a.dias_40)} width={largura} height={y(0) - y(a.dias_40)} />
            {a.dias_40 === 0 && <line className="zero" x1={cx - largura / 2} x2={cx + largura / 2} y1={y(0) - 1} y2={y(0) - 1} />}
            <text className="valor" x={cx} y={y(a.dias_40) - 7} textAnchor="middle">
              {a.dias_40}
            </text>
            {rotulo && <text className="eixo-x" x={cx} y={A - 10} textAnchor="middle">{`’${String(a.ano).slice(2)}`}</text>}
            <title>{`${a.ano}: ${a.dias_40} dias com máxima ≥ 40 °C${a.ano === ultimoAno ? ' (até novembro)' : ''}`}</title>
          </g>
        )
      })}
    </svg>
  )
}
