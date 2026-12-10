import { describe, expect, it } from 'vitest'
import type { Tendencia } from './dados'
import { anosSuspeitos, saltoDoVies, validacaoDe, veredictoLongo, type Reanalise } from './reanalise'

function tendencia(inclinacao: number, inferior: number, superior: number): Tendencia {
  return {
    n: 65,
    inclinacao_por_decada: inclinacao,
    ic95_inferior: inferior,
    ic95_superior: superior,
    intercepto: 0,
    r2: 0.3,
    x_inicio: 1961,
    x_fim: 2025,
    y_inicio: 33,
    y_fim: 34,
    significativa: inferior > 0 || superior < 0,
  }
}

function base(parcial: Partial<Reanalise> = {}): Reanalise {
  return {
    gerado_em: '2026-12-10',
    fonte: 'ERA5',
    modelo_principal: 'era5',
    ultimo_dia: '2026-12-03',
    mudanca_coordenadas: '2019-01-01',
    validacao: [
      { variavel: 'temp_max', descricao: 'Máxima', modelo: 'era5', dias: 5861, vies: 0.27, reqm: 1.3, correlacao_diaria: 0.88, correlacao_anomalia_mensal: 0.66, meses: 150 },
      { variavel: 'temp_max', descricao: 'Máxima', modelo: 'era5_land', dias: 5861, vies: 0.97, reqm: 1.83, correlacao_diaria: 0.86, correlacao_anomalia_mensal: 0.67, meses: 150 },
    ],
    vies_anual: [],
    vies_por_periodo: [
      { periodo: 'antes de 2019', dias: 3983, vies_temp_max: 0.0, vies_temp_min: -1.1, vies_umidade_min: -5 },
      { periodo: 'desde 2019', dias: 1878, vies_temp_max: 0.85, vies_temp_min: -0.73, vies_umidade_min: -7.9 },
    ],
    era5_anual: [],
    anual_preenchido: [],
    tendencias: {
      era5_1961_temp_max: tendencia(0.29, 0.17, 0.41),
      era5_1961_temp_min: tendencia(0.16, 0.06, 0.26),
    },
    ...parcial,
  }
}

describe('validacaoDe', () => {
  it('usa o modelo principal por padrão e aceita outro', () => {
    expect(validacaoDe(base(), 'temp_max')?.vies).toBe(0.27)
    expect(validacaoDe(base(), 'temp_max', 'era5_land')?.vies).toBe(0.97)
    expect(validacaoDe(base(), 'temp_min')).toBeNull()
  })
})

describe('saltoDoVies', () => {
  it('calcula a mudança de patamar na troca de coordenadas', () => {
    const s = saltoDoVies(base())!
    expect(s.ano).toBe(2019)
    expect(s.antes).toBe(0)
    expect(s.diferenca).toBeCloseTo(0.85)
    expect(saltoDoVies(base(), 'vies_temp_min')!.diferenca).toBeCloseTo(0.37)
  })

  it('devolve null sem os dois períodos', () => {
    expect(saltoDoVies(base({ vies_por_periodo: [] }))).toBeNull()
    const r = base()
    r.vies_por_periodo[1].vies_temp_max = null
    expect(saltoDoVies(r)).toBeNull()
  })
})

describe('veredictoLongo', () => {
  it('diz sim quando máximas e mínimas sobem com significância', () => {
    const frase = veredictoLongo(base())!
    expect(frase).toContain('a resposta é sim')
    expect(frase).toContain('+0,3 °C')
    expect(frase).toContain('+0,16 °C')
    expect(frase).toContain('entre 1961 e 2025')
  })

  it('separa dia e noite e o caso sem tendência', () => {
    const soMax = base({ tendencias: { era5_1961_temp_max: tendencia(0.29, 0.17, 0.41), era5_1961_temp_min: tendencia(0.1, -0.05, 0.25) } })
    expect(veredictoLongo(soMax)).toContain('as tardes esquentaram')
    const soMin = base({ tendencias: { era5_1961_temp_max: tendencia(0.1, -0.1, 0.3), era5_1961_temp_min: tendencia(0.16, 0.06, 0.26) } })
    expect(veredictoLongo(soMin)).toContain('as noites esquentaram')
    const nada = base({ tendencias: { era5_1961_temp_max: tendencia(0.1, -0.1, 0.3), era5_1961_temp_min: tendencia(0, -0.1, 0.1) } })
    expect(veredictoLongo(nada)).toContain('não mostra uma tendência clara')
    expect(veredictoLongo(base({ tendencias: {} }))).toBeNull()
  })
})

describe('anosSuspeitos', () => {
  const linha = (ano: number, vies: number, dias = 330) => ({ ano, dias, vies_temp_max: vies, vies_temp_min: -1, vies_umidade_min: -5 })

  it('marca anos longe da mediana do próprio período', () => {
    const r = base({
      vies_anual: [
        linha(2012, 0.1), linha(2013, 0.2), linha(2015, 0.3), linha(2018, -0.8), linha(2008, -1.3),
        linha(2021, 0.8), linha(2022, 0.7), linha(2023, 1.0),
      ],
    })
    // Antes de 2019 a mediana é 0,1: só 2008 passa de 1 °C. Depois, todos perto de 0,8.
    expect(anosSuspeitos(r)).toEqual([2008])
    expect(anosSuspeitos(r, 0.8)).toEqual([2008, 2018])
  })

  it('ignora anos com poucos dias e períodos com menos de 3 anos', () => {
    const r = base({ vies_anual: [linha(2012, 0.1), linha(2013, 0.2), linha(2015, 0.3), linha(2007, 3, 85), linha(2021, 5), linha(2022, 0.7)] })
    expect(anosSuspeitos(r)).toEqual([])
  })
})
