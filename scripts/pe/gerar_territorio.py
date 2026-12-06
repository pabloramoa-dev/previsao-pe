"""Gera config/pe_territorio.yaml e enriquece config/locais.yaml.

    python -m scripts.pe.gerar_territorio          # grava
    python -m scripts.pe.gerar_territorio --check  # só confere (CI)

Fontes, todas versionadas em scripts/pe/:
  * municipios_ibge_pe.csv — código IBGE, nome oficial, sede (lat/lon) e fuso
    das 185 localidades do cadastro do IBGE (184 municípios + o Distrito
    Estadual de Fernando de Noronha, código 2605459);
  * lei_rd.py — as 12 Regiões de Desenvolvimento da LC estadual 388/2018 com
    as alterações de 2018 (Pombos) e 2020 (Goiana), e a lista de municípios
    defrontantes com o mar do IBGE 2024.
Nada aqui é inventado: o texto de clima e relevo é descritivo e regional, e
as coordenadas das praias vêm do OpenStreetMap (Nominatim, consulta de
06/12/2026), conferidas uma a uma.
"""
from __future__ import annotations

import argparse
import csv
import sys
import unicodedata
from pathlib import Path

import yaml

from scripts.pe import lei_rd

RAIZ = Path(__file__).resolve().parents[2]
CSV = Path(__file__).with_name('municipios_ibge_pe.csv')
SAIDA = RAIZ / 'config' / 'pe_territorio.yaml'
LOCAIS = RAIZ / 'config' / 'locais.yaml'

# Ordem editorial das regiões e seus rótulos curtos no quadro.
ROTULO = {
    'RD12': 'Grande Recife', 'RD11': 'Mata Norte', 'RD10': 'Mata Sul',
    'RD09': 'Agreste Setentrional', 'RD08': 'Agreste Central', 'RD07': 'Agreste Meridional',
    'RD06': 'Sertão do Moxotó', 'RD05': 'Sertão do Pajeú', 'RD01': 'Sertão de Itaparica',
    'RD04': 'Sertão Central', 'RD03': 'Sertão do Araripe', 'RD02': 'São Francisco',
}
NORONHA = 'Fernando de Noronha'

