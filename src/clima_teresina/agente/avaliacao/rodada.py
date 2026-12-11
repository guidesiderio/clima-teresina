"""Rodada de avaliação: roda o agente nas perguntas de referência e mede acerto, custo e tempo.

Métrica principal: acurácia de execução. A pergunta conta como certa quando o resultado do
SQL final do agente contém os valores da resposta de referência (ou de uma interpretação
alternativa aceita), com tolerância numérica. Nas perguntas sem resposta nos dados, conta
como certa quando o agente diz que não encontrou a resposta.

Métrica auxiliar: os valores certos aparecem no texto da resposta (ajuda a separar erro de
verdade de SQL certo com formato diferente na análise de erros).
"""

from __future__ import annotations

import datetime as dt
import json
import re
import statistics
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from clima_teresina.agente.agente import Agente, RespostaAgente
from clima_teresina.agente.avaliacao.perguntas import (
    RAIZ,
    Pergunta,
    normalizar_linhas,
    resposta_aceita,
    valores_iguais,
)

PASTA_RESULTADOS = RAIZ / "avaliacao" / "resultados"

MESES = {
    "janeiro": 1,
    "fevereiro": 2,
    "março": 3,
    "marco": 3,
    "abril": 4,
    "maio": 5,
    "junho": 6,
    "julho": 7,
    "agosto": 8,
    "setembro": 9,
    "outubro": 10,
    "novembro": 11,
    "dezembro": 12,
}


@dataclass
class ResultadoPergunta:
    id: str
    categoria: str
    pergunta: str
    acertou: bool
    acerto_texto: bool
    motivo: str
    resposta: str
    sql: str | None
    resultado: list[list[Any]] | None
    esperado: list[list[Any]] | None
    encontrou_resposta: bool
    chamadas_modelo: int
    erros_sql: int
    tokens_entrada: int
    tokens_saida: int
    custo_usd: float
    segundos: float
    interrompido: str | None = None


@dataclass
class Rodada:
    modelo: str
    estrategia: str
    data: str
    resultados: list[ResultadoPergunta] = field(default_factory=list)
    puladas: list[str] = field(default_factory=list)
    teto_usd: float = 0.0
    rotulo: str = ""
    versao: str = "v2"
    fonte: str = "neon"

    @property
    def custo_total(self) -> float:
        return sum(r.custo_usd for r in self.resultados)

    @property
    def acuracia(self) -> float:
        return _proporcao([r.acertou for r in self.resultados])


def _proporcao(valores: list[bool]) -> float:
    return sum(valores) / len(valores) if valores else 0.0


def numeros_no_texto(texto: str) -> list[float]:
    """Números citados num texto em português (vírgula decimal, ponto de milhar, meses)."""
    achados: list[float] = []
    for bruto in re.findall(r"-?\d[\d.,]*", texto):
        bruto = bruto.rstrip(".,")
        if re.fullmatch(r"-?\d{1,3}(\.\d{3})+(,\d+)?", bruto):  # 1.558,2
            achados.append(float(bruto.replace(".", "").replace(",", ".")))
        elif re.fullmatch(r"-?\d+,\d+", bruto):  # 30,61
            achados.append(float(bruto.replace(",", ".")))
        elif "," in bruto:  # lista sem espaço: 9,10,11
            achados += [float(n) for n in bruto.split(",") if re.fullmatch(r"-?\d+(\.\d+)?", n)]
        else:
            try:
                achados.append(float(bruto))
            except ValueError:
                continue
    minusculo = texto.casefold()
    achados += [float(n) for nome, n in MESES.items() if re.search(rf"\b{nome}\b", minusculo)]
    return achados


