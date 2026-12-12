import { useEffect, useState } from 'react'
import { Agora } from './componentes/Agora'
import { Barras40 } from './componentes/Barras40'
import { CicloAnual } from './componentes/CicloAnual'
import { Listras } from './componentes/Listras'
import { MapaCalor } from './componentes/MapaCalor'
import { PainelAnual } from './componentes/PainelAnual'
import { SerieLonga } from './componentes/SerieLonga'
import { BotaoTema } from './componentes/Tema'
import { ViesAnual } from './componentes/ViesAnual'
import {
  anosDivergenciaA312,
  comparacaoA312De,
  dataBr,
  recordeDias40,
  resumoCobertura,
  resumoConvencional,
  serieConvencional,
  textoEstabilidadeMin,
  type Convencional,
} from './lib/convencional'
import { MESES, comSinal, num, recorde, responder, serie, ultimoMesContraNormal, type Metricas } from './lib/dados'
import { anosSuspeitos, saltoDoVies, validacaoDe, veredictoLongo, type Reanalise } from './lib/reanalise'

const REPO = 'https://github.com/guidesiderio/clima-teresina'

export default function App() {
  const [m, setM] = useState<Metricas | null>(null)
  const [r, setR] = useState<Reanalise | null>(null)
  const [c, setC] = useState<Convencional | null>(null)
  const [erro, setErro] = useState(false)

  useEffect(() => {
    fetch('/dados/metricas.json')
      .then((resp) => (resp.ok ? resp.json() : Promise.reject(new Error(String(resp.status)))))
      .then(setM)
      .catch(() => setErro(true))
    // A reanálise e a convencional são complementos: se faltarem, a página segue sem o capítulo.
    fetch('/dados/reanalise.json')
      .then((resp) => (resp.ok ? resp.json() : Promise.reject(new Error(String(resp.status)))))
      .then(setR)
      .catch(() => setR(null))
    fetch('/dados/convencional.json')
      .then((resp) => (resp.ok ? resp.json() : Promise.reject(new Error(String(resp.status)))))
      .then(setC)
      .catch(() => setC(null))
  }, [])

  if (erro) return <main className="vazio">Não foi possível carregar os dados do histórico.</main>
  if (!m) return <main className="vazio mono">carregando duas décadas de calor…</main>
  return <Pagina m={m} r={r} c={c} />
}

function Pagina({ m, r, c }: { m: Metricas; r: Reanalise | null; c: Convencional | null }) {
  const resposta = responder(m)
  const longo = r ? veredictoLongo(r) : null
  const resumoConv = c ? resumoConvencional(c) : null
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
            {(longo || resumoConv) && (
              <p className="resposta-longa">
                {longo && (
                  <>
                    {longo} <a href="#c6">Ver a reanálise</a>
                  </>
                )}
                {longo && resumoConv && ' '}
                {resumoConv && (
                  <>
                    {resumoConv} <a href="#c8">Ver a estação convencional</a>
                  </>
                )}
              </p>
            )}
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

        {r && <CapituloReanalise m={m} r={r} />}

        {c && <CapituloConvencional m={m} r={r} c={c} numeral={r ? 'VII' : 'VI'} />}

        <section className="capitulo agora-capitulo" aria-labelledby="c7">
          <header>
            <span className="numeral">{r && c ? 'VIII' : r || c ? 'VII' : 'VI'}</span>
            <h2 id="c7">Agora em Teresina</h2>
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
            {c &&
              ` A estação convencional ${c.estacao.codigo} (desde ${c.anual[0]?.ano ?? 1961}) amplia o histórico, mas tem lacunas longas (1968–1975 e 1985), ficou sem máxima a partir de 2022 e foi fechada pelo INMET.`}
          </p>
        </section>
        <p className="mono assinatura">
          Fonte: INMET (dados históricos{c ? ` e BDMEP ${c.estacao.codigo}` : ''}), ERA5 do Copernicus/ECMWF pelo Open-Meteo e OpenWeatherMap · atualizado em {m.gerado_em.split('-').reverse().join('/')} ·{' '}
          <a href={REPO}>código e método</a>
        </p>
      </footer>
    </>
  )
}

