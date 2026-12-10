// Tipos e lógica pura do painel. Tudo aqui é testado em dados.test.ts.

export interface Tendencia {
  n: number
  inclinacao_por_decada: number
  ic95_inferior: number
  ic95_superior: number
  intercepto: number
  r2: number
  x_inicio: number
  x_fim: number
  y_inicio: number
  y_fim: number
  significativa: boolean
}

export interface Anual {
  ano: number
  ano_valido: boolean
  pico_calor_valido: boolean
  dias_validos: number
  temp_max_media: number | null
  temp_min_media: number | null
  temp_media: number | null
  temp_max_absoluta: number | null
  temp_min_absoluta: number | null
  dias_40: number | null
  noites_quentes: number | null
  brobro_temp_max: number | null
  brobro_temp_min: number | null
  seco_umidade_min_media: number | null
  seco_umidade_min_absoluta: number | null
}

export interface Mensal {
  ano: number
  mes: number
  mes_valido: boolean
  dias_validos: number
  temp_max_media: number | null
  temp_min_media: number | null
  temp_media: number | null
  temp_max_absoluta: number | null
  temp_min_absoluta: number | null
  dias_40: number
  noites_quentes: number
  umidade_min_media: number | null
  umidade_min_absoluta: number | null
}

export interface Climatologia {
  mes: number
  anos: number
  temp_max_media: number
  temp_min_media: number
  temp_media: number
  umidade_min_media: number
  temp_max_desvio: number | null
}

export interface MesMaisQuente {
  ano: number
  mes: number
  temp_max_media: number
  meses_validos: number
}

export interface Metricas {
  gerado_em: string
  estacao: { codigo: string; nome: string; fonte: string }
  limiares: {
    dia_muito_quente_c: number
    noite_quente_c: number
    meses_brobro: number[]
    meses_secos: number[]
  }
  anual: Anual[]
  mensal: Mensal[]
  mes_mais_quente: MesMaisQuente[]
  climatologia_mensal: Climatologia[]
  tendencias: Record<string, Tendencia | null>
  descricoes: Record<string, string>
}

export interface Leitura {
  observado_em: string
  temperatura_c: number
  sensacao_termica_c: number | null
  umidade_pct: number | null
  descricao: string | null
  vento_velocidade_ms: number | null
}

export const MESES = [
  'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
  'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro',
]
export const MESES_CURTOS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']

/** Número no formato brasileiro, com vírgula decimal. */
export function num(valor: number | null | undefined, casas = 1): string {
  if (valor === null || valor === undefined || Number.isNaN(valor)) return '—'
  return valor.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas })
}

/** Número com sinal explícito (+0,5 / −0,3), usando o sinal de menos tipográfico. */
export function comSinal(valor: number, casas = 1): string {
  const arredondado = Number(valor.toFixed(casas))
  if (arredondado === 0) return num(0, casas)
  return (arredondado > 0 ? '+' : '−') + num(Math.abs(arredondado), casas)
}

export type Veredito = 'sim' | 'de-dia' | 'a-noite' | 'indicios' | 'inconclusivo' | 'nao'

export interface Resposta {
  veredito: Veredito
  titulo: string
  subtitulo: string
}

function sobe(t: Tendencia | null | undefined): boolean {
  return !!t && t.significativa && t.inclinacao_por_decada > 0
}

function desce(t: Tendencia | null | undefined): boolean {
  return !!t && t.significativa && t.inclinacao_por_decada < 0
}

/**
 * Resposta direta à pergunta do painel, montada a partir das tendências das anomalias mensais
 * (a série com mais pontos). Usa só o que passou no teste do intervalo de 95%.
 */
