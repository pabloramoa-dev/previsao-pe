"""Cobertura territorial de Pernambuco: 184 municípios + Fernando de Noronha."""
from __future__ import annotations

import csv
from collections import Counter
from pathlib import Path

import pytest
import yaml

from scripts.pe import lei_rd

RAIZ = Path(__file__).resolve().parents[1]
TERR = yaml.safe_load((RAIZ / 'config' / 'pe_territorio.yaml').read_text(encoding='utf-8'))
LOCAIS = yaml.safe_load((RAIZ / 'config' / 'locais.yaml').read_text(encoding='utf-8'))
ESTADO = yaml.safe_load((RAIZ / 'config' / 'estado.yaml').read_text(encoding='utf-8'))
IBGE = {r['nome']: r for r in csv.DictReader(
    (RAIZ / 'scripts' / 'pe' / 'municipios_ibge_pe.csv').open(encoding='utf-8'))}

LOC = TERR['localidades']
DESTAQUES = ['Recife', 'Olinda', 'Jaboatão dos Guararapes', 'Paulista', 'Cabo de Santo Agostinho',
             'Ipojuca', 'Caruaru', 'Garanhuns', 'Petrolina', 'Serra Talhada', 'Arcoverde', 'Salgueiro',
             'Araripina', 'Goiana', 'Palmares', 'Gravatá', 'Fernando de Noronha']


def test_185_localidades_sem_duplicidade():
    assert len(LOC) == 185
    assert len({l['ibge'] for l in LOC}) == 185
    assert len({l['id'] for l in LOC}) == 185
    assert len({l['nome'] for l in LOC}) == 185
    assert TERR['totais'] == {'localidades': 185, 'municipios': 184, 'distrito_estadual': 1,
                              'regioes_desenvolvimento': 12}


def test_nenhum_municipio_ausente_do_ibge():
    assert {l['nome'] for l in LOC} == set(IBGE)
    assert all(str(l['ibge']).startswith('26') and len(str(l['ibge'])) == 7 for l in LOC)


def test_noronha_distrito_estadual_com_fuso_proprio():
    fn = next(l for l in LOC if l['ibge'] == 2605459)
    assert fn['nome'] == 'Fernando de Noronha'
    assert fn['tipo'] == 'distrito_estadual'
    assert fn['fuso'] == 'America/Noronha'
    assert all(l['fuso'] == 'America/Recife' for l in LOC if l['ibge'] != 2605459)


def test_doze_regioes_pela_lei_vigente():
    cont = Counter(l['rd'] for l in LOC)
    assert set(cont) == {f'RD{i:02d}' for i in range(1, 13)}
    esperado = {'RD01': 7, 'RD02': 7, 'RD03': 10, 'RD04': 8, 'RD05': 17, 'RD06': 7, 'RD07': 26,
                'RD08': 27, 'RD09': 19, 'RD10': 23, 'RD11': 19, 'RD12': 15}
    assert dict(cont) == esperado
    assert sum(cont.values()) == 185


def test_pombos_e_goiana_conforme_alteracoes():
    por = {l['nome']: l for l in LOC}
    assert por['Pombos']['regiao_desenvolvimento'] == 'Agreste Central'   # LC 397/2018
    assert por['Goiana']['regiao_desenvolvimento'] == 'Mata Norte'        # LC 426/2020


def test_coordenadas_reais_dentro_de_pernambuco():
    for l in LOC:
        r = IBGE[l['nome']]
        assert l['latitude'] == round(float(r['latitude']), 4)
        assert l['longitude'] == round(float(r['longitude']), 4)
        if l['nome'] == 'Fernando de Noronha':
            assert -4.0 < l['latitude'] < -3.7 and -32.6 < l['longitude'] < -32.3
        else:
            assert -9.6 < l['latitude'] < -7.2, l['nome']
            assert -41.5 < l['longitude'] < -34.7, l['nome']


def test_litoral_pelo_ibge():
    defr = {l['nome'] for l in LOC if l['litoral'] == 'defrontante_mar'}
    assert len(defr) == 14
    assert {'Recife', 'Ipojuca', 'Tamandaré', 'Fernando de Noronha', 'Goiana'} <= defr
    assert {l['nome'] for l in LOC if l['litoral'] == 'estuarino'} == {'Rio Formoso', 'Itapissuma'}


def test_cada_regiao_com_perfil_meteorologico():
    for r in TERR['regioes']:
        assert r['geografia'] and r['clima'] and r['periodo_chuvoso'] and r['riscos']
    assert len(TERR['regioes']) == 13


def test_locais_yaml_tem_as_185_com_rd():
    locs = [l for l in LOCAIS['locations'] if l.get('type') == 'city']
    assert len(locs) == 185
    assert len({l['ibge'] for l in locs}) == 185
    assert all(l.get('rd') and l.get('timezone') and l.get('litoral') for l in locs)


def test_quadro_e_territorios_cobrem_tudo_sem_repetir():
    ids_quadro = [i for r in ESTADO['regioes'] for i in r['ids']]
    ids_terr = [i for t in ESTADO['territorios'] for i in t['ids']]
    todos = {l['id'] for l in LOC}
    assert len(ids_quadro) == len(set(ids_quadro)) == 185
    assert set(ids_quadro) == set(ids_terr) == todos


@pytest.mark.parametrize('nome', DESTAQUES)
def test_destaques_cadastrados(nome):
    assert any(l['nome'] == nome for l in LOC)


def test_praias_proprias_perto_do_municipio():
    por = {l['nome']: l for l in LOC}
    nomes = {p['name'] for p in TERR['praias']}
    assert {'Porto de Galinhas', 'Maracaípe', 'Praia dos Carneiros', 'Boa Viagem', 'Maria Farinha'} <= nomes
    for p in TERR['praias']:
        sede = por[p['municipio']]
        assert abs(p['latitude'] - sede['latitude']) < 0.2 and abs(p['longitude'] - sede['longitude']) < 0.2


def test_lei_sem_municipio_fora_do_ibge():
    nomes = [n for v in lei_rd.municipios_por_rd().values() for n in v]
    assert len(nomes) == len(set(nomes)) == 185
    assert set(nomes) == set(IBGE)