# Características descritivas por região (relevo, hidrografia, regime de chuva).
# O regime segue a divisão usada pela APAC: quadra chuvosa do leste (litoral e
# Mata) de abril a julho; no Sertão, de janeiro/fevereiro a abril/maio; o
# Agreste é transição.
PERFIL = {
    'RD12': dict(
        geografia='Planície costeira e tabuleiros, com morros de encosta ocupados; rios Capibaribe, Beberibe, Jaboatão e Pirapama.',
        clima='Tropical úmido. Quadra chuvosa de abril a julho, com chuva forte em poucas horas trazida por ondas de leste.',
        riscos=['chuva intensa', 'alagamento', 'deslizamento de barreira', 'inundação', 'impacto no trânsito', 'ressaca'],
        periodo_chuvoso='abril a julho', macro='litoral'),
    'RD11': dict(
        geografia='Zona da Mata norte, relevo de colinas e várzeas; rios Goiana, Capibaribe-Mirim, Tracunhaém e Siriji.',
        clima='Úmido a subúmido. Chuvas concentradas de abril a julho; cheias rápidas nos rios em episódios intensos.',
        riscos=['chuva intensa', 'transbordamento de rios', 'inundação', 'deslizamento', 'agricultura (cana)'],
        periodo_chuvoso='abril a julho', macro='mata'),
    'RD10': dict(
        geografia='Zona da Mata sul, colinas e vales estreitos; rios Una, Sirinhaém, Ipojuca e Formoso; litoral sul com praias e estuários.',
        clima='Uma das faixas mais chuvosas do estado. Quadra chuvosa de abril a julho, com histórico de cheias nos vales.',
        riscos=['chuva intensa', 'transbordamento de rios', 'inundação', 'deslizamento', 'agricultura (cana)'],
        periodo_chuvoso='abril a julho', macro='mata'),
    'RD09': dict(
        geografia='Vertente norte do Planalto da Borborema; alto Capibaribe; polo de confecções.',
        clima='Transição entre Mata e Sertão. Chuvas irregulares de março a julho; madrugadas mais amenas.',
        riscos=['chuva localizada', 'variação de temperatura', 'estiagem', 'agricultura'],
        periodo_chuvoso='março a julho', macro='agreste'),
    'RD08': dict(
        geografia='Planalto da Borborema, com serras e brejos de altitude; vale do Ipojuca.',
        clima='Transição. Chuvas de março a julho; neblina e temperaturas mais baixas nas serras no inverno.',
        riscos=['chuva localizada', 'neblina', 'frio em altitude', 'estiagem', 'agricultura'],
        periodo_chuvoso='março a julho', macro='agreste'),
    'RD07': dict(
        geografia='Planalto de Garanhuns e bacia leiteira, nas maiores altitudes do Agreste.',
        clima='Madrugadas mais frias do estado no inverno, com neblina. Chuvas de abril a julho.',
        riscos=['frio em altitude', 'neblina', 'chuva localizada', 'estiagem', 'pecuária'],
        periodo_chuvoso='abril a julho', macro='agreste'),
    'RD06': dict(
        geografia='Transição Agreste–Sertão, vale do rio Moxotó; Arcoverde é a porta do Sertão.',
        clima='Semiárido. Quadra chuvosa de fevereiro a maio, irregular; calor e ar seco no segundo semestre.',
        riscos=['calor intenso', 'baixa umidade', 'estiagem', 'chuva forte localizada', 'agricultura e pecuária'],
        periodo_chuvoso='fevereiro a maio', macro='sertao'),
    'RD05': dict(
        geografia='Vale do rio Pajeú; Triunfo e Santa Cruz da Baixa Verde ficam em serra, mais amenas.',
        clima='Semiárido. Quadra chuvosa de janeiro/fevereiro a abril/maio; calor forte e umidade baixa na estiagem.',
        riscos=['calor intenso', 'baixa umidade', 'estiagem', 'chuva forte localizada', 'agricultura e pecuária'],
        periodo_chuvoso='fevereiro a maio', macro='sertao'),
    'RD01': dict(
        geografia='Margens do lago de Itaparica, no rio São Francisco.',
        clima='Semiárido, entre as áreas mais secas do estado. Chuva curta no início do ano; calor e ar seco.',
        riscos=['calor intenso', 'baixa umidade', 'estiagem', 'vento', 'agricultura e pecuária'],
        periodo_chuvoso='janeiro a abril', macro='sao_francisco'),
    'RD04': dict(
        geografia='Centro do Sertão; Salgueiro é entroncamento das BRs 116 e 232.',
        clima='Semiárido. Chuvas concentradas de janeiro a abril; calor forte e baixa umidade no resto do ano.',
        riscos=['calor intenso', 'baixa umidade', 'estiagem', 'chuva forte localizada', 'agricultura e pecuária'],
        periodo_chuvoso='janeiro a abril', macro='sertao'),
    'RD03': dict(
        geografia='Chapada do Araripe, divisa com Ceará e Piauí; polo gesseiro.',
        clima='Semiárido. Quadra chuvosa de janeiro a abril; a chapada é um pouco mais amena.',
        riscos=['calor intenso', 'baixa umidade', 'estiagem', 'chuva forte localizada', 'agricultura e pecuária'],
        periodo_chuvoso='janeiro a abril', macro='sertao'),
    'RD02': dict(
        geografia='Vale do São Francisco, fruticultura irrigada; Petrolina na divisa com Juazeiro (BA).',
        clima='Semiárido quente o ano todo. Chuva concentrada de janeiro a abril; umidade baixa e vento à tarde.',
        riscos=['temperatura elevada', 'baixa umidade', 'vento', 'agricultura irrigada', 'comunicados hidrológicos do rio São Francisco'],
        periodo_chuvoso='janeiro a abril', macro='sao_francisco'),
    NORONHA: dict(
        geografia='Arquipélago oceânico, Distrito Estadual; parque nacional marinho.',
        clima='Tropical oceânico. Período chuvoso de março a julho, sob a Zona de Convergência Intertropical; swell de norte no verão.',
        riscos=['condições do mar', 'ondas', 'vento', 'chuva', 'passeios turísticos'],
        periodo_chuvoso='março a julho', macro='noronha'),
}