export function responder(m: Metricas): Resposta {
  const max = m.tendencias.anomalia_mensal_temp_max
  const min = m.tendencias.anomalia_mensal_temp_min
  const inicio = max ? Math.floor(max.x_inicio) : m.anual[0]?.ano
  const periodo = `desde ${inicio}`
  if (sobe(max) && sobe(min)) {
    return {
      veredito: 'sim',
      titulo: 'Sim. Os dias e as noites estão mais quentes.',
      subtitulo: `As máximas sobem ${comSinal(max!.inclinacao_por_decada)} °C e as mínimas ${comSinal(min!.inclinacao_por_decada)} °C por década ${periodo}.`,
    }
  }
  if (sobe(max)) {
    return {
      veredito: 'de-dia',
      titulo: 'Sim, de dia. As tardes esquentaram; as noites, não.',
      subtitulo: `A máxima diária sobe ${comSinal(max!.inclinacao_por_decada)} °C por década ${periodo}, já descontada a época do ano. A mínima ficou estável (${comSinal(min?.inclinacao_por_decada ?? 0)} °C por década).`,
    }
  }
  if (sobe(min)) {
    return {
      veredito: 'a-noite',
      titulo: 'Sim, à noite. As madrugadas esfriam menos.',
      subtitulo: `A mínima diária sobe ${comSinal(min!.inclinacao_por_decada)} °C por década ${periodo}; a máxima não mudou de forma clara.`,
    }
  }
  if (desce(max) || desce(min)) {
    return {
      veredito: 'nao',
      titulo: 'Não. A série mostra resfriamento.',
      subtitulo: `Tendência por década: máximas ${comSinal(max?.inclinacao_por_decada ?? 0)} °C, mínimas ${comSinal(min?.inclinacao_por_decada ?? 0)} °C ${periodo}.`,
    }
  }
  if (max && max.inclinacao_por_decada >= 0.1 && max.ic95_superior > -max.ic95_inferior) {
    return {
      veredito: 'indicios',
      titulo: 'Há sinais de tardes mais quentes, mas ainda não dá para cravar.',
      subtitulo: `${periodo[0].toUpperCase()}${periodo.slice(1)}, a máxima diária sobe ${comSinal(max.inclinacao_por_decada)} °C por década, já descontada a época do ano. Com uma série tão curta, o intervalo de 95% vai de ${comSinal(max.ic95_inferior)} a ${comSinal(max.ic95_superior)} °C e ainda inclui zero.`,
    }
  }
  return {
    veredito: 'inconclusivo',
    titulo: 'Ainda não dá para afirmar.',
    subtitulo: `As variações ${periodo} cabem dentro do que o acaso explicaria com uma série tão curta.`,
  }
}

/** Escala linear de `dominio` para `faixa`. */
export function escala(dominio: [number, number], faixa: [number, number]) {
  const [d0, d1] = dominio
  const [f0, f1] = faixa
  const k = d1 === d0 ? 0 : (f1 - f0) / (d1 - d0)
  return (x: number) => f0 + (x - d0) * k
}

/** Marcas "redondas" de eixo entre min e max. */
export function marcas(min: number, max: number, alvo = 5): number[] {
  if (max <= min) return [min]
  const bruto = (max - min) / alvo
  const potencia = 10 ** Math.floor(Math.log10(bruto))
  const passo = [1, 2, 2.5, 5, 10].map((f) => f * potencia).find((p) => p >= bruto) ?? bruto
  const saida: number[] = []
  for (let v = Math.ceil(min / passo) * passo; v <= max + 1e-9; v += passo) {
    saida.push(Number(v.toFixed(10)))
  }
  return saida
}

export interface Celula {
  ano: number
  mes: number
  anomalia: number | null
  valor: number | null
}

/** Anomalia da máxima de cada mês (mês − média do mesmo mês em todos os anos válidos). */
export function anomaliasMensais(m: Metricas): Celula[] {
  const normal = new Map(m.climatologia_mensal.map((c) => [c.mes, c.temp_max_media]))
  return m.mensal.map((linha) => {
    const valido = linha.mes_valido && linha.temp_max_media !== null
    const base = normal.get(linha.mes)
    return {
      ano: linha.ano,
      mes: linha.mes,
      valor: valido ? linha.temp_max_media : null,
      anomalia: valido && base !== undefined ? linha.temp_max_media! - base : null,
    }
  })
}

/** Cor divergente azul → neutro → vermelho para uma anomalia em °C (satura em ±limite). */
export function corAnomalia(anomalia: number | null, limite = 2.5): string {
  if (anomalia === null) return 'var(--sem-dado)'
  const t = Math.max(-1, Math.min(1, anomalia / limite))
  // Paleta de 9 tons, do frio ao quente, com o centro em papel.
  const paleta = [
    '#1d4e89', '#3b75af', '#7fa8cf', '#c3d5e6', '#ece4d4',
    '#f2c29b', '#e58a5a', '#c8502c', '#8e2312',
  ]
  const indice = Math.round(((t + 1) / 2) * (paleta.length - 1))
  return paleta[indice]
}

