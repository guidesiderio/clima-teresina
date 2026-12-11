"""Calcula (ou confere) as respostas certas do `perguntas.yaml` rodando o SQL de referência."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from clima_teresina.agente.avaliacao import perguntas as modulo_perguntas
from clima_teresina.agente.avaliacao.perguntas import (
    CATEGORIAS,
    COMPARACOES,
    calcular_resposta,
    resultados_equivalentes,
)
from clima_teresina.agente.executor import Executor
from clima_teresina.agente.fontes import FONTE_PADRAO, FONTES


class _Dumper(yaml.SafeDumper):
    pass


def _texto(dumper: yaml.SafeDumper, dado: str) -> yaml.Node:
    estilo = "|" if "\n" in dado else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", dado, style=estilo)


def _lista(dumper: yaml.SafeDumper, dado: list) -> yaml.Node:
    # Linhas de resultado (listas de escalares) ficam numa linha só: [10, 31.2]
    simples = all(not isinstance(v, list | dict) and not (isinstance(v, str) and "\n" in v) for v in dado)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", dado, flow_style=simples)


_Dumper.add_representer(str, _texto)
_Dumper.add_representer(list, _lista)


def validar_estrutura(dados: dict[str, Any]) -> list[str]:
    """Erros de preenchimento do YAML (campos obrigatórios, categorias, fontes, ids repetidos)."""
    erros: list[str] = []
    vistos: set[str] = set()
    for item in dados.get("perguntas", []):
        ident = item.get("id", "?")
        if ident in vistos:
            erros.append(f"{ident}: id repetido")
        vistos.add(ident)
        if not item.get("pergunta"):
            erros.append(f"{ident}: sem texto da pergunta")
        if item.get("categoria") not in CATEGORIAS:
            erros.append(f"{ident}: categoria inválida {item.get('categoria')!r}")
        if item.get("comparacao", "linhas") not in COMPARACOES:
            erros.append(f"{ident}: comparação inválida {item.get('comparacao')!r}")
        fonte_item = item.get("fonte")
        if fonte_item is not None and fonte_item not in FONTES:
            erros.append(f"{ident}: fonte inválida {fonte_item!r}")
        if item.get("categoria") == "sem_resposta":
            if item.get("sql"):
                erros.append(f"{ident}: pergunta sem resposta não deve ter SQL")
        elif not item.get("sql"):
            erros.append(f"{ident}: falta o SQL de referência")
    return erros


def atualizar_respostas(
    executor: Executor,
    caminho: Path | None = None,
    gravar: bool = True,
    fonte: str = FONTE_PADRAO,
) -> list[str]:
    """Roda o SQL de referência de cada pergunta aplicável à `fonte`. Devolve as divergências.

    Perguntas marcadas para outra fonte (ex.: `fonte: neon` quando `fonte="local"`) são puladas
    sem erro. Com ``gravar=True`` reescreve o YAML com as respostas calculadas; com ``False`` só
    confere se as respostas gravadas batem com o banco atual.
    """
    arquivo = caminho if caminho is not None else modulo_perguntas.ARQUIVO_PERGUNTAS
    dados = yaml.safe_load(arquivo.read_text(encoding="utf-8"))
    divergencias = validar_estrutura(dados)
    if divergencias:
        return divergencias
    for item in dados["perguntas"]:
        fonte_item = item.get("fonte")
        if fonte_item is not None and fonte_item != fonte:
            continue
        if not item.get("sql"):
            item["resposta"] = None
            continue
        nova = calcular_resposta(executor, item["sql"])
        alternativas = [calcular_resposta(executor, s) for s in item.get("sql_alternativos") or []]
        antiga = item.get("resposta")
        comparacao = item.get("comparacao", "linhas")
        if antiga is None and not gravar:
            divergencias.append(f"{item['id']}: sem resposta gravada (banco {nova})")
        elif antiga is not None and not resultados_equivalentes(antiga, nova, comparacao):
            divergencias.append(f"{item['id']}: gravado {antiga} x banco {nova}")
        if not nova:
            divergencias.append(f"{item['id']}: o SQL de referência não devolveu linhas")
        item["resposta"] = nova
        if alternativas:
            item["respostas_alternativas"] = alternativas
    if gravar:
        cabecalho = _cabecalho(arquivo)
        corpo = yaml.dump(dados, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=100, indent=2)
        arquivo.write_text(cabecalho + corpo, encoding="utf-8")
    return divergencias


def _cabecalho(caminho: Path) -> str:
    """Preserva o bloco de comentários do topo do arquivo."""
    linhas = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        if not linha.startswith("#"):
            break
        linhas.append(linha)
    return "\n".join(linhas) + "\n\n" if linhas else ""
