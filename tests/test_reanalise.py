import itertools
import json
import math
import statistics
from datetime import date, timedelta

import duckdb
import pyarrow as pa
import pytest
import requests
from sinteticos import curva, serie_por_dia

from clima_teresina import metricas, reanalise
from clima_teresina.metricas import tabela
from clima_teresina.processar import gravar_particoes
from clima_teresina.qualidade import conectar
from clima_teresina.reanalise import Bloco, ErroReanalise

FIXTURE = "openmeteo_2024-10-01_a_03.json"


def _resposta_real(fixtures) -> dict:
    return json.loads((fixtures / FIXTURE).read_text(encoding="utf-8"))


def _intervalo(inicio: date, fim: date) -> list[date]:
    return [inicio + timedelta(days=i) for i in range((fim - inicio).days + 1)]


# ---------------------------------------------------------------- blocos


def test_blocos_de_dez_anos_civis():
    resultado = reanalise.blocos(date(1940, 1, 1), date(1969, 12, 31))
    assert resultado == [
        Bloco(date(1940, 1, 1), date(1949, 12, 31)),
        Bloco(date(1950, 1, 1), date(1959, 12, 31)),
        Bloco(date(1960, 1, 1), date(1969, 12, 31)),
    ]


def test_blocos_comecando_no_meio_do_ano_e_terminando_antes_do_fim_do_bloco():
    resultado = reanalise.blocos(date(1945, 6, 15), date(1962, 3, 1))
    assert resultado == [
        Bloco(date(1945, 6, 15), date(1954, 12, 31)),
        Bloco(date(1955, 1, 1), date(1962, 3, 1)),
    ]


def test_blocos_sem_buracos_nem_sobreposicao():
    inicio, fim = date(1940, 1, 1), date(2026, 12, 9)
    resultado = reanalise.blocos(inicio, fim)
    assert resultado[0].inicio == inicio and resultado[-1].fim == fim
    for anterior, seguinte in itertools.pairwise(resultado):
        assert seguinte.inicio == anterior.fim + timedelta(days=1)
        assert seguinte.inicio.month == 1 and seguinte.inicio.day == 1
    assert all(b.fim.year - b.inicio.year < reanalise.ANOS_POR_BLOCO for b in resultado)


def test_blocos_de_um_so_dia():
    dia = date(2024, 2, 29)
    assert reanalise.blocos(dia, dia) == [Bloco(dia, dia)]


def test_blocos_de_um_ano_atravessando_a_virada():
    assert reanalise.blocos(date(2023, 12, 31), date(2024, 1, 1), anos=1) == [
        Bloco(date(2023, 12, 31), date(2023, 12, 31)),
        Bloco(date(2024, 1, 1), date(2024, 1, 1)),
    ]


def test_blocos_rejeita_fim_antes_do_inicio():
    with pytest.raises(ValueError):
        reanalise.blocos(date(2024, 1, 2), date(2024, 1, 1))


# ---------------------------------------------------------------- ler_resposta


def test_ler_resposta_real_com_dois_modelos(fixtures):
    tabela_lida = reanalise.ler_resposta(_resposta_real(fixtures))
    assert tabela_lida.schema == reanalise.ESQUEMA
    assert tabela_lida.num_rows == 6
    linhas = tabela_lida.to_pylist()
    assert [(r["modelo"], r["dia"]) for r in linhas] == [
        ("era5", date(2024, 10, 1)),
        ("era5", date(2024, 10, 2)),
        ("era5", date(2024, 10, 3)),
        ("era5_land", date(2024, 10, 1)),
        ("era5_land", date(2024, 10, 2)),
        ("era5_land", date(2024, 10, 3)),
    ]
    assert linhas[0] == {
        "dia": date(2024, 10, 1),
        "modelo": "era5",
        "temp_max": 37.5,
        "temp_min": 24.4,
        "temp_media": 30.4,
        "umidade_min": 29.0,
        "chuva_mm": 0.0,
    }
    assert linhas[5]["temp_max"] == 38.3 and linhas[5]["temp_min"] == 24.7
    # umidade chega como inteiro na API e vira float
    assert all(isinstance(r["umidade_min"], float) for r in linhas)
    # chuva do era5_land é nula nesses dias, mas o resto não: as linhas ficam
    assert [r["chuva_mm"] for r in linhas[3:]] == [None, None, None]
    assert linhas[3]["umidade_min"] == 24.0


def _um_modelo(dados: dict, modelo: str = "era5") -> dict:
    diario = {"time": dados["daily"]["time"]}
    for api in reanalise.VARIAVEIS:
        diario[api] = dados["daily"][f"{api}_{modelo}"]
    return {"daily": diario}


def test_ler_resposta_de_um_modelo_so_sem_sufixo(fixtures):
    dados = _um_modelo(_resposta_real(fixtures), "era5_land")
    tabela_lida = reanalise.ler_resposta(dados, ("era5_land",))
    assert tabela_lida.num_rows == 3
    assert tabela_lida.column("modelo").to_pylist() == ["era5_land"] * 3
    assert tabela_lida.column("temp_max").to_pylist() == [38.1, 37.3, 38.3]
    assert tabela_lida.column("umidade_min").to_pylist() == [24.0, 25.0, 24.0]


