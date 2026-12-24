"""Especiais com mapa do Previsão PE.

    python -m scripts.pe.especial fim_de_semana   # sexta 18h40: sábado e domingo
    python -m scripts.pe.especial semana          # domingo 19h: segunda a domingo

Saída em output/especial/: MP4 1080x1920, CAPA.jpg, LEGENDA.txt, roteiro e dados.
Não publica: a publicação é do workflow, depois da janela de 96 h.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from scripts.pe import especial_comum as C

OUT = C.RAIZ / 'output' / 'especial'
DIAS_SEM = ['SEGUNDA', 'TERÇA', 'QUARTA', 'QUINTA', 'SEXTA', 'SÁBADO', 'DOMINGO']
DIAS_FALA = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
PERIODOS = ['madrugada', 'manhã', 'tarde', 'noite']


def periodo_falado(k: int) -> str:
    return ('de madrugada', 'pela manhã', 'à tarde', 'à noite')[k]


def quando_dia(d: dt.date) -> str:
    nome = DIAS_FALA[d.weekday()]
    return ('no ' if nome in ('sábado', 'domingo') else 'na ') + nome


def o_dia(d: dt.date) -> str:
    nome = DIAS_FALA[d.weekday()]
    return ('o ' if nome in ('sábado', 'domingo') else 'a ') + nome


INTERIOR = {'RD01', 'RD02', 'RD03', 'RD04', 'RD05', 'RD06', 'RD07', 'RD08', 'RD09'}


def datas(modo: str, hoje: dt.date) -> list[dt.date]:
    if modo == 'fim_de_semana':
        sab = hoje + dt.timedelta(days=(5 - hoje.weekday()) % 7)
        return [sab, sab + dt.timedelta(days=1)]
    seg = hoje + dt.timedelta(days=(7 - hoje.weekday()) % 7 or 7)
    return [seg + dt.timedelta(days=i) for i in range(7)]


def cidades_ok(dados, j):
    return [p for p in dados['pontos'] if p['tipo'] == 'cidade' and p['dias'][j]]


def roteiro(modo: str, dados: dict) -> tuple[list[dict], str]:
    """Cenas: fala, quem fala, foco no mapa (cidade/RD/Noronha) e painel."""
    dias = dados['dias']
    por_nome = {p['nome']: p for p in dados['pontos']}
    cenas: list[dict] = []
    def cena(fala, quem, **k):
        cenas.append(dict(fala=fala, quem=quem, **k))
    # 50 mm ou mais em um dia: abre com utilidade pública (regra da rede)
    fortes = sorted(((p['dias'][j]['chuva'], p['nome'], j) for j in range(len(dias))
                     for p in cidades_ok(dados, j) if p['dias'][j]['chuva'] >= 50), reverse=True)
    if fortes:
        locais = list(dict.fromkeys(n for _, n, _ in fortes))[:4]
        lista = ', '.join(locais[:-1]) + ' e ' + locais[-1] if len(locais) > 1 else locais[0]
        cena(f'Atenção, Pernambuco! A previsão indica cinquenta milímetros ou mais de chuva em um dia '
             f'em {lista}. Fique de olho nos avisos oficiais.', 'bia', foco=locais[0], j=fortes[0][2],
             painel='alerta50')
    if modo == 'fim_de_semana':
        if not fortes:
            cena('Vai à praia neste fim de semana? Veja como fica o tempo em Pernambuco.', 'bia',
                 foco=None, j=0, painel='abertura')
        for j, nome_dia in enumerate(('sábado', 'domingo')):
            r = por_nome['Recife']['dias'][j]
            if not r:
                continue
            fala = f'No {nome_dia}, no Recife, de {r["min"]} a {r["max"]} graus'
            if r['chuva'] >= 1 and r['horario_confiavel']:
                fala += f', com chuva mais provável {periodo_falado(int(np.argmax(r["periodos"])))}'
            elif r['chuva'] < 1:
                fala += ', com pouca chuva prevista'
            cena(fala + '.', 'bira' if j else 'bia', foco='Recife', j=j, painel='dia')
            interior = [p for p in cidades_ok(dados, j) if p['rd'] in INTERIOR]
            if interior:
                q = max(interior, key=lambda p: p['dias'][j]['max'])
                f = min(interior, key=lambda p: p['dias'][j]['min'])
                fala = f'No interior, {q["nome"]} chega a {q["dias"][j]["max"]} graus'
                if f['nome'] != q['nome']:
                    fala += f'; {C.em(f["nome"])}, a mínima fica em {f["dias"][j]["min"]}'
                cena(fala + '.', 'bia' if j else 'bira', foco=q['nome'], j=j, painel='dia')
        praias = [p for p in dados['pontos'] if p['tipo'] == 'praia' and all(p['dias'])]
        if praias:
            melhor = min(praias, key=lambda p: (p['dias'][0]['chuva'] + p['dias'][1]['chuva'],
                                                 p['dias'][0]['vento'] or 0))
            j = 0 if melhor['dias'][0]['chuva'] <= melhor['dias'][1]['chuva'] else 1
            d = melhor['dias'][j]
            uv = f' Índice ultravioleta pode chegar a {d["uv"]}; use protetor.' if d['uv'] and d['uv'] >= 6 else ''
            cena(f'Praia? {melhor["nome"]} tem a menor chuva prevista {quando_dia(dias[j])}, '
                 f'{C.mm(d["chuva"]).replace(" mm", " milímetros")}, vento até {d["vento"]} quilômetros por hora.{uv} '
                 f'Confira os avisos da Marinha antes de entrar no mar.', 'bira', foco=melhor['nome'], j=j,
                 painel='praia', ponto=melhor['nome'])
    else:
        if not fortes:
            cena('Como fica o tempo em Pernambuco nesta semana? Veja dia a dia.', 'bia', foco=None, j=0,
                 painel='abertura')
        rec = por_nome['Recife']['dias']
        validos = [j for j in range(7) if rec[j]]
        if validos:
            mx = [rec[j]['max'] for j in validos]
            fala = (f'No Recife, máximas em torno de {mx[0]} graus' if min(mx) == max(mx) else
                    f'No Recife, as máximas ficam entre {min(mx)} e {max(mx)} graus')
            chuvas = [rec[j]['chuva'] for j in validos]
            chuvoso = max(validos, key=lambda j: rec[j]['chuva'])
            seco = min(validos, key=lambda j: rec[j]['chuva'])
            if max(chuvas) - min(chuvas) >= 2:
                fala += (f'. O dia mais chuvoso deve ser {o_dia(dias[chuvoso])}; '
                         f'o mais seco, {o_dia(dias[seco])}')
            cena(fala + '.', 'bira', foco='Recife', j=chuvoso, painel='semana')
        for rd, rotulo in (('RD08', 'Agreste'), ('RD05', 'Sertão'), ('RD02', 'Vale do São Francisco')):
            ps = [p for p in dados['pontos'] if p['tipo'] == 'cidade' and p['rd'] == rd and any(p['dias'])]
            if not ps:
                continue
            p = ps[0]; ds = [(j, x) for j, x in enumerate(p['dias']) if x]
            quente = max(ds, key=lambda t: t[1]['max'])
            chuva_total = round(sum(x['chuva'] for _, x in ds))
            fala = (f'No {rotulo}, {C.em(p["nome"])}, o pico de calor é {quando_dia(dias[quente[0]])}, '
                    f'com {quente[1]["max"]} graus')
            fala += (f', e cerca de {chuva_total} milímetros na semana.' if chuva_total >= 2
                     else ', e quase nada de chuva na semana.')
            cena(fala, 'bia' if rd != 'RD05' else 'bira', foco=p['nome'], j=quente[0], painel='semana')
        # maior mudança dia a dia (temperatura máxima média do estado)
        medias = []
        for j in range(7):
            cs = cidades_ok(dados, j)
            medias.append(np.mean([p['dias'][j]['max'] for p in cs]) if cs else None)
        saltos = [(abs(medias[j] - medias[j - 1]), j) for j in range(1, 7)
                  if medias[j] is not None and medias[j - 1] is not None]
        if saltos and max(saltos)[0] >= 1.5:
            _, j = max(saltos)
            sobe = medias[j] > medias[j - 1]
            cena(f'Mudança importante: a partir {"do" if dias[j].weekday() >= 5 else "da"} {DIAS_FALA[dias[j].weekday()]}, as temperaturas '
                 f'{"sobem" if sobe else "caem"} em boa parte do estado.', 'bia', foco=None, j=j, painel='semana')
    fn = por_nome['Fernando de Noronha']
    jf = next((j for j in range(len(dias)) if fn['dias'][j]), None)
    if jf is not None:
        d = fn['dias'][jf]
        cena(f'Em Noronha, uma hora à frente do Recife, de {d["min"]} a {d["max"]} graus, vento até '
             f'{d["vento"]} quilômetros por hora {quando_dia(dias[jf])}.', 'bira', foco='Fernando de Noronha',
             j=jf, painel='noronha')
    # maior acumulado no encerramento
    todos = [(p['dias'][j]['chuva'], p['nome'], j) for j in range(len(dias)) for p in cidades_ok(dados, j)]
    if todos:
        v, n, j = max(todos)
        if v >= 1:
            cena(f'O maior acumulado previsto é {C.em(n)}: {C.mm(v).replace(" mm", " milímetros")} '
                 f'{quando_dia(dias[j])}.', 'bia', foco=n, j=j, painel='maior')
    cena('Siga a Previsão Pernambuco. Digite o nome da sua cidade aqui embaixo que eu te envio a previsão atualizada.',
         'bira', foco=None, j=0, painel='fim')
    return cenas, ''


def legenda(modo: str, dados: dict, cenas: list[dict]) -> str:
    dias = dados['dias']
    mencionadas = [c['foco'] for c in cenas if c.get('foco')]
    tags = ['#PrevisaoPE', '#Pernambuco', '#PrevisaoDoTempo', '#TempoPE', '#Recife']
    for n, t in (('Caruaru', '#Caruaru'), ('Petrolina', '#Petrolina'), ('Garanhuns', '#Garanhuns'),
                 ('Fernando de Noronha', '#Noronha'), ('Porto de Galinhas', '#PortoDeGalinhas'),
                 ('Serra Talhada', '#SerraTalhada')):
        if n in mencionadas:
            tags.append(t)
    if modo == 'fim_de_semana':
        cab = (f'Vai à praia, correr ou viajar neste fim de semana? ☀️🌧️\n\n'
               f'Previsão de sábado e domingo ({dias[0]:%d/%m} e {dias[1]:%d/%m}) para Pernambuco, '
               f'do litoral ao Sertão, com Fernando de Noronha.\n\n'
               'Qual é o seu programa: praia, trilha ou descanso? Conta aqui embaixo!')
        tags.insert(4, '#FimDeSemana')
    else:
        cab = (f'Como fica o tempo em Pernambuco nesta semana? 📅\n\n'
               f'Tendência de {dias[0]:%d/%m} a {dias[-1]:%d/%m}: temperaturas, chuva e mudanças '
               'importantes, do Recife ao São Francisco.\n\n'
               'Qual dia você precisa que fique firme? Comenta aqui!')
    corpo = ('\n\nDigite o nome da sua cidade nos comentários que eu respondo com a previsão atualizada. '
             'Siga @previsaope e compartilhe com quem vai sair.\n\n'
             'Dados: MET Norway (CC BY 4.0) · Mapa: IBGE. Previsão sujeita a atualização; acompanhe os avisos '
             'oficiais da APAC, do INMET e da Defesa Civil.\n\n')
    return cab + corpo + ' '.join(tags)


def desenhar_fn(dados, malha, cenas, limites, audio, base_cache, elenco, modo):
    dias = dados['dias']
    por_nome = {p['nome']: p for p in dados['pontos']}
    titulo = 'FIM DE SEMANA' if modo == 'fim_de_semana' else 'SEMANA'
    faixa = f'{dias[0]:%d/%m} A {dias[-1]:%d/%m/%Y}'
    chuva_dia = []
    for j in range(len(dias)):
        chuva_dia.append([p['dias'][j]['chuva'] if p['dias'][j] else None for p in dados['pontos']])
    def base_dia(j, rd):
        k = (j, rd)
        if k not in base_cache:
            base_cache[k] = C.camada_chuva(C.mapa_base(malha, rd), dados, chuva_dia[j])
            if len(base_cache) > 6:
                base_cache.pop(next(iter(base_cache)))
        return base_cache[k]

    def quadro(q: int) -> Image.Image:
        t = q / C.FPS
        s = min(len(cenas) - 1, int(np.searchsorted(limites, t, side='right') - 1))
        cn = cenas[s]; frac = float(np.clip((t - limites[s]) / (limites[s + 1] - limites[s]), 0, 1))
        foco = por_nome.get(cn.get('foco')) if cn.get('foco') else None
        j = cn.get('j', 0)
        rd = foco['rd'] if foco and foco['rd'] not in ('praia', 'FN') else None
        base = base_dia(j, rd)
        no_fn = foco is not None and foco['nome'] == 'Fernando de Noronha'
        z = 1 + (1.15 * math.sin(math.pi * min(1, frac * 1.6)) ** 2 if foco and not no_fn else 0)
        left, top, cw, ch = C.janela((foco['lon'], foco['lat']) if foco and not no_fn else None, z)
        m = base.crop((int(left), int(top), int(left + cw), int(top + ch))).resize((C.MW, C.MH), Image.Resampling.BILINEAR)
        im = Image.new('RGB', (C.W, C.H), '#091824'); im.paste(m, (0, C.MAP_Y0)); d = ImageDraw.Draw(im)
        def tela(lon, lat):
            x, y = C.proj(lon, lat)
            return (x - left) / cw * C.MW, (y - top) / ch * C.MH + C.MAP_Y0
        # cidades: rótulo sem sobrepor (colisão simples), nunca dentro do quadro de Noronha
        ocupado = [C.FN_BOX]
        for p in [x for x in dados['pontos'] if x['tipo'] in ('cidade', 'praia') and x['nome'] != 'Fernando de Noronha']:
            x, y = tela(p['lon'], p['lat'])
            if not (20 < x < C.W - 20 and C.MAP_Y0 + 20 < y < C.MAP_Y0 + C.MH - 20):
                continue
            focado = foco is not None and p['nome'] == foco['nome']
            if not focado and p['tipo'] == 'praia':
                continue
            if not focado and p['nome'] not in C.ROTULO_SEMPRE and z < 1.6:
                continue
            dj = p['dias'][j]
            rot = p['nome'] if p['nome'] != 'Jaboatão dos Guararapes' else 'Jaboatão'
            temp = f'{dj["max"]}°' if dj else '—'
            caixa_w = 12 * len(rot) + 64
            esquerda = x + 12 + caixa_w > C.W - 16   # perto da borda: rótulo à esquerda do ponto
            bx = (x - 12 - caixa_w, y - 16, x - 10, y + 14) if esquerda else (x + 10, y - 16, x + 10 + caixa_w, y + 14)
            if any(not (bx[2] < o[0] or bx[0] > o[2] or bx[3] < o[1] or bx[1] > o[3]) for o in ocupado) and not focado:
                d.ellipse((x - 4, y - 4, x + 4, y + 4), fill='#f5f9ff'); continue
            ocupado.append(bx)
            if focado:
                r = 16 + 8 * (1 + math.sin(t * 5))
                d.ellipse((x - r, y - r, x + r, y + r), outline='#ffd17c', width=4)
            d.ellipse((x - 6, y - 6, x + 6, y + 6), fill='#ffdb81' if focado else '#f5f9ff')
            C.txt(d, (x - 12 if esquerda else x + 12, y - 15), f'{rot} {temp}', 24 if focado else 21, '#ffffff',
                  contorno=3, anchor='ra' if esquerda else None)
        fn = por_nome['Fernando de Noronha']['dias'][j]
        C.quadro_noronha(im, malha, (f'{fn["min"]}°/{fn["max"]}° · {C.mm(fn["chuva"])}' if fn else 'sem dado'),
                         no_fn, t)
        # cabeçalho
        d.rectangle((0, 0, C.W, C.MAP_Y0), fill='#101f2d')
        C.txt(d, (48, 22), f'PREVISÃO PERNAMBUCO  /  {titulo}', 38, '#81d9ef')
        C.txt(d, (48, 72), faixa, 50)
        dia_txt = f'{DIAS_SEM[dias[j].weekday()]}  •  {dias[j]:%d/%m}'
        C.txt(d, (48, 140), dia_txt if cn['painel'] not in ('abertura', 'fim') else
              ('PRAIA • CORRIDA • PASSEIOS' if modo == 'fim_de_semana' else 'EVOLUÇÃO DIA A DIA'), 34, '#ffdc85')
        # legenda da chuva
        y0 = C.MAP_Y0 + C.MH + 8
        d.rectangle((0, y0 - 8, C.W, C.H), fill='#0d1d2a')
        C.txt(d, (40, y0 + 4), 'CHUVA NO DIA (mm)', 22)
        for k, (v, cor) in enumerate(zip([1, 5, 10, 20, 35, 50], ['#2878aa', '#24aac4', '#2ab472', '#c6cf3e', '#ffaa34', '#e44344'])):
            x = 330 + k * 120
            d.rectangle((x, y0 + 6, x + 104, y0 + 22), fill=cor); C.txt(d, (x + 52, y0 + 26), str(v), 18, anchor='mt')
        # faixa: períodos (fim de semana) ou dias (semana) do ponto em foco
        y1 = y0 + 60
        alvo = foco or por_nome['Recife']
        d.rounded_rectangle((30, y1, C.W - 30, y1 + 78), radius=16, fill='#112331')
        if modo == 'fim_de_semana':
            dj = alvo['dias'][j]
            for k, nome in enumerate(['MADRUGADA', 'MANHÃ', 'TARDE', 'NOITE']):
                x = 44 + k * 252
                d.rounded_rectangle((x, y1 + 10, x + 238, y1 + 68), radius=10, fill='#203b4a')
                C.txt(d, (x + 119, y1 + 14), nome, 20, anchor='mt')
                C.txt(d, (x + 119, y1 + 40), C.mm(dj['periodos'][k]) if dj and dj['horario_confiavel'] else '—',
                      22, '#b9e7f1', anchor='mt')
        else:
            for k in range(7):
                x = 40 + k * 145; dj = alvo['dias'][k]
                ativo = k == j
                d.rounded_rectangle((x, y1 + 8, x + 136, y1 + 70), radius=10, fill='#28657d' if ativo else '#203b4a')
                C.txt(d, (x + 68, y1 + 12), DIAS_SEM[dias[k].weekday()][:3], 18, anchor='mt')
                C.txt(d, (x + 68, y1 + 38), f'{dj["min"]}°/{dj["max"]}°' if dj else '—', 20, '#ffdc85', anchor='mt')
        # legenda sincronizada (karaokê por blocos)
        y2 = y1 + 96
        linhas = C.legenda_sincronizada(cn['fala'], frac)
        d.rounded_rectangle((30, y2, C.W - 30, y2 + 112), radius=18, fill='#f8fafc')
        for k, l in enumerate(linhas[:2]):
            C.txt(d, (C.W // 2, y2 + 14 + k * 46), l, 36, '#14283b' if k == 0 else '#5b7184', anchor='mt')
        # rodapé: quem fala e elenco
        y3 = y2 + 132
        quem = cn['quem']
        C.txt(d, (42, y3), ('BIA' if quem == 'bia' else 'BIRA') + '  •  ' +
              ({'dia': 'DIA A DIA', 'praia': 'PRAIA', 'noronha': 'NORONHA', 'maior': 'MAIOR CHUVA',
                'semana': 'TENDÊNCIA', 'alerta50': 'UTILIDADE PÚBLICA', 'fim': 'SIGA @PREVISAOPE',
                'abertura': 'PREVISÃO ESPECIAL'}[cn['painel']]), 28, '#81d9ef')
        if foco and foco['dias'][j]:
            dj = foco['dias'][j]
            C.txt(d, (42, y3 + 46), foco['nome'], 34)
            C.txt(d, (42, y3 + 92), f'{dj["min"]}° / {dj["max"]}°', 56)
            C.txt(d, (42, y3 + 162), f'chuva {C.mm(dj["chuva"])}' + (f'  ·  vento {dj["vento"]} km/h' if dj['vento'] is not None else ''), 26, '#bde8ff')
        elif cn['painel'] == 'fim':
            C.txt(d, (42, y3 + 50), 'Siga @previsaope', 40)
            C.txt(d, (42, y3 + 104), 'Digite sua cidade!', 34, '#ffdc85')
        a = audio[max(0, int(t * C.SR) - 550): int(t * C.SR) + 550]
        for nome, x in (('bia', 650), ('bira', 860)):
            falando = quem == nome
            boca = min(4, int(np.sqrt(np.mean(a * a)) * 28)) if falando and len(a) else 0
            img = elenco[nome, boca]
            y = y3 + 10 + (int(3 * math.sin(t * 4)) if falando else 0)
            im.paste(img, (x, y), img)
            C.txt(d, (x + 100, y3 + 286), nome.upper(), 20, '#81d9ef' if falando else '#a0b0bb', anchor='mt')
        C.txt(d, (42, C.H - 96), 'MET Norway (CC BY 4.0) • limites IBGE', 22, '#a9c2cf', negrito=False)
        C.txt(d, (42, C.H - 64), 'Previsão sujeita a atualização • avisos oficiais: APAC, INMET, Defesa Civil', 20,
              '#a9c2cf', negrito=False)
        return im
    return quadro


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('modo', choices=('fim_de_semana', 'semana'))
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    hoje = dt.datetime.now(C.TZ).date()
    dias = datas(a.modo, hoje)
    dados = C.coletar(dias)
    cenas, _ = roteiro(a.modo, dados)
    from fala_final import com_fala_final   # todo vídeo termina com a mesma fala
    cenas[-1] = dict(cenas[-1], fala=com_fala_final(cenas[-1]['fala']))
    leg = legenda(a.modo, dados, cenas)
    (OUT / 'LEGENDA.txt').write_text(leg, encoding='utf-8')
    (OUT / 'roteiro.txt').write_text('\n'.join(f"[{c['quem']}] {c['fala']}" for c in cenas), encoding='utf-8')
    resumo = {'modo': a.modo, 'dias': [d.isoformat() for d in dias], 'coletado_utc': dados['coletado'],
              'falhas': dados['falhas'], 'cenas': cenas,
              'pontos': [{k: v for k, v in p.items() if k not in ('serie', 'tz')} for p in dados['pontos']
                         if p['tipo'] != 'grade']}
    (OUT / 'dados.json').write_text(json.dumps(resumo, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
    audio, limites = C.narrar([c['fala'] for c in cenas], [c['quem'] for c in cenas])
    wav = OUT / 'narracao.wav'; C.gravar_wav(wav, audio)
    total = len(audio) // (C.SR // C.FPS)
    dur = total / C.FPS
    if not 20 <= dur <= 120:
        raise SystemExit(f'duração fora da janela (20-120 s): {dur:.1f}')
    malha = C.carregar_malha()
    desenhar = desenhar_fn(dados, malha, cenas, limites, audio, {}, C.elenco(), a.modo)
    video = OUT / f'PREVISAO_PE_{a.modo.upper()}.mp4'
    C.codificar(video, wav, total, desenhar)
    capa_q = int(min(total - 1, (limites[1] + 0.8) * C.FPS)) if len(limites) > 2 else 30
    desenhar(capa_q).save(OUT / 'CAPA.jpg', quality=92)
    (OUT / 'capa_ms.txt').write_text(str(int(capa_q / C.FPS * 1000)))
    (OUT / 'chave.txt').write_text(f'{a.modo}-{dias[0].isoformat()}')
    print(json.dumps({'video': str(video), 'duracao_s': round(dur, 1), 'cenas': len(cenas)}, ensure_ascii=False))


if __name__ == '__main__':
    sys.exit(main())
