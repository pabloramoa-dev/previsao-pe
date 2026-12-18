"""Plantão de alertas de PE: cobertura, tipos, só oficial, simulação bloqueada."""
import datetime as dt
import os
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def na_raiz(monkeypatch):
    monkeypatch.chdir(RAIZ)


def test_cobertura_185():
    from plantao_pe.coletar import locais
    assert len({x["ibge"] for x in locais()}) == 185


def test_tipos_hidrologicos_e_costeiros():
    from plantao_pe.coletar import tipo_hidro
    assert tipo_hidro("Risco de transbordamento") == "inundacao"
    assert tipo_hidro("Alagamento") == "alagamento"
    assert tipo_hidro("Deslizamento de barreiras") == "deslizamento"
    assert tipo_hidro("Ressaca") == "ressaca"
    assert tipo_hidro("Baixa umidade") == "umidade"


def test_roteiro_de_simulacao_e_marcado_e_nunca_publica():
    from plantao_pe.simulacao import consulta_simulada
    from plantao_pe.renderizar import roteiro
    from src.previsao.publish.janela import avaliar
    r = roteiro(consulta_simulada())
    assert r["simulacao"] is True
    falas = " ".join(f["fala"] for f in r["falas"])
    assert "recorte" not in falas.lower()
    assert "%" not in falas and "por cento" not in falas
    # Uma orientação telefônica na fala; os dois contatos ficam no painel.
    assert falas.count("um, nove, nove") == 1
    assert "um nove nove" not in falas
    assert "um nove três" not in falas
    assert "199" in str(r["falas"]) and "193" in str(r["falas"])
    agora = dt.datetime.now(dt.timezone.utc)
    assert not avaliar((agora - dt.timedelta(days=30)).isoformat(), agora, "autorizada", "1")[0]


def test_no_maximo_dez_municipios_narrados():
    from plantao_pe.simulacao import consulta_simulada
    from plantao_pe.renderizar import roteiro
    r = roteiro(consulta_simulada())
    citados = [c.strip() for f in r["falas"] if f.get("onde") for c in
               f["onde"].replace(" e ", ", ").split(",")]
    assert len(citados) <= 10
    assert citados[0] == "Recife"


def test_aviso_vencido_nao_gera():
    from plantao_pe.simulacao import consulta_simulada
    from plantao_pe.renderizar import roteiro
    rel = consulta_simulada()
    for a in rel["avisos_oficiais"]:
        a["fim"] = (dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=1)).isoformat()
    with pytest.raises(ValueError):
        roteiro(rel)


def test_extraordinaria_so_fonte_oficial_e_recente():
    from scripts.pe import extraordinarias as X
    agora = dt.datetime(2026, 12, 7, 12, tzinfo=dt.timezone.utc)
    itens = [
        dict(url='https://www.pe.gov.br/noticia/x', title='Defesa Civil registra alagamentos em Olinda e Paulista',
             content='Chuva provocou alagamento', published_date='2026-12-07T09:00:00Z'),
        dict(url='https://portal-qualquer.com.br/y', title='Alagamento em Recife', content='alagamento',
             published_date='2026-12-07T10:00:00Z'),
        dict(url='https://www.recife.pe.gov.br/z', title='Deslizamento em Recife', content='barreira',
             published_date='2026-12-04T10:00:00Z'),
    ]
    oc = X.avaliar(itens, agora)
    assert len(oc) == 1 and oc[0]['tipo'] == 'alagamento'
    assert set(oc[0]['cidades']) >= {'Olinda', 'Paulista'}
    r = X.roteiro(oc[0], simulacao=True)
    assert r['selo'].startswith('TESTE')
    assert '@previsaope' in r['legenda']
