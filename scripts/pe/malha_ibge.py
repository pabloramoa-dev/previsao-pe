"""Malha oficial do IBGE para os mapas do Previsão PE.

    python -m scripts.pe.malha_ibge           # baixa e grava assets/pe/malha.json
    python -m scripts.pe.malha_ibge --check   # confere o arquivo versionado

Fonte: API de malhas do IBGE (servicodados.ibge.gov.br/api/v3/malhas), qualidade
intermediária: limites dos 185 municípios de PE (inclui Fernando de Noronha) e
contorno das UFs vizinhas para contexto. As Regiões de Desenvolvimento são a
união dos municípios de cada RD (LC 388/2018). Simplificação leve (~0,005°),
abaixo de um pixel no mapa do Reel.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import requests

RAIZ = Path(__file__).resolve().parents[2]
ARQ = RAIZ / 'assets' / 'pe' / 'malha.json'
API = 'https://servicodados.ibge.gov.br/api/v3/malhas'
UA = {'User-Agent': 'PrevisaoPE/1.0 github.com/pabloramoa-dev/previsao-pe'}
VIZINHAS = {'25': 'PB', '27': 'AL', '29': 'BA', '22': 'PI', '23': 'CE'}


def _get(url: str, params: dict) -> dict:
    for tentativa in range(4):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=60)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(str(r.status_code))
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError):
            if tentativa == 3:
                raise
            import time
            time.sleep(5 * (tentativa + 1))
    raise RuntimeError('inalcançável')


def _aneis(geom: dict) -> list[list[list[float]]]:
    co = geom['coordinates']
    polys = [co] if geom['type'] == 'Polygon' else co
    return [p[0] for p in polys]


def baixar() -> dict:
    from shapely.geometry import shape, mapping
    from shapely.ops import unary_union
    from scripts.pe import lei_rd
    import csv
    fmt = {'formato': 'application/vnd.geo+json', 'qualidade': 'intermediaria'}
    mun = _get(f'{API}/estados/26', dict(fmt, intrarregiao='municipio'))
    est = _get(f'{API}/estados/26', fmt)
    feats = mun['features']
    if len(feats) != 185:
        raise SystemExit(f'malha com {len(feats)} municípios (esperado 185)')
    nomes = {r['codigo_ibge']: r['nome'] for r in csv.DictReader(
        (RAIZ / 'scripts' / 'pe' / 'municipios_ibge_pe.csv').open(encoding='utf-8'))}
    rd_de = {n: rd for rd, ns in lei_rd.municipios_por_rd().items() for n in ns}
    municipios, por_rd = {}, {}
    for f in feats:
        cod = str(f['properties']['codarea'])
        g = shape(f['geometry']).simplify(0.005, preserve_topology=True)
        municipios[cod] = [[[round(x, 4), round(y, 4)] for x, y in anel]
                           for anel in _aneis(mapping(g))]
        rd = rd_de[nomes[cod]]
        if cod != '2605459':   # Noronha vai no quadro próprio
            por_rd.setdefault(rd, []).append(shape(f['geometry']))
    rds = {rd: [[[round(x, 4), round(y, 4)] for x, y in anel] for anel in
                _aneis(mapping(unary_union(gs).simplify(0.006, preserve_topology=True)))]
           for rd, gs in por_rd.items()}
    contorno = [[[round(x, 4), round(y, 4)] for x, y in anel] for anel in
                _aneis(mapping(shape(est['features'][0]['geometry']).simplify(0.004)))]
    vizinhas = {}
    for cod, uf in VIZINHAS.items():
        v = _get(f'{API}/estados/{cod}', dict(fmt, qualidade='minima'))
        vizinhas[uf] = [[[round(x, 3), round(y, 3)] for x, y in anel]
                        for anel in _aneis(v['features'][0]['geometry'])]
    return {'fonte': 'IBGE — API de malhas v3 (servicodados.ibge.gov.br), qualidade intermediária',
            'municipios': municipios, 'regioes': rds, 'contorno': contorno, 'vizinhas': vizinhas}


def carregar(baixar_se_faltar: bool = True) -> dict:
    if ARQ.exists():
        return json.loads(ARQ.read_text(encoding='utf-8'))
    if not baixar_se_faltar:
        raise FileNotFoundError(ARQ)
    dados = baixar()
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps(dados, separators=(',', ':')), encoding='utf-8')
    return dados


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.check:
        d = carregar(baixar_se_faltar=False)
        assert len(d['municipios']) == 185 and len(d['regioes']) == 12, 'malha incompleta'
        print('malha ok: 185 municípios, 12 RDs')
        return
    dados = baixar()
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps(dados, separators=(',', ':')), encoding='utf-8')
    print('gravado', ARQ, ARQ.stat().st_size, 'bytes')


if __name__ == '__main__':
    sys.exit(main())
