import { describe, expect, it } from 'vitest'
import type { Tendencia } from './dados'
import {
  anosDivergenciaA312,
  comparacaoA312De,
  dataBr,
  recordeDias40,
  resumoCobertura,
  resumoConvencional,
  segmentosContinuos,
  serieConvencional,
  textoEstabilidadeMin,
  type AnualConvencional,
  type Convencional,
} from './convencional'

function tendencia(inclinacao: number, inferior: number, superior: number, xInicio = 1961, xFim = 2020): Tendencia {
  return {
    n: 46,
    inclinacao_por_decada: inclinacao,
    ic95_inferior: inferior,
    ic95_superior: superior,
    intercepto: 0,
    r2: 0.25,
    x_inicio: xInicio,
    x_fim: xFim,
    y_inicio: 33.4,
    y_fim: 34.4,
    significativa: inferior > 0 || superior < 0,
  }
}

function linhaAnual(ano: number, parcial: Partial<AnualConvencional> = {}): AnualConvencional {
  return {
    ano,
    meses_validos_temp_max: 12,
    meses_validos_temp_min: 12,
    meses_validos_temp_media: 12,
    meses_validos_chuva: 12,
    temp_max_valido: true,
    temp_min_valido: true,
    temp_media_valido: true,
    chuva_valido: true,
    pico_calor_max_valido: true,
    pico_calor_min_valido: true,
    temp_max_media: 34.0,
    temp_min_media: 22.5,
    temp_media: 27.8,
    dias_40: 0,
    noites_quentes: 5,
    chuva_mm: 1400,
    ...parcial,
  }
}

function base(parcial: Partial<Convencional> = {}): Convencional {
  return {
    gerado_em: '2026-12-12',
    estacao: {
      codigo: '82578',
      nome: 'Teresina',
      fonte: 'INMET (BDMEP)',
      situacao: 'Fechada',
      latitude: -5.03,
      longitude: -42.8,
      altitude: 75.73,
      primeiro_dia: '1961-01-01',
      ultimo_dia: '2024-12-07',
    },
    regras: {
      fracao_minima_mes: 0.8,
      meses_validos_minimos_ano: 10,
      meses_pico_calor: [9, 10, 11],
      dia_muito_quente_c: 40,
      noite_quente_c: 25,
      faixas: { temp_max: [10, 46] },
      descartes: [],
      total_descartes: 0,
    },
    anual: [
      linhaAnual(1967, { temp_max_media: 33.5, dias_40: 0 }),
      linhaAnual(1968, { temp_max_valido: false, temp_max_media: null, pico_calor_max_valido: false, dias_40: null }),
      linhaAnual(1976, { temp_max_media: 33.9, dias_40: 1 }),
      linhaAnual(2015, { temp_max_media: 35.34, dias_40: 12 }),
      linhaAnual(2021, { meses_validos_temp_max: 9, temp_max_valido: false, temp_max_media: null, pico_calor_max_valido: false, dias_40: null }),
      linhaAnual(2024, { meses_validos_temp_max: 0, temp_max_valido: false, temp_max_media: null, pico_calor_max_valido: false, dias_40: null }),
      linhaAnual(2025, { temp_max_valido: false, temp_min_valido: false, temp_max_media: null, temp_min_media: null, pico_calor_max_valido: false, dias_40: null }),
    ],
    comparacao_a312: {
      total: [
        { variavel: 'temp_max', descricao: 'Máxima', dias: 4159, vies: 0.21, reqm: 1.06, correlacao: 0.92 },
        { variavel: 'temp_min', descricao: 'Mínima', dias: 4644, vies: -0.24, reqm: 1.11, correlacao: 0.77 },
      ],
      por_ano: [
        { ano: 2008, dias_temp_max: 337, vies_temp_max: 1.35, reqm_temp_max: 1.5, correlacao_temp_max: 0.9, dias_temp_min: 227, vies_temp_min: -1.47, reqm_temp_min: 1.6, correlacao_temp_min: 0.7 },
        { ano: 2012, dias_temp_max: 333, vies_temp_max: -0.28, reqm_temp_max: 0.6, correlacao_temp_max: 0.95, dias_temp_min: 333, vies_temp_min: -0.41, reqm_temp_min: 0.7, correlacao_temp_min: 0.85 },
        { ano: 2018, dias_temp_max: 344, vies_temp_max: 1.35, reqm_temp_max: 1.5, correlacao_temp_max: 0.9, dias_temp_min: 343, vies_temp_min: -1.47, reqm_temp_min: 1.6, correlacao_temp_min: 0.7 },
        { ano: 2020, dias_temp_max: 76, vies_temp_max: -1.4, reqm_temp_max: 1.5, correlacao_temp_max: 0.8, dias_temp_min: 76, vies_temp_min: 0.34, reqm_temp_min: 0.5, correlacao_temp_min: 0.8 },
      ],
    },
    vies_era5_por_decada: [
      { decada: 1980, dias_temp_max: 3095, vies_temp_max: 0.57, dias_temp_min: 3013, vies_temp_min: -1.62 },
      { decada: 2020, dias_temp_max: 548, vies_temp_max: 0.53, dias_temp_min: 1466, vies_temp_min: -0.3 },
    ],
    estabilidade_vies_era5: {
      limite_amplitude_c: 0.5,
      dias_minimos_decada: 365,
      temp_max: { decadas_avaliadas: 7, decada_min: 2000, vies_min: 0.12, decada_max: 1980, vies_max: 0.57, amplitude: 0.45, mudanca_patamar: false },
      temp_min: { decadas_avaliadas: 7, decada_min: 1980, vies_min: -1.62, decada_max: 2020, vies_max: -0.3, amplitude: 1.32, mudanca_patamar: true },
    },
    tendencias: {
      convencional_temp_max: tendencia(0.16, 0.03, 0.28),
      convencional_temp_min: tendencia(0.06, -0.13, 0.26, 1961, 2024),
    },
    ...parcial,
  }
}

