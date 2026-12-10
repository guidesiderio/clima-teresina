"""Linha de comando: `uv run clima-teresina <comando>`."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

PASTA_DADOS = Path("data")
PASTA_CSV = PASTA_DADOS / "raw" / "inmet"
PASTA_HORARIO = PASTA_DADOS / "processed" / "horario"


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


def construir_parser() -> argparse.ArgumentParser:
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
    return parser


def main(argv: list[str] | None = None) -> int:
    args = construir_parser().parse_args(argv)
    logging.basicConfig(
        level=logging.INFO if args.verboso else logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
