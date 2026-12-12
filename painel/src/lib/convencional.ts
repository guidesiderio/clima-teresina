// Tipos e lógica pura da estação convencional 82578 (BDMEP/INMET). Testado em convencional.test.ts.
import { comSinal, num, type Tendencia } from './dados'

export interface DescarteRegra {
  regra: string
  descricao: string
  ocorrencias: number
}

export interface AnualConvencional {
  ano: number
  meses_validos_temp_max: number
  meses_validos_temp_min: number
  meses_validos_temp_media: number
  meses_validos_chuva: number
  temp_max_valido: boolean
  temp_min_valido: boolean
  temp_media_valido: boolean
  chuva_valido: boolean
  pico_calor_max_valido: boolean
  pico_calor_min_valido: boolean
  temp_max_media: number | null
  temp_min_media: number | null
  temp_media: number | null
  dias_40: number | null
  noites_quentes: number | null
  chuva_mm: number | null
}

export interface ComparacaoA312Total {
  variavel: string
  descricao: string
  dias: number
  vies: number | null
  reqm: number | null
  correlacao: number | null
}

export interface ComparacaoA312Ano {
  ano: number
  dias_temp_max: number
  vies_temp_max: number | null
  reqm_temp_max: number | null
  correlacao_temp_max: number | null
  dias_temp_min: number
  vies_temp_min: number | null
  reqm_temp_min: number | null
  correlacao_temp_min: number | null
}

export interface ViesEra5Decada {
  decada: number
  dias_temp_max: number
  vies_temp_max: number | null
  dias_temp_min: number
  vies_temp_min: number | null
}

export interface ResumoEstabilidade {
  decadas_avaliadas: number
  decada_min: number
  vies_min: number
  decada_max: number
  vies_max: number
  amplitude: number
  mudanca_patamar: boolean
}

export interface Convencional {
  gerado_em: string
  estacao: {
    codigo: string
    nome: string
    fonte: string
    situacao: string
    latitude: number | null
    longitude: number | null
    altitude: number | null
    primeiro_dia: string | null
    ultimo_dia: string | null
  }
  regras: {
    fracao_minima_mes: number
    meses_validos_minimos_ano: number
    meses_pico_calor: number[]
    dia_muito_quente_c: number
    noite_quente_c: number
    faixas: Record<string, number[]>
    descartes: DescarteRegra[]
    total_descartes: number
  }
  anual: AnualConvencional[]
  comparacao_a312: {
    total: ComparacaoA312Total[]
    por_ano: ComparacaoA312Ano[]
  }
  vies_era5_por_decada: ViesEra5Decada[]
  estabilidade_vies_era5: {
    limite_amplitude_c: number
    dias_minimos_decada: number
    temp_max: ResumoEstabilidade | null
    temp_min: ResumoEstabilidade | null
  }
  tendencias: Record<string, Tendencia | null>
}

export interface PontoAnual {
  ano: number
  valor: number | null
}

export interface PontoValido {
  ano: number
  valor: number
}

/** Extrai uma série anual da convencional mantendo os anos sem dado como null. */
export function serieConvencional(
  c: Convencional,
  coluna: 'temp_max_media' | 'temp_min_media' | 'temp_media' | 'dias_40' | 'noites_quentes',
): PontoAnual[] {
  return c.anual.map((a) => ({ ano: a.ano, valor: a[coluna] }))
}

/**
 * Quebra uma série anual em trechos contínuos de anos consecutivos com dado.
 * Lacunas (valor null ou salto de ano) iniciam um novo trecho para nunca ligar 1967 a 1976.
 */
export function segmentosContinuos(pontos: PontoAnual[]): PontoValido[][] {
  const ordenados = [...pontos].sort((a, b) => a.ano - b.ano)
  const trechos: PontoValido[][] = []
  let atual: PontoValido[] = []
  for (const p of ordenados) {
    if (p.valor === null) {
      if (atual.length) trechos.push(atual)
      atual = []
      continue
    }
    const anterior = atual.at(-1)
    if (anterior && p.ano !== anterior.ano + 1) {
      trechos.push(atual)
      atual = []
    }
    atual.push({ ano: p.ano, valor: p.valor })
  }
  if (atual.length) trechos.push(atual)
  return trechos
}

/** Comparação total convencional − A312 para uma variável. */
export function comparacaoA312De(
  c: Convencional,
  variavel: 'temp_max' | 'temp_min',
): ComparacaoA312Total | null {
  return c.comparacao_a312.total.find((item) => item.variavel === variavel) ?? null
}

function sobe(t: Tendencia | null | undefined): t is Tendencia {
  return !!t && t.significativa && t.inclinacao_por_decada > 0
}

