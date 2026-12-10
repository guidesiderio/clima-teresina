"""Séries horárias sintéticas no mesmo esquema do Parquet do INMET."""

from datetime import UTC, date, datetime, timedelta

import pyarrow as pa

from clima_teresina.parser import COLUNAS_MEDIDAS, ESQUEMA, FUSO_LOCAL


def curva(hora: int, minima: float, maxima: float) -> float:
    """Mínima às 6h, máxima às 15h, descida lenta à noite."""
    return minima + (maxima - minima) * max(0.0, 1 - abs(hora - 15) / 9)


def serie_por_dia(dias: dict[date, tuple[float, float]], umidade: float = 60.0) -> pa.Table:
    """Uma leitura por hora para cada dia, com `(máxima, mínima)` exatas.

    O INMET marca o fim do intervalo, então a hora h do dia D é gravada às h+1 (horário local).
    """
    colunas = {f.name: [] for f in ESQUEMA}
    for dia, (maxima, minima) in sorted(dias.items()):
        for hora in range(24):
            local = datetime(dia.year, dia.month, dia.day, hora) + timedelta(hours=1)
            utc = local.replace(tzinfo=FUSO_LOCAL).astimezone(UTC)
            temp = curva(hora, minima, maxima)
            valores = dict.fromkeys(COLUNAS_MEDIDAS) | {
                "temperatura_c": temp,
                "temperatura_max_c": temp,
                "temperatura_min_c": temp,
                "umidade_pct": umidade,
                "umidade_min_pct": umidade,
                "precipitacao_mm": 0.5 if hora == 16 else 0.0,
            }
            colunas["estacao"].append("A312")
            colunas["data_hora_utc"].append(utc)
            colunas["data_hora_local"].append(local)
            colunas["data_local"].append(local.date())
            for nome in COLUNAS_MEDIDAS:
                colunas[nome].append(valores[nome])
    return pa.Table.from_pydict(colunas, schema=ESQUEMA)


def dias_do_ano(ano: int, maxima: float = 35.0, minima: float = 23.0) -> dict[date, tuple[float, float]]:
    inicio = date(ano, 1, 1)
    total = (date(ano + 1, 1, 1) - inicio).days
    return {inicio + timedelta(days=i): (maxima, minima) for i in range(total)}
