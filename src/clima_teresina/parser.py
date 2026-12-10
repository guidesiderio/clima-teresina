"""Leitura dos CSVs horários das estações automáticas do INMET.

O formato mudou ao longo dos anos (veja `docs/dados.md`):

- até 2018: cabeçalho `DATA (YYYY-MM-DD);HORA (UTC)`, datas `2005-01-01`, horas `00:00`,
  faltantes como `-9999`;
- de 2019 em diante: cabeçalho `Data;Hora UTC`, datas `2023/01/01`, horas `0000 UTC`,
  faltantes como campo vazio.

Em todos: 8 linhas de metadados antes do cabeçalho, separador `;`, decimal com vírgula
(às vezes sem o zero, como `,6`), codificação latin-1, um `;` sobrando no fim de cada linha
e horário em UTC. As colunas são reconhecidas pelo conteúdo do nome, não pela posição.
"""

from __future__ import annotations

import csv
import io
import logging
import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

import pyarrow as pa

log = logging.getLogger(__name__)

FUSO_LOCAL = ZoneInfo("America/Fortaleza")
VALORES_FALTANTES = {"", "-9999", "-9999,0", "-9999.0", "null", "NULL"}

# (nome da coluna de saída, palavras que precisam aparecer no cabeçalho normalizado)
# A ordem importa: regras mais específicas vêm antes das genéricas.
REGRAS_COLUNAS: list[tuple[str, tuple[str, ...]]] = [
    ("precipitacao_mm", ("PRECIPITACAO",)),
    ("pressao_max_hpa", ("PRESSAO", "MAX")),
    ("pressao_min_hpa", ("PRESSAO", "MIN")),
    ("pressao_hpa", ("PRESSAO",)),
    ("radiacao_kj_m2", ("RADIACAO",)),
    ("orvalho_max_c", ("ORVALHO", "MAX")),
    ("orvalho_min_c", ("ORVALHO", "MIN")),
    ("orvalho_c", ("ORVALHO",)),
    ("temperatura_max_c", ("TEMPERATURA", "MAXIMA")),
    ("temperatura_min_c", ("TEMPERATURA", "MINIMA")),
    ("temperatura_c", ("TEMPERATURA", "BULBO SECO")),
    ("umidade_max_pct", ("UMIDADE", "MAX")),
    ("umidade_min_pct", ("UMIDADE", "MIN")),
    ("umidade_pct", ("UMIDADE",)),
    ("vento_direcao_graus", ("VENTO", "DIRECAO")),
    ("vento_rajada_ms", ("VENTO", "RAJADA")),
    ("vento_velocidade_ms", ("VENTO", "VELOCIDADE")),
]
COLUNAS_MEDIDAS = [nome for nome, _ in REGRAS_COLUNAS]

ESQUEMA = pa.schema(
    [
        pa.field("estacao", pa.string(), nullable=False),
        pa.field("data_hora_utc", pa.timestamp("ms", tz="UTC"), nullable=False),
        pa.field("data_hora_local", pa.timestamp("ms"), nullable=False),
        pa.field("data_local", pa.date32(), nullable=False),
        *[pa.field(nome, pa.float64()) for nome in COLUNAS_MEDIDAS],
    ]
)


class ErroFormato(ValueError):
    """O arquivo não tem o formato esperado de CSV do INMET."""