describe('segmentosContinuos', () => {
  it('quebra em lacunas null e em saltos de ano (nunca liga 1967 a 1976)', () => {
    const trechos = segmentosContinuos([
      { ano: 1966, valor: 33.1 },
      { ano: 1967, valor: 33.5 },
      { ano: 1968, valor: null },
      { ano: 1976, valor: 33.9 },
      { ano: 1977, valor: 34.1 },
      { ano: 1979, valor: 34.4 },
    ])
    expect(trechos).toEqual([
      [{ ano: 1966, valor: 33.1 }, { ano: 1967, valor: 33.5 }],
      [{ ano: 1976, valor: 33.9 }, { ano: 1977, valor: 34.1 }],
      [{ ano: 1979, valor: 34.4 }],
    ])
  })

  it('devolve lista vazia quando todos os valores são nulos', () => {
    expect(segmentosContinuos([{ ano: 1969, valor: null }, { ano: 1970, valor: null }])).toEqual([])
  })
})

describe('serieConvencional e comparacaoA312De', () => {
  it('extrai a série anual preservando nulos', () => {
    const s = serieConvencional(base(), 'temp_max_media')
    expect(s.map((p) => p.valor)).toEqual([33.5, null, 33.9, 35.34, null, null, null])
  })

  it('retorna a comparação certa por variável', () => {
    expect(comparacaoA312De(base(), 'temp_max')?.vies).toBe(0.21)
    expect(comparacaoA312De(base(), 'temp_min')?.vies).toBe(-0.24)
    expect(comparacaoA312De(base({ comparacao_a312: { total: [], por_ano: [] } }), 'temp_max')).toBeNull()
  })
})

describe('resumoConvencional', () => {
  it('destaca o aquecimento das tardes quando só a máxima é significativa', () => {
    const frase = resumoConvencional(base())!
    expect(frase).toContain('82578')
    expect(frase).toContain('1961–2020')
    expect(frase).toContain('+0,16 °C')
    expect(frase).toContain('aquecimento das tardes')
  })

  it('cobre ambos os sinais, só mínimas e caso não significativo', () => {
    const ambos = base({
      tendencias: {
        convencional_temp_max: tendencia(0.2, 0.1, 0.3),
        convencional_temp_min: tendencia(0.15, 0.05, 0.25),
      },
    })
    expect(resumoConvencional(ambos)).toContain('confirma os dois sinais')

    const soMin = base({
      tendencias: {
        convencional_temp_max: tendencia(0.05, -0.1, 0.2),
        convencional_temp_min: tendencia(0.15, 0.05, 0.25),
      },
    })
    expect(resumoConvencional(soMin)).toContain('mínimas subindo')

    const nada = base({
      tendencias: {
        convencional_temp_max: tendencia(0.05, -0.1, 0.2),
        convencional_temp_min: tendencia(0.02, -0.1, 0.14),
      },
    })
    expect(resumoConvencional(nada)).toContain('não passam no teste de 95%')
    expect(resumoConvencional(base({ tendencias: {} }))).toBeNull()
  })
})

describe('resumoCobertura, anosDivergenciaA312, recordeDias40 e formatação', () => {
  it('conta anos ativos até ultimo_dia ignorando 2025 todo nulo', () => {
    const cov = resumoCobertura(base(), 'temp_max_valido')!
    expect(cov.anoInicial).toBe(1967)
    expect(cov.anoFinal).toBe(2024)
    expect(cov.totalAnos).toBe(6)
    expect(cov.anosValidos).toBe(3)
    expect(cov.ultimoAnoValido).toBe(2015)
    expect(cov.ultimoAnoComMedicao).toBe(2021)
  })

  it('identifica anos com forte divergência contra a A312 com dias suficientes', () => {
    expect(anosDivergenciaA312(base())).toEqual([2008, 2018])
  })

  it('encontra o recorde de dias ≥ 40 °C e formata datas e estabilidade', () => {
    expect(recordeDias40(base())).toEqual({ ano: 2015, valor: 12 })
    expect(dataBr('2024-12-07')).toBe('07/12/2024')
    expect(dataBr(null)).toBe('—')
    expect(textoEstabilidadeMin(base())).toContain('1,32 °C')
    expect(textoEstabilidadeMin(base())).toContain('1980s')
  })
})
