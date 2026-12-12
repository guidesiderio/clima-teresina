"""Linha de comando: `uv run clima-teresina <comando>`."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

PASTA_DADOS = Path("data")
PASTA_CSV = PASTA_DADOS / "raw" / "inmet"
PASTA_HORARIO = PASTA_DADOS / "processed" / "horario"
# Agregados pequenos (~100 KB) versionados com o painel, que os lê como arquivo estático.
SAIDA_METRICAS = Path("painel") / "public" / "dados" / "metricas.json"
ARQUIVO_ERA5 = PASTA_DADOS / "processed" / "era5" / "diario.parquet"
SAIDA_REANALISE = Path("painel") / "public" / "dados" / "reanalise.json"
ARQUIVO_CONVENCIONAL = PASTA_DADOS / "raw" / "bdmep" / "teresina_82578.csv"
SAIDA_CONVENCIONAL = Path("painel") / "public" / "dados" / "convencional.json"
BANCO_AGENTE = PASTA_DADOS / "processed" / "agente.duckdb"


def _intervalo_anos(texto: str) -> list[int]:
    try:
        if "-" in texto:
            inicio, fim = (int(p) for p in texto.split("-", 1))
            anos = list(range(inicio, fim + 1))
        else:
            anos = [int(a) for a in texto.split(",")]
    except ValueError as erro:
        raise argparse.ArgumentTypeError(f"anos inválidos: {texto!r}") from erro
    if not anos:
        raise argparse.ArgumentTypeError(f"intervalo vazio ou invertido: {texto!r}")
    return anos


def cmd_baixar(args: argparse.Namespace) -> int:
    from clima_teresina.inmet import baixar_todos

    resultados = baixar_todos(args.pasta_csv, args.anos)
    for r in resultados:
        print(f"{r.ano}: {r.situacao}" + (f" ({r.erro})" if r.erro else ""))
    return 1 if any(r.situacao == "erro" for r in resultados) else 0


def cmd_processar(args: argparse.Namespace) -> int:
    from clima_teresina.processar import processar

    resumo = processar(args.pasta_csv, args.pasta_horario)
    print(
        f"{resumo.arquivos} arquivos, {resumo.linhas} horas, {resumo.duplicadas} duplicadas; "
        f"anos {resumo.anos[0]} a {resumo.anos[-1]} em {args.pasta_horario}"
    )
    return 0


def cmd_qualidade(args: argparse.Namespace) -> int:
    from datetime import date

    from clima_teresina.qualidade import conectar, gerar_relatorio

    con = conectar(args.pasta_horario)
    texto = gerar_relatorio(con, date.today().isoformat())
    args.saida.write_text(texto, encoding="utf-8")
    print(f"Relatório gravado em {args.saida}")
    return 0


def cmd_metricas(args: argparse.Namespace) -> int:
    import json
    from datetime import date

    from clima_teresina import metricas
    from clima_teresina.qualidade import conectar

    con = conectar(args.pasta_horario)
    metricas.criar_views(con)
    dados = metricas.exportar(con, date.today().isoformat())
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"Agregados gravados em {args.saida}\n")
    print("Tendência por década (IC 95%):")
    for nome, t in dados["tendencias"].items():
        if t is None:
            continue
        marca = "*" if t["significativa"] else " "
        print(
            f" {marca} {nome:28s} {t['inclinacao_por_decada']:+7.2f} "
            f"[{t['ic95_inferior']:+7.2f}, {t['ic95_superior']:+7.2f}]  n={t['n']}"
        )
    print("\n* intervalo de 95% não inclui zero")
    return 0


def cmd_coletar(args: argparse.Namespace) -> int:
    from zoneinfo import ZoneInfo

    from clima_teresina import coleta

    coleta.carregar_env()
    try:
        resultado = coleta.coletar(
            coleta.variavel("DATABASE_URL"), coleta.variavel("OPENWEATHER_API_KEY"), forcar=args.forcar
        )
    except coleta.ErroColeta as erro:
        print(f"Erro na coleta: {erro}", file=sys.stderr)
        return 1
    if resultado["pulada"]:
        print(f"Hora corrente já coletada; nada a fazer ({resultado['total']} leituras em {coleta.TABELA})")
        return 0
    leitura = resultado["leitura"]
    local = leitura["observado_em"].astimezone(ZoneInfo("America/Fortaleza"))
    situacao = "nova" if resultado["nova"] else "já gravada"
    print(
        f"{local:%Y-%m-%d %H:%M} (hora local): {leitura['temperatura_c']:.1f} °C, "
        f"umidade {leitura['umidade_pct']}%, {leitura['descricao']} [{situacao}]"
    )
    if resultado["legado_copiado"]:
        print(f"{resultado['legado_copiado']} leituras copiadas de public.clima_atual")
    print(f"{resultado['total']} leituras em {coleta.TABELA}")
    return 0


def cmd_exportar_neon(args: argparse.Namespace) -> int:
    from clima_teresina import coleta, exportar_neon, metricas
    from clima_teresina.qualidade import conectar

    coleta.carregar_env()
    con = conectar(args.pasta_horario)
    metricas.criar_views(con)
    try:
        totais = exportar_neon.exportar(con, coleta.variavel("DATABASE_URL"))
    except (coleta.ErroColeta, exportar_neon.ErroExportacao) as erro:
        print(f"Erro na exportação: {erro}", file=sys.stderr)
        return 1
    for nome, total in totais.items():
        print(f"{coleta.SCHEMA}.{nome}: {total} linhas")
    return 0


def cmd_reanalise(args: argparse.Namespace) -> int:
    import json
    from datetime import date

    from clima_teresina import metricas, reanalise
    from clima_teresina.qualidade import conectar

    if not args.sem_baixar:
        try:
            diario = reanalise.baixar()
        except reanalise.ErroReanalise as erro:
            print(f"Erro ao baixar o ERA5: {erro}", file=sys.stderr)
            return 1
        reanalise.salvar(diario, args.arquivo_era5)
        print(f"{diario.num_rows} dias × modelo gravados em {args.arquivo_era5}")
    elif not args.arquivo_era5.exists():
        print(f"{args.arquivo_era5} não existe; rode sem --sem-baixar", file=sys.stderr)
        return 1

    con = conectar(args.pasta_horario)
    metricas.criar_views(con)
    reanalise.criar_views(con, args.arquivo_era5)
    dados = reanalise.exportar(con, date.today().isoformat())
    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(json.dumps(dados, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(f"Agregados gravados em {args.saida} (ERA5 até {dados['ultimo_dia']})\n")

    def fmt(valor, formato: str) -> str:
        return "—" if valor is None else format(valor, formato)

    print("A312 − reanálise, dias válidos:")
    for v in dados["validacao"]:
        print(
            f"  {v['modelo']:9s} {v['variavel']:12s} viés {fmt(v['vies'], '+6.2f')}  "
            f"REQM {fmt(v['reqm'], '5.2f')}  r diário {fmt(v['correlacao_diaria'], '.2f')}  "
            f"r anomalia mensal {fmt(v['correlacao_anomalia_mensal'], '.2f')}"
        )
    print("\nViés da máxima por período (sem os anos suspeitos):")
    for p in dados["vies_por_periodo"]:
        print(f"  {p['periodo']:15s} {fmt(p['vies_temp_max'], '+6.2f')}  ({p['dias']} dias)")
    print(f"Anos suspeitos (provável problema de sensor): {dados['anos_suspeitos'] or 'nenhum'}")
    print("\nTendência por década (IC 95%):")
    for nome, t in dados["tendencias"].items():
        if t is None:
            continue
        marca = "*" if t["significativa"] else " "
        print(
            f" {marca} {nome:34s} {t['inclinacao_por_decada']:+6.2f} "
            f"[{t['ic95_inferior']:+6.2f}, {t['ic95_superior']:+6.2f}]  n={t['n']}"
        )
    return 0


def cmd_convencional(args: argparse.Namespace) -> int:
    import json
    from datetime import date

    from clima_teresina import convencional, metricas, reanalise
    from clima_teresina.parser import ErroFormato
    from clima_teresina.qualidade import conectar

    if not args.arquivo.exists():
        print(f"Arquivo da estação convencional não encontrado: {args.arquivo}", file=sys.stderr)
        return 1
    if not args.pasta_horario.exists() or not any(args.pasta_horario.glob("*/*.parquet")):
        print(
            f"Parquets da estação A312 não encontrados em {args.pasta_horario}; rode 'processar' antes.",
            file=sys.stderr,
        )
        return 1
    if not args.arquivo_era5.exists():
        print(
            f"Parquet do ERA5 não encontrado em {args.arquivo_era5}; rode 'reanalise' antes.",
            file=sys.stderr,
        )
        return 1

    try:
        metadados, tabela_conv = convencional.ler_csv_bdmep(args.arquivo.read_bytes())
    except ErroFormato as erro:
        print(f"Erro ao ler {args.arquivo}: {erro}", file=sys.stderr)
        return 1

    con = conectar(args.pasta_horario)
    metricas.criar_views(con)
    reanalise.criar_views(con, args.arquivo_era5)
    convencional.criar_views(con, tabela_conv, metadados)
    dados = convencional.exportar(con, date.today().isoformat(), metadados)

    args.saida.parent.mkdir(parents=True, exist_ok=True)
    args.saida.write_text(
        json.dumps(dados, ensure_ascii=False, indent=1, allow_nan=False, default=str),
        encoding="utf-8",
    )

    def fmt(valor, formato: str) -> str:
        return "—" if valor is None else format(valor, formato)

    est = dados["estacao"]
    anual = dados["anual"]
    n_max = sum(1 for a in anual if a["temp_max_valido"])
    n_min = sum(1 for a in anual if a["temp_min_valido"])
    n_d40 = sum(1 for a in anual if a["pico_calor_max_valido"])
    n_nq = sum(1 for a in anual if a["pico_calor_min_valido"])

    print(
        f"Agregados gravados em {args.saida} "
        f"(estação {est['codigo']}, {est['primeiro_dia']} a {est['ultimo_dia']}, {est['situacao']})\n"
    )
    print(f"Anos válidos: máxima={n_max}, mínima={n_min}, dias ≥ 40 °C={n_d40}, noites ≥ 25 °C={n_nq}")
    total_desc = dados["regras"]["total_descartes"]
    print(f"Descartes de qualidade: {total_desc}")
    for r in dados["regras"]["descartes"]:
        if r["ocorrencias"]:
            print(f"  {r['regra']}: {r['ocorrencias']} ({r['descricao']})")

    print("\nConvencional − A312 (sobreposição):")
    for v in dados["comparacao_a312"]["total"]:
        print(
            f"  {v['variavel']:10s} viés {fmt(v['vies'], '+6.2f')}  "
            f"REQM {fmt(v['reqm'], '5.2f')}  r {fmt(v['correlacao'], '.2f')}  ({v['dias']} dias)"
        )

    print("\nViés convencional − ERA5 por década:")
    for d in dados["vies_era5_por_decada"]:
        print(
            f"  {d['decada']}s  máx {fmt(d['vies_temp_max'], '+6.2f')} ({d['dias_temp_max']} d)  "
            f"mín {fmt(d['vies_temp_min'], '+6.2f')} ({d['dias_temp_min']} d)"
        )

    print("\nTendência por década (IC 95%):")
    for nome, t in dados["tendencias"].items():
        if t is None:
            continue
        marca = "*" if t["significativa"] else " "
        print(
            f" {marca} {nome:30s} {t['inclinacao_por_decada']:+6.2f} "
            f"[{t['ic95_inferior']:+6.2f}, {t['ic95_superior']:+6.2f}]  n={t['n']}"
        )
    print("\n* intervalo de 95% não inclui zero")
    return 0


def cmd_preparar_agente(args: argparse.Namespace) -> int:
    from clima_teresina.agente.fontes import preparar_banco

    try:
        totais = preparar_banco(args.pasta_horario, args.banco)
    except FileNotFoundError as erro:
        print(f"Erro ao preparar banco do agente: {erro}", file=sys.stderr)
        return 1
    for nome, total in totais.items():
        print(f"{nome}: {total} linhas")
    print(f"Banco gravado em {args.banco}")
    return 0


def cmd_perguntar(args: argparse.Namespace) -> int:
    from clima_teresina import coleta
    from clima_teresina.agente.agente import Agente, resposta_em_json
    from clima_teresina.agente.fontes import criar_executor
    from clima_teresina.agente.llm import ClienteOpenAI

    coleta.carregar_env()
    try:
        executor = criar_executor(args.fonte, args.banco)
        cliente = ClienteOpenAI(modelo=args.modelo)
    except (FileNotFoundError, RuntimeError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1

    agente = Agente(
        cliente,
        executor,
        estrategia=args.estrategia,
        versao=args.versao,
        fonte=args.fonte,
    )
    try:
        r = agente.perguntar(args.pergunta)
    finally:
        if hasattr(executor, "fechar"):
            executor.fechar()
    if args.json:
        print(resposta_em_json(r))
        return 0 if r.interrompido is None else 1
    print(r.resposta)
    if r.sql:
        print("\nSQL usado:\n" + r.sql)
    if r.resultado is not None:
        print("\n" + r.resultado.como_texto(max_linhas=20))
    print(
        f"\n[{r.modelo}: {r.chamadas_modelo} chamadas, {r.erros_sql} erros de SQL, "
        f"{r.tokens_entrada + r.tokens_saida} tokens, US$ {r.custo_usd:.4f}, {r.segundos:.1f} s]"
    )
    if r.interrompido:
        print(f"Interrompido: {r.interrompido}", file=sys.stderr)
        return 1
    return 0


def cmd_avaliar(args: argparse.Namespace) -> int:
    from clima_teresina.agente.agente import Agente
    from clima_teresina.agente.avaliacao.perguntas import (
        carregar_perguntas,
        filtrar_por_fonte,
        fonte_ao_vivo,
        recalcular_respostas,
    )
    from clima_teresina.agente.avaliacao.rodada import rodar, salvar
    from clima_teresina.agente.fontes import criar_executor
    from clima_teresina.agente.llm import ClienteOpenAI

    if args.repeticoes < 1:
        print("Erro: --repeticoes deve ser pelo menos 1.", file=sys.stderr)
        return 1

    perguntas = carregar_perguntas()
    if args.ids:
        escolhidas = {i.strip() for i in args.ids.split(",") if i.strip()}
        perguntas = [p for p in perguntas if p.id in escolhidas]
    perguntas, ignoradas = filtrar_por_fonte(perguntas, args.fonte)
    if ignoradas:
        print(
            f"Pulando {len(ignoradas)} pergunta(s) exclusivas de outra fonte: "
            f"{', '.join(p.id for p in ignoradas)}"
        )
    if not perguntas:
        print("Erro: nenhuma pergunta selecionada para avaliar.", file=sys.stderr)
        return 1

    try:
        executor = criar_executor(args.fonte, args.banco)
        cliente = ClienteOpenAI(modelo=args.modelo)
    except (FileNotFoundError, RuntimeError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1

    agente = Agente(
        cliente,
        executor,
        estrategia=args.estrategia,
        versao=args.versao,
        fonte=args.fonte,
    )
    gasto = 0.0
    try:
        for i in range(1, args.repeticoes + 1):
            rotulo = args.rotulo
            if args.repeticoes > 1:
                rotulo = f"{rotulo}-r{i}" if rotulo else f"r{i}"
            if fonte_ao_vivo(args.fonte):  # os dados mudam com a coleta: gabarito do momento
                mudaram = recalcular_respostas(perguntas, executor)
                if mudaram:
                    print(f"Respostas de referência recalculadas agora: {', '.join(mudaram)}")
            rodada = rodar(
                agente,
                perguntas,
                teto_usd=max(args.teto - gasto, 0.0),
                paralelo=args.paralelo,
                rotulo=rotulo,
            )
            gasto += rodada.custo_total
            md, _js = salvar(rodada)
            print(
                f"Rodada {i}: acurácia {rodada.acuracia:.0%} "
                f"({sum(r.acertou for r in rodada.resultados)}/{len(rodada.resultados)}), "
                f"custo US$ {rodada.custo_total:.4f}. Relatório: {md}"
            )
            if gasto >= args.teto:
                print(f"Teto de US$ {args.teto:.2f} atingido; parando.")
                break
    finally:
        if hasattr(executor, "fechar"):
            executor.fechar()
    print(f"Gasto total: US$ {gasto:.4f}")
    return 0


def cmd_referencias(args: argparse.Namespace) -> int:
    from clima_teresina.agente.avaliacao.referencias import atualizar_respostas
    from clima_teresina.agente.fontes import criar_executor

    try:
        executor = criar_executor(args.fonte, args.banco)
    except (FileNotFoundError, RuntimeError, ValueError) as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1

    try:
        divergencias = atualizar_respostas(executor, gravar=not args.verificar, fonte=args.fonte)
    finally:
        if hasattr(executor, "fechar"):
            executor.fechar()

    for linha in divergencias:
        print(linha)
    if args.verificar:
        print("Respostas conferem com o banco." if not divergencias else "Há divergências.")
        return 1 if divergencias else 0
    print("Respostas de referência atualizadas em avaliacao/perguntas.yaml.")
    return 0


def cmd_resumo(args: argparse.Namespace) -> int:
    from clima_teresina.agente.avaliacao import rodada as modulo_rodada
    from clima_teresina.agente.avaliacao.resumo import agrupar, carregar_rodadas, resumo_markdown

    arquivos = [Path(a) for a in args.arquivos] or sorted(modulo_rodada.PASTA_RESULTADOS.glob(args.padrao))
    if not arquivos:
        print("Nenhum resultado encontrado.", file=sys.stderr)
        return 1
    texto = resumo_markdown(agrupar(carregar_rodadas(arquivos)), titulo=args.titulo)
    if args.saida:
        args.saida.parent.mkdir(parents=True, exist_ok=True)
        args.saida.write_text(texto, encoding="utf-8")
        print(f"Resumo gravado em {args.saida}")
    else:
        print(texto)
    return 0


def cmd_recorrigir(args: argparse.Namespace) -> int:
    from clima_teresina.agente.avaliacao.perguntas import carregar_perguntas, fonte_ao_vivo
    from clima_teresina.agente.avaliacao.rodada import carregar_rodada, recorrigir, salvar

    perguntas = carregar_perguntas()
    for arquivo in map(Path, args.arquivos):
        rodada = carregar_rodada(arquivo)
        if fonte_ao_vivo(rodada.fonte):
            print(f"{arquivo.name}: fonte ao vivo, gabarito da própria rodada; pulado")
            continue
        mudaram = recorrigir(rodada, perguntas)
        if mudaram:
            salvar(rodada, arquivo.parent)
        print(f"{arquivo.name}: {', '.join(mudaram) or 'sem mudanças'}")
    return 0


def cmd_tudo(args: argparse.Namespace) -> int:
    codigo = cmd_baixar(args)
    cmd_processar(args)
    args.saida = args.saida_qualidade
    cmd_qualidade(args)
    args.saida = args.saida_metricas
    cmd_metricas(args)
    return codigo


def construir_parser() -> argparse.ArgumentParser:
    from clima_teresina.agente.llm import MODELO_PADRAO, MODELOS_PERMITIDOS

    parser = argparse.ArgumentParser(prog="clima-teresina", description=__doc__)
    parser.add_argument("-v", "--verboso", action="store_true", help="mostra o log detalhado")
    parser.add_argument("--pasta-csv", type=Path, default=PASTA_CSV)
    parser.add_argument("--pasta-horario", type=Path, default=PASTA_HORARIO)
    sub = parser.add_subparsers(dest="comando", required=True)

    baixar = sub.add_parser("baixar", help="baixa os CSVs de Teresina dos zips anuais do INMET")
    baixar.add_argument("--anos", type=_intervalo_anos, help="ex.: 2004-2026 ou 2023,2024")
    baixar.set_defaults(func=cmd_baixar)

    processar = sub.add_parser("processar", help="converte os CSVs em Parquet particionado por ano")
    processar.set_defaults(func=cmd_processar)

    qualidade = sub.add_parser("qualidade", help="gera o relatório de qualidade e cobertura")
    qualidade.add_argument("--saida", type=Path, default=Path("docs") / "qualidade.md")
    qualidade.set_defaults(func=cmd_qualidade)

    metricas = sub.add_parser("metricas", help="calcula as métricas e grava os agregados em JSON")
    metricas.add_argument("--saida", type=Path, default=SAIDA_METRICAS)
    metricas.set_defaults(func=cmd_metricas)

    coletar = sub.add_parser("coletar", help="grava o clima atual da OpenWeatherMap no Neon")
    coletar.add_argument(
        "--forcar", action="store_true", help="coleta mesmo se a hora corrente já tiver leitura"
    )
    coletar.set_defaults(func=cmd_coletar)

    exportar = sub.add_parser(
        "exportar-neon", help="grava as tabelas diária, mensal e anual no Neon (schema clima_teresina)"
    )
    exportar.set_defaults(func=cmd_exportar_neon)

    reanalise = sub.add_parser(
        "reanalise", help="baixa o ERA5 do Open-Meteo e compara com a A312 (preenche as lacunas)"
    )
    reanalise.add_argument("--arquivo-era5", type=Path, default=ARQUIVO_ERA5)
    reanalise.add_argument("--saida", type=Path, default=SAIDA_REANALISE)
    reanalise.add_argument(
        "--sem-baixar", action="store_true", help="reaproveita o Parquet do ERA5 já baixado"
    )
    reanalise.set_defaults(func=cmd_reanalise)

    convencional = sub.add_parser(
        "convencional",
        help="analisa o CSV diário da estação convencional (82578) junto com a A312 e o ERA5",
    )
    convencional.add_argument("--arquivo", type=Path, default=ARQUIVO_CONVENCIONAL)
    convencional.add_argument("--saida", type=Path, default=SAIDA_CONVENCIONAL)
    convencional.add_argument("--arquivo-era5", type=Path, default=ARQUIVO_ERA5)
    convencional.add_argument("--pasta-horario", type=Path, default=argparse.SUPPRESS)
    convencional.set_defaults(func=cmd_convencional)

    preparar_agente = sub.add_parser(
        "preparar-agente",
        help="monta o banco DuckDB local (diario, mensal e anual) consultado pelo agente",
    )
    preparar_agente.add_argument("--banco", type=Path, default=BANCO_AGENTE)
    preparar_agente.set_defaults(func=cmd_preparar_agente)

    perguntar = sub.add_parser("perguntar", help="faz uma pergunta em português ao agente texto → SQL")
    perguntar.add_argument("pergunta", help="pergunta em português sobre o clima de Teresina")
    perguntar.add_argument("--fonte", default="local", choices=("local", "neon"))
    perguntar.add_argument("--modelo", default=MODELO_PADRAO, choices=MODELOS_PERMITIDOS)
    perguntar.add_argument("--banco", type=Path, default=None, help="arquivo DuckDB da fonte local")
    perguntar.add_argument(
        "--estrategia", default="esquema_no_prompt", choices=("esquema_no_prompt", "ferramentas")
    )
    perguntar.add_argument("--versao", default="v2", choices=("v1", "v2"), help="versão do prompt")
    perguntar.add_argument("--json", action="store_true", help="saída em JSON")
    perguntar.set_defaults(func=cmd_perguntar)

    avaliar = sub.add_parser("avaliar", help="roda o agente nas perguntas de avaliação")
    avaliar.add_argument("--modelo", default=MODELO_PADRAO, choices=MODELOS_PERMITIDOS)
    avaliar.add_argument("--fonte", default="neon", choices=("local", "neon"))
    avaliar.add_argument("--banco", type=Path, default=None, help="arquivo DuckDB da fonte local")
    avaliar.add_argument(
        "--estrategia", default="esquema_no_prompt", choices=("esquema_no_prompt", "ferramentas")
    )
    avaliar.add_argument("--versao", default="v2", choices=("v1", "v2"), help="versão do prompt")
    avaliar.add_argument("--teto", type=float, default=0.15, help="gasto máximo total em US$")
    avaliar.add_argument("--repeticoes", type=int, default=1, help="quantas rodadas (teto é do total)")
    avaliar.add_argument("--paralelo", type=int, default=4, help="perguntas em paralelo por rodada")
    avaliar.add_argument("--ids", default="", help="só estas perguntas (ex.: c01,c02)")
    avaliar.add_argument("--rotulo", default="", help="sufixo do nome do relatório")
    avaliar.set_defaults(func=cmd_avaliar)

    referencias = sub.add_parser(
        "referencias", help="calcula ou confere as respostas certas em avaliacao/perguntas.yaml"
    )
    referencias.add_argument("--fonte", default="local", choices=("local", "neon"))
    referencias.add_argument("--banco", type=Path, default=None, help="arquivo DuckDB da fonte local")
    referencias.add_argument("--verificar", action="store_true", help="só confere, sem gravar")
    referencias.set_defaults(func=cmd_referencias)

    resumo = sub.add_parser("resumo", help="junta várias rodadas numa tabela comparativa")
    resumo.add_argument("arquivos", nargs="*", help="JSONs de rodadas (padrão: --padrao)")
    resumo.add_argument("--padrao", default="*.json", help="glob em avaliacao/resultados/")
    resumo.add_argument("--titulo", default="Resumo das avaliações")
    resumo.add_argument("--saida", type=Path, default=None, help="grava o Markdown neste arquivo")
    resumo.set_defaults(func=cmd_resumo)

    recorrigir = sub.add_parser("recorrigir", help="reaplica o gabarito atual a rodadas já gravadas")
    recorrigir.add_argument("arquivos", nargs="+", help="JSONs de rodadas")
    recorrigir.set_defaults(func=cmd_recorrigir)

    tudo = sub.add_parser("tudo", help="baixar, processar, qualidade e metricas em sequência")
    tudo.add_argument("--anos", type=_intervalo_anos, help="anos a baixar (padrão: todos)")
    tudo.add_argument("--saida-qualidade", type=Path, default=Path("docs") / "qualidade.md")
    tudo.add_argument("--saida-metricas", type=Path, default=SAIDA_METRICAS)
    tudo.set_defaults(func=cmd_tudo)
    return parser


def main(argv: list[str] | None = None) -> int:
    # Antes do parse: o --help também escreve acentos e setas, e o console do Windows usa cp1252.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8")
    args = construir_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verboso else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