def test_ler_resposta_com_um_modelo_nao_aceita_nomes_com_sufixo(fixtures):
    # um modelo só: a chave procurada é sem sufixo, então a resposta de dois modelos não serve
    with pytest.raises(ErroReanalise, match="temperature_2m_max ausente"):
        reanalise.ler_resposta(_resposta_real(fixtures), ("era5",))


def test_ler_resposta_descarta_so_dias_totalmente_nulos(fixtures):
    dados = _um_modelo(_resposta_real(fixtures))
    diario = dados["daily"]
    for api in reanalise.VARIAVEIS:
        diario[api][2] = None  # o último dia ainda não saiu (atraso do ERA5)
    diario["temperature_2m_min"][1] = None  # o segundo tem só uma variável nula
    tabela_lida = reanalise.ler_resposta(dados, ("era5",))
    assert tabela_lida.column("dia").to_pylist() == [date(2024, 10, 1), date(2024, 10, 2)]
    assert tabela_lida.column("temp_min").to_pylist() == [24.4, None]
    assert tabela_lida.column("temp_max").to_pylist() == [37.5, 37.3]


def test_ler_resposta_so_com_nulos_da_tabela_vazia_no_esquema(fixtures):
    dados = _um_modelo(_resposta_real(fixtures))
    for api in reanalise.VARIAVEIS:
        dados["daily"][api] = [None, None, None]
    tabela_lida = reanalise.ler_resposta(dados, ("era5",))
    assert tabela_lida.num_rows == 0
    assert tabela_lida.schema == reanalise.ESQUEMA


def test_ler_resposta_variavel_ausente(fixtures):
    dados = _resposta_real(fixtures)
    del dados["daily"]["relative_humidity_2m_min_era5_land"]
    with pytest.raises(ErroReanalise, match="relative_humidity_2m_min_era5_land ausente"):
        reanalise.ler_resposta(dados)


def test_ler_resposta_variavel_com_tamanho_diferente(fixtures):
    dados = _resposta_real(fixtures)
    dados["daily"]["precipitation_sum_era5"].pop()
    with pytest.raises(ErroReanalise, match="precipitation_sum_era5 com tamanho diferente"):
        reanalise.ler_resposta(dados)


def test_ler_resposta_de_erro_da_api_traz_o_motivo():
    erro = {"error": True, "reason": "Parameter 'start_date' is out of allowed range"}
    with pytest.raises(ErroReanalise, match="sem dados diários: Parameter 'start_date'"):
        reanalise.ler_resposta(erro)


def test_ler_resposta_sem_daily_e_sem_motivo():
    with pytest.raises(ErroReanalise) as excinfo:
        reanalise.ler_resposta({"latitude": -5.0})
    assert str(excinfo.value) == "resposta sem dados diários"


# ---------------------------------------------------------------- baixar_bloco e baixar


class Resposta:
    def __init__(self, status: int = 200, corpo=None):
        self.status_code, self.corpo = status, corpo

    def json(self):
        if isinstance(self.corpo, Exception):
            raise self.corpo
        return self.corpo


class SessaoFalsa:
    """Devolve as respostas na ordem; uma exceção na lista é levantada no `get`.

    Com `responder`, a resposta é calculada a partir dos parâmetros de cada chamada.
    """

    def __init__(self, *respostas, responder=None):
        self.respostas = list(respostas)
        self.responder = responder
        self.chamadas = []
        self.headers = {}

    def get(self, url, params, timeout):
        self.chamadas.append((url, dict(params), timeout))
        if self.responder:
            return self.responder(params)
        resposta = self.respostas.pop(0)
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


@pytest.fixture
def esperas(monkeypatch):
    registradas = []
    monkeypatch.setattr(reanalise.time, "sleep", registradas.append)
    return registradas


BLOCO = Bloco(date(2024, 10, 1), date(2024, 10, 3))


def test_baixar_bloco_envia_os_parametros(fixtures, esperas):
    sessao = SessaoFalsa(Resposta(200, _resposta_real(fixtures)))
    tabela_lida = reanalise.baixar_bloco(sessao, BLOCO)
    assert tabela_lida.num_rows == 6
    url, params, timeout = sessao.chamadas[0]
    assert url == reanalise.URL_ARQUIVO
    assert timeout == reanalise.TEMPO_LIMITE_S
    assert params == {
        "latitude": "-5.0347",
        "longitude": "-42.8014",
        "start_date": "2024-10-01",
        "end_date": "2024-10-03",
        "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean,"
        "relative_humidity_2m_min,precipitation_sum",
        "timezone": "America/Fortaleza",
        "models": "era5,era5_land",
    }
    assert esperas == []


def test_baixar_bloco_com_um_modelo(fixtures, esperas):
    sessao = SessaoFalsa(Resposta(200, _um_modelo(_resposta_real(fixtures))))
    tabela_lida = reanalise.baixar_bloco(sessao, BLOCO, ("era5",))
    assert sessao.chamadas[0][1]["models"] == "era5"
    assert tabela_lida.column("modelo").to_pylist() == ["era5"] * 3


