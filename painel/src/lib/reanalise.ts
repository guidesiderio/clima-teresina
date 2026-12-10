// Tipos e lógica pura da comparação com a reanálise ERA5. Testado em reanalise.test.ts.
import { comSinal, type Tendencia } from './dados'

export interface Validacao {
  variavel: string
  descricao: string
  modelo: string
  dias: number
  vies: number
  reqm: number
  correlacao_diaria: number | null
  correlacao_anomalia_mensal: number | null
  meses: number
}

export interface ViesAnual {
  ano: number
  dias: number
  vies_temp_max: number | null
  vies_temp_min: number | null
  vies_umidade_min: number | null
}

export interface ViesPeriodo {
  periodo: string
  dias: number
  vies_temp_max: number | null
  vies_temp_min: number | null
  vies_umidade_min: number | null
}

export interface Era5Anual {
  ano: number
  temp_max_media: number
  temp_min_media: number
  temp_media: number
  umidade_min_media: number | null
  chuva_mm: number | null
}

export interface AnualPreenchido {
  ano: number
  meses_inmet: number
  temp_max_media: number
  temp_min_media: number
  temp_media: number
}

export interface Reanalise {
  gerado_em: string
  fonte: string
  modelo_principal: string
  ultimo_dia: string | null
  mudanca_coordenadas: string
  validacao: Validacao[]
  vies_anual: ViesAnual[]
  vies_por_periodo: ViesPeriodo[]
  era5_anual: Era5Anual[]
  anual_preenchido: AnualPreenchido[]
  tendencias: Record<string, Tendencia | null>
}

/** Linha da validação de uma variável (no modelo principal, se não for indicado outro). */
export function validacaoDe(r: Reanalise, variavel: string, modelo = r.modelo_principal): Validacao | null {
  return r.validacao.find((v) => v.variavel === variavel && v.modelo === modelo) ?? null
}

export interface Salto {
  antes: number
  depois: number
  diferenca: number
  ano: number
}

/** Quanto o viés da máxima (A312 − ERA5) mudou com a troca de coordenadas da estação. */
export function saltoDoVies(r: Reanalise, coluna: 'vies_temp_max' | 'vies_temp_min' = 'vies_temp_max'): Salto | null {
  if (r.vies_por_periodo.length !== 2) return null
  const [antes, depois] = r.vies_por_periodo.map((p) => p[coluna])
  if (antes === null || depois === null) return null
  return { antes, depois, diferenca: depois - antes, ano: Number(r.mudanca_coordenadas.slice(0, 4)) }
}

function sobe(t: Tendencia | null | undefined): t is Tendencia {
  return !!t && t.significativa && t.inclinacao_por_decada > 0
}

/** Frase para a abertura: o que a série longa da reanálise diz sobre o aquecimento. */
export function veredictoLongo(r: Reanalise): string | null {
  const max = r.tendencias.era5_1961_temp_max
  const min = r.tendencias.era5_1961_temp_min
  if (!max || !min) return null
  const inicio = Math.round(max.x_inicio)
  const fim = Math.round(max.x_fim)
  if (sobe(max) && sobe(min)) {
    return `Na escala de décadas, a resposta é sim: a reanálise ERA5 mostra as máximas subindo ${comSinal(max.inclinacao_por_decada)} °C e as mínimas ${comSinal(min.inclinacao_por_decada, 2)} °C por década entre ${inicio} e ${fim}.`
  }
  if (sobe(max)) {
    return `Na escala de décadas, as tardes esquentaram: a reanálise ERA5 mostra as máximas subindo ${comSinal(max.inclinacao_por_decada)} °C por década entre ${inicio} e ${fim}.`
  }
  if (sobe(min)) {
    return `Na escala de décadas, as noites esquentaram: a reanálise ERA5 mostra as mínimas subindo ${comSinal(min.inclinacao_por_decada, 2)} °C por década entre ${inicio} e ${fim}.`
  }
  return `Na escala de décadas, a reanálise ERA5 (${inicio} a ${fim}) não mostra uma tendência clara.`
}

/**
 * Anos em que o viés da máxima se afasta mais de `limite` °C da mediana do seu período (antes ou
 * depois da troca de coordenadas): sinal de problema no sensor da estação, não de clima.
 */
export function anosSuspeitos(r: Reanalise, limite = 1, diasMinimos = 200): number[] {
  const corte = Number(r.mudanca_coordenadas.slice(0, 4))
  const grupos = [r.vies_anual.filter((v) => v.ano < corte), r.vies_anual.filter((v) => v.ano >= corte)]
  const suspeitos: number[] = []
  for (const grupo of grupos) {
    const bons = grupo.filter((v) => v.dias >= diasMinimos && v.vies_temp_max !== null)
    if (bons.length < 3) continue
    const ordenados = bons.map((v) => v.vies_temp_max!).sort((a, b) => a - b)
    const meio = Math.floor(ordenados.length / 2)
    const mediana = ordenados.length % 2 ? ordenados[meio] : (ordenados[meio - 1] + ordenados[meio]) / 2
    for (const v of bons) if (Math.abs(v.vies_temp_max! - mediana) > limite) suspeitos.push(v.ano)
  }
  return suspeitos.sort((a, b) => a - b)
}
