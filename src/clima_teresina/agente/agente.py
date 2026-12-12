"""Agente texto → SQL: pergunta → plano → SQL → execução → correção → resposta.

O modelo conversa com o banco por ferramentas (function calling):

- ``listar_tabelas`` e ``descrever_tabela``: esquema com descrições e exemplos de valores;
- ``executar_sql``: roda um SELECT no executor seguro e devolve a tabela ou o erro;
- ``responder``: encerra com a resposta em português, o SQL usado e se havia dados.

Quando o SQL dá erro, a mensagem volta para o modelo corrigir, até ``max_erros_sql`` vezes.
O laço inteiro tem teto de passos (chamadas ao modelo), então o custo por pergunta é limitado.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

from clima_teresina.agente.dicionario import (
    carregar_dicionario,
    contexto_fonte,
    descrever_esquema,
    esquema_em_cache,
    tabela_na_fonte,
)
from clima_teresina.agente.executor import ErroSQL, Executor, ResultadoSQL
from clima_teresina.agente.fontes import FONTE_PADRAO, obter_fonte
from clima_teresina.agente.llm import ARGUMENTOS_INVALIDOS, ClienteLLM, custo_usd

INSTRUCOES = """\
Você é um analista de dados que responde perguntas em português do Brasil sobre um banco \
{dialeto}. Você só sabe o que está no banco: nunca invente números.

Como trabalhar:
1. Leia a pergunta e o esquema. Se a pergunta pedir algo que não existe no banco (outra \
cidade, período fora dos dados, outro tipo de medida, previsão do futuro), chame `responder` \
com encontrou_resposta=false e explique o que falta, sem rodar SQL.
2. Planeje em uma frase como responder e escreva UM SELECT que já devolva a resposta final \
(agregue no SQL; não traga linhas brutas para calcular de cabeça). Rode com `executar_sql`.
3. Se der erro, leia a mensagem, corrija e rode de novo.
4. Confira se o resultado faz sentido (unidades, período, nulos, lacunas dos dados).
5. Chame `responder` com: a resposta curta em português com o número e a unidade; o SQL \
final exatamente como executado (o que devolve a resposta); e encontrou_resposta=true. \
Escreva números no padrão brasileiro (vírgula decimal: 30,5 °C) e meses pelo nome.

Regras do SQL: dialeto {dialeto}, só SELECT/WITH, um comando por vez, sem PIVOT. Devolva \
poucas colunas, com nomes claros. Quando a pergunta for vaga, siga as convenções das \
observações abaixo e diga na resposta qual interpretação usou.