def _datas_no_texto(texto: str) -> set[str]:
    datas = set(re.findall(r"\d{4}-\d{2}-\d{2}", texto))
    for d, m, a in re.findall(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b", texto):
        datas.add(f"{a}-{int(m):02d}-{int(d):02d}")
    for d, mes, a in re.findall(r"\b(\d{1,2})(?:º)? de (\w+) de (\d{4})", texto.casefold()):
        if mes in MESES:
            datas.add(f"{a}-{MESES[mes]:02d}-{int(d):02d}")
    return datas


def valores_no_texto(esperado: list[list[Any]], texto: str) -> bool:
    """Todos os valores da resposta de referência aparecem no texto da resposta?"""
    numeros = numeros_no_texto(texto)
    datas = _datas_no_texto(texto)
    for linha in esperado:
        for valor in linha:
            if isinstance(valor, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", valor):
                if valor not in datas:
                    return False
            elif isinstance(valor, int | float):
                if not any(valores_iguais(valor, n) for n in numeros):
                    return False
            elif str(valor).casefold() not in texto.casefold():
                return False
    return True


def corrigir(pergunta: Pergunta, r: RespostaAgente) -> ResultadoPergunta:
    obtido = normalizar_linhas(r.resultado.linhas) if r.resultado is not None else None
    if pergunta.sem_resposta:
        acertou = not r.encontrou_resposta and r.interrompido is None
        motivo = "disse que não há dados" if acertou else "respondeu algo que não está nos dados"
        acerto_texto = acertou
    elif r.interrompido:
        acertou, acerto_texto, motivo = False, False, f"interrompido: {r.interrompido}"
    elif not r.encontrou_resposta:
        acertou, motivo = False, "disse que não há dados, mas há"
        acerto_texto = False
    elif obtido is None:
        acertou, motivo = False, "sem resultado de SQL"
        acerto_texto = valores_no_texto(pergunta.resposta or [], r.resposta)
    else:
        acertou = resposta_aceita(pergunta, obtido)
        motivo = "resultado confere" if acertou else "resultado diferente da referência"
        candidatas = [pergunta.resposta or [], *pergunta.respostas_alternativas]
        acerto_texto = any(valores_no_texto(c, r.resposta) for c in candidatas)
    return ResultadoPergunta(
        id=pergunta.id,
        categoria=pergunta.categoria,
        pergunta=pergunta.pergunta,
        acertou=acertou,
        acerto_texto=acerto_texto,
        motivo=motivo,
        resposta=r.resposta,
        sql=r.sql,
        resultado=obtido[:20] if obtido is not None else None,
        esperado=pergunta.resposta,
        encontrou_resposta=r.encontrou_resposta,
        chamadas_modelo=r.chamadas_modelo,
        erros_sql=r.erros_sql,
        tokens_entrada=r.tokens_entrada,
        tokens_saida=r.tokens_saida,
        custo_usd=r.custo_usd,
        segundos=r.segundos,
        interrompido=r.interrompido,
    )


def rodar(
    agente: Agente,
    perguntas: list[Pergunta],
    teto_usd: float = 0.15,
    paralelo: int = 4,
    avisar: Callable[[str], None] = print,
    rotulo: str = "",
) -> Rodada:
    """Roda as perguntas; para de enviar novas quando o gasto acumulado passa do teto."""
    rodada = Rodada(
        modelo=agente.cliente.modelo,
        estrategia=agente.estrategia,
        data=dt.datetime.now().strftime("%Y-%m-%d %H:%M"),
        teto_usd=teto_usd,
        rotulo=rotulo,
        versao=agente.versao,
        fonte=agente.fonte,
    )
    _ = agente.instrucoes  # monta o prompt uma vez antes das threads
    trava = threading.Lock()
    gasto = [0.0]

    def tarefa(p: Pergunta) -> ResultadoPergunta | None:
        with trava:
            if gasto[0] >= teto_usd:
                return None
        resultado = corrigir(p, agente.perguntar(p.pergunta))
        with trava:
            gasto[0] += resultado.custo_usd
        marca = "ok " if resultado.acertou else "ERR"
        avisar(f"[{marca}] {p.id} ({resultado.segundos:.1f} s, US$ {resultado.custo_usd:.4f})")
        return resultado

    with ThreadPoolExecutor(max_workers=max(paralelo, 1)) as pool:
        futuros = {pool.submit(tarefa, p): p for p in perguntas}
        for futuro in as_completed(futuros):
            resultado = futuro.result()
            if resultado is None:
                rodada.puladas.append(futuros[futuro].id)
            else:
                rodada.resultados.append(resultado)
    ordem = {p.id: i for i, p in enumerate(perguntas)}
    rodada.resultados.sort(key=lambda r: ordem[r.id])
    rodada.puladas.sort(key=lambda i: ordem[i])
    return rodada


def _percentil(valores: list[float], p: float) -> float:
    if not valores:
        return 0.0
    ordenados = sorted(valores)
    indice = min(round(p * (len(ordenados) - 1)), len(ordenados) - 1)
    return ordenados[indice]


def _pct(valor: float) -> str:
    return f"{valor * 100:.0f}%".replace(".", ",")


def _celula(texto: Any, limite: int = 160) -> str:
    texto = " ".join(str(texto).split()).replace("|", "\\|")
    return texto if len(texto) <= limite else texto[: limite - 1] + "…"


def relatorio_markdown(rodada: Rodada) -> str:
    rs = rodada.resultados
    tempos = [r.segundos for r in rs]
    linhas = [
        f"# Avaliação — {rodada.data}" + (f" ({rodada.rotulo})" if rodada.rotulo else ""),
        "",
        f"- Fonte: `{rodada.fonte}`; modelo: `{rodada.modelo}`; "
        f"estratégia: `{rodada.estrategia}`; versão do prompt: `{rodada.versao}`",
        f"- Perguntas avaliadas: {len(rs)}"
        + (f" (puladas pelo teto de gasto: {', '.join(rodada.puladas)})" if rodada.puladas else ""),
        f"- **Acurácia de execução: {_pct(rodada.acuracia)}** ({sum(r.acertou for r in rs)}/{len(rs)})",
        f"- Valores certos no texto da resposta: {_pct(_proporcao([r.acerto_texto for r in rs]))}",
        f"- Custo total: US$ {rodada.custo_total:.4f} (teto US$ {rodada.teto_usd:.2f}); "
        f"por pergunta: US$ {rodada.custo_total / max(len(rs), 1):.4f}",
        f"- Latência: mediana {statistics.median(tempos) if tempos else 0:.1f} s, "
        f"p90 {_percentil(tempos, 0.9):.1f} s",
        f"- Tokens: {sum(r.tokens_entrada for r in rs)} de entrada, "
        f"{sum(r.tokens_saida for r in rs)} de saída; "
        f"chamadas ao modelo: {sum(r.chamadas_modelo for r in rs)}; "
        f"erros de SQL corrigidos ou não: {sum(r.erros_sql for r in rs)}",
        "",
        "## Por categoria",
        "",
        "| Categoria | Acertos | Acurácia |",
        "|---|---|---|",
    ]
    categorias: dict[str, list[ResultadoPergunta]] = {}
    for r in rs:
        categorias.setdefault(r.categoria, []).append(r)
    for categoria, itens in categorias.items():
        acertos = sum(r.acertou for r in itens)
        linhas.append(f"| {categoria} | {acertos}/{len(itens)} | {_pct(acertos / len(itens))} |")
    linhas += [
        "",
        "## Pergunta a pergunta",
        "",
        "| | Id | Categoria | Pergunta | Resposta do agente | s | US$ |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in rs:
        linhas.append(
            f"| {'✅' if r.acertou else '❌'} | {r.id} | {r.categoria} | {_celula(r.pergunta)} "
            f"| {_celula(r.resposta)} | {r.segundos:.1f} | {r.custo_usd:.4f} |"
        )
    erros = [r for r in rs if not r.acertou]
    if erros:
        linhas += ["", "## Erros", ""]
        for r in erros:
            linhas += [
                f"### {r.id} — {r.pergunta}",
                "",
                f"- Motivo: {r.motivo}"
                + (" (os valores certos aparecem no texto)" if r.acerto_texto else ""),
                f"- Esperado: `{r.esperado}`",
                f"- Obtido: `{r.resultado}`",
                f"- Resposta: {_celula(r.resposta, 400)}",
                "",
            ]
            if r.sql:
                linhas += ["```sql", r.sql.strip(), "```", ""]
    return "\n".join(linhas).rstrip() + "\n"


def salvar(rodada: Rodada, pasta: Path | None = None) -> tuple[Path, Path]:
    """Grava o relatório (`.md`) e os dados brutos (`.json`) da rodada."""
    destino = pasta if pasta is not None else PASTA_RESULTADOS
    destino.mkdir(parents=True, exist_ok=True)
    dia = rodada.data[:10]
    base = f"{dia}_{rodada.fonte}_{rodada.modelo}_{rodada.estrategia}_{rodada.versao}"
    if rodada.rotulo:
        base += f"_{rodada.rotulo}"
    md = destino / f"{base}.md"
    js = destino / f"{base}.json"
    md.write_text(relatorio_markdown(rodada), encoding="utf-8")
    dados = asdict(rodada)
    dados["acuracia"] = rodada.acuracia
    dados["custo_total"] = rodada.custo_total
    js.write_text(json.dumps(dados, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return md, js


def carregar_rodada(arquivo: Path) -> Rodada:
    dados = json.loads(arquivo.read_text(encoding="utf-8"))
    campos = {f for f in Rodada.__dataclass_fields__ if f != "resultados"}
    rodada = Rodada(**{k: v for k, v in dados.items() if k in campos})
    rodada.resultados = [ResultadoPergunta(**r) for r in dados["resultados"]]
    return rodada


def recorrigir(rodada: Rodada, perguntas: list[Pergunta]) -> list[str]:
    """Reaplica a correção ao resultado guardado (quando o gabarito muda, sem chamar o modelo).

    Só mexe nas perguntas com resultado de SQL guardado; devolve os ids que mudaram.
    """
    por_id = {p.id: p for p in perguntas}
    mudaram = []
    for r in rodada.resultados:
        p = por_id.get(r.id)
        if p is None or p.sem_resposta or r.interrompido or r.resultado is None:
            continue
        if not r.encontrou_resposta:
            continue
        acertou = resposta_aceita(p, r.resultado)
        if acertou != r.acertou:
            mudaram.append(r.id)
            r.acertou = acertou
            r.motivo = "resultado confere" if acertou else "resultado diferente da referência"
            r.esperado = p.resposta
    return mudaram