# Pontos de praia (OpenStreetMap/Nominatim, 06/12/2026). Viram pontos de
# coleta próprios para mar, vento e UV; o comentário "Porto de Galinhas" cai
# aqui em vez de na sede de Ipojuca.
PRAIAS = [
    dict(id='porto_de_galinhas', name='Porto de Galinhas', municipio='Ipojuca', latitude=-8.5008, longitude=-35.0030,
         aliases=['porto de galinhas', 'porto galinhas', 'galinhas']),
    dict(id='maracaipe', name='Maracaípe', municipio='Ipojuca', latitude=-8.5258, longitude=-35.0071,
         aliases=['maracaipe', 'maracaípe', 'praia de maracaipe']),
    dict(id='praia_dos_carneiros', name='Praia dos Carneiros', municipio='Tamandaré', latitude=-8.7062, longitude=-35.0799,
         aliases=['carneiros', 'praia dos carneiros']),
    dict(id='boa_viagem', name='Boa Viagem', municipio='Recife', latitude=-8.1276, longitude=-34.8977,
         aliases=['boa viagem', 'praia de boa viagem']),
    dict(id='forte_orange', name='Forte Orange (Itamaracá)', municipio='Ilha de Itamaracá', latitude=-7.8104, longitude=-34.8387,
         aliases=['forte orange', 'praia do forte']),
    dict(id='maria_farinha', name='Maria Farinha', municipio='Paulista', latitude=-7.8550, longitude=-34.8395,
         aliases=['maria farinha']),
]

# Variações comuns de escrita (além do nome e do nome sem acento).
VARIANTES = {
    'Jaboatão dos Guararapes': ['jaboatao', 'jaboatão', 'jaboatao guararapes'],
    'Cabo de Santo Agostinho': ['cabo', 'cabo santo agostinho'],
    'Ilha de Itamaracá': ['itamaraca', 'itamaracá'],
    'Vitória de Santo Antão': ['vitoria', 'vitória', 'vitoria santo antao'],
    'São Lourenço da Mata': ['sao lourenco', 'são lourenço'],
    'Santa Cruz do Capibaribe': ['santa cruz capibaribe', 'scc'],
    'Belém do São Francisco': ['belem de sao francisco', 'belém de são francisco'],
    'Iguaracy': ['iguaraci'],
    'Glória do Goitá': ['gloria de goita', 'glória de goitá'],
    'São Caetano': ['sao caitano', 'são caitano'],
    'Lagoa de Itaenga': ['lagoa do itaenga'],
    'Fernando de Noronha': ['noronha', 'fernando noronha', 'ilha de noronha'],
    'Afogados da Ingazeira': ['afogados'],
    'São José do Egito': ['sao jose egito'],
    'Brejo da Madre de Deus': ['brejo madre de deus'],
    'Nazaré da Mata': ['nazare'],
    'São Vicente Ferrer': ['sao vicente ferrer', 'são vicente férrer'],
}
# Textos que podem ser mais de um lugar: o atendimento pergunta antes.
AMBIGUOS = {
    'santa cruz': ['Santa Cruz', 'Santa Cruz do Capibaribe', 'Santa Cruz da Baixa Verde'],
    'santa maria': ['Santa Maria da Boa Vista', 'Santa Maria do Cambucá'],
    'sao jose': ['São José do Belmonte', 'São José do Egito', 'São José da Coroa Grande'],
    'lagoa': ['Lagoa Grande', 'Lagoa do Ouro', 'Lagoa dos Gatos', 'Lagoa do Carro', 'Lagoa de Itaenga'],
    'bom jardim': ['Bom Jardim'],
    'bonito': ['Bonito'],
    'belem': ['Belém do São Francisco', 'Belém de Maria'],
    'sao joao': ['São João'],
    'terra nova': ['Terra Nova'],
    'vertentes': ['Vertentes', 'Vertente do Lério'],
    'agua preta': ['Água Preta'],
}