@pytest.mark.parametrize("status", [429, 500, 502, 503])
def test_baixar_bloco_tenta_de_novo_em_429_e_5xx(fixtures, esperas, status):
    sessao = SessaoFalsa(Resposta(status, {"error": True}), Resposta(200, _resposta_real(fixtures)))
    tabela_lida = reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)
    assert tabela_lida.num_rows == 6
    assert len(sessao.chamadas) == 2
    assert esperas == [0]


def test_baixar_bloco_espera_dobrando(fixtures, esperas):
    sessao = SessaoFalsa(Resposta(429), Resposta(503), Resposta(500), Resposta(200, _resposta_real(fixtures)))
    reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=1.5)
    assert esperas == [1.5, 3.0, 6.0]
    assert len(sessao.chamadas) == reanalise.TENTATIVAS


def test_baixar_bloco_esgota_as_tentativas(esperas):
    sessao = SessaoFalsa(*[Resposta(503) for _ in range(reanalise.TENTATIVAS)])
    with pytest.raises(ErroReanalise) as excinfo:
        reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)
    mensagem = str(excinfo.value)
    assert "HTTP 503" in mensagem and f"{reanalise.TENTATIVAS} tentativas" in mensagem
    assert "2024-10-01 a 2024-10-03" in mensagem
    assert len(sessao.chamadas) == reanalise.TENTATIVAS
    assert len(esperas) == reanalise.TENTATIVAS - 1


def test_baixar_bloco_erro_400_nao_tenta_de_novo(esperas):
    motivo = "Parameter 'start_date' is out of allowed range from 1940-01-01 to 2026-12-09"
    sessao = SessaoFalsa(Resposta(400, {"error": True, "reason": motivo}))
    with pytest.raises(ErroReanalise) as excinfo:
        reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)
    assert str(excinfo.value) == f"HTTP 400: {motivo}"
    assert len(sessao.chamadas) == 1
    assert esperas == []


def test_baixar_bloco_erro_4xx_sem_motivo(esperas):
    sessao = SessaoFalsa(Resposta(404, {}))
    with pytest.raises(ErroReanalise, match="HTTP 404: erro desconhecido"):
        reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)


def test_baixar_bloco_corpo_que_nao_e_json(esperas):
    sessao = SessaoFalsa(Resposta(200, ValueError("Expecting value")))
    with pytest.raises(ErroReanalise, match=r"não é JSON \(HTTP 200\)"):
        reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)
    assert len(sessao.chamadas) == 1


def test_baixar_bloco_200_com_erro_no_json(esperas):
    sessao = SessaoFalsa(Resposta(200, {"error": True, "reason": "Cannot initialize"}))
    with pytest.raises(ErroReanalise, match="Cannot initialize"):
        reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)


def test_baixar_bloco_tenta_de_novo_em_falha_de_rede(fixtures, esperas):
    sessao = SessaoFalsa(
        requests.ConnectionError("conexão recusada"),
        requests.Timeout("lento"),
        Resposta(200, _resposta_real(fixtures)),
    )
    assert reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0).num_rows == 6
    assert len(sessao.chamadas) == 3


def test_baixar_bloco_falha_de_rede_persistente(esperas):
    sessao = SessaoFalsa(*[requests.Timeout("lento") for _ in range(reanalise.TENTATIVAS)])
    with pytest.raises(ErroReanalise, match=r"falha de rede \(Timeout\) após 4 tentativas"):
        reanalise.baixar_bloco(sessao, BLOCO, espera_inicial=0)


def _resposta_gerada(params) -> Resposta:
    """Resposta de dois modelos para o intervalo pedido, com valores que codificam o dia."""
    inicio = date.fromisoformat(params["start_date"])
    fim = date.fromisoformat(params["end_date"])
    dias = _intervalo(inicio, fim)
    diario = {"time": [d.isoformat() for d in dias]}
    for n, modelo in enumerate(params["models"].split(",")):
        for api in reanalise.VARIAVEIS:
            diario[f"{api}_{modelo}"] = [d.toordinal() % 1000 + n / 10 for d in dias]
    return Resposta(200, {"daily": diario})


def test_baixar_concatena_os_blocos_em_ordem(esperas):
    sessao = SessaoFalsa(responder=_resposta_gerada)
    # blocos de 10 anos civis a partir do início: o segundo começa em 2019-01-01
    inicio, fim = date(2009, 12, 30), date(2019, 1, 2)
    tabela_lida = reanalise.baixar(inicio, fim, sessao=sessao, pausa=0, espera_inicial=0)
    pedidos = [(p["start_date"], p["end_date"]) for _, p, _ in sessao.chamadas]
    assert pedidos == [("2009-12-30", "2018-12-31"), ("2019-01-01", "2019-01-02")]
    assert esperas == [0]  # uma pausa entre os dois blocos
    assert "User-Agent" in sessao.headers
    dias = _intervalo(inicio, fim)
    assert tabela_lida.schema == reanalise.ESQUEMA
    n = len(dias)
    assert tabela_lida.column("modelo").to_pylist() == ["era5"] * n + ["era5_land"] * n
    assert tabela_lida.column("dia").to_pylist() == dias + dias
    assert tabela_lida.column("temp_max").to_pylist()[:n] == [d.toordinal() % 1000 for d in dias]


