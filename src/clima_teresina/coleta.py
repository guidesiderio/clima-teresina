"""Coleta contínua do clima atual de Teresina (OpenWeatherMap → Neon).

Roda de hora em hora no GitHub Actions (`.github/workflows/coleta.yml`). A carga é idempotente:
a chave da tabela é a cidade mais o horário da observação informado pela API (`dt`), então
rodar duas vezes com a mesma observação não duplica a linha.
"""

from __future__ import annotations

import logging
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

URL_API = "https://api.openweathermap.org/data/2.5/weather"
# Coordenadas do centro de Teresina usadas pela OpenWeatherMap (id 3386496).
LATITUDE = -5.0892
LONGITUDE = -42.8019
TIMEOUT_SEGUNDOS = 20
FONTE = "openweathermap/weather"
SCHEMA = "clima_teresina"
TABELA = f"{SCHEMA}.leituras"

COLUNAS = [
    "id_cidade",
    "observado_em",
    "cidade",
    "pais",
    "latitude",
    "longitude",
    "temperatura_c",
    "sensacao_termica_c",
    "temperatura_min_c",
    "temperatura_max_c",
    "umidade_pct",
    "pressao_hpa",
    "vento_velocidade_ms",
    "vento_direcao_graus",
    "vento_rajada_ms",
    "nebulosidade_pct",
    "visibilidade_m",
    "chuva_1h_mm",
    "condicao",
    "descricao",
    "nascer_do_sol",
    "por_do_sol",
    "fonte",
    "extraido_em",
    "resposta",
]

DDL = f"""
create schema if not exists {SCHEMA};
create table if not exists {TABELA} (
    id_cidade bigint not null,
    observado_em timestamptz not null,
    cidade text not null,
    pais text,
    latitude double precision,
    longitude double precision,
    temperatura_c double precision not null,
    sensacao_termica_c double precision,
    temperatura_min_c double precision,
    temperatura_max_c double precision,
    umidade_pct integer,
    pressao_hpa integer,
    vento_velocidade_ms double precision,
    vento_direcao_graus integer,
    vento_rajada_ms double precision,
    nebulosidade_pct integer,
    visibilidade_m integer,
    chuva_1h_mm double precision,
    condicao text,
    descricao text,
    nascer_do_sol timestamptz,
    por_do_sol timestamptz,
    fonte text not null,
    extraido_em timestamptz not null,
    carregado_em timestamptz not null default now(),
    resposta jsonb,
    primary key (id_cidade, observado_em)
);
comment on table {TABELA} is
    'Clima atual de Teresina na OpenWeatherMap, coletado de hora em hora pelo GitHub Actions';
"""


class ErroColeta(RuntimeError):
    """Falha de configuração ou resposta inesperada da API."""


def carregar_env(caminho: Path = Path(".env")) -> None:
    """Lê `CHAVE=valor` de um arquivo .env sem sobrescrever variáveis já definidas.

    No GitHub Actions as variáveis vêm dos segredos e o arquivo não existe.
    """
    if not caminho.exists():
        return
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        linha = linha.strip()
        if not linha or linha.startswith("#") or "=" not in linha:
            continue
        chave, valor = linha.split("=", 1)
        os.environ.setdefault(chave.strip(), valor.strip().strip("'\""))


def variavel(nome: str) -> str:
    valor = (os.environ.get(nome) or "").strip()
    if not valor:
        raise ErroColeta(f"variável de ambiente {nome} ausente ou vazia")
    return valor


def buscar_clima_atual(api_key: str, sessao: requests.Session | None = None) -> dict[str, Any]:
    """Consulta a API; a chave nunca aparece em logs nem na mensagem de erro."""
    sessao = sessao or requests.Session()
    params = {"lat": LATITUDE, "lon": LONGITUDE, "appid": api_key, "units": "metric", "lang": "pt_br"}
    try:
        resposta = sessao.get(URL_API, params=params, timeout=TIMEOUT_SEGUNDOS)
    except requests.RequestException as erro:
        raise ErroColeta(f"falha de rede ao consultar a OpenWeatherMap: {type(erro).__name__}") from None
    if resposta.status_code != 200:
        corpo = resposta.text[:200].replace(api_key, "***")
        raise ErroColeta(f"OpenWeatherMap respondeu {resposta.status_code}: {corpo}")
    try:
        return resposta.json()
    except ValueError:
        raise ErroColeta("OpenWeatherMap devolveu um corpo que não é JSON") from None


def _epoch(valor: int | None) -> datetime | None:
    return datetime.fromtimestamp(valor, tz=UTC) if valor is not None else None


