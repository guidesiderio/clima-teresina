import { useMemo, useState } from 'react'
import { MESES, anomaliasMensais, comSinal, corAnomalia, num, type Metricas } from '../lib/dados'

/** Uma listra por mês, da cor da anomalia da máxima. Lacunas ficam hachuradas. */
export function Listras({ m }: { m: Metricas }) {
  const celulas = useMemo(() => anomaliasMensais(m), [m])
  const [ativa, setAtiva] = useState<number | null>(null)
  const anos = [...new Set(celulas.map((c) => c.ano))]
  const primeiro = anos[0]
  const indice = (ano: number, mes: number) => (ano - primeiro) * 12 + (mes - 1)
  const total = anos.length * 12
  const porIndice = new Map(celulas.map((c) => [indice(c.ano, c.mes), c]))
  const celulaAtiva = ativa !== null ? porIndice.get(ativa) : undefined
  const largura = 1000
  const passo = largura / total

  return (
    <figure className="listras">
      <svg
        viewBox={`0 0 ${largura} 120`}
        preserveAspectRatio="none"
        role="img"
        aria-label={`Uma listra por mês de ${primeiro} a ${anos.at(-1)}: azul quando a máxima ficou abaixo da média do mês, vermelho quando ficou acima, hachurado quando faltam dados.`}
        onMouseLeave={() => setAtiva(null)}
      >
        <defs>
          <pattern id="hachura" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="6" height="6" fill="var(--sem-dado)" />
            <line x1="0" y1="0" x2="0" y2="6" stroke="var(--linha)" strokeWidth="2" />
          </pattern>
        </defs>
        {Array.from({ length: total }, (_, i) => {
          const c = porIndice.get(i)
          const cor = c && c.anomalia !== null ? corAnomalia(c.anomalia) : 'url(#hachura)'
          return (
            <rect
              key={i}
              x={i * passo}
              y={0}
              width={passo + 0.4}
              height={120}
              fill={cor}
              opacity={ativa === null || ativa === i ? 1 : 0.55}
              onMouseEnter={() => setAtiva(i)}
            />
          )
        })}
      </svg>
      <div className="listras-anos" aria-hidden="true">
        {anos.filter((a) => a % 2 === 0).map((a) => (
          <span key={a} style={{ left: `${((indice(a, 1) + 6) / total) * 100}%` }}>
            {a}
          </span>
        ))}
      </div>
      <figcaption className="listras-legenda">
        <span className="escala" aria-hidden="true">
          <i style={{ background: corAnomalia(-2.5) }} />
          <i style={{ background: corAnomalia(-1.2) }} />
          <i style={{ background: corAnomalia(0) }} />
          <i style={{ background: corAnomalia(1.2) }} />
          <i style={{ background: corAnomalia(2.5) }} />
        </span>
        <span className="mono">
          {celulaAtiva
            ? celulaAtiva.anomalia !== null
              ? `${MESES[celulaAtiva.mes - 1]} de ${celulaAtiva.ano}: máxima média de ${num(celulaAtiva.valor)} °C, ${comSinal(celulaAtiva.anomalia)} °C em relação ao normal do mês`
              : `${MESES[celulaAtiva.mes - 1]} de ${celulaAtiva.ano}: dados insuficientes`
            : 'cada listra é um mês · mais frio ← normal do mês → mais quente · passe o cursor'}
        </span>
      </figcaption>
    </figure>
  )
}
