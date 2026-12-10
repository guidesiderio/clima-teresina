import { describe, expect, it } from 'vitest'
import {
  anomaliasMensais,
  comSinal,
  corAnomalia,
  escala,
  marcas,
  mesLocal,
  num,
  recorde,
  responder,
  resumirRecentes,
  retaTendencia,
  ultimoMesContraNormal,
  type Leitura,
  type Metricas,
  type Tendencia,
} from './dados'

function tendencia(inclinacao: number, significativa: boolean): Tendencia {
  return {
    n: 100,
    inclinacao_por_decada: inclinacao,
    ic95_inferior: inclinacao - (significativa ? 0.1 : 1),
    ic95_superior: inclinacao + (significativa ? 0.1 : 1),
    intercepto: 0,
    r2: 0.1,
    x_inicio: 2008.04,
    x_fim: 2026.9,
    y_inicio: -0.4,
    y_fim: 0.5,
    significativa,
  }
}

function metricas(max: Tendencia | null, min: Tendencia | null): Metricas {
  return {
    gerado_em: '2026-12-10',
    estacao: { codigo: 'A312', nome: 'Teresina', fonte: 'INMET' },
    limiares: { dia_muito_quente_c: 40, noite_quente_c: 25, meses_brobro: [9, 10, 11, 12], meses_secos: [7, 8, 9, 10] },
    anual: [],
    mensal: [
      mensal(2024, 11, 37, true),
      mensal(2025, 11, 38, true),
      mensal(2026, 10, 39, true),
      mensal(2026, 11, 39.5, true),
      mensal(2026, 12, 35, false),
    ],
    mes_mais_quente: [],
    climatologia_mensal: [
      { mes: 10, anos: 1, temp_max_media: 38, temp_min_media: 24, temp_media: 30, umidade_min_media: 26, temp_max_desvio: null },
      { mes: 11, anos: 3, temp_max_media: 38, temp_min_media: 24, temp_media: 30, umidade_min_media: 30, temp_max_desvio: 1 },
      { mes: 12, anos: 3, temp_max_media: 35, temp_min_media: 23.5, temp_media: 29, umidade_min_media: 37, temp_max_desvio: 1 },
    ],
    tendencias: { anomalia_mensal_temp_max: max, anomalia_mensal_temp_min: min },
    descricoes: {},
  }
}

function mensal(ano: number, mes: number, max: number, valido: boolean) {
  return {
    ano, mes, mes_valido: valido, dias_validos: valido ? 30 : 5,
    temp_max_media: max, temp_min_media: 24, temp_media: 30, temp_max_absoluta: max + 2,
    temp_min_absoluta: 22, dias_40: 0, noites_quentes: 0, umidade_min_media: 30, umidade_min_absoluta: 20,
  }
}

describe('formatação', () => {
  it('usa vírgula decimal e travessão para nulos', () => {
    expect(num(34.567)).toBe('34,6')
    expect(num(2, 0)).toBe('2')
    expect(num(null)).toBe('—')
  })

  it('mostra o sinal, com menos tipográfico e sem "−0"', () => {
    expect(comSinal(0.5)).toBe('+0,5')
    expect(comSinal(-0.34)).toBe('−0,3')
    expect(comSinal(-0.04)).toBe('0,0')
  })
})

describe('responder', () => {
  it('só as máximas subindo: "de dia"', () => {
    const r = responder(metricas(tendencia(0.5, true), tendencia(0.02, false)))
    expect(r.veredito).toBe('de-dia')
    expect(r.subtitulo).toContain('+0,5 °C por década desde 2008')
  })

  it('as duas subindo: "sim"', () => {
    expect(responder(metricas(tendencia(0.5, true), tendencia(0.3, true))).veredito).toBe('sim')
  })

  it('só as mínimas subindo: "à noite"', () => {
    expect(responder(metricas(tendencia(0.2, false), tendencia(0.3, true))).veredito).toBe('a-noite')
  })

  it('máxima subindo sem significância: indícios, com o intervalo', () => {
    const r = responder(metricas({ ...tendencia(0.5, false), ic95_inferior: -0.28, ic95_superior: 1.28 }, null))
    expect(r.veredito).toBe('indicios')
    expect(r.subtitulo).toContain('de −0,3 a +1,3 °C')
    expect(r.subtitulo.startsWith('Desde 2008')).toBe(true)
  })

  it('nada significativo: inconclusivo', () => {
    expect(responder(metricas(tendencia(0.05, false), null)).veredito).toBe('inconclusivo')
  })

  it('queda significativa: "não"', () => {
    expect(responder(metricas(tendencia(-0.4, true), tendencia(0, false))).veredito).toBe('nao')
  })
})

