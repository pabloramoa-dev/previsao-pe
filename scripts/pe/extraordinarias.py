"""Edições extraordinárias do Previsão PE (monitor das 7h e das 19h).

Procura ocorrências CONFIRMADAS de enchente, inundação, temporal, deslizamento,
interdição ligada ao clima, ressaca e outros eventos extremos em Pernambuco nas
últimas 24 h. Só vira roteiro o que estiver publicado por fonte OFICIAL
(governo estadual, APAC, Defesa Civil, prefeituras, CEMADEN, Marinha, INMET):
notícia de portal sozinha não basta.

Fonte de busca: Tavily (plano gratuito, segredo TAVILY_API_KEY), restrita aos
domínios oficiais; sem a chave, o monitor registra "inconclusivo" e não gera
nada. Modo padrão: simulação (EXTRA_MODO != publicar) — vídeo só no artifact.

    python -m scripts.pe.extraordinarias            # grava output/extra/
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

import requests
import yaml

RAIZ = Path(__file__).resolve().parents[2]
OUT = RAIZ / 'output' / 'extra'
REG = RAIZ / 'data' / 'extraordinarias.json'
TZ = dt.timezone(dt.timedelta(hours=-3))
OFICIAIS = ('pe.gov.br', 'apac.pe.gov.br', 'recife.pe.gov.br', 'cemaden.gov.br', 'inmet.gov.br',
            'marinha.mil.br', 'gov.br', 'mdr.gov.br', 'defesacivil.pe.gov.br')
EVENTOS = {
    'deslizamento': r'deslizament|desabament|barreira',
    'inundacao': r'inunda|enchent|transbord|cheia',
    'alagamento': r'alagament|alagad',
    'temporal': r'temporal|tempestade|vendaval|granizo',
    'ressaca': r'ressaca|agita[cç][aã]o mar[ií]tima',
    'interdicao': r'interdi[cç]|bloqueio de via|pista interditada',
}
TITULO = {'deslizamento': 'DESLIZAMENTO', 'inundacao': 'INUNDAÇÃO', 'alagamento': 'ALAGAMENTOS',
          'temporal': 'TEMPORAL', 'ressaca': 'RESSACA', 'interdicao': 'INTERDIÇÃO'}


def norm(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', s.casefold()) if unicodedata.category(c) != 'Mn')


def oficial(url: str) -> bool:
    host = (urlparse(url).hostname or '').casefold()
    return any(host == d or host.endswith('.' + d) for d in OFICIAIS) or host.endswith('.pe.gov.br')


def municipios() -> list[str]:
    terr = yaml.safe_load((RAIZ / 'config' / 'pe_territorio.yaml').read_text(encoding='utf-8'))
    return [l['nome'] for l in terr['localidades']]


def buscar(chave: str) -> list[dict]:
    consultas = ['Pernambuco alagamento OR deslizamento OR inundação Defesa Civil',
                 'APAC Pernambuco chuva ocorrências', 'Recife chuva ocorrências Defesa Civil',
                 'Pernambuco ressaca maré Marinha aviso']
    achados = []
    for q in consultas:
        r = requests.post('https://api.tavily.com/search', timeout=40, json={
            'api_key': chave, 'query': q, 'topic': 'news', 'days': 1, 'max_results': 8,
            'include_domains': list(OFICIAIS)})
        if r.status_code == 429:
            break
        r.raise_for_status()
        achados += r.json().get('results') or []
    return list({a['url']: a for a in achados if a.get('url')}.values())


def avaliar(itens: list[dict], agora: dt.datetime) -> list[dict]:
    nomes = municipios()
    chaves = {norm(n): n for n in nomes if len(n) > 4}
    ocorr = []
    for a in itens:
        if not oficial(a['url']):
            continue
        texto = norm(f"{a.get('title', '')} {a.get('content', '')}")
        tipos = [t for t, rx in EVENTOS.items() if re.search(rx, texto)]
        if not tipos:
            continue
        cidades = [n for k, n in chaves.items() if re.search(rf'\b{re.escape(k)}\b', texto)]
        if not cidades:
            continue
        pub = a.get('published_date')
        try:
            quando = dt.datetime.fromisoformat(pub.replace('Z', '+00:00')) if pub else None
        except ValueError:
            quando = None
        if quando is None or not dt.timedelta(0) <= agora - quando <= dt.timedelta(hours=24):
            continue   # sem data verificável ou velho: não publica
        ocorr.append(dict(tipo=tipos[0], cidades=cidades[:10], url=a['url'], titulo=a.get('title', ''),
                          fonte=urlparse(a['url']).hostname, publicado=quando.isoformat(),
                          chave=hashlib.sha256(a['url'].encode()).hexdigest()[:16]))
    return ocorr


def roteiro(o: dict, simulacao: bool) -> dict:
    cid = o['cidades']
    lista = ', '.join(cid[:-1]) + ' e ' + cid[-1] if len(cid) > 1 else cid[0]
    titulo = TITULO[o['tipo']]
    falas = [
        {'cena': 'abertura', 'quem': 'bia', 'fala': f'Atenção, Pernambuco! {titulo.capitalize()} confirmado por fonte oficial.'},
        {'cena': 'cartaz', 'quem': 'bira', 'fala': f'Ocorrência informada em {lista}.', 'nome': titulo,
         'rotulo': 'OCORRÊNCIA • FONTE OFICIAL', 'onde': lista, 'quando': 'Últimas 24 horas', 'risco': titulo},
        {'cena': 'frase', 'quem': 'bia', 'fala': f'A informação é de {o["fonte"]}. Siga as orientações da Defesa Civil.'},
        {'cena': 'frase', 'quem': 'bira', 'fala': 'Evite áreas alagadas e encostas. Emergência: Defesa Civil um nove nove, '
                                                   'Bombeiros um nove três.'},
        {'cena': 'cta', 'quem': 'bia', 'chamada': 'COMPARTILHE', 'sub': 'Defesa Civil 199 • Bombeiros 193',
         'fala': 'Envie para quem mora nessas cidades.'},
    ]
    legenda = (f'{titulo} — ocorrência confirmada em {lista}.\nFonte oficial: {o["url"]}\n'
               'Defesa Civil 199 | Bombeiros 193\nSua cidade foi afetada? Comente.\n'
               'Siga @previsaope e compartilhe.\n#PrevisaoPE #Pernambuco #TempoPE #Recife')
    return dict(tipo='alerta', apresenta='bia', titulo=titulo, etiquetas=['OCORRÊNCIA CONFIRMADA'],
                selo='TESTE · SIMULAÇÃO' if simulacao else 'EXTRA', ceu='tempestade', trilha=False,
                fonte=o['fonte'], ticker=['DEFESA CIVIL 199', 'BOMBEIROS 193'], falas=falas, legenda=legenda,
                validade=(dt.datetime.fromisoformat(o['publicado']) + dt.timedelta(hours=24)).isoformat())


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    agora = dt.datetime.now(dt.timezone.utc)
    chave = os.environ.get('TAVILY_API_KEY', '').strip()
    reg = json.loads(REG.read_text()) if REG.exists() else {}
    if not chave:
        rel = {'decisao': 'inconclusivo: TAVILY_API_KEY ausente', 'ocorrencias': []}
    else:
        try:
            ocorr = avaliar(buscar(chave), agora)
            novas = [o for o in ocorr if o['chave'] not in reg]
            rel = {'decisao': 'ocorrência elegível' if novas else 'sem ocorrência nova confirmada',
                   'ocorrencias': ocorr, 'novas': novas}
        except requests.RequestException as exc:
            rel = {'decisao': f'inconclusivo: busca indisponível ({type(exc).__name__})', 'ocorrencias': []}
    simulacao = os.environ.get('EXTRA_MODO', 'simulacao') != 'publicar'
    gerar = bool(rel.get('novas'))
    if gerar:
        o = rel['novas'][0]
        (OUT / 'roteiro.yaml').write_text(yaml.safe_dump(roteiro(o, simulacao), allow_unicode=True,
                                                         sort_keys=False), encoding='utf-8')
        (OUT / 'LEGENDA.txt').write_text(roteiro(o, simulacao)['legenda'], encoding='utf-8')
        (OUT / 'chave.txt').write_text(o['chave'])
    rel.update(emitido_em=agora.isoformat(), simulacao=simulacao, gerar=gerar)
    (OUT / 'relatorio.json').write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding='utf-8')
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a') as f:
            f.write(f"gerar={'true' if gerar else 'false'}\nsimulacao={'true' if simulacao else 'false'}\n")
    print(json.dumps({k: v for k, v in rel.items() if k != 'ocorrencias'}, ensure_ascii=False)[:800])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