{contexto}
"""

VERIFICACAO_V2 = """
Antes de chamar `responder`, confira em uma frase: (a) filtrei dia_valido, mes_valido ou \
ano_valido quando calculei média, ranking ou contagem? (b) usei as convenções das observações \
(dia de chuva = chuva_mm >= 1, mês mais quente = maior temp_media)? (c) o SQL que vou citar é \
exatamente o que rodou sem erro?
"""

FERRAMENTAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "name": "listar_tabelas",
        "description": "Lista as tabelas disponíveis no banco.",
        "parameters": {"type": "object", "properties": {}, "additionalProperties": False},
        "strict": True,
    },
    {
        "type": "function",
        "name": "descrever_tabela",
        "description": (
            "Mostra as colunas de uma tabela com tipo, descrição em português, faixa de "
            "valores e quantidade de nulos."
        ),
        "parameters": {
            "type": "object",
            "properties": {"tabela": {"type": "string", "description": "nome da tabela"}},
            "required": ["tabela"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "executar_sql",
        "description": (
            "Executa um único SELECT (somente leitura) e devolve o resultado em tabela, "
            "ou a mensagem de erro para você corrigir."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "plano": {
                    "type": "string",
                    "description": "Uma frase: o que a consulta calcula e por quê.",
                },
                "sql": {"type": "string", "description": "O SELECT a executar."},
            },
            "required": ["plano", "sql"],
            "additionalProperties": False,
        },
        "strict": True,
    },
    {
        "type": "function",
        "name": "responder",
        "description": "Encerra com a resposta final ao usuário.",
        "parameters": {
            "type": "object",
            "properties": {
                "resposta": {
                    "type": "string",
                    "description": "Resposta curta em português, com número e unidade.",
                },
                "sql": {
                    "type": ["string", "null"],
                    "description": "SELECT final que devolve a resposta (null se não há dados).",
                },
                "encontrou_resposta": {
                    "type": "boolean",
                    "description": "false se os dados não permitem responder.",
                },
            },
            "required": ["resposta", "sql", "encontrou_resposta"],
            "additionalProperties": False,
        },
        "strict": True,
    },
]

ESTRATEGIAS = ("esquema_no_prompt", "ferramentas")
VERSOES = ("v1", "v2")
MAX_PASSOS_PADRAO = 8


@dataclass
class Passo:
    """Um passo do raciocínio visível do agente (para logs e auditoria)."""

    tipo: str  # "ferramenta" | "texto"
    nome: str
    argumentos: dict[str, Any] = field(default_factory=dict)
    saida: str = ""
    erro: bool = False


@dataclass
class RespostaAgente:
    pergunta: str
    resposta: str
    sql: str | None
    resultado: ResultadoSQL | None
    encontrou_resposta: bool
    passos: list[Passo] = field(default_factory=list)
    chamadas_modelo: int = 0
    erros_sql: int = 0
    tokens_entrada: int = 0
    tokens_entrada_cache: int = 0
    tokens_entrada_escrita_cache: int = 0
    tokens_saida: int = 0
    custo_usd: float = 0.0
    segundos: float = 0.0
    modelo: str = ""
    interrompido: str | None = None  # motivo, se o agente não terminou normalmente


class Agente:
    def __init__(
        self,
        cliente: ClienteLLM,
        executor: Executor,
        estrategia: str = "esquema_no_prompt",
        max_passos: int = MAX_PASSOS_PADRAO,
        max_erros_sql: int = 3,
        linhas_para_o_modelo: int = 30,
        versao: str = "v1",
        fonte: str = FONTE_PADRAO,
    ) -> None:
        obter_fonte(fonte)  # valida o nome
        if estrategia not in ESTRATEGIAS:
            raise ValueError(f"Estratégia desconhecida: {estrategia}. Use {ESTRATEGIAS}.")
        if versao not in VERSOES:
            raise ValueError(f"Versão desconhecida: {versao}. Use {VERSOES}.")
        self.versao = versao
        self.fonte = fonte
        self.cliente = cliente
        self.executor = executor
        self.estrategia = estrategia
        self.max_passos = max_passos
        self.max_erros_sql = max_erros_sql
        self.linhas_para_o_modelo = linhas_para_o_modelo
        self._instrucoes: str | None = None

    @property
    def instrucoes(self) -> str:
        if self._instrucoes is None:
            contexto = contexto_fonte(self.versao, self.fonte)
            if self.estrategia == "esquema_no_prompt":
                esquema = esquema_em_cache(self.executor, self.fonte)
                contexto += "\n\nEsquema do banco:\n\n" + esquema
            else:
                contexto += "\n\nUse listar_tabelas e descrever_tabela para conhecer o esquema."
            instrucoes = INSTRUCOES.format(dialeto=self.executor.dialeto, contexto=contexto)
            if self.versao == "v2":
                dicionario = carregar_dicionario(self.fonte)
                verificacao = (dicionario.get("verificacao_v2_por_fonte") or {}).get(
                    self.fonte
                ) or dicionario.get("verificacao_v2")
                instrucoes += "\n" + verificacao.strip() + "\n" if verificacao else VERIFICACAO_V2
            self._instrucoes = instrucoes
        return self._instrucoes

    def _ferramentas(self) -> list[dict[str, Any]]:
        if self.estrategia == "esquema_no_prompt":
            return [f for f in FERRAMENTAS if f["name"] in ("executar_sql", "responder")]
        return FERRAMENTAS

    def perguntar(self, pergunta: str) -> RespostaAgente:
        inicio = time.perf_counter()
        r = RespostaAgente(
            pergunta=pergunta,
            resposta="",
            sql=None,
            resultado=None,
            encontrou_resposta=False,
            modelo=self.cliente.modelo,
        )
        entrada: list[dict[str, Any]] = [{"role": "user", "content": pergunta}]
        anterior: str | None = None
        resultados: dict[str, ResultadoSQL] = {}
        ultimo_ok: ResultadoSQL | None = None
        recusas_finais = 0
        try:
            while r.chamadas_modelo < self.max_passos:
                resposta = self.cliente.responder(self.instrucoes, entrada, self._ferramentas(), anterior)
                r.chamadas_modelo += 1
                r.tokens_entrada += resposta.tokens_entrada
                r.tokens_entrada_cache += resposta.tokens_entrada_cache
                r.tokens_entrada_escrita_cache += resposta.tokens_entrada_escrita_cache
                r.tokens_saida += resposta.tokens_saida
                anterior = resposta.id
                if not resposta.chamadas:
                    # Respondeu em texto sem chamar `responder`: aceita, com o último SQL válido.
                    r.passos.append(Passo("texto", "mensagem", saida=resposta.texto))
                    r.resposta = resposta.texto.strip()
                    if ultimo_ok is not None:
                        r.sql, r.resultado, r.encontrou_resposta = ultimo_ok.sql, ultimo_ok, True
                    return r
                entrada = []
                for chamada in resposta.chamadas:
                    if chamada.argumentos.get(ARGUMENTOS_INVALIDOS):
                        aviso = (
                            "ERRO: os argumentos chegaram incompletos ou com JSON inválido. "
                            "Chame a ferramenta de novo com argumentos completos e curtos."
                        )
                        r.passos.append(Passo("ferramenta", chamada.nome, {}, aviso, True))
                        entrada.append(
                            {
                                "type": "function_call_output",
                                "call_id": chamada.call_id,
                                "output": aviso,
                            }
                        )
                        continue
                    if chamada.nome == "responder":
                        problema = None
                        if self.versao == "v2" and not recusas_finais:
                            problema = self._checar_sql_final(chamada.argumentos, resultados)
                        if problema is None:
                            self._finalizar(r, chamada.argumentos, resultados)
                            return r
                        # Verificação: o SQL citado não roda. Devolve o erro uma vez.
                        recusas_finais += 1
                        r.passos.append(Passo("ferramenta", "responder", chamada.argumentos, problema, True))
                        entrada.append(
                            {
                                "type": "function_call_output",
                                "call_id": chamada.call_id,
                                "output": problema,
                            }
                        )
                        continue
                    saida, erro = self._rodar_ferramenta(chamada.nome, chamada.argumentos)
                    if chamada.nome == "executar_sql":
                        if isinstance(saida, ResultadoSQL):
                            resultados[_chave(saida.sql)] = saida
                            ultimo_ok = saida
                            texto = saida.como_texto(self.linhas_para_o_modelo)
                            avisos = list(saida.avisos)
                            if self.versao == "v2":
                                avisos += verificar_resultado(saida)
                            if avisos:
                                texto += "\n" + "\n".join(avisos)
                        else:
                            r.erros_sql += 1
                            texto = saida
                    else:
                        texto = str(saida)
                    r.passos.append(Passo("ferramenta", chamada.nome, chamada.argumentos, texto, erro))
                    if r.erros_sql > self.max_erros_sql:
                        texto += "\nLimite de tentativas com erro atingido: chame `responder` agora."
                    entrada.append(
                        {
                            "type": "function_call_output",
                            "call_id": chamada.call_id,
                            "output": texto,
                        }
                    )
            r.interrompido = f"limite de {self.max_passos} passos atingido"
            r.resposta = "Não consegui chegar a uma resposta dentro do limite de passos."
            if ultimo_ok is not None:
                r.sql, r.resultado = ultimo_ok.sql, ultimo_ok
            return r
        except Exception as erro:  # falha da API: registra e devolve sem quebrar o chamador
            r.interrompido = f"{type(erro).__name__}: {erro}"
            r.resposta = "Erro ao consultar o modelo de linguagem."
            return r
        finally:
            r.segundos = time.perf_counter() - inicio
            r.custo_usd = custo_usd(
                r.modelo,
                r.tokens_entrada,
                r.tokens_entrada_cache,
                r.tokens_saida,
                r.tokens_entrada_escrita_cache,
            )

    def _rodar_ferramenta(self, nome: str, argumentos: dict[str, Any]) -> tuple[Any, bool]:
        try:
            if nome == "executar_sql":
                return self.executor.executar(argumentos.get("sql", "")), False
            if nome == "listar_tabelas":
                tabelas = [t for t in self.executor.listar_tabelas() if tabela_na_fonte(t, self.fonte)]
                return ", ".join(tabelas), False
            if nome == "descrever_tabela":
                tabela = argumentos.get("tabela", "")
                disponiveis = [t for t in self.executor.listar_tabelas() if tabela_na_fonte(t, self.fonte)]
                if tabela not in disponiveis:
                    raise ErroSQL(f"Tabela {tabela!r} não existe. Tabelas: {disponiveis}")
                return descrever_esquema(self.executor, [tabela], self.fonte), False
            return f"ERRO: ferramenta desconhecida {nome!r}.", True
        except ErroSQL as erro:
            return f"ERRO: {erro}", True

    def _checar_sql_final(
        self, argumentos: dict[str, Any], resultados: dict[str, ResultadoSQL]
    ) -> str | None:
        """Na v2, só aceita a resposta se o SQL citado roda sem erro."""
        sql = argumentos.get("sql")
        if not argumentos.get("encontrou_resposta") or not sql:
            return None
        if _chave(sql) in resultados:
            return None
        try:
            resultados[_chave(sql)] = self.executor.executar(sql)
        except ErroSQL as erro:
            return (
                f"VERIFICAÇÃO: o SQL da resposta não roda ({erro}). Corrija com `executar_sql` "
                "e chame `responder` de novo com o SQL que funcionou."
            )
        return None

    def _finalizar(
        self,
        r: RespostaAgente,
        argumentos: dict[str, Any],
        resultados: dict[str, ResultadoSQL],
    ) -> None:
        r.passos.append(Passo("ferramenta", "responder", argumentos))
        r.resposta = str(argumentos.get("resposta", "")).strip()
        r.encontrou_resposta = bool(argumentos.get("encontrou_resposta", False))
        sql = argumentos.get("sql")
        if not r.encontrou_resposta or not sql:
            return
        r.sql = sql
        r.resultado = resultados.get(_chave(sql))
        if r.resultado is None:
            # O modelo citou um SQL que não rodou (ou com outra formatação): roda agora.
            try:
                r.resultado = self.executor.executar(sql)
            except ErroSQL as erro:
                r.passos.append(Passo("ferramenta", "executar_sql", {"sql": sql}, str(erro), True))


_MEDIA_DIARIO = re.compile(r"avg\s*\(\s*[\w.]*(?:temp_|umidade_)", re.IGNORECASE)
_TABELA_DIARIO = re.compile(r"\bdiario\b", re.IGNORECASE)


def verificar_resultado(resultado: ResultadoSQL) -> list[str]:
    """Checagens baratas do resultado, devolvidas ao modelo como avisos (versão v2)."""
    avisos: list[str] = []
    if not resultado.linhas:
        avisos.append(
            "VERIFICAÇÃO: a consulta não devolveu linhas. Confira filtros de data e se o "
            "período existe nos dados antes de concluir que não há resposta."
        )
    elif all(v is None for linha in resultado.linhas for v in linha):
        avisos.append("VERIFICAÇÃO: o resultado só tem nulos. Confira colunas e filtros.")
    sql = resultado.sql
    if _MEDIA_DIARIO.search(sql) and _TABELA_DIARIO.search(sql) and "dia_valido" not in sql.casefold():
        avisos.append(
            "VERIFICAÇÃO: média em diario sem filtrar dia_valido. Dias com cobertura incompleta "
            "distorcem a média; refaça com dia_valido = true e use esse resultado."
        )
    return avisos


def _chave(sql: str) -> str:
    return " ".join(sql.strip().rstrip(";").split()).casefold()


def resposta_em_json(r: RespostaAgente) -> str:
    """Resumo serializável (para logs e para a CLI com --json)."""
    return json.dumps(
        {
            "pergunta": r.pergunta,
            "resposta": r.resposta,
            "sql": r.sql,
            "encontrou_resposta": r.encontrou_resposta,
            "colunas": r.resultado.colunas if r.resultado else None,
            "linhas": [list(map(str, linha)) for linha in r.resultado.linhas[:20]] if r.resultado else None,
            "chamadas_modelo": r.chamadas_modelo,
            "erros_sql": r.erros_sql,
            "tokens_entrada": r.tokens_entrada,
            "tokens_saida": r.tokens_saida,
            "custo_usd": round(r.custo_usd, 6),
            "segundos": round(r.segundos, 2),
            "interrompido": r.interrompido,
        },
        ensure_ascii=False,
        indent=2,
    )
