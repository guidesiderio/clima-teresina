"""Resumo de várias rodadas de avaliação: média e faixa da acurácia por configuração.

Uma rodada só é ruidosa (o modelo não é determinístico), então cada configuração (fonte,
modelo, estratégia, versão do prompt) é rodada algumas vezes e o resumo mostra a média, o
mínimo e o máximo, além da estabilidade de cada pergunta (em quantas rodadas ela acertou).
"""

from __future__ import annotations

import json
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Grupo:
    modelo: str
    estrategia: str
    versao: str
    n_perguntas: int
    fonte: str = "neon"
    rodadas: list[dict[str, Any]] = field(default_factory=list)

    @property
    def chave(self) -> str:
        return f"{self.fonte} · {self.modelo} · {self.estrategia} · {self.versao}"

    @property
    def acuracias(self) -> list[float]:
        return [r["acuracia"] for r in self.rodadas]

    @property
    def custos(self) -> list[float]:
        return [r["custo_total"] for r in self.rodadas]

    def tempos(self) -> list[float]:
        return [p["segundos"] for r in self.rodadas for p in r["resultados"]]

    def acertos_por_pergunta(self) -> dict[str, tuple[int, int]]:
        contagem: dict[str, tuple[int, int]] = {}
        for r in self.rodadas:
            for p in r["resultados"]:
                certos, total = contagem.get(p["id"], (0, 0))
                contagem[p["id"]] = (certos + int(p["acertou"]), total + 1)
        return contagem

    def acuracia_por_categoria(self) -> dict[str, float]:
        acertos: dict[str, list[bool]] = {}
        for r in self.rodadas:
            for p in r["resultados"]:
                acertos.setdefault(p["categoria"], []).append(bool(p["acertou"]))
        return {c: sum(v) / len(v) for c, v in acertos.items()}


def carregar_rodadas(arquivos: Iterable[Path]) -> list[dict[str, Any]]:
    rodadas = []
    for arquivo in sorted(arquivos):
        dados = json.loads(arquivo.read_text(encoding="utf-8"))
        dados.setdefault("versao", "v2")
        dados.setdefault("fonte", "neon")
        dados["arquivo"] = arquivo.name
        rodadas.append(dados)
    return rodadas


def agrupar(rodadas: list[dict[str, Any]]) -> list[Grupo]:
    grupos: dict[tuple[str, str, str, int, str], Grupo] = {}
    for r in rodadas:
        n = len(r["resultados"]) + len(r.get("puladas", []))
        chave = (r["modelo"], r["estrategia"], r["versao"], n, r.get("fonte", "neon"))
        grupos.setdefault(chave, Grupo(*chave)).rodadas.append(r)
    return list(grupos.values())


def _pct(valor: float) -> str:
    return f"{valor * 100:.0f}%"


def resumo_markdown(grupos: list[Grupo], titulo: str = "Resumo das avaliações") -> str:
    linhas = [
        f"# {titulo}",
        "",
        "Cada linha junta as rodadas de uma configuração (fonte · modelo · estratégia · versão do "
        "prompt) sobre o mesmo conjunto de perguntas. Acurácia = média das rodadas (mínimo–"
        "máximo).",
        "",
        "| Configuração | Perguntas | Rodadas | Acurácia | Custo por rodada (US$) | Latência mediana (s) |",
        "|---|---|---|---|---|---|",
    ]
    for g in grupos:
        acc = g.acuracias
        tempos = g.tempos()
        linhas.append(
            f"| {g.chave} | {g.n_perguntas} | {len(g.rodadas)} "
            f"| **{_pct(statistics.mean(acc))}** ({_pct(min(acc))}–{_pct(max(acc))}) "
            f"| {statistics.mean(g.custos):.4f} "
            f"| {statistics.median(tempos) if tempos else 0:.1f} |"
        )

    categorias = sorted({c for g in grupos for c in g.acuracia_por_categoria()})
    linhas += [
        "",
        "## Acurácia por categoria (todas as rodadas)",
        "",
        "| Categoria | " + " | ".join(g.chave for g in grupos) + " |",
        "|---|" + "---|" * len(grupos),
    ]
    por_categoria = [g.acuracia_por_categoria() for g in grupos]
    for c in categorias:
        celulas = [_pct(pc[c]) if c in pc else "—" for pc in por_categoria]
        linhas.append(f"| {c} | " + " | ".join(celulas) + " |")

    acertos = [g.acertos_por_pergunta() for g in grupos]
    ids = sorted({i for a in acertos for i in a}, key=lambda i: (len(i), i))
    instaveis = [i for i in ids if any(a.get(i, (1, 1))[0] < a.get(i, (1, 1))[1] for a in acertos)]
    linhas += [
        "",
        "## Perguntas com algum erro (acertos / rodadas)",
        "",
    ]
    if not instaveis:
        linhas.append("Nenhuma: todas as perguntas acertadas em todas as rodadas.")
    else:
        linhas += [
            "| Pergunta | " + " | ".join(g.chave for g in grupos) + " |",
            "|---|" + "---|" * len(grupos),
        ]
        for i in instaveis:
            celulas = []
            for a in acertos:
                if i not in a:
                    celulas.append("—")
                    continue
                certos, total = a[i]
                celulas.append(f"{certos}/{total}" + (" ⚠️" if certos < total else ""))
            linhas.append(f"| {i} | " + " | ".join(celulas) + " |")
    return "\n".join(linhas).rstrip() + "\n"