def normalizar(resposta: dict[str, Any], extraido_em: datetime) -> dict[str, Any]:
    """Achata a resposta da API numa linha da tabela `leituras`."""
    try:
        principal = resposta["main"]
        observado_em = _epoch(resposta["dt"])
        id_cidade = int(resposta["id"])
        temperatura = float(principal["temp"])
    except (KeyError, TypeError, ValueError) as erro:
        raise ErroColeta(f"resposta sem campo obrigatório: {erro}") from erro
    condicoes = resposta.get("weather") or [{}]
    vento = resposta.get("wind") or {}
    sistema = resposta.get("sys") or {}
    coordenadas = resposta.get("coord") or {}
    return {
        "id_cidade": id_cidade,
        "observado_em": observado_em,
        "cidade": resposta.get("name") or "Teresina",
        "pais": sistema.get("country"),
        "latitude": coordenadas.get("lat"),
        "longitude": coordenadas.get("lon"),
        "temperatura_c": temperatura,
        "sensacao_termica_c": principal.get("feels_like"),
        "temperatura_min_c": principal.get("temp_min"),
        "temperatura_max_c": principal.get("temp_max"),
        "umidade_pct": principal.get("humidity"),
        "pressao_hpa": principal.get("pressure"),
        "vento_velocidade_ms": vento.get("speed"),
        "vento_direcao_graus": vento.get("deg"),
        "vento_rajada_ms": vento.get("gust"),
        "nebulosidade_pct": (resposta.get("clouds") or {}).get("all"),
        "visibilidade_m": resposta.get("visibility"),
        "chuva_1h_mm": (resposta.get("rain") or {}).get("1h", 0.0),
        "condicao": condicoes[0].get("main"),
        "descricao": condicoes[0].get("description"),
        "nascer_do_sol": _epoch(sistema.get("sunrise")),
        "por_do_sol": _epoch(sistema.get("sunset")),
        "fonte": FONTE,
        "extraido_em": extraido_em,
        "resposta": resposta,
    }


def garantir_schema(con) -> None:
    con.execute(DDL)


def gravar(con, leitura: dict[str, Any]) -> bool:
    """Insere a leitura; devolve False se a observação já estava gravada."""
    from psycopg.types.json import Jsonb

    valores = [Jsonb(leitura[c]) if c == "resposta" else leitura[c] for c in COLUNAS]
    sql = (
        f"insert into {TABELA} ({', '.join(COLUNAS)}) "
        f"values ({', '.join(['%s'] * len(COLUNAS))}) "
        "on conflict (id_cidade, observado_em) do nothing"
    )
    return con.execute(sql, valores).rowcount == 1


def copiar_legado(con) -> int:
    """Copia as leituras do antigo `pipeline_weather` (`public.clima_atual`, só leitura)."""
    existe = con.execute("select to_regclass('public.clima_atual') is not null").fetchone()[0]
    if not existe:
        return 0
    comuns = [c for c in COLUNAS if c not in ("vento_rajada_ms", "chuva_1h_mm", "resposta")]
    # Colunas obrigatórias aqui e opcionais lá recebem um valor padrão.
    padroes = {"fonte": f"coalesce(fonte, '{FONTE}')", "extraido_em": "coalesce(extraido_em, observado_em)"}
    expressoes = [padroes.get(c, c) for c in comuns]
    cursor = con.execute(
        f"insert into {TABELA} ({', '.join(comuns)}) "
        f"select {', '.join(expressoes)} from public.clima_atual "
        "where id_cidade is not null and observado_em is not null and temperatura_c is not null "
        "on conflict (id_cidade, observado_em) do nothing"
    )
    return cursor.rowcount


def coletar(database_url: str, api_key: str, sessao: requests.Session | None = None) -> dict[str, Any]:
    """Busca o clima atual e grava no Neon. Devolve a leitura e se ela era nova."""
    import psycopg

    resposta = buscar_clima_atual(api_key, sessao)
    leitura = normalizar(resposta, datetime.now(UTC))
    try:
        with psycopg.connect(database_url, connect_timeout=30) as con:
            garantir_schema(con)
            nova = gravar(con, leitura)
            con.commit()  # a leitura da hora fica gravada mesmo se a cópia do legado falhar
            legado = 0
            try:
                with con.transaction():
                    legado = copiar_legado(con)
            except psycopg.Error as erro:
                logger.warning("cópia de public.clima_atual falhou: %s", type(erro).__name__)
            total = con.execute(f"select count(*) from {TABELA}").fetchone()[0]
    except psycopg.Error as erro:
        # A mensagem do psycopg pode citar o host, mas não a senha da URL.
        raise ErroColeta(f"falha no banco: {type(erro).__name__}: {str(erro).strip()[:300]}") from None
    return {"leitura": leitura, "nova": nova, "legado_copiado": legado, "total": total}
