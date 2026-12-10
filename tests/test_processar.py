import shutil
from datetime import date

import duckdb
import pyarrow.parquet as pq

from clima_teresina.processar import processar


def test_processar_particiona_por_ano_local(tmp_path, fixtures):
    csvs = tmp_path / "csv"
    csvs.mkdir()
    shutil.copy(fixtures / "inmet_2005_trecho.csv", csvs / "2005.csv")
    shutil.copy(fixtures / "inmet_2023_trecho.csv", csvs / "2023.csv")
    saida = tmp_path / "horario"

    resumo = processar(csvs, saida)
    # as 3 primeiras horas UTC de 2023 caem em 2022 no horário local
    assert resumo.anos == [2005, 2022, 2023]
    assert resumo.linhas == 26 + 34
    assert pq.read_table(saida / "ano=2022" / "dados.parquet").num_rows == 3

    # idempotente: rodar de novo dá o mesmo resultado e não deixa sobras
    assert processar(csvs, saida) == resumo
    assert sorted(p.name for p in tmp_path.iterdir()) == ["csv", "horario"]

    con = duckdb.connect()
    caminho = f"{saida.as_posix()}/*/*.parquet"
    linhas = con.execute(
        f"select count(*), min(data_local) from read_parquet('{caminho}', hive_partitioning=true)"
    ).fetchall()[0]
    assert linhas == (60, date(2005, 5, 13))