export interface ComparacaoMes {
  ano: number
  mes: number
  valor: number
  normal: number
  diferenca: number
  desvios: number | null
  posicao: number
  total: number
}

/** Último mês válido do histórico comparado com a média do mesmo mês nos outros anos. */
export function ultimoMesContraNormal(m: Metricas): ComparacaoMes | null {
  const validos = m.mensal.filter((l) => l.mes_valido && l.temp_max_media !== null)
  const ultimo = validos.at(-1)
  if (!ultimo) return null
  const normal = m.climatologia_mensal.find((c) => c.mes === ultimo.mes)
  if (!normal) return null
  const mesmos = validos.filter((l) => l.mes === ultimo.mes).map((l) => l.temp_max_media!)
  const ordenados = [...mesmos].sort((a, b) => b - a)
  const diferenca = ultimo.temp_max_media! - normal.temp_max_media
  return {
    ano: ultimo.ano,
    mes: ultimo.mes,
    valor: ultimo.temp_max_media!,
    normal: normal.temp_max_media,
    diferenca,
    desvios: normal.temp_max_desvio ? diferenca / normal.temp_max_desvio : null,
    posicao: ordenados.indexOf(ultimo.temp_max_media!) + 1,
    total: mesmos.length,
  }
}

export interface ResumoRecentes {
  atual: Leitura
  maxima24h: number
  minima24h: number
  normalMax: number | null
  normalMin: number | null
}

/** Última leitura e extremos das últimas 24 horas da coleta contínua. */
export function resumirRecentes(leituras: Leitura[], m: Metricas | null, agora = new Date()): ResumoRecentes | null {
  if (leituras.length === 0) return null
  const ordenadas = [...leituras].sort((a, b) => a.observado_em.localeCompare(b.observado_em))
  const atual = ordenadas.at(-1)!
  const limite = agora.getTime() - 24 * 3600 * 1000
  const ultimas = ordenadas.filter((l) => new Date(l.observado_em).getTime() >= limite)
  const base = ultimas.length ? ultimas : [atual]
  const temps = base.map((l) => l.temperatura_c)
  const mes = mesLocal(atual.observado_em)
  const normal = m?.climatologia_mensal.find((c) => c.mes === mes)
  return {
    atual,
    maxima24h: Math.max(...temps),
    minima24h: Math.min(...temps),
    normalMax: normal?.temp_max_media ?? null,
    normalMin: normal?.temp_min_media ?? null,
  }
}

/** Mês (1–12) no horário de Teresina (UTC−3, sem horário de verão). */
export function mesLocal(iso: string): number {
  const d = new Date(new Date(iso).getTime() - 3 * 3600 * 1000)
  return d.getUTCMonth() + 1
}

/** Data e hora no horário de Teresina, ex.: "10/12 02:10". */
export function horaLocal(iso: string): string {
  return new Date(iso).toLocaleString('pt-BR', {
    timeZone: 'America/Fortaleza',
    day: '2-digit',
    month: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  })
}

/** Anos com dado numa coluna, em ordem. */
export function serie<K extends keyof Anual>(m: Metricas, coluna: K): { ano: number; valor: number | null }[] {
  return m.anual.map((a) => ({ ano: a.ano, valor: (a[coluna] as number | null) ?? null }))
}

/** Pontos da reta de tendência nos extremos do período ajustado. */
export function retaTendencia(t: Tendencia | null | undefined): [number, number][] {
  if (!t) return []
  return [
    [t.x_inicio, t.y_inicio],
    [t.x_fim, t.y_fim],
  ]
}

export interface Recorde {
  ano: number
  valor: number
  segundo: { ano: number; valor: number } | null
}

/** Maior valor de uma coluna anual e o segundo colocado. */
export function recorde(m: Metricas, coluna: keyof Anual): Recorde | null {
  const linhas = m.anual
    .filter((a) => typeof a[coluna] === 'number')
    .map((a) => ({ ano: a.ano, valor: a[coluna] as number }))
    .sort((a, b) => b.valor - a.valor || b.ano - a.ano)
  if (!linhas.length) return null
  return { ...linhas[0], segundo: linhas[1] ?? null }
}