def slug(t: str) -> str:
    import re
    b = ''.join(c for c in unicodedata.normalize('NFD', t.casefold()) if unicodedata.category(c) != 'Mn')
    return re.sub(r'[^a-z0-9]+', '_', b).strip('_')


def sem_acento(t: str) -> str:
    return slug(t).replace('_', ' ')


def ler_ibge() -> dict[str, dict]:
    with CSV.open(encoding='utf-8') as f:
        return {r['nome']: r for r in csv.DictReader(f)}


def montar() -> dict:
    ibge = ler_ibge()
    por_rd = lei_rd.municipios_por_rd()
    rd_de: dict[str, str] = {}
    for rd, nomes in por_rd.items():
        for n in nomes:
            if n in rd_de:
                raise SystemExit(f'{n} em duas RDs')
            if n not in ibge:
                raise SystemExit(f'{n} (lei, {rd}) não está no cadastro do IBGE')
            rd_de[n] = rd
    faltam = sorted(set(ibge) - set(rd_de))
    if faltam:
        raise SystemExit(f'sem RD: {faltam}')
    locais = []
    for nome, r in sorted(ibge.items(), key=lambda kv: kv[1]['codigo_ibge']):
        rd = rd_de[nome]
        codigo = int(r['codigo_ibge'])
        area = NORONHA if nome == NORONHA else rd
        litoral = ('defrontante_mar' if codigo in lei_rd.DEFRONTANTES_MAR_IBGE_2024
                   else 'estuarino' if nome in lei_rd.ESTUARINOS else 'interior')
        perfil = PERFIL[area]
        locais.append({
            'id': slug(nome), 'nome': nome, 'ibge': codigo,
            'tipo': 'distrito_estadual' if nome == NORONHA else 'municipio',
            'latitude': round(float(r['latitude']), 4), 'longitude': round(float(r['longitude']), 4),
            'rd': rd, 'regiao_desenvolvimento': lei_rd.RD[rd][0],
            'area_editorial': NORONHA if nome == NORONHA else ROTULO[rd],
            'fuso': r['fuso_horario'] if nome == NORONHA else 'America/Recife',
            'litoral': litoral, 'macro': perfil['macro'],
        })
    regioes = []
    for rd in ROTULO:
        p = PERFIL[rd]
        regioes.append({'rd': rd, 'nome_legal': lei_rd.RD[rd][0], 'rotulo': ROTULO[rd],
                        'municipios': sum(1 for l in locais if l['rd'] == rd and l['nome'] != NORONHA),
                        **{k: p[k] for k in ('geografia', 'clima', 'periodo_chuvoso', 'riscos')}})
    p = PERFIL[NORONHA]
    regioes.append({'rd': 'FN', 'nome_legal': 'Distrito Estadual de Fernando de Noronha (área adicional)',
                    'rotulo': NORONHA, 'municipios': 1, 'fuso': 'America/Noronha (UTC-2, uma hora à frente de Brasília)',
                    **{k: p[k] for k in ('geografia', 'clima', 'periodo_chuvoso', 'riscos')}})
    return {
        'fontes': {
            'municipios': 'IBGE — cadastro de municípios (sede, código e fuso), scripts/pe/municipios_ibge_pe.csv',
            'regioes': f'{lei_rd.LEI} — {lei_rd.FONTE_URL}',
            'litoral': 'IBGE — Municípios Defrontantes com o Mar 2024',
            'praias': 'OpenStreetMap (Nominatim), consulta de 06/12/2026',
        },
        'totais': {'localidades': len(locais), 'municipios': len(locais) - 1, 'distrito_estadual': 1,
                   'regioes_desenvolvimento': 12},
        'regioes': regioes,
        'praias': PRAIAS,
        'localidades': locais,
    }


