"""Rodízio: todas as regiões todo dia, ninguém excluído, destaques recorrentes."""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta
from pathlib import Path

import pytest

from src.previsao import estado, rodizio

RAIZ = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def config_real(monkeypatch):
    """Este arquivo valida o canal (config/), não o estado de referência."""
    monkeypatch.setenv('PREVISAO_CONFIG_DIR', str(RAIZ / 'config'))


@pytest.fixture
def arquivo(tmp_path, monkeypatch):
    caminho = tmp_path / 'rodizio.json'
    monkeypatch.setattr(rodizio, 'ARQUIVO', caminho)
    return caminho


def _simular(dias, arquivo, monkeypatch):
    inicio = date(2026, 12, 7)
    aparicoes = defaultdict(list)
    regioes_por_dia = defaultdict(set)
    for n in range(dias):
        hoje = inicio + timedelta(days=n)
        for turno, hora in (('manha', '6'), ('noite', '18')):
            monkeypatch.setenv('PREVISAO_HORA_ALVO', hora)
            esc = rodizio.escolher(estado.regioes(), hoje=hoje, turno=turno)
            rodizio.registrar(list(esc.values()), hoje, turno, 'teste', arquivo)
            regioes_por_dia[hoje] |= set(esc)
            for mid in esc.values():
                aparicoes[mid].append(hoje)
    return aparicoes, regioes_por_dia


def test_quadro_por_turno_tem_6_ou_7_linhas(monkeypatch):
    monkeypatch.setenv('PREVISAO_HORA_ALVO', '6')
    manha = [r[0] for r in estado.regioes()]
    monkeypatch.setenv('PREVISAO_HORA_ALVO', '18')
    noite = [r[0] for r in estado.regioes()]
    assert manha[0] == 'Recife' and 'Fernando de Noronha' in noite
    assert set(manha) | set(noite) == {r[0] for r in estado.regioes(todas=True)}
    assert 6 <= len(manha) <= 7 and 6 <= len(noite) <= 7


def test_todas_as_regioes_todo_dia(arquivo, monkeypatch):
    _, por_dia = _simular(10, arquivo, monkeypatch)
    todas = {r[0] for r in estado.regioes(todas=True)}
    assert len(todas) == 14  # 12 RDs (a 12ª em duas linhas: Recife + Metropolitana) + Noronha
    assert all(v == todas for v in por_dia.values())


def test_nenhum_municipio_fica_de_fora(arquivo, monkeypatch):
    aparicoes, _ = _simular(120, arquivo, monkeypatch)
    todos = {i for r in estado.regioes(todas=True) for i in r[1]}
    assert len(todos) == 185
    assert todos == set(aparicoes), sorted(todos - set(aparicoes))


def test_destaques_voltam_no_prazo(arquivo, monkeypatch):
    aparicoes, _ = _simular(40, arquivo, monkeypatch)
    for mid, limite in rodizio.destaques().items():
        datas = sorted(set(aparicoes[mid]))
        assert datas, mid
        intervalos = [(b - a).days for a, b in zip(datas, datas[1:])]
        assert max(intervalos) <= limite + 1, (mid, max(intervalos), limite)


def test_escolha_estavel_na_reexecucao(arquivo, monkeypatch):
    monkeypatch.setenv('PREVISAO_HORA_ALVO', '6')
    a = rodizio.escolher(estado.regioes(), hoje=date(2026, 12, 7), turno='manha')
    b = rodizio.escolher(estado.regioes(), hoje=date(2026, 12, 7), turno='manha')
    assert a == b


def test_registro_guarda_ultima_aparicao(arquivo):
    rodizio.registrar(['caruaru'], date(2026, 12, 7), 'manha', 'teste', arquivo)
    doc = rodizio.ler(arquivo)
    assert doc['municipios']['caruaru']['ultima'] == '2026-12-07'
    assert doc['municipios']['caruaru']['vezes'] == 1