def test_baixar_nao_troca_o_user_agent_da_sessao(esperas):
    sessao = SessaoFalsa(responder=_resposta_gerada)
    sessao.headers["User-Agent"] = "meu agente"
    reanalise.baixar(date(2024, 1, 1), date(2024, 1, 1), sessao=sessao, pausa=0)
    assert sessao.headers["User-Agent"] == "meu agente"


def test_baixar_para_no_primeiro_bloco_que_falha(esperas):
    sessao = SessaoFalsa(Resposta(400, {"error": True, "reason": "ruim"}))
    with pytest.raises(ErroReanalise, match="ruim"):
        reanalise.baixar(date(2000, 1, 1), date(2025, 1, 1), sessao=sessao, pausa=0, espera_inicial=0)
    assert len(sessao.chamadas) == 1


def test_salvar_grava_e_le_de_volta(tmp_path, fixtures):
    tabela_lida = reanalise.ler_resposta(_resposta_real(fixtures))
    caminho = tmp_path / "sub" / "era5.parquet"
    reanalise.salvar(tabela_lida, caminho)
    assert caminho.exists()
    assert not caminho.with_suffix(".parquet.tmp").exists()
    import pyarrow.parquet as pq

    assert pq.read_table(caminho).equals(tabela_lida)


# ---------------------------------------------------------------- views com dados sintéticos
#
# A312 sintética em 2017 e 2019 com máxima e mínima variando de um dia para o outro, sem 10 a 31
# de março de 2017 e sem 5 a 31 de julho de 2019 (meses inválidos, mas com alguns dias válidos
# para que o viés daquele mês exista). ERA5 sintético de 2016-07-01 a 2020-01-10 com diferença
# conhecida da A312 em cada período; nos dias sem A312 ele ganha um desvio extra, para que o mês
# preenchido não coincida por acaso com a "verdade" da estação.

ANOS_INMET = (2017, 2019)
# Os dados sintéticos têm um ano de cada lado da quebra; nos testes ela fica em 2019.
QUEBRA_SINTETICA = date(2019, 1, 1)
LACUNAS = set(_intervalo(date(2017, 3, 10), date(2017, 3, 31))) | set(
    _intervalo(date(2019, 7, 5), date(2019, 7, 31))
)
INICIO_ERA5, FIM_ERA5 = date(2016, 7, 1), date(2020, 1, 10)
UMIDADE_INMET = 60.0
# (máxima, mínima, média) a somar à A312 e a umidade mínima do ERA5, por modelo e período
DESVIOS = {
    ("era5", True): (-0.5, 1.0, -0.3, 55.0),
    ("era5", False): (1.0, -1.0, 0.2, 58.0),
    ("era5_land", True): (-3.0, 2.0, -1.0, 50.0),
    ("era5_land", False): (-2.0, 1.5, -0.5, 52.0),
}
EXTRA_LACUNA = (-2.0, 0.7, 0.4)
# Nulos no ERA5: dezembro de 2019 do era5 fica incompleto; 2018 do era5_land também.
NULOS = {("era5", date(2019, 12, 25), "temp_max"), ("era5_land", date(2018, 5, 10), "temp_min")}


def inmet(dia: date) -> tuple[float, float, float]:
    """Máxima, mínima e média diárias que a view `diario` calcula para a série sintética."""
    maxima = 35.0 + 0.5 * (dia.toordinal() % 3)
    # período 7: 2017 e 2019 (730 dias de distância) não ficam com médias mensais iguais
    minima = 23.0 + 0.4 * (dia.toordinal() % 7)
    media = sum(curva(h, minima, maxima) for h in range(24)) / 24
    return maxima, minima, media


def era5(dia: date, modelo: str) -> dict:
    maxima, minima, media = inmet(dia)
    dmax, dmin, dmed, umidade = DESVIOS[(modelo, dia < QUEBRA_SINTETICA)]
    if dia in LACUNAS:
        dmax, dmin, dmed = (a + b for a, b in zip((dmax, dmin, dmed), EXTRA_LACUNA, strict=True))
    linha = {
        "temp_max": maxima + dmax,
        "temp_min": minima + dmin,
        "temp_media": media + dmed,
        "umidade_min": umidade,
        "chuva_mm": 1.0 if modelo == "era5" else 2.0,
    }
    for modelo_nulo, dia_nulo, coluna in NULOS:
        if (modelo_nulo, dia_nulo) == (modelo, dia):
            linha[coluna] = None
    return linha


def dias_inmet() -> list[date]:
    dias = [d for ano in ANOS_INMET for d in _intervalo(date(ano, 1, 1), date(ano, 12, 31))]
    return [d for d in dias if d not in LACUNAS]


