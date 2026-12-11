"""Conjunto de perguntas de avaliação (`avaliacao/perguntas.yaml`) e comparação de resultados.

Cada pergunta tem o SQL de referência e a resposta certa calculada por ele. A comparação com o
resultado do agente é por execução ("execution accuracy"): o que importa são os valores que a
consulta devolve, não o texto do SQL.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

import yaml

from clima_teresina.agente.executor import Executor


def _raiz_projeto() -> Path:
    candidata = Path(__file__).resolve().parents[4]
    if (candidata / "pyproject.toml").exists() or (candidata / "avaliacao").exists():
        return candidata
    return Path.cwd()


RAIZ = _raiz_projeto()
ARQUIVO_PERGUNTAS = RAIZ / "avaliacao" / "perguntas.yaml"

CATEGORIAS = {
    "agregacao",
    "filtro_data",
    "comparacao",
    "ranking",
    "ambigua",
    "sem_resposta",
    "multi_passo",
    "lacunas",
}
COMPARACOES = {"linhas", "conjunto", "ordem"}
FONTES_AO_VIVO = {"neon"}

MESES = {
    nome: i
    for i, nomes in enumerate(
        [
            ("janeiro", "jan"),
            ("fevereiro", "fev"),
            ("março", "marco", "mar"),
            ("abril", "abr"),
            ("maio", "mai"),
            ("junho", "jun"),
            ("julho", "jul"),
            ("agosto", "ago"),
            ("setembro", "set"),
            ("outubro", "out"),
            ("novembro", "nov"),
            ("dezembro", "dez"),
        ],
        start=1,
    )
    for nome in nomes
}


def fonte_ao_vivo(fonte: str) -> bool:
    """Fontes cujos dados mudam continuamente (ex.: coleta horária no Neon)."""
    return fonte in FONTES_AO_VIVO


@dataclass
class Pergunta:
    id: str
    pergunta: str
    categoria: str
    sql: str | None
    resposta: list[list[Any]] | None
    comparacao: str = "linhas"
    fonte: str | None = None  # None = vale para todas as fontes; "neon" = só na fonte neon
    sql_alternativos: list[str] = field(default_factory=list)
    respostas_alternativas: list[list[list[Any]]] = field(default_factory=list)
    observacao: str = ""

    @property
    def sem_resposta(self) -> bool:
        return self.categoria == "sem_resposta"

    def aplica_na_fonte(self, fonte: str) -> bool:
        return self.fonte is None or self.fonte == fonte


def carregar_perguntas(caminho: Path | None = None) -> list[Pergunta]:
    arquivo = caminho if caminho is not None else ARQUIVO_PERGUNTAS
    dados = yaml.safe_load(arquivo.read_text(encoding="utf-8"))
    perguntas = []
    for item in dados["perguntas"]:
        perguntas.append(
            Pergunta(
                id=item["id"],
                pergunta=item["pergunta"],
                categoria=item["categoria"],
                sql=item.get("sql"),
                resposta=item.get("resposta"),
                comparacao=item.get("comparacao", "linhas"),
                fonte=item.get("fonte"),
                sql_alternativos=item.get("sql_alternativos") or [],
                respostas_alternativas=item.get("respostas_alternativas") or [],
                observacao=item.get("observacao", ""),
            )
        )
    return perguntas


def filtrar_por_fonte(perguntas: list[Pergunta], fonte: str) -> tuple[list[Pergunta], list[Pergunta]]:
    """Separa as perguntas aplicáveis à fonte das que pertencem apenas a outra fonte."""
    aplicaveis: list[Pergunta] = []
    puladas: list[Pergunta] = []
    for p in perguntas:
        if p.aplica_na_fonte(fonte):
            aplicaveis.append(p)
        else:
            puladas.append(p)
    return aplicaveis, puladas


def normalizar_valor(valor: Any) -> Any:
    """Deixa o valor comparável e serializável em YAML (datas viram texto ISO)."""
    if isinstance(valor, Decimal):
        return float(valor)
    if isinstance(valor, dt.datetime):
        return valor.isoformat(sep=" ")
    if isinstance(valor, dt.date):
        return valor.isoformat()
    if isinstance(valor, float):
        return round(valor, 6)
    if hasattr(valor, "item"):  # escalares do numpy
        return normalizar_valor(valor.item())
    return valor


def normalizar_linhas(linhas: list[tuple[Any, ...]] | list[list[Any]]) -> list[list[Any]]:
    return [[normalizar_valor(v) for v in linha] for linha in linhas]


def calcular_resposta(executor: Executor, sql: str) -> list[list[Any]]:
    return normalizar_linhas(executor.executar(sql).linhas)


def recalcular_respostas(perguntas: list[Pergunta], executor: Executor) -> list[str]:
    """Troca, em memória, as respostas gravadas pelas do banco agora; devolve os ids que mudaram.

    Serve às fontes que mudam sozinhas (a coleta horária no Neon): o gabarito vale para o
    momento da rodada, e cada resultado guarda o `esperado` daquele momento.
    """
    mudaram = []
    for p in perguntas:
        if not p.sql:
            continue
        nova = calcular_resposta(executor, p.sql)
        if p.resposta is None or not resultados_equivalentes(p.resposta, nova, p.comparacao):
            mudaram.append(p.id)
        p.resposta = nova
        if p.sql_alternativos:
            p.respostas_alternativas = [calcular_resposta(executor, s) for s in p.sql_alternativos]
    return mudaram


def valores_iguais(esperado: Any, obtido: Any) -> bool:
    """Igualdade com tolerância: números aceitam arredondamento para 1 casa decimal."""
    esperado, obtido = normalizar_valor(esperado), normalizar_valor(obtido)
    if esperado is None or obtido is None:
        return esperado is None and obtido is None
    if isinstance(esperado, bool) or isinstance(obtido, bool):
        return type(esperado) is type(obtido) and esperado == obtido
    if isinstance(esperado, int | float) and isinstance(obtido, int | float):
        if math.isnan(float(esperado)) or math.isnan(float(obtido)):
            return False
        return abs(esperado - obtido) <= max(0.051, 0.001 * abs(esperado))
    if isinstance(esperado, int | float) or isinstance(obtido, int | float):
        # Mês pelo nome de um lado e pelo número do outro (ex.: 'novembro' x 11).
        texto = str(obtido if isinstance(esperado, int | float) else esperado)
        numero = esperado if isinstance(esperado, int | float) else obtido
        mes = MESES.get(texto.strip().casefold())
        if mes is not None:
            return numero == mes
        # Número guardado como texto de um lado (ex.: '2019' x 2019).
        try:
            return valores_iguais(float(esperado), float(obtido))
        except (TypeError, ValueError):
            return False
    return str(esperado).strip().casefold() == str(obtido).strip().casefold()


def linha_contem(esperada: list[Any], obtida: list[Any]) -> bool:
    """Cada valor da linha esperada aparece (em qualquer coluna, sem reuso) na linha obtida.

    Assim o agente pode devolver colunas a mais (ex.: o mês e a média, quando a referência só
    tem o mês) sem ser penalizado, mas não pode faltar nenhum valor da referência.
    """
    livres = list(obtida)
    for valor in esperada:
        for i, candidato in enumerate(livres):
            if valores_iguais(valor, candidato):
                del livres[i]
                break
        else:
            return False
    return True


def resultados_equivalentes(
    esperado: list[list[Any]], obtido: list[list[Any]], comparacao: str = "linhas"
) -> bool:
    """Compara o resultado de referência com o do agente.

    - ``ordem``: mesma quantidade de linhas, na mesma ordem.
    - ``linhas``/``conjunto``: mesma quantidade de linhas, em qualquer ordem.
    """
    if comparacao not in COMPARACOES:
        raise ValueError(f"Comparação desconhecida: {comparacao}")
    obtido = normalizar_linhas(obtido)
    if len(esperado) != len(obtido):
        return False
    if comparacao == "ordem":
        return all(linha_contem(e, o) for e, o in zip(esperado, obtido, strict=True))
    restantes = list(obtido)
    for linha in esperado:
        for i, candidata in enumerate(restantes):
            if linha_contem(linha, candidata):
                del restantes[i]
                break
        else:
            return False
    return True


def resposta_aceita(pergunta: Pergunta, obtido: list[list[Any]]) -> bool:
    """Confere o resultado do agente contra a resposta principal e as alternativas."""
    candidatas = [pergunta.resposta or [], *pergunta.respostas_alternativas]
    return any(resultados_equivalentes(c, obtido, pergunta.comparacao) for c in candidatas)