/** Frase-resumo sobre a tendência longa medida na estação convencional. */
export function resumoConvencional(c: Convencional): string | null {
  const max = c.tendencias.convencional_temp_max
  const min = c.tendencias.convencional_temp_min
  if (!max && !min) return null
  if (sobe(max) && sobe(min)) {
    return `A estação convencional ${c.estacao.codigo} confirma os dois sinais: máximas sobem ${comSinal(max.inclinacao_por_decada, 2)} °C (${Math.round(max.x_inicio)}–${Math.round(max.x_fim)}) e mínimas ${comSinal(min.inclinacao_por_decada, 2)} °C por década.`
  }
  if (sobe(max)) {
    return `A estação convencional ${c.estacao.codigo} (${Math.round(max.x_inicio)}–${Math.round(max.x_fim)}) confirma o aquecimento das tardes: máximas sobem ${comSinal(max.inclinacao_por_decada, 2)} °C por década (IC 95% ${comSinal(max.ic95_inferior, 2)} a ${comSinal(max.ic95_superior, 2)}).`
  }
  if (sobe(min)) {
    return `A estação convencional ${c.estacao.codigo} (${Math.round(min.x_inicio)}–${Math.round(min.x_fim)}) mostra mínimas subindo ${comSinal(min.inclinacao_por_decada, 2)} °C por década, sem tendência clara nas máximas.`
  }
  const ref = max ?? min!
  return `Na estação convencional ${c.estacao.codigo} (${Math.round(ref.x_inicio)}–${Math.round(ref.x_fim)}), as tendências anuais não passam no teste de 95%.`
}

export interface ResumoCobertura {
  anoInicial: number
  anoFinal: number
  totalAnos: number
  anosValidos: number
  ultimoAnoValido: number | null
  ultimoAnoComMedicao: number | null
}

/** Resume cobertura e lacunas da convencional até o último ano com medições registradas. */
export function resumoCobertura(
  c: Convencional,
  coluna: 'temp_max_valido' | 'temp_min_valido' | 'pico_calor_max_valido' = 'temp_max_valido',
): ResumoCobertura | null {
  if (!c.anual.length) return null
  const ultimoAnoComDado = c.estacao.ultimo_dia
    ? Number(c.estacao.ultimo_dia.slice(0, 4))
    : c.anual.at(-1)!.ano
  const ativos = c.anual.filter((a) => a.ano <= ultimoAnoComDado)
  if (!ativos.length) return null
  const validos = ativos.filter((a) => a[coluna])
  const colunaMeses = coluna === 'temp_min_valido' ? 'meses_validos_temp_min' : 'meses_validos_temp_max'
  const comMedicao = ativos.filter((a) => a[colunaMeses] > 0)
  return {
    anoInicial: ativos[0].ano,
    anoFinal: ativos.at(-1)!.ano,
    totalAnos: ativos.length,
    anosValidos: validos.length,
    ultimoAnoValido: validos.at(-1)?.ano ?? null,
    ultimoAnoComMedicao: comMedicao.at(-1)?.ano ?? null,
  }
}

/** Formata data ISO AAAA-MM-DD como DD/MM/AAAA. */
export function dataBr(iso: string | null | undefined): string {
  if (!iso) return '—'
  const partes = iso.split('-')
  return partes.length === 3 ? `${partes[2]}/${partes[1]}/${partes[0]}` : iso
}

/** Anos em que a diferença máxima convencional − A312 excede o limiar (sinal de sensor na A312). */
export function anosDivergenciaA312(c: Convencional, limite = 1.0, diasMinimos = 200): number[] {
  return c.comparacao_a312.por_ano
    .filter((a) => a.dias_temp_max >= diasMinimos && a.vies_temp_max !== null && Math.abs(a.vies_temp_max) > limite)
    .map((a) => a.ano)
}

/** Recorde de dias ≥ 40 °C na convencional. */
export function recordeDias40(c: Convencional): { ano: number; valor: number } | null {
  const validos = c.anual
    .filter((a) => a.dias_40 !== null)
    .sort((a, b) => b.dias_40! - a.dias_40! || b.ano - a.ano)
  return validos.length ? { ano: validos[0].ano, valor: validos[0].dias_40! } : null
}

/** Texto curto de amplitude do viés convencional − ERA5 por década. */
export function textoEstabilidadeMin(c: Convencional): string | null {
  const est = c.estabilidade_vies_era5.temp_min
  if (!est) return null
  return `${num(est.amplitude, 2)} °C entre décadas (${est.decada_min}s: ${comSinal(est.vies_min, 2)} °C; ${est.decada_max}s: ${comSinal(est.vies_max, 2)} °C)`
}