def tabela_era5() -> pa.Table:
    colunas = {nome: [] for nome in reanalise.ESQUEMA.names}
    for modelo in reanalise.MODELOS:
        for dia in _intervalo(INICIO_ERA5, FIM_ERA5):
            colunas["dia"].append(dia)
            colunas["modelo"].append(modelo)
            for coluna, valor in era5(dia, modelo).items():
                colunas[coluna].append(valor)
    return pa.Table.from_pydict(colunas, schema=reanalise.ESQUEMA)


@pytest.fixture(scope="module", autouse=True)
def quebra_em_2019():
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(reanalise, "QUEBRA_VIES", QUEBRA_SINTETICA)
        yield


@pytest.fixture(scope="module")
def con(tmp_path_factory, quebra_em_2019):
    pasta = tmp_path_factory.mktemp("reanalise")
    dias = {d: inmet(d)[:2] for d in dias_inmet()}
    gravar_particoes(serie_por_dia(dias, umidade=UMIDADE_INMET), pasta / "horario")
    conexao = conectar(pasta / "horario")
    metricas.criar_views(conexao)
    caminho = pasta / "era5.parquet"
    reanalise.salvar(tabela_era5(), caminho)
    reanalise.criar_views(conexao, caminho)
    return conexao


def _media(valores):
    return sum(valores) / len(valores)


def _dias_do_mes(ano: int, mes: int) -> list[date]:
    inicio = date(ano, mes, 1)
    fim = date(ano + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)
    return _intervalo(inicio, fim)


def test_sintetico_bate_com_a_view_diario(con):
    # garante que as contas esperadas abaixo partem dos mesmos valores diários das views
    linhas = tabela(con, "select dia, temp_max, temp_min, temp_media from diario_valido order by dia")
    assert [r["dia"] for r in linhas] == dias_inmet()
    for r in linhas[:40]:
        assert (r["temp_max"], r["temp_min"], r["temp_media"]) == pytest.approx(inmet(r["dia"]))


def test_era5_diario_le_o_parquet(con):
    linhas = tabela(
        con,
        "select modelo, count(*) as n, min(dia) as i, max(dia) as f from era5_diario group by 1 order by 1",
    )
    total = len(_intervalo(INICIO_ERA5, FIM_ERA5))
    assert linhas == [
        {"modelo": "era5", "n": total, "i": INICIO_ERA5, "f": FIM_ERA5},
        {"modelo": "era5_land", "n": total, "i": INICIO_ERA5, "f": FIM_ERA5},
    ]


def test_era5_mensal_marca_meses_completos(con):
    linhas = {(r["modelo"], r["ano"], r["mes"]): r for r in tabela(con, "select * from era5_mensal")}
    assert linhas[("era5", 2018, 2)]["mes_completo"] and linhas[("era5", 2018, 2)]["dias"] == 28
    assert not linhas[("era5", 2020, 1)]["mes_completo"]  # só 10 dias
    assert not linhas[("era5", 2019, 12)]["mes_completo"]  # máxima nula num dia
    assert linhas[("era5_land", 2019, 12)]["mes_completo"]
    assert not linhas[("era5_land", 2018, 5)]["mes_completo"]  # mínima nula num dia
    assert linhas[("era5", 2017, 6)]["chuva_mm"] == pytest.approx(30.0)
    esperado = _media([era5(d, "era5")["temp_max"] for d in _dias_do_mes(2017, 3)])
    assert linhas[("era5", 2017, 3)]["temp_max_media"] == pytest.approx(esperado)


def test_era5_anual_exige_doze_meses_completos(con):
    anos = tabela(con, "select modelo, ano from era5_anual order by modelo, ano")
    # 2016 começa em julho, 2019 tem dezembro incompleto no era5, 2018 tem maio incompleto no
    # era5_land e 2020 só tem 10 dias
    assert anos == [
        {"modelo": "era5", "ano": 2017},
        {"modelo": "era5", "ano": 2018},
        {"modelo": "era5_land", "ano": 2017},
        {"modelo": "era5_land", "ano": 2019},
    ]
    ano = tabela(con, "select * from era5_anual where modelo = 'era5' and ano = 2018")[0]
    meses = [_media([era5(d, "era5")["temp_min"] for d in _dias_do_mes(2018, m)]) for m in range(1, 13)]
    assert ano["temp_min_media"] == pytest.approx(_media(meses))
    assert ano["chuva_mm"] == pytest.approx(365.0)


def test_vies_mensal_por_periodo(con):
    linhas = tabela(con, "select * from vies_mensal order by modelo, periodo, mes")
    assert len(linhas) == 2 * 2 * 12  # modelos x períodos x meses
    for r in linhas:
        antes = r["periodo"] == "antes de 2019"
        dmax, dmin, dmed, umidade = DESVIOS[(r["modelo"], antes)]
        assert r["vies_temp_max"] == pytest.approx(-dmax), r
        assert r["vies_temp_min"] == pytest.approx(-dmin), r
        assert r["vies_temp_media"] == pytest.approx(-dmed), r
        assert r["vies_umidade_min"] == pytest.approx(UMIDADE_INMET - umidade), r
        ano = 2017 if antes else 2019
        validos = [d for d in _dias_do_mes(ano, r["mes"]) if d not in LACUNAS]
        assert r["dias"] == len(validos), r
    marco = next(r for r in linhas if (r["modelo"], r["periodo"], r["mes"]) == ("era5", "antes de 2019", 3))
    assert marco["dias"] == 9


