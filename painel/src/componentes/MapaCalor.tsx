import { useMemo, useState } from 'react'
import { MESES, MESES_CURTOS, anomaliasMensais, comSinal, corAnomalia, num, type Celula, type Metricas } from '../lib/dados'

/** Grade ano × mês com a anomalia da máxima. Linhas = anos, colunas = meses. */
export function MapaCalor({ m }: { m: Metricas }) {
  const celulas = useMemo(() => anomaliasMensais(m), [m])
  const [ativa, setAtiva] = useState<Celula | null>(null)
  const anos = [...new Set(celulas.map((c) => c.ano))]
  const chave = (ano: number, mes: number) => ano * 100 + mes
  const mapa = new Map(celulas.map((c) => [chave(c.ano, c.mes), c]))

  return (
    <div className="mapa">
      <div className="mapa-grade" role="table" aria-label="Anomalia da máxima média de cada mês, em °C" onMouseLeave={() => setAtiva(null)}>
        <div role="row" className="mapa-linha mapa-cabecalho">
          <span role="columnheader" />
          {MESES_CURTOS.map((mes) => (
            <span role="columnheader" key={mes}>
              {mes}
            </span>
          ))}
        </div>
        {anos.map((ano) => (
          <div role="row" className="mapa-linha" key={ano}>
            <span role="rowheader" className="mapa-ano">
              {ano}
            </span>
            {MESES.map((nome, i) => {
              const c = mapa.get(chave(ano, i + 1))
              const vazio = !c || c.anomalia === null
              const rotulo = vazio
                ? `${nome} de ${ano}: sem dados suficientes`
                : `${nome} de ${ano}: ${num(c.valor)} °C, ${comSinal(c.anomalia!)} °C`
              return (
                <span
                  role="cell"
                  key={i}
                  className={vazio ? 'mapa-celula vazia' : 'mapa-celula'}
                  style={vazio ? undefined : { background: corAnomalia(c.anomalia) }}
                  aria-label={rotulo}
                  title={rotulo}
                  tabIndex={vazio ? -1 : 0}
                  onMouseEnter={() => c && setAtiva(c)}
                  onFocus={() => c && setAtiva(c)}
                />
              )
            })}
          </div>
        ))}
      </div>
      <p className="mapa-leitura mono" aria-live="polite">
        {ativa && ativa.anomalia !== null
          ? `${MESES[ativa.mes - 1]} de ${ativa.ano} · máxima média ${num(ativa.valor)} °C · ${comSinal(ativa.anomalia)} °C do normal`
          : 'passe o cursor ou navegue com Tab pelas células'}
      </p>
    </div>
  )
}