function CapituloConvencional({
  m,
  r,
  c,
  numeral,
}: {
  m: Metricas
  r: Reanalise | null
  c: Convencional
  numeral: string
}) {
  const anoInicio = c.anual[0]?.ano ?? 1961
  const ultimoAnoAtivo = c.estacao.ultimo_dia ? Number(c.estacao.ultimo_dia.slice(0, 4)) : (c.anual.at(-1)?.ano ?? 2024)
  const anualAtivo = c.anual.filter((a) => a.ano <= ultimoAnoAtivo)
  const convMax = serieConvencional(c, 'temp_max_media').filter((p) => p.ano <= ultimoAnoAtivo)
  const convMin = serieConvencional(c, 'temp_min_media').filter((p) => p.ano <= ultimoAnoAtivo)
  const era5Max = r ? r.era5_anual.filter((a) => a.ano >= anoInicio).map((a) => ({ ano: a.ano, valor: a.temp_max_media })) : []
  const era5Min = r ? r.era5_anual.filter((a) => a.ano >= anoInicio).map((a) => ({ ano: a.ano, valor: a.temp_min_media })) : []
  const estacaoMax = serie(m, 'temp_max_media').filter((p) => p.valor !== null)
  const estacaoMin = serie(m, 'temp_min_media').filter((p) => p.valor !== null)

  const tMax = c.tendencias.convencional_temp_max
  const tMin = c.tendencias.convencional_temp_min
  const tEra5Max = c.tendencias.era5_mesmos_anos_temp_max
  const tD40 = c.tendencias.convencional_dias_40
  const compMax = comparacaoA312De(c, 'temp_max')
  const compMin = comparacaoA312De(c, 'temp_min')
  const divergentes = anosDivergenciaA312(c)
  const covMax = resumoCobertura(c, 'temp_max_valido')
  const rec40 = recordeDias40(c)
  const estMin = textoEstabilidadeMin(c)

  return (
    <section className="capitulo" aria-labelledby="c8">
      <header>
        <span className="numeral">{numeral}</span>
        <h2 id="c8">Desde {anoInicio}: a estação convencional</h2>
        <p>
          Antes da automática A312, o INMET mediu o tempo em Teresina com termômetros convencionais no mesmo terreno
          (estação {c.estacao.codigo}, BDMEP). A série diária alcança seis décadas — com falhas longas e fechamento
          recente — e permite testar o aquecimento em medições diretas, não só na reanálise.
        </p>
      </header>

      <div className="dupla">
        <SerieLonga
          titulo="Média das máximas diárias"
          convencional={convMax}
          era5={era5Max}
          estacao={estacaoMax}
          tendencia={tMax}
          cor="var(--sol)"
          mostrarPreSatelite={false}
          rotuloTendencia={`82578 (${tMax ? `${Math.round(tMax.x_inicio)}–${Math.round(tMax.x_fim)}` : anoInicio})`}
        />
        <SerieLonga
          titulo="Média das mínimas diárias"
          convencional={convMin}
          era5={era5Min}
          estacao={estacaoMin}
          tendencia={tMin}
          cor="var(--noite)"
          mostrarPreSatelite={false}
          rotuloTendencia={`82578 (${tMin ? `${Math.round(tMin.x_inicio)}–${Math.round(tMin.x_fim)}` : anoInicio})`}
        />
      </div>
      <p className="legenda mono">
        linha colorida e pontos: estação convencional {c.estacao.codigo} (faixas cinza: lacunas)
        {era5Max.length > 0 && ' · linha cinza fina: ERA5'} · losangos: estação A312 · tracejado: tendência da {c.estacao.codigo}
      </p>

      <div className="conv-barras-bloco">
        <h3 className="painel-titulo">
          Dias com máxima ≥ {c.regras.dia_muito_quente_c} °C na convencional ({anoInicio}–{ultimoAnoAtivo})
        </h3>
        <Barras40 anual={anualAtivo} anoInicial={anoInicio} passoRotulo={10} rotuloAnoCompleto />
        <p className="legenda mono">
          barras cinza curtas: anos sem setembro, outubro e novembro válidos (não são zero)
          {rec40 && ` · recorde na 82578: ${rec40.valor} dias em ${rec40.ano}`}
          {tD40 &&
            ` · tendência: ${comSinal(tD40.inclinacao_por_decada, 2)} dias/década (IC 95% ${comSinal(tD40.ic95_inferior, 2)} a ${comSinal(tD40.ic95_superior, 2)})`}
        </p>
      </div>

      <section className="fatos" aria-label="Destaques da estação convencional">
        {tMax && (
          <article>
            <span className="fato-numero">{comSinal(tMax.inclinacao_por_decada, 2)}°</span>
            <p>
              por década sobem as máximas da {c.estacao.codigo} ({Math.round(tMax.x_inicio)}–{Math.round(tMax.x_fim)},{' '}
              {tMax.n} anos válidos), com IC 95% de {comSinal(tMax.ic95_inferior, 2)} a {comSinal(tMax.ic95_superior, 2)} °C
              {tEra5Max && ` — nos mesmos anos, o ERA5 dá ${comSinal(tEra5Max.inclinacao_por_decada, 2)} °C`}.
              {tMin && (
                <>
                  {' '}
                  Nas mínimas ({comSinal(tMin.inclinacao_por_decada, 2)} °C, IC {comSinal(tMin.ic95_inferior, 2)} a{' '}
                  {comSinal(tMin.ic95_superior, 2)}){' '}
                  {tMin.significativa ? 'a subida também é significativa' : 'o sinal não é claro'}
                  {c.estabilidade_vies_era5.temp_min?.mudanca_patamar && estMin
                    ? `, e o viés contra o ERA5 varia ${estMin}`
                    : ''}
                  .
                </>
              )}
            </p>
          </article>
        )}
        {compMax && compMax.vies !== null && (
          <article>
            <span className="fato-numero">{comSinal(compMax.vies, 2)}°</span>
            <p>
              é a diferença média (convencional menos A312) nas máximas em {compMax.dias.toLocaleString('pt-BR')} dias em
              comum (r = {num(compMax.correlacao, 2)}, REQM {num(compMax.reqm, 2)} °C
              {compMin && compMin.vies !== null ? `; mínimas ${comSinal(compMin.vies, 2)} °C` : ''}).
              {divergentes.length > 0 &&
                ` Em ${divergentes.join(' e ')} a diferença passa de 1 °C, confirmando a falha de sensor da A312.`}
            </p>
          </article>
        )}
        {covMax && (
          <article>
            <span className="fato-numero">
              {covMax.anosValidos}/{covMax.totalAnos}
            </span>
            <p>
              anos entre {covMax.anoInicial} e {covMax.anoFinal} têm cobertura suficiente para a média das máximas —
              faltam 1968–1975, 1985 e vários anos parciais. A estação está {c.estacao.situacao.toLowerCase()}
              {covMax.ultimoAnoComMedicao ? `: a máxima parou depois de ${covMax.ultimoAnoComMedicao}` : ''} e o último
              registro útil é de {dataBr(c.estacao.ultimo_dia)}.
            </p>
          </article>
        )}
      </section>

      {c.vies_era5_por_decada.length > 0 && (
        <details className="tabela">
          <summary className="mono">viés convencional − ERA5 por década</summary>
          <p className="nota-tabela">
            Diferença média diária entre a convencional {c.estacao.codigo} e o ERA5 em cada década. Um viés estável
            indica série sem degraus instrumentais; mudanças de patamar acima de {num(c.estabilidade_vies_era5.limite_amplitude_c)} °C
            pedem cautela ao interpretar a tendência.
          </p>
          <div className="tabela-rolagem">
            <table>
              <thead>
                <tr>
                  <th scope="col">década</th>
                  <th scope="col">dias (máx.)</th>
                  <th scope="col">viés máx. (°C)</th>
                  <th scope="col">dias (mín.)</th>
                  <th scope="col">viés mín. (°C)</th>
                </tr>
              </thead>
              <tbody>
                {c.vies_era5_por_decada.map((d) => (
                  <tr key={d.decada}>
                    <th scope="row">{d.decada}s</th>
                    <td>{d.dias_temp_max.toLocaleString('pt-BR')}</td>
                    <td>{d.vies_temp_max !== null ? comSinal(d.vies_temp_max, 2) : '—'}</td>
                    <td>{d.dias_temp_min.toLocaleString('pt-BR')}</td>
                    <td>{d.vies_temp_min !== null ? comSinal(d.vies_temp_min, 2) : '—'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </details>
      )}
    </section>
  )
}

function CapituloReanalise({ m, r }: { m: Metricas; r: Reanalise }) {
  const salto = saltoDoVies(r)
  const vMax = validacaoDe(r, 'temp_max')
  const vMin = validacaoDe(r, 'temp_min')
  const suspeitos = anosSuspeitos(r)
  const tMax = r.tendencias.era5_1961_temp_max
  const tMin = r.tendencias.era5_1961_temp_min
  const preMax = r.tendencias.preenchido_temp_max
  const mesmosAnos = r.tendencias.era5_anos_validos_inmet_temp_max
  const estacaoMax = serie(m, 'temp_max_media').filter((p) => p.valor !== null)
  const estacaoMin = serie(m, 'temp_min_media').filter((p) => p.valor !== null)
  const anoMudanca = Number(r.mudanca_coordenadas.slice(0, 4))
  const so5 = r.anual_preenchido.filter((a) => a.meses_inmet < 6).map((a) => a.ano)

  return (
    <section className="capitulo" aria-labelledby="c6">
      <header>
        <span className="numeral">VI</span>
        <h2 id="c6">Oito décadas de reanálise</h2>
        <p>
          O ERA5 é a reconstrução do clima do planeta feita pelo serviço europeu Copernicus: um modelo do tempo
          alimentado com tudo o que foi medido desde 1940, numa grade de uns 28 km. Ele não substitui a estação, mas cobre
          os anos em que ela não existia ou falhou.
        </p>
      </header>
      <div className="dupla">
        <SerieLonga
          titulo="Média das máximas diárias"
          era5={r.era5_anual.map((a) => ({ ano: a.ano, valor: a.temp_max_media }))}
          estacao={estacaoMax}
          tendencia={tMax}
          cor="var(--sol)"
        />
        <SerieLonga
          titulo="Média das mínimas diárias"
          era5={r.era5_anual.map((a) => ({ ano: a.ano, valor: a.temp_min_media }))}
          estacao={estacaoMin}
          tendencia={tMin}
          cor="var(--noite)"
        />
      </div>
      <p className="legenda mono">
        linha: ERA5, média anual · losangos: anos completos da estação A312 · tracejado: tendência desde 1961
      </p>

      <section className="fatos" aria-label="O que a comparação mostra">
        {vMax && (
          <article>
            <span className="fato-numero">{num(vMax.correlacao_diaria, 2)}</span>
            <p>
              é a correlação dia a dia entre a máxima da estação e a do ERA5 em {vMax.dias.toLocaleString('pt-BR')} dias. Nas
              mínimas cai para {num(vMin?.correlacao_diaria, 2)}
              {vMin && (
                <>
                  {' '}
                  e a estação mede noites {num(Math.abs(vMin.vies))} °C mais {vMin.vies < 0 ? 'frias' : 'quentes'}, em
                  média
                </>
              )}
              : ela registra o extremo de cada hora num ponto só, e a reanálise suaviza os extremos numa célula de 28 km
              que mistura cidade, mata e rio.
            </p>
          </article>
        )}
        {salto && (
          <article>
            <span className="fato-numero">{comSinal(salto.diferenca)}°</span>
            <p>
              foi o salto da máxima da estação em relação ao ERA5 a partir de {salto.ano}, quando o INMET passou a informar
              coordenadas 4 km ao norte. Antes a diferença era de {comSinal(salto.antes, 2)} °C; depois, {comSinal(salto.depois, 2)}{' '}
              °C. Parte do aquecimento recente da estação pode ser só isso.
            </p>
          </article>
        )}
        {preMax && mesmosAnos && (
          <article>
            <span className="fato-numero">{comSinal(preMax.inclinacao_por_decada)}°</span>
            <p>
              por década é a tendência das máximas da estação com as lacunas preenchidas pelo ERA5 ({Math.round(preMax.x_inicio)}–
              {Math.round(preMax.x_fim)}), ainda sem significância (IC 95% {comSinal(preMax.ic95_inferior)} a{' '}
              {comSinal(preMax.ic95_superior)}). Nos mesmos anos, o próprio ERA5 dá {comSinal(mesmosAnos.inclinacao_por_decada)} °C:
              vinte anos são curtos demais.
            </p>
          </article>
        )}
      </section>

      <div className="vies-bloco">
        <h3 className="painel-titulo">Estação menos ERA5, máxima diária média de cada ano</h3>
        <ViesAnual vies={r.vies_anual} periodos={r.vies_por_periodo} anoMudanca={anoMudanca} suspeitos={suspeitos} />
        <p className="legenda mono">
          barras para cima: a estação mediu mais quente que o ERA5 · linhas: média de cada período
          {suspeitos.length > 0 && ` · em destaque, anos fora do padrão (${suspeitos.join(', ')}), provável problema de sensor`}
        </p>
      </div>

      <TabelaValidacao r={r} preenchidos={so5} />
    </section>
  )
}

function TabelaValidacao({ r, preenchidos }: { r: Reanalise; preenchidos: number[] }) {
  return (
    <details className="tabela">
      <summary className="mono">como o ERA5 se compara à estação</summary>
      <p className="nota-tabela">
        Dias válidos da A312 contra o mesmo dia no ERA5 (grade de 0,25°) e no ERA5-Land (0,1°). Viés: estação menos
        reanálise. A correlação das anomalias mensais diz se a reanálise acerta quando um mês foi mais quente ou mais
        frio que o normal, o que importa para preencher lacunas. O ERA5 foi o escolhido por errar menos nas máximas. Na
        série preenchida, {preenchidos.length > 0 ? `${preenchidos.join(', ')} ${preenchidos.length > 1 ? 'têm' : 'tem'} mais da metade dos meses vindos da reanálise` : 'a maior parte dos meses vem da estação'}.
      </p>
      <div className="tabela-rolagem">
        <table>
          <thead>
            <tr>
              <th scope="col">variável</th>
              <th scope="col">modelo</th>
              <th scope="col">dias</th>
              <th scope="col">viés</th>
              <th scope="col">erro médio (REQM)</th>
              <th scope="col">r diário</th>
              <th scope="col">r anomalia mensal</th>
            </tr>
          </thead>
          <tbody>
            {r.validacao.map((v) => (
              <tr key={`${v.variavel}-${v.modelo}`}>
                <th scope="row">{v.descricao}</th>
                <td>{v.modelo === 'era5' ? 'ERA5' : 'ERA5-Land'}</td>
                <td>{v.dias.toLocaleString('pt-BR')}</td>
                <td>{comSinal(v.vies, 2)}</td>
                <td>{num(v.reqm, 2)}</td>
                <td>{num(v.correlacao_diaria, 2)}</td>
                <td>{num(v.correlacao_anomalia_mensal, 2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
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