describe('escalas e eixos', () => {
  it('escala linear', () => {
    const x = escala([2000, 2020], [0, 100])
    expect(x(2010)).toBe(50)
    expect(escala([1, 1], [0, 10])(1)).toBe(0)
  })

  it('marcas redondas', () => {
    expect(marcas(31.2, 36.8)).toEqual([32, 34, 36])
    expect(marcas(0, 25)).toEqual([0, 5, 10, 15, 20, 25])
    expect(marcas(3, 3)).toEqual([3])
  })

  it('cor da anomalia satura e trata nulo', () => {
    expect(corAnomalia(null)).toBe('var(--sem-dado)')
    expect(corAnomalia(0)).toBe('#ece4d4')
    expect(corAnomalia(10)).toBe(corAnomalia(2.5))
    expect(corAnomalia(-10)).toBe('#1d4e89')
  })
})

describe('anomalias e comparação', () => {
  it('anomalia só em meses válidos', () => {
    const celulas = anomaliasMensais(metricas(null, null))
    expect(celulas.find((c) => c.ano === 2026 && c.mes === 11)?.anomalia).toBeCloseTo(1.5)
    expect(celulas.find((c) => c.ano === 2026 && c.mes === 12)?.anomalia).toBeNull()
  })

  it('último mês válido contra a normal', () => {
    const c = ultimoMesContraNormal(metricas(null, null))!
    expect([c.ano, c.mes]).toEqual([2026, 11])
    expect(c.diferenca).toBeCloseTo(1.5)
    expect(c.desvios).toBeCloseTo(1.5)
    expect(c.posicao).toBe(1)
    expect(c.total).toBe(3)
  })

  it('reta de tendência usa as pontas exportadas', () => {
    expect(retaTendencia(tendencia(0.5, true))).toEqual([
      [2008.04, -0.4],
      [2026.9, 0.5],
    ])
    expect(retaTendencia(null)).toEqual([])
  })
})

describe('leituras recentes', () => {
  const leituras: Leitura[] = [
    { observado_em: '2026-12-09T17:00:00Z', temperatura_c: 36.1, sensacao_termica_c: 37, umidade_pct: 40, descricao: 'nublado', vento_velocidade_ms: 2 },
    { observado_em: '2026-12-10T05:00:00Z', temperatura_c: 25.8, sensacao_termica_c: 26.7, umidade_pct: 83, descricao: 'céu limpo', vento_velocidade_ms: 1 },
    { observado_em: '2026-12-08T17:00:00Z', temperatura_c: 39.0, sensacao_termica_c: 40, umidade_pct: 30, descricao: 'sol', vento_velocidade_ms: 3 },
  ]

  it('resume as últimas 24 horas e compara com a normal do mês local', () => {
    const r = resumirRecentes(leituras, metricas(null, null), new Date('2026-12-10T05:30:00Z'))!
    expect(r.atual.temperatura_c).toBe(25.8)
    expect(r.maxima24h).toBe(36.1)
    expect(r.minima24h).toBe(25.8)
    expect(r.normalMax).toBe(35)
  })

  it('lista vazia', () => {
    expect(resumirRecentes([], null)).toBeNull()
  })

  it('mês local de Teresina (UTC−3)', () => {
    expect(mesLocal('2026-12-01T02:00:00Z')).toBe(11)
    expect(mesLocal('2026-12-01T03:00:00Z')).toBe(12)
  })
})

describe('recorde', () => {
  it('maior valor e segundo colocado, ignorando nulos', () => {
    const m = metricas(null, null)
    m.anual = [2015, 2016, 2024, 2026].map((ano, i) => ({
      ano, ano_valido: true, pico_calor_valido: true, dias_validos: 365,
      temp_max_media: null, temp_min_media: null, temp_media: null, temp_max_absoluta: null,
      temp_min_absoluta: null, dias_40: [7, 8, null, 25][i], noites_quentes: null,
      brobro_temp_max: null, brobro_temp_min: null, seco_umidade_min_media: null,
      seco_umidade_min_absoluta: null,
    }))
    expect(recorde(m, 'dias_40')).toEqual({ ano: 2026, valor: 25, segundo: { ano: 2016, valor: 8 } })
    expect(recorde(m, 'temp_media')).toBeNull()
  })
})