def test_vies_anual_e_por_periodo(con):
    anual = tabela(con, "select * from vies_anual where modelo = 'era5' order by ano")
    assert [r["ano"] for r in anual] == [2017, 2019]
    assert anual[0]["vies_temp_max"] == pytest.approx(0.5)
    assert anual[1]["vies_temp_min"] == pytest.approx(1.0)
    periodos = reanalise.vies_por_periodo(con)
    assert [p["periodo"] for p in periodos] == ["antes de 2019", "desde 2019"]
    assert periodos[0]["vies_temp_max"] == pytest.approx(0.5)
    assert periodos[0]["vies_temp_min"] == pytest.approx(-1.0)
    assert periodos[0]["vies_umidade_min"] == pytest.approx(5.0)
    assert periodos[1]["vies_temp_max"] == pytest.approx(-1.0)
    assert periodos[1]["vies_temp_min"] == pytest.approx(1.0)
    assert periodos[1]["vies_umidade_min"] == pytest.approx(2.0)
    land = reanalise.vies_por_periodo(con, "era5_land")
    assert land[0]["vies_temp_max"] == pytest.approx(3.0)


def _validacao_esperada(modelo: str, variavel: str) -> dict:
    indice = {"temp_max": 0, "temp_min": 1, "temp_media": 2}
    pares = []
    for dia in dias_inmet():
        estacao = UMIDADE_INMET if variavel == "umidade_min" else inmet(dia)[indice[variavel]]
        outro = era5(dia, modelo)[variavel]
        if outro is not None:
            pares.append((dia, estacao, outro))
    difs = [a - b for _, a, b in pares]
    esperado = {
        "dias": len(pares),
        "vies": _media(difs),
        "reqm": math.sqrt(_media([d * d for d in difs])),
    }
    # anomalias mensais só com os meses válidos da A312
    por_mes: dict[tuple[int, int], list] = {}
    for dia, a, b in pares:
        por_mes.setdefault((dia.year, dia.month), []).append((a, b))
    invalidos = {(2017, 3), (2019, 7)}
    mensal = {k: (_media([a for a, _ in v]), _media([b for _, b in v])) for k, v in por_mes.items()}
    mensal = {k: v for k, v in mensal.items() if k not in invalidos}
    clima = {
        mes: (
            _media([v[0] for k, v in mensal.items() if k[1] == mes]),
            _media([v[1] for k, v in mensal.items() if k[1] == mes]),
        )
        for mes in {k[1] for k in mensal}
    }
    anomalias = [(v[0] - clima[k[1]][0], v[1] - clima[k[1]][1]) for k, v in mensal.items()]
    esperado["meses"] = len(mensal)
    esperado["anomalias"] = anomalias
    esperado["pares"] = pares
    return esperado


@pytest.mark.parametrize("modelo", reanalise.MODELOS)
@pytest.mark.parametrize("variavel", ["temp_max", "temp_min", "temp_media"])
def test_validacao_temperaturas(con, modelo, variavel):
    linha = next(v for v in reanalise.validacao(con) if v["modelo"] == modelo and v["variavel"] == variavel)
    esperado = _validacao_esperada(modelo, variavel)
    assert linha["descricao"] == reanalise.VARIAVEIS_VALIDACAO[variavel]
    assert linha["dias"] == esperado["dias"]
    assert linha["vies"] == pytest.approx(esperado["vies"])
    assert linha["reqm"] == pytest.approx(esperado["reqm"])
    assert linha["meses"] == esperado["meses"] == 22
    estacao = [a for _, a, _ in esperado["pares"]]
    outro = [b for _, _, b in esperado["pares"]]
    assert linha["correlacao_diaria"] == pytest.approx(statistics.correlation(estacao, outro))
    anomalias = esperado["anomalias"]
    assert linha["correlacao_anomalia_mensal"] == pytest.approx(
        statistics.correlation([a for a, _ in anomalias], [b for _, b in anomalias])
    )


def test_validacao_ordem_e_umidade_constante(con):
    resultado = reanalise.validacao(con)
    assert [(v["variavel"], v["modelo"]) for v in resultado] == [
        (variavel, modelo) for variavel in reanalise.VARIAVEIS_VALIDACAO for modelo in reanalise.MODELOS
    ]
    umidade = next(v for v in resultado if v["variavel"] == "umidade_min" and v["modelo"] == "era5")
    esperado = _validacao_esperada("era5", "umidade_min")
    assert umidade["vies"] == pytest.approx(esperado["vies"])
    assert umidade["reqm"] == pytest.approx(esperado["reqm"])
    # a A312 sintética tem umidade constante: não há correlação definida
    for chave in ("correlacao_diaria", "correlacao_anomalia_mensal"):
        valor = umidade[chave]
        assert valor is None or math.isnan(valor)


