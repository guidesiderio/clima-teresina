"""Dicionário de dados: descrições em português + perfil real das colunas (exemplos de valores).

É o texto que o agente lê para escrever SQL. As descrições ficam em `dicionario.yaml` (um
único arquivo para as fontes `local` e `neon`); os exemplos de valores, faixas e contagens
são calculados no banco na hora.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import Any

import yaml

from clima_teresina.agente.executor import Executor
from clima_teresina.agente.fontes import FONTE_PADRAO, obter_fonte

TIPOS_NUMERICOS = (
    "INTEGER",
    "BIGINT",
    "DOUBLE",
    "FLOAT",
    "DECIMAL",
    "SMALLINT",
    "HUGEINT",
    "REAL",  # Postgres
    "NUMERIC",  # Postgres
)
# Faixa (mín. a máx.) também para datas e horários; "TIMESTAMP WITH TIME ZONE" é do Postgres.
TIPOS_DATA = ("DATE", "TIMESTAMP", "TIMESTAMP WITH TIME ZONE", "TIMESTAMP WITHOUT TIME ZONE")


@cache
def _carregar_yaml() -> dict[str, Any]:
    texto = resources.files("clima_teresina.agente").joinpath("dicionario.yaml").read_text("utf-8")
    return yaml.safe_load(texto)


def carregar_dicionario(fonte: str = FONTE_PADRAO) -> dict[str, Any]:
    obter_fonte(fonte)
    return _carregar_yaml()


def tabela_na_fonte(tabela: str, fonte: str = FONTE_PADRAO) -> bool:
    """Indica se a tabela faz parte da fonte (ex.: `leituras` só existe em `neon`)."""
    info = carregar_dicionario(fonte)["tabelas"].get(tabela, {})
    fontes = info.get("fontes")
    return fontes is None or fonte in fontes


def tabelas_da_fonte(fonte: str = FONTE_PADRAO) -> dict[str, Any]:
    """Subconjunto de `tabelas` do dicionário que pertence à fonte informada."""
    dicionario = carregar_dicionario(fonte)
    return {nome: info for nome, info in dicionario["tabelas"].items() if tabela_na_fonte(nome, fonte)}


@dataclass
class PerfilColuna:
    nome: str
    tipo: str
    descricao: str
    nulos: int
    exemplos: str


def _eh_faixa(tipo: str) -> bool:
    """Colunas resumidas pela faixa (mín. a máx.): números e datas (DuckDB e Postgres)."""
    tipo = tipo.upper()
    return tipo.startswith(TIPOS_NUMERICOS) or tipo in TIPOS_DATA


def _exemplos_coluna(executor: Executor, tabela: str, coluna: str) -> str:
    """Até três valores distintos de uma coluna de texto (ou booleana)."""
    r = executor.executar(f'SELECT DISTINCT "{coluna}" FROM "{tabela}" WHERE "{coluna}" IS NOT NULL LIMIT 3')
    return ", ".join(repr(linha[0]) for linha in r.linhas) or "todos nulos"


def colunas_visiveis(executor: Executor, tabela: str, fonte: str = FONTE_PADRAO) -> list[tuple[str, str]]:
    """Colunas da tabela, sem as que o dicionário marca como ocultas (não vão para o prompt)."""
    info = carregar_dicionario(fonte)["tabelas"].get(tabela, {})
    ocultas = set(info.get("ocultas", []))
    return [(c, t) for c, t in executor.colunas(tabela) if c not in ocultas]


def perfil_tabela(
    executor: Executor, tabela: str, fonte: str = FONTE_PADRAO
) -> tuple[int, list[PerfilColuna]]:
    """Total de linhas e perfil de cada coluna visível.

    Contagem, nulos e faixas saem de uma consulta só por tabela (no Neon cada consulta custa
    uma ida e volta pela rede); exemplos de texto, uma consulta por coluna.
    """
    descricoes = carregar_dicionario(fonte)["tabelas"].get(tabela, {}).get("colunas", {})
    colunas = colunas_visiveis(executor, tabela, fonte)
    faixas = [c for c, t in colunas if _eh_faixa(t)]
    expressoes = ["count(*)"]
    expressoes += [f'count(*) - count("{c}")' for c, _ in colunas]
    expressoes += [f'min("{c}"), max("{c}")' for c in faixas]
    linha = executor.executar(f'SELECT {", ".join(expressoes)} FROM "{tabela}"').linhas[0]
    total, nulos, resto = linha[0], linha[1 : 1 + len(colunas)], linha[1 + len(colunas) :]
    faixa = {
        c: (
            "todos nulos"
            if resto[2 * i] is None and resto[2 * i + 1] is None
            else f"de {resto[2 * i]} a {resto[2 * i + 1]}"
        )
        for i, c in enumerate(faixas)
    }
    perfis = [
        PerfilColuna(
            nome=coluna,
            tipo=tipo,
            descricao=descricoes.get(coluna, "(sem descrição)"),
            nulos=int(n),
            exemplos=faixa.get(coluna) or _exemplos_coluna(executor, tabela, coluna),
        )
        for (coluna, tipo), n in zip(colunas, nulos, strict=True)
    ]
    return int(total), perfis


def descrever_esquema(executor: Executor, tabelas: list[str] | None = None, fonte: str = FONTE_PADRAO) -> str:
    """Texto do esquema para o prompt do agente (e para a ferramenta `descrever_tabela`)."""
    dicionario = carregar_dicionario(fonte)
    selecionadas = tabelas if tabelas is not None else executor.listar_tabelas()
    selecionadas = [t for t in selecionadas if tabela_na_fonte(t, fonte)]
    partes: list[str] = []
    for tabela in selecionadas:
        info = dicionario["tabelas"].get(tabela, {})
        total, perfis = perfil_tabela(executor, tabela, fonte)
        partes.append(f"## Tabela {tabela} ({total} linhas)")
        if info.get("descricao"):
            partes.append(info["descricao"].strip())
        for p in perfis:
            nulos = f"; {p.nulos} nulos" if p.nulos else ""
            partes.append(f"- {p.nome} ({p.tipo}): {p.descricao} Valores: {p.exemplos}{nulos}.")
        partes.append("")
    return "\n".join(partes).strip()


def esquema_em_cache(executor: Executor, fonte: str = FONTE_PADRAO, ttl_s: float = 600) -> str:
    """`descrever_esquema` de todas as tabelas, guardado no próprio executor por `ttl_s`.

    No DuckDB o perfil sai em milissegundos, mas no Neon são várias consultas pela rede; o
    prazo existe porque a coleta do Neon cresce com o tempo e as faixas de valores mudam.
    """
    cache_esquema = executor.__dict__.setdefault("_cache_esquema", {})
    agora = time.monotonic()
    guardado = cache_esquema.get(fonte)
    if guardado is None or agora - guardado[0] > ttl_s:
        guardado = (agora, descrever_esquema(executor, fonte=fonte))
        cache_esquema[fonte] = guardado
    return guardado[1]


def contexto_fonte(versao: str = "v1", fonte: str = FONTE_PADRAO) -> str:
    """Descrição geral da fonte e observações de uso (vai no início do prompt).

    A versão ``v2`` acrescenta regras de verificação e exemplos resolvidos (few-shot) no
    dialeto da fonte escolhida.
    """
    dicionario = carregar_dicionario(fonte)
    descricao = dicionario["descricao"].strip()
    extra_fonte = (dicionario.get("descricao_por_fonte") or {}).get(fonte)
    if extra_fonte:
        descricao = f"{descricao}\n\n{extra_fonte.strip()}"
    linhas = [descricao, "", "Observações:"]
    linhas += [f"- {obs}" for obs in dicionario.get("observacoes", [])]
    linhas += [f"- {obs}" for obs in (dicionario.get("observacoes_por_fonte") or {}).get(fonte, [])]
    if versao == "v2":
        linhas += [f"- {obs}" for obs in dicionario.get("observacoes_v2", [])]
        linhas += [f"- {obs}" for obs in (dicionario.get("observacoes_v2_por_fonte") or {}).get(fonte, [])]
        exemplos = (dicionario.get("exemplos_v2_por_fonte") or {}).get(fonte) or dicionario.get(
            "exemplos_v2", []
        )
        if exemplos:
            linhas += ["", "Exemplos resolvidos (o formato que se espera):"]
            for ex in exemplos:
                linhas += [
                    "",
                    f"Pergunta: {ex['pergunta']}",
                    f"SQL:\n{ex['sql'].strip()}",
                    f"Resposta: {ex['resposta']}",
                ]
    return "\n".join(linhas)


def dicionario_markdown(executor: Executor, fonte: str = FONTE_PADRAO) -> str:
    """Resumo em Markdown do dicionário a partir do banco e de `dicionario.yaml`."""
    dicionario = carregar_dicionario(fonte)
    obs = [
        *dicionario.get("observacoes", []),
        *(dicionario.get("observacoes_por_fonte") or {}).get(fonte, []),
    ]
    saida = [
        "# Dicionário de dados",
        "",
        dicionario["descricao"].strip(),
        "",
        "## Observações de uso",
        "",
        *[f"- {item}" for item in obs],
        "",
    ]
    for tabela in executor.listar_tabelas():
        if not tabela_na_fonte(tabela, fonte):
            continue
        info = dicionario["tabelas"].get(tabela, {})
        total, perfis = perfil_tabela(executor, tabela, fonte)
        saida += [f"## `{tabela}` ({total} linhas)", "", info.get("descricao", "").strip(), ""]
        saida += ["| Coluna | Tipo | Descrição | Valores | Nulos |", "|---|---|---|---|---|"]
        saida += [f"| `{p.nome}` | {p.tipo} | {p.descricao} | {p.exemplos} | {p.nulos} |" for p in perfis]
        saida.append("")
    return "\n".join(saida)