def normalizar(texto: str) -> str:
    """Maiúsculas, sem acentos e com espaços simples: `Precipitação  total` → `PRECIPITACAO TOTAL`."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", sem_acento).strip().upper()


def mapear_coluna(cabecalho: str) -> str | None:
    norm = normalizar(cabecalho)
    if not norm:
        return None
    if norm.startswith("DATA"):
        return "data"
    if norm.startswith("HORA"):
        return "hora"
    for nome, palavras in REGRAS_COLUNAS:
        if all(p in norm for p in palavras):
            return nome
    return None


_NUMERO = re.compile(r"-?\d*[.,]?\d+")


def converter_numero(texto: str) -> float | None:
    valor = texto.strip()
    if valor in VALORES_FALTANTES:
        return None
    if not _NUMERO.fullmatch(valor):
        return None
    numero = float(valor.replace(",", "."))
    if numero <= -9999:
        return None
    return numero


_FORMATOS_DATA = ("%Y-%m-%d", "%Y/%m/%d", "%d/%m/%Y")


def converter_data(texto: str) -> date:
    valor = texto.strip()
    for formato in _FORMATOS_DATA:
        try:
            return datetime.strptime(valor, formato).date()
        except ValueError:
            continue
    raise ErroFormato(f"Data em formato desconhecido: {texto!r}")


def converter_hora(texto: str) -> int:
    """`0000 UTC`, `00:00`, `0000` ou `1200 UTC` → hora inteira (0 a 23)."""
    digitos = re.sub(r"\D", "", texto.upper().replace("UTC", ""))
    if len(digitos) in (3, 4):
        digitos = digitos.zfill(4)
        hora, minuto = int(digitos[:2]), int(digitos[2:])
    elif len(digitos) in (1, 2):
        hora, minuto = int(digitos), 0
    else:
        raise ErroFormato(f"Hora em formato desconhecido: {texto!r}")
    if not (0 <= hora <= 23) or minuto != 0:
        raise ErroFormato(f"Hora fora do padrão horário: {texto!r}")
    return hora


@dataclass
class ArquivoInmet:
    metadados: dict[str, str]
    tabela: pa.Table
    linhas_lidas: int = 0
    linhas_duplicadas: int = 0
    colunas_ignoradas: list[str] = field(default_factory=list)


def _ler_texto(conteudo: bytes | str) -> str:
    if isinstance(conteudo, str):
        return conteudo
    if conteudo.startswith(b"\xef\xbb\xbf"):
        return conteudo[3:].decode("utf-8")
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("latin-1")


def _separar_metadados(linhas: Iterable[str]) -> tuple[dict[str, str], list[str] | None, Iterable[str]]:
    metadados: dict[str, str] = {}
    iterador = iter(linhas)
    for numero, linha in enumerate(iterador):
        campos = linha.rstrip("\r\n").split(";")
        if len(campos) >= 2 and normalizar(campos[1]).startswith("HORA"):
            return metadados, campos, iterador
        if len(campos) >= 2 and campos[0].strip().endswith(":"):
            chave = normalizar(campos[0].strip().rstrip(":"))
            metadados[chave] = campos[1].strip()
        if numero > 30:
            break
    raise ErroFormato("Cabeçalho com DATA e HORA não encontrado nas primeiras linhas")


def ler_csv_inmet(conteudo: bytes | str, estacao: str | None = None) -> ArquivoInmet:
    """Converte o conteúdo de um CSV do INMET numa tabela Arrow com `ESQUEMA`.

    Linhas com data e hora repetidas mantêm a primeira ocorrência.
    """
    texto = _ler_texto(conteudo)
    metadados, cabecalho, resto = _separar_metadados(io.StringIO(texto))
    mapa = [mapear_coluna(c) for c in cabecalho]
    if "data" not in mapa or "hora" not in mapa:
        raise ErroFormato("Cabeçalho sem colunas de data e hora")
    if "temperatura_c" not in mapa:
        raise ErroFormato("Cabeçalho sem a coluna de temperatura do ar")
    ignoradas = [c for c, m in zip(cabecalho, mapa, strict=True) if m is None and c.strip()]
    if ignoradas:
        log.warning("Colunas não reconhecidas e ignoradas: %s", ignoradas)

    codigo = estacao or metadados.get("CODIGO (WMO)") or "desconhecida"
    i_data, i_hora = mapa.index("data"), mapa.index("hora")
    indices = {nome: mapa.index(nome) for nome in COLUNAS_MEDIDAS if nome in mapa}

    colunas: dict[str, list] = {f.name: [] for f in ESQUEMA}
    vistos: set[datetime] = set()
    lidas = duplicadas = 0
    for campos in csv.reader(resto, delimiter=";"):
        if not campos or not any(c.strip() for c in campos):
            continue
        lidas += 1
        if len(campos) <= max(i_data, i_hora):
            raise ErroFormato(f"Linha de dados {lidas} sem data ou hora: {';'.join(campos)!r}")
        momento = datetime.combine(converter_data(campos[i_data]), datetime.min.time(), tzinfo=UTC)
        momento += timedelta(hours=converter_hora(campos[i_hora]))
        if momento in vistos:
            duplicadas += 1
            continue
        vistos.add(momento)
        local = momento.astimezone(FUSO_LOCAL).replace(tzinfo=None)
        colunas["estacao"].append(codigo)
        colunas["data_hora_utc"].append(momento)
        colunas["data_hora_local"].append(local)
        colunas["data_local"].append(local.date())
        for nome in COLUNAS_MEDIDAS:
            i = indices.get(nome)
            colunas[nome].append(converter_numero(campos[i]) if i is not None and i < len(campos) else None)

    tabela = pa.Table.from_pydict(colunas, schema=ESQUEMA).sort_by("data_hora_utc")
    if duplicadas:
        log.warning("%d linhas com data e hora repetidas foram descartadas", duplicadas)
    return ArquivoInmet(metadados, tabela, lidas, duplicadas, ignoradas)