def test_mensal_preenchido_marca_a_origem(con):
    linhas = tabela(con, "select * from mensal_preenchido order by ano, mes")
    # de janeiro de 2017 a novembro de 2019 (dezembro de 2019 do era5 está incompleto)
    assert [(r["ano"], r["mes"]) for r in linhas] == [
        (a, m) for a in (2017, 2018, 2019) for m in range(1, 13) if (a, m) != (2019, 12)
    ]
    era5_meses = {(r["ano"], r["mes"]) for r in linhas if r["origem"] == "era5"}
    assert era5_meses == {(2017, 3), (2019, 7)} | {(2018, m) for m in range(1, 13)}


def _preenchido(con, ano, mes):
    return tabela(con, f"select * from mensal_preenchido where ano = {ano} and mes = {mes}")[0]


def test_mensal_preenchido_mes_valido_fica_com_a_a312(con):
    linha = _preenchido(con, 2017, 6)
    assert linha["origem"] == "inmet"
    dias = _dias_do_mes(2017, 6)
    assert linha["temp_max_media"] == pytest.approx(_media([inmet(d)[0] for d in dias]))
    assert linha["temp_min_media"] == pytest.approx(_media([inmet(d)[1] for d in dias]))
    assert linha["temp_media"] == pytest.approx(_media([inmet(d)[2] for d in dias]))


@pytest.mark.parametrize("ano, mes", [(2017, 3), (2018, 3), (2018, 8), (2019, 7)])
def test_mensal_preenchido_mes_invalido_vira_era5_mais_vies_do_periodo(con, ano, mes):
    linha = _preenchido(con, ano, mes)
    assert linha["origem"] == "era5"
    dias = _dias_do_mes(ano, mes)
    dmax, dmin, dmed, _ = DESVIOS[("era5", ano < 2019)]
    for i, (coluna_era5, coluna) in enumerate(
        [("temp_max", "temp_max_media"), ("temp_min", "temp_min_media"), ("temp_media", "temp_media")]
    ):
        media_era5 = _media([era5(d, "era5")[coluna_era5] for d in dias])
        vies = -(dmax, dmin, dmed)[i]
        assert linha[coluna] == pytest.approx(media_era5 + vies), coluna
    # com o viés do outro período o resultado seria outro
    outro_dmax = DESVIOS[("era5", ano >= 2019)][0]
    media_max = _media([era5(d, "era5")["temp_max"] for d in dias])
    assert linha["temp_max_media"] != pytest.approx(media_max - outro_dmax)


def test_mensal_preenchido_em_2018_recupera_a_a312_que_faltou(con):
    # sem desvio extra, ERA5 + viés de antes de 2019 devolve exatamente a fórmula da A312
    linha = _preenchido(con, 2018, 10)
    dias = _dias_do_mes(2018, 10)
    assert linha["temp_max_media"] == pytest.approx(_media([inmet(d)[0] for d in dias]))
    assert linha["temp_min_media"] == pytest.approx(_media([inmet(d)[1] for d in dias]))


def test_anual_preenchido_so_com_doze_meses(con):
    linhas = tabela(con, "select * from anual_preenchido order by ano")
    assert [(r["ano"], r["meses_inmet"]) for r in linhas] == [(2017, 11), (2018, 0)]
    meses = tabela(con, "select temp_max_media from mensal_preenchido where ano = 2017")
    assert linhas[0]["temp_max_media"] == pytest.approx(_media([m["temp_max_media"] for m in meses]))


def test_exportar(con):
    dados = reanalise.exportar(con, "2026-12-10")
    assert set(dados) == {
        "gerado_em",
        "fonte",
        "modelo_principal",
        "coordenadas",
        "ultimo_dia",
        "mudanca_coordenadas",
        "quebra_vies",
        "anos_suspeitos",
        "validacao",
        "vies_mensal",
        "vies_anual",
        "vies_por_periodo",
        "era5_anual",
        "anual_preenchido",
        "meses_preenchidos",
        "tendencias",
    }
    assert dados["gerado_em"] == "2026-12-10"
    assert dados["modelo_principal"] == "era5"
    assert dados["ultimo_dia"] == "2020-01-10"
    assert dados["mudanca_coordenadas"] == "2019-01-01"
    assert dados["quebra_vies"] == "2019-01-01"
    assert dados["anos_suspeitos"] == []  # um ano por período: sem mediana
    assert {r["periodo"] for r in dados["vies_anual"]} == {"antes de 2019", "desde 2019"}
    assert dados["coordenadas"] == {"latitude": reanalise.LATITUDE, "longitude": reanalise.LONGITUDE}
    assert len(dados["validacao"]) == len(reanalise.VARIAVEIS_VALIDACAO) * len(reanalise.MODELOS)
    assert len(dados["vies_mensal"]) == 24  # só o era5
    assert dados["vies_mensal"][0] == {
        "periodo": "antes de 2019",
        "mes": 1,
        "dias": 31,
        "vies_temp_max": 0.5,
        "vies_temp_min": -1.0,
        "vies_temp_media": 0.3,
        "vies_umidade_min": 5.0,
    }
    assert [r["ano"] for r in dados["era5_anual"]] == [2017, 2018]
    assert [r["ano"] for r in dados["anual_preenchido"]] == [2017, 2018]
    assert [(r["ano"], r["mes"]) for r in dados["meses_preenchidos"]] == [(2017, 3)] + [
        (2018, m) for m in range(1, 13)
    ] + [(2019, 7)]
    # todos os valores vão com duas casas
    for linha in dados["meses_preenchidos"]:
        assert linha["temp_max_media"] == round(linha["temp_max_media"], 2)
    variaveis = ("temp_max", "temp_min", "temp_media")
    nomes = {f"era5_{i}_{v}" for i in reanalise.INICIOS_TENDENCIA for v in variaveis}
    nomes |= {"preenchido_temp_max", "era5_anos_preenchido_temp_max", "era5_anos_preenchido_temp_min"}
    assert nomes <= set(dados["tendencias"])
    texto = json.dumps(dados, default=str)
    assert json.loads(texto)["ultimo_dia"] == "2020-01-10"


