import { useEffect, useState } from 'react'
import { Agora } from './componentes/Agora'
import { Barras40 } from './componentes/Barras40'
import { CicloAnual } from './componentes/CicloAnual'
import { Listras } from './componentes/Listras'
import { MapaCalor } from './componentes/MapaCalor'
import { PainelAnual } from './componentes/PainelAnual'
import { BotaoTema } from './componentes/Tema'
import { MESES, comSinal, num, recorde, responder, serie, ultimoMesContraNormal, type Metricas } from './lib/dados'

const REPO = 'https://github.com/guidesiderio/clima-teresina'

export default function App() {
  const [m, setM] = useState<Metricas | null>(null)
  const [erro, setErro] = useState(false)

  useEffect(() => {
    fetch('/dados/metricas.json')
      .then((r) => (r.ok ? r.json() : Promise.reject(new Error(String(r.status)))))
      .then(setM)
      .catch(() => setErro(true))
  }, [])

  if (erro) return <main className="vazio">Não foi possível carregar os dados do histórico.</main>
  if (!m) return <main className="vazio mono">carregando duas décadas de calor…</main>
  return <Pagina m={m} />
}

function Pagina({ m }: { m: Metricas }) {
  const resposta = responder(m)
  const tMax = m.tendencias.anomalia_mensal_temp_max
  const tMin = m.tendencias.anomalia_mensal_temp_min
  const anoInicial = m.anual[0].ano
  const anoFinal = m.anual.at(-1)!.ano
  const rec40 = recorde(m, 'dias_40')
  const comparacao = ultimoMesContraNormal(m)
  const ultimoAno = comparacao?.ano ?? anoFinal
  const validos = m.anual.filter((a) => a.ano_valido).map((a) => a.ano)
  const maisQuente = m.mensal
    .filter((l) => l.mes_valido && l.temp_max_absoluta !== null)
    .reduce((a, b) => (b.temp_max_absoluta! >= a.temp_max_absoluta! ? b : a))
  const contagemMes = new Map<number, number>()
  for (const q of m.mes_mais_quente) contagemMes.set(q.mes, (contagemMes.get(q.mes) ?? 0) + 1)
  const [mesCampeao, vezes] = [...contagemMes.entries()].sort((a, b) => b[1] - a[1])[0] ?? [10, 0]

  return (
    <>
      <header className="cabecalho">
        <p className="mono sobrelinha">
          <span>Almanaque do calor</span>
          <span>Teresina, Piauí · 5°05′ S 42°48′ O</span>
          <span>estação INMET {m.estacao.codigo}</span>
        </p>
        <BotaoTema />
      </header>

      <main>
        <section className="abertura" aria-labelledby="pergunta">
          <div className="abertura-texto revelar" style={{ ['--i' as string]: 0 }}>
            <h1 id="pergunta" className="pergunta">
              Teresina está mais quente?
            </h1>
            <p className={`resposta veredito-${resposta.veredito}`}>{resposta.titulo}</p>
            <p className="resposta-detalhe">{resposta.subtitulo}</p>
          </div>
          {tMax && (
            <aside className="numero-grande revelar" style={{ ['--i' as string]: 1 }} aria-label="Tendência das máximas">
              <span className="mono rotulo">máximas, por década</span>
              <span className="valor">
                {comSinal(tMax.inclinacao_por_decada)}
                <small>°C</small>
              </span>
              <span className="mono intervalo">
                IC 95%: {comSinal(tMax.ic95_inferior)} a {comSinal(tMax.ic95_superior)}
              </span>
              {tMin && (
                <span className="mono intervalo">
                  mínimas: {comSinal(tMin.inclinacao_por_decada)} °C ({comSinal(tMin.ic95_inferior)} a{' '}
                  {comSinal(tMin.ic95_superior)})
                </span>
              )}
            </aside>
          )}
        </section>

        <div className="revelar" style={{ ['--i' as string]: 2 }}>
          <Listras m={m} />
        </div>

        <section className="fatos revelar" style={{ ['--i' as string]: 3 }} aria-label="Destaques">
          {rec40 && (
            <article>
              <span className="fato-numero">{rec40.valor}</span>
              <p>
                dias com máxima de 40 °C ou mais em {rec40.ano}
                {rec40.ano === ultimoAno ? ', até novembro' : ''}. O recorde anterior era {rec40.segundo?.valor} (
                {rec40.segundo?.ano}).
              </p>
            </article>
          )}
          {comparacao && (
            <article>
              <span className="fato-numero">{comSinal(comparacao.diferenca)}°</span>
              <p>
                foi quanto {MESES[comparacao.mes - 1]} de {comparacao.ano} ficou acima da máxima normal do mês (
                {num(comparacao.valor)} contra {num(comparacao.normal)} °C): o {comparacao.posicao}º mais quente de{' '}
                {comparacao.total} {MESES[comparacao.mes - 1]}s medidos.
              </p>
            </article>
          )}
          <article>
            <span className="fato-numero">{num(maisQuente.temp_max_absoluta)}°</span>
            <p>
              é a maior máxima registrada pela estação, em {MESES[maisQuente.mes - 1]} de {maisQuente.ano}.{' '}
              {MESES[mesCampeao - 1][0].toUpperCase() + MESES[mesCampeao - 1].slice(1)} foi o mês mais quente em {vezes}{' '}
              de {m.mes_mais_quente.length} anos.
            </p>
          </article>
        </section>

        <section className="capitulo" aria-labelledby="c1">
          <header>
            <span className="numeral">I</span>
            <h2 id="c1">A série, ano a ano</h2>
            <p>
              Médias anuais só nos {validos.length} anos com cobertura suficiente ({validos[0]}–{validos.at(-1)}); as
              faixas hachuradas são anos com falhas longas da estação. A linha tracejada é a tendência.
            </p>
          </header>
          <div className="dupla">
            <PainelAnual
              titulo="Média das máximas diárias"
              pontos={serie(m, 'temp_max_media')}
              tendencia={m.tendencias.temp_max_media}
              cor="var(--sol)"
              unidade="°C"
              anoInicial={anoInicial + 1}
              anoFinal={anoFinal}
            />
            <PainelAnual
              titulo="Média das mínimas diárias"
              pontos={serie(m, 'temp_min_media')}
              tendencia={m.tendencias.temp_min_media}
              cor="var(--noite)"
              unidade="°C"
              anoInicial={anoInicial + 1}
              anoFinal={anoFinal}
            />
          </div>
          <TabelaAnual m={m} />
        </section>

        <section className="capitulo" aria-labelledby="c2">
          <header>
            <span className="numeral">II</span>
            <h2 id="c2">Dias de 40 °C</h2>
            <p>
              Todos caem entre setembro e dezembro, por isso a contagem só vale em anos com setembro, outubro e novembro
              bem medidos (os tracinhos cinza marcam anos sem esses meses). Meses com poucos dias faltando têm a
              contagem ajustada pela cobertura.
            </p>
          </header>
          <Barras40 anual={m.anual} ultimoAno={ultimoAno} />
        </section>

        <section className="capitulo" aria-labelledby="c3">
          <header>
            <span className="numeral">III</span>
            <h2 id="c3">Cada mês contra o seu normal</h2>
            <p>
              A cor mostra quanto a máxima média do mês ficou acima (vermelho) ou abaixo (azul) da média daquele mês em
              todos os anos. Cinza listrado: dados insuficientes.
            </p>
          </header>
          <MapaCalor m={m} />
        </section>

        <section className="capitulo" aria-labelledby="c4">
          <header>
            <span className="numeral">IV</span>
            <h2 id="c4">{ultimoAno} contra o normal</h2>
            <p>
              A faixa vai da mínima à máxima média de cada mês em todos os anos válidos. Os pontos são {ultimoAno}: em
              vermelho a máxima, em azul a mínima.
            </p>
          </header>
          <CicloAnual m={m} ano={ultimoAno} />
        </section>

        <section className="capitulo" aria-labelledby="c5">
          <header>
            <span className="numeral">V</span>
            <h2 id="c5">B-R-O-BRÓ e o ar seco</h2>
            <p>
              Setembro a dezembro, os meses terminados em "bro", são o auge do calor no Piauí. De julho a outubro a umidade
              do ar despenca. Cada ano precisa de 3 dos 4 meses medidos.
            </p>
          </header>
          <div className="dupla">
            <PainelAnual
              titulo="Máxima média de setembro a dezembro"
              pontos={serie(m, 'brobro_temp_max')}
              tendencia={m.tendencias.brobro_temp_max}
              cor="var(--brasa)"
              unidade="°C"
              anoInicial={anoInicial + 1}
              anoFinal={anoFinal}
              destaque={ultimoAno}
            />
            <PainelAnual
              titulo="Umidade mínima diária, julho a outubro"
              pontos={serie(m, 'seco_umidade_min_media')}
              tendencia={m.tendencias.seco_umidade_min_media}
              cor="var(--seco)"
              unidade="%"
              casas={0}
              anoInicial={anoInicial + 1}
              anoFinal={anoFinal}
              destaque={ultimoAno}
            />
          </div>
        </section>

        <section className="capitulo agora-capitulo" aria-labelledby="c6">
          <header>
            <span className="numeral">VI</span>
            <h2 id="c6">Agora em Teresina</h2>
            <p>O histórico do INMET chega com um ou dois meses de atraso. Para o presente, uma leitura por hora.</p>
          </header>
          <Agora m={m} />
        </section>
      </main>

      <footer className="rodape">
        <section>
          <h2>Como ler</h2>
          <p>
            Dados horários da estação automática A312 do INMET, de {anoInicial} a {anoFinal}. Um dia só conta com 20 horas
            medidas, incluindo a madrugada e a tarde; um mês, com 80% dos dias; um ano, com 10 meses bons. As tendências
            são regressões lineares com intervalo de 95%, corrigido pela autocorrelação entre meses seguidos.
          </p>
        </section>
        <section>
          <h2>Limitações</h2>
          <p>
            Vinte anos são pouco para clima, e só {validos.length} deles estão completos; 2025 não tem nenhum dado. A
            estação fica dentro da cidade, então parte do aquecimento pode ser da própria cidade em volta. Trocas de
            sensor não são documentadas nos arquivos públicos.
          </p>
        </section>
        <p className="mono assinatura">
          Fonte: INMET (dados históricos) e OpenWeatherMap · atualizado em {m.gerado_em.split('-').reverse().join('/')} ·{' '}
          <a href={REPO}>código e método</a>
        </p>
      </footer>
    </>
  )
}

function TabelaAnual({ m }: { m: Metricas }) {
  const linhas = m.anual.filter((a) => a.ano_valido || a.pico_calor_valido)
  return (
    <details className="tabela">
      <summary className="mono">ver os números</summary>
      <div className="tabela-rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">ano</th>
              <th scope="col">máx. média</th>
              <th scope="col">mín. média</th>
              <th scope="col">maior máx.</th>
              <th scope="col">dias ≥ 40</th>
              <th scope="col">noites ≥ 25</th>
              <th scope="col">umid. mín. seca</th>
            </tr>
          </thead>
          <tbody>
            {linhas.map((a) => (
              <tr key={a.ano}>
                <th scope="row">{a.ano}</th>
                <td>{num(a.temp_max_media)}</td>
                <td>{num(a.temp_min_media)}</td>
                <td>{num(a.temp_max_absoluta)}</td>
                <td>{a.dias_40 ?? '—'}</td>
                <td>{a.noites_quentes ?? '—'}</td>
                <td>{num(a.seco_umidade_min_media, 0)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  )
}
