"""Roteiro dos especiais (sem rede): datas, 50 mm, Noronha, CTA, nada inventado."""
import datetime as dt
from pathlib import Path

import pytest

from scripts.pe import especial as E
from scripts.pe import especial_comum as C

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def config_real(monkeypatch):
    monkeypatch.setenv('PREVISAO_CONFIG_DIR', str(RAIZ / 'config'))


def _dia(mx=31, mn=23, chuva=2.0, vento=20, uv=11):
    return dict(min=mn, max=mx, chuva=chuva, uv=uv, vento=vento, horario_confiavel=True,
                periodos=[0.2, chuva - 0.4, 0.1, 0.1])


def _dados(n, chuva_forte=None):
    cad, praias = C.cadastro()
    pts = []
    for nome, rd in C.CIDADES:
        dias = [_dia(chuva=(60.0 if nome == chuva_forte else 2.0)) for _ in range(n)]
        pts.append(dict(tipo='cidade', nome=nome, rd=rd, lat=cad[nome]['latitude'], lon=cad[nome]['longitude'], dias=dias))
    for p in praias:
        pts.append(dict(tipo='praia', nome=p['name'], rd='praia', lat=p['latitude'], lon=p['longitude'],
                        dias=[_dia() for _ in range(n)]))
    return dict(pontos=pts, dias=E.datas('fim_de_semana' if n == 2 else 'semana', dt.date(2026, 12, 11)),
                falhas=[], coletado='x')


def test_datas():
    assert E.datas('fim_de_semana', dt.date(2026, 12, 11)) == [dt.date(2026, 12, 12), dt.date(2026, 12, 13)]
    sem = E.datas('semana', dt.date(2026, 12, 13))
    assert sem[0] == dt.date(2026, 12, 14) and len(sem) == 7 and sem[0].weekday() == 0


@pytest.mark.parametrize('modo,n', [('fim_de_semana', 2), ('semana', 7)])
def test_roteiro_basico(modo, n):
    cenas, _ = E.roteiro(modo, _dados(n))
    falas = [c['fala'] for c in cenas]
    assert falas[-1] == ('Siga a Previsão Pernambuco. Digite o nome da sua cidade aqui embaixo '
                         'que eu te envio a previsão atualizada.')
    assert any('Noronha' in f for f in falas)
    assert any('maior acumulado' in f for f in falas)
    assert all('recorte' not in f.lower() for f in falas)
    assert {c['quem'] for c in cenas} == {'bia', 'bira'}


def test_50mm_abre_o_video():
    cenas, _ = E.roteiro('fim_de_semana', _dados(2, chuva_forte='Palmares'))
    assert cenas[0]['painel'] == 'alerta50' and 'Palmares' in cenas[0]['fala']


def test_dado_ausente_nao_vira_zero():
    d = _dados(2)
    for p in d['pontos']:
        if p['nome'] == 'Recife':
            p['dias'] = [None, None]
    cenas, _ = E.roteiro('fim_de_semana', d)
    assert not any('no Recife, de' in c['fala'] for c in cenas)


def test_legenda_tem_cta_hashtags_e_fonte():
    d = _dados(2)
    cenas, _ = E.roteiro('fim_de_semana', d)
    leg = E.legenda('fim_de_semana', d, cenas)
    for x in ('@previsaope', '#PrevisaoPE', '#Pernambuco', '#PrevisaoDoTempo', '#TempoPE', '#Recife', 'MET Norway'):
        assert x in leg
    assert len(leg) < 2200