def test_periodos_seguem_a_quebra():
    assert reanalise.periodos() == ("antes de 2019", "desde 2019")


# ---------------------------------------------------------------- anos suspeitos (tabelas falsas)


def _con_vies_anual(linhas: list[tuple]) -> duckdb.DuckDBPyConnection:
    conexao = duckdb.connect()
    conexao.execute(
        "create table vies_anual (modelo varchar, ano int, periodo varchar, dias int, "
        "vies_temp_max double, vies_temp_min double, vies_umidade_min double)"
    )
    conexao.executemany("insert into vies_anual values (?, ?, ?, ?, ?, ?, ?)", linhas)
    reanalise.criar_view_anos_suspeitos(conexao)
    return conexao


def test_anos_suspeitos_pela_maxima_ou_pela_minima():
    antes, depois = "antes de 2020", "desde 2020"
    con_falsa = _con_vies_anual(
        [
            ("era5", 2008, antes, 330, -1.3, -0.3, None),  # máxima foge da mediana (0,2)
            ("era5", 2012, antes, 330, 0.1, -1.2, None),
            ("era5", 2015, antes, 330, 0.2, -1.3, None),
            ("era5", 2016, antes, 330, 0.3, -1.2, None),
            ("era5", 2018, antes, 330, -0.7, 0.3, None),  # mínima foge da mediana (−1,2)
            ("era5", 2011, antes, 150, -3.0, 2.0, None),  # poucos dias: nem conta
            ("era5", 2021, depois, 320, 0.8, -1.1, None),
            ("era5", 2022, depois, 320, 0.7, -0.7, None),
            ("era5", 2023, depois, 365, 1.0, -0.3, None),
            ("era5_land", 2008, antes, 330, -5.0, 0.0, None),  # período com um ano só: sem mediana
        ]
    )
    linhas = tabela(con_falsa, "select modelo, ano from anos_suspeitos order by modelo, ano")
    assert linhas == [{"modelo": "era5", "ano": 2008}, {"modelo": "era5", "ano": 2018}]


def test_anos_suspeitos_limite_exclusivo():
    antes = "antes de 2020"
    # mediana 0,0; desvio de exatamente 1,0 não é suspeito, 1,01 é
    con_falsa = _con_vies_anual(
        [
            ("era5", 2010, antes, 300, 0.0, 0.0, None),
            ("era5", 2011, antes, 300, 0.0, 0.0, None),
            ("era5", 2012, antes, 300, 1.0, 0.0, None),
            ("era5", 2013, antes, 300, 0.0, -1.01, None),
        ]
    )
    assert [r["ano"] for r in tabela(con_falsa, "select ano from anos_suspeitos")] == [2013]


def test_vies_mensal_ignora_os_anos_suspeitos():
    con_falsa = duckdb.connect()
    con_falsa.execute(
        "create table comparacao_diaria (modelo varchar, ano int, mes int, periodo varchar, "
        "temp_max double, era5_temp_max double, temp_min double, era5_temp_min double, "
        "temp_media double, era5_temp_media double, umidade_min double, era5_umidade_min double)"
    )
    linhas = [
        ("era5", ano, 1, "antes de 2020", 35.0 + d, 34.0, 23.0, 24.0, 28.0, 28.5, 40.0, 45.0)
        for ano, d in ((2010, 0.0), (2011, 0.0), (2018, -3.0))
    ]
    con_falsa.executemany("insert into comparacao_diaria values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", linhas)
    con_falsa.execute("create table anos_suspeitos as select 'era5' as modelo, 2018 as ano")
    reanalise.criar_view_vies_mensal(con_falsa)
    linha = tabela(con_falsa, "select * from vies_mensal")[0]
    assert linha["dias"] == 2
    assert linha["vies_temp_max"] == pytest.approx(1.0)
    assert linha["vies_temp_min"] == pytest.approx(-1.0)
