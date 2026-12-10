import io
import json
import zipfile

from clima_teresina.inmet import baixar_ano, baixar_todos, localizar_membro


def _zip(arquivos: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as z:
        for nome, dados in arquivos.items():
            z.writestr(nome, dados)
    return buffer.getvalue()


class ServidorFalso:
    """Faz o papel do portal: uma URL por ano devolve um zip em memória."""

    def __init__(self, zips: dict[int, bytes]):
        self.zips = zips
        self.aberturas = 0

    def __call__(self, url: str):
        ano = int(url.rsplit("/", 1)[1].removesuffix(".zip"))
        if ano not in self.zips:
            raise FileNotFoundError(url)
        self.aberturas += 1
        return io.BytesIO(self.zips[ano])


def test_localizar_membro_ignora_outras_estacoes():
    conteudo = _zip(
        {
            "2019/INMET_NE_PI_A345_ORIENTE_01-01-2019.CSV": b"x",
            "2019/INMET_NE_PI_A312_TERESINA_01-01-2019_A_31-12-2019.CSV": b"y",
            "2019/A312_NAO_E_CSV.txt": b"z",
        }
    )
    with zipfile.ZipFile(io.BytesIO(conteudo)) as z:
        assert localizar_membro(z).filename.endswith("A312_TERESINA_01-01-2019_A_31-12-2019.CSV")
        assert localizar_membro(z, "A999") is None


def test_baixar_ano_e_idempotente(tmp_path):
    servidor = ServidorFalso({2023: _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"versao 1"})})
    assert baixar_ano(2023, tmp_path, servidor).situacao == "baixado"
    assert (tmp_path / "2023.csv").read_bytes() == b"versao 1"
    assert baixar_ano(2023, tmp_path, servidor).situacao == "inalterado"

    servidor.zips[2023] = _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"versao 2, com mais horas"})
    assert baixar_ano(2023, tmp_path, servidor).situacao == "atualizado"
    assert (tmp_path / "2023.csv").read_bytes() == b"versao 2, com mais horas"
    assert not list(tmp_path.glob("*.tmp"))


def test_baixar_ano_ausente(tmp_path):
    servidor = ServidorFalso({2003: _zip({"INMET_NE_CE_A305_FORTALEZA.CSV": b"x"})})
    assert baixar_ano(2003, tmp_path, servidor).situacao == "ausente"
    assert baixar_ano(2099, tmp_path, servidor).situacao == "ausente"


def test_baixar_todos_grava_manifesto(tmp_path):
    servidor = ServidorFalso(
        {
            2022: _zip({"2022/INMET_NE_PI_A312_TERESINA_2022.CSV": b"a"}),
            2023: _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"b"}),
        }
    )
    baixar_todos(tmp_path, [2022, 2023, 2024], servidor)
    manifesto = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
    assert set(manifesto) == {"2022", "2023"}
    assert manifesto["2022"]["membro"] == "2022/INMET_NE_PI_A312_TERESINA_2022.CSV"
    primeiro_download = manifesto["2023"]["baixado_em"]
    baixar_todos(tmp_path, [2023], servidor)
    manifesto = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
    assert manifesto["2023"]["situacao"] == "inalterado"
    assert manifesto["2023"]["baixado_em"] == primeiro_download
    assert "2022" in manifesto  # anos não pedidos continuam no manifesto


def test_falha_em_um_ano_nao_derruba_os_outros(tmp_path):
    class ServidorInstavel(ServidorFalso):
        def __call__(self, url):
            if url.endswith("2022.zip"):
                raise ConnectionError("portal fora do ar")
            return super().__call__(url)

    servidor = ServidorInstavel({2023: _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"b"})})
    resultados = baixar_todos(tmp_path, [2022, 2023], servidor)
    assert [r.situacao for r in resultados] == ["erro", "baixado"]
    assert "portal fora do ar" in resultados[0].erro
    manifesto = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
    assert set(manifesto) == {"2023"}


def test_manifesto_corrompido_e_recriado(tmp_path):
    (tmp_path / "manifesto.json").write_text("{quebrado", encoding="utf-8")
    servidor = ServidorFalso({2023: _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"b"})})
    baixar_todos(tmp_path, [2023], servidor)
    assert "2023" in json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))


def test_arquivo_local_sem_manifesto_ganha_data(tmp_path):
    servidor = ServidorFalso({2023: _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"b"})})
    baixar_ano(2023, tmp_path, servidor)  # sem passar por baixar_todos: não há manifesto
    baixar_todos(tmp_path, [2023], servidor)
    manifesto = json.loads((tmp_path / "manifesto.json").read_text(encoding="utf-8"))
    assert manifesto["2023"]["situacao"] == "inalterado"
    assert manifesto["2023"]["baixado_em"]


def test_lista_vazia_de_anos_nao_baixa_nada(tmp_path):
    servidor = ServidorFalso({2023: _zip({"INMET_NE_PI_A312_TERESINA_2023.CSV": b"b"})})
    assert baixar_todos(tmp_path, [], servidor) == []
    assert servidor.aberturas == 0