def enriquecer_locais(terr: dict) -> dict:
    doc = yaml.safe_load(LOCAIS.read_text(encoding='utf-8'))
    por_nome = {l['nome']: l for l in terr['localidades']}
    est = yaml.safe_load((RAIZ / 'config' / 'estado.yaml').read_text(encoding='utf-8'))
    ancoras = {r['ids'][0] for r in est['regioes']}
    for loc in doc['locations']:
        loc['sample_tier'] = 1 if loc['id'] in ancoras else 2
        loc['spatial_fit'] = 'alto' if loc['id'] in ancoras else 'medio'
        t = por_nome[loc['name']]
        assert loc['ibge'] == t['ibge'], loc['name']
        aliases = set(loc.get('aliases') or [])
        aliases |= {a.casefold() for a in VARIANTES.get(loc['name'], [])}
        loc['aliases'] = sorted(aliases)
        loc.update(rd=t['rd'], regiao_desenvolvimento=t['regiao_desenvolvimento'],
                   timezone=t['fuso'], litoral=t['litoral'], macro=t['macro'])
    for zid, z in doc['zones'].items():
        membros = [l for l in doc['locations'] if l['zone'] == zid]
        z['coastal'] = any(l['litoral'] == 'defrontante_mar' for l in membros)
    ids_por_nome = {l['name']: l['id'] for l in doc['locations']}
    doc['points_of_interest'] = {'beaches': [
        {'id': p['id'], 'name': p['name'], 'location': ids_por_nome[p['municipio']],
         'municipality': ids_por_nome[p['municipio']], 'latitude': p['latitude'],
         'longitude': p['longitude'], 'aliases': p['aliases'], 'type': 'beach'}
        for p in PRAIAS]}
    doc['ambiguous'] = {k: [ids_por_nome[n] for n in v] for k, v in AMBIGUOS.items()}
    # alias ambíguo não pode continuar como alias exclusivo de um só lugar
    for loc in doc['locations']:
        loc['aliases'] = [a for a in loc['aliases'] if a not in AMBIGUOS]
    doc['meta']['source_note'] = (
        'Sedes municipais do cadastro do IBGE (184 municipios + Distrito Estadual de Fernando de Noronha). '
        'RDs pela LC estadual 388/2018 (alteracoes 2018 e 2020). Previsao por ponto; nunca afirmar '
        'diferenca dentro do municipio.')
    return doc


def dump(d) -> str:
    return yaml.safe_dump(d, allow_unicode=True, sort_keys=False, width=120)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    terr = montar()
    texto_t = '# Gerado por scripts/pe/gerar_territorio.py — nao editar a mao.\n' + dump(terr)
    locais = enriquecer_locais(terr)
    texto_l = ('# Pontos do canal: sedes municipais (IBGE). sample_tier 1 = ancora; 2 = rodizio.\n'
               '# Enriquecido por scripts/pe/gerar_territorio.py.\n' + dump(locais))
    if a.check:
        ok = SAIDA.exists() and SAIDA.read_text(encoding='utf-8') == texto_t
        ok = ok and LOCAIS.read_text(encoding='utf-8') == texto_l
        if not ok:
            sys.exit('territorio desatualizado: rode python -m scripts.pe.gerar_territorio')
        print('territorio ok:', terr['totais'])
        return
    SAIDA.write_text(texto_t, encoding='utf-8')
    LOCAIS.write_text(texto_l, encoding='utf-8')
    print('gravado:', terr['totais'])


if __name__ == '__main__':
    main()
