"""Motor dos especiais com mapa (fim de semana e semana) do Previsão PE.

Adaptado do especial estadual aprovado no O Tempo SP, com três mudanças:
* dados da MET Norway (locationforecast/complete, CC BY 4.0), a mesma fonte
  dos Reels diários, em vez de Open-Meteo — compatível com uso comercial;
* mapa real: malha do IBGE (assets/pe/malha.json, ver malha_ibge.py), com
  Regiões de Desenvolvimento e Fernando de Noronha num quadro separado;
* legenda sincronizada com a fala e destaque da cidade enquanto é narrada.

Nada é inventado: ponto sem dado fica fora da fala e aparece com "—" no mapa;
chuva ausente nunca vira zero.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import math
import os
import subprocess
import time
import wave
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[2]
TZ = ZoneInfo('America/Recife')
TZ_FN = ZoneInfo('America/Noronha')
W, H, FPS, SR = 1080, 1920, 30, 44100
UA = {'User-Agent': 'PrevisaoPE/1.0 github.com/pabloramoa-dev/previsao-pe (instagram @previsaope)'}
MET = 'https://api.met.no/weatherapi/locationforecast/2.0/complete'
CACHE = RAIZ / '.cache' / 'metno'

# Cidades do mapa: as de destaque do canal + uma referência por região.
CIDADES = [
    ('Recife', 'RD12'), ('Olinda', 'RD12'), ('Jaboatão dos Guararapes', 'RD12'), ('Paulista', 'RD12'),
    ('Cabo de Santo Agostinho', 'RD12'), ('Ipojuca', 'RD12'), ('Goiana', 'RD11'), ('Carpina', 'RD11'),
    ('Palmares', 'RD10'), ('Vitória de Santo Antão', 'RD10'), ('Surubim', 'RD09'),
    ('Santa Cruz do Capibaribe', 'RD09'), ('Caruaru', 'RD08'), ('Gravatá', 'RD08'),
    ('Garanhuns', 'RD07'), ('Arcoverde', 'RD06'), ('Serra Talhada', 'RD05'),
    ('Afogados da Ingazeira', 'RD05'), ('Floresta', 'RD01'), ('Salgueiro', 'RD04'),
    ('Araripina', 'RD03'), ('Ouricuri', 'RD03'), ('Petrolina', 'RD02'), ('Fernando de Noronha', 'FN'),
]
# Rótulos que aparecem no mapa inteiro (os demais só quando em foco).
ROTULO_SEMPRE = {'Recife', 'Caruaru', 'Garanhuns', 'Serra Talhada', 'Salgueiro', 'Araripina', 'Petrolina',
                 'Arcoverde', 'Palmares', 'Goiana', 'Floresta'}
# Extensão geográfica do mapa continental (com folga) e área útil na tela.
LON0, LON1 = -41.55, -34.55
MAP_Y0, MW, MH = 205, 1080, 775
LAT_C = -8.35
LAT_SPAN = (LON1 - LON0) * MH / MW
LAT0, LAT1 = LAT_C + LAT_SPAN / 2, LAT_C - LAT_SPAN / 2
BW, BH = 2160, int(2160 * MH / MW)
# Quadro de Noronha (canto inferior direito do mapa, sobre o oceano/AL).
FN_BOX = (812, MAP_Y0 + MH - 205, 1066, MAP_Y0 + MH - 12)
FN_LON, FN_LAT = (-32.48, -32.36), (-3.80, -3.90)

FONTE = '/usr/share/fonts/truetype/dejavu/DejaVuSans'
_F: dict = {}


def fonte(n: int, negrito: bool = True):
    k = (n, negrito)
    if k not in _F:
        _F[k] = ImageFont.truetype(FONTE + ('-Bold.ttf' if negrito else '.ttf'), n)
    return _F[k]


def txt(d, xy, s, n=30, fill='#edf5fb', anchor=None, negrito=True, contorno=0):
    d.text(xy, s, font=fonte(n, negrito), fill=fill, anchor=anchor,
           stroke_width=contorno, stroke_fill='#0b1824' if contorno else None)


# ------------------------------------------------------------------ dados ---
def cadastro() -> dict[str, dict]:
    import yaml
    terr = yaml.safe_load((RAIZ / 'config' / 'pe_territorio.yaml').read_text(encoding='utf-8'))
    return {l['nome']: l for l in terr['localidades']}, terr['praias']


def _met(lat: float, lon: float) -> dict:
    """MET Norway com cache em disco e If-Modified-Since (termos de uso da API)."""
    CACHE.mkdir(parents=True, exist_ok=True)
    chave = CACHE / f'{lat:.4f}_{lon:.4f}.json'
    cab = dict(UA)
    if chave.exists():
        meta = json.loads(chave.read_text())
        if time.time() - meta.get('_baixado', 0) < 1800:
            return meta
        if meta.get('_last_modified'):
            cab['If-Modified-Since'] = meta['_last_modified']
    for tentativa in range(4):
        try:
            r = requests.get(MET, params={'lat': f'{lat:.4f}', 'lon': f'{lon:.4f}'}, headers=cab, timeout=40)
            if r.status_code == 304 and chave.exists():
                meta = json.loads(chave.read_text()); meta['_baixado'] = time.time()
                chave.write_text(json.dumps(meta)); return meta
            if r.status_code in (429, 500, 502, 503, 504):
                espera = float(r.headers.get('Retry-After', 10 * (tentativa + 1)))
                time.sleep(min(espera, 60)); continue
            r.raise_for_status()
            j = r.json(); j['_baixado'] = time.time(); j['_last_modified'] = r.headers.get('Last-Modified')
            chave.write_text(json.dumps(j)); time.sleep(0.12)
            return j
        except (requests.Timeout, requests.ConnectionError):
            time.sleep(8 * (tentativa + 1))
    raise RuntimeError(f'MET Norway indisponível para {lat},{lon}')


def serie_horaria(j: dict, tz: ZoneInfo) -> dict[dt.datetime, dict]:
    """Horas locais -> {temp, chuva (mm na hora), vento (km/h), nuvem, umid, uv, simbolo}.
    Usa next_1_hours onde existe; depois disso, distribui next_6_hours por igual
    (marcado `seis_horas`) só para somas diárias — nunca para horário de chuva."""
    out: dict[dt.datetime, dict] = {}
    fim_1h = None
    for t in j['properties']['timeseries']:
        quando = dt.datetime.fromisoformat(t['time'].replace('Z', '+00:00')).astimezone(tz)
        inst = t['data']['instant']['details']
        n1, n6 = t['data'].get('next_1_hours'), t['data'].get('next_6_hours')
        base = dict(temp=inst.get('air_temperature'), vento=(inst.get('wind_speed') or 0) * 3.6
                    if inst.get('wind_speed') is not None else None,
                    nuvem=inst.get('cloud_area_fraction'), umid=inst.get('relative_humidity'),
                    uv=inst.get('ultraviolet_index_clear_sky'), direcao=inst.get('wind_from_direction'))
        if n1:
            out[quando] = dict(base, chuva=n1['details'].get('precipitation_amount'),
                               simbolo=n1.get('summary', {}).get('symbol_code'), seis_horas=False)
            fim_1h = quando
        elif n6 and (fim_1h is None or quando > fim_1h):
            mm = n6['details'].get('precipitation_amount')
            for k in range(6):
                h = quando + dt.timedelta(hours=k)
                out[h] = dict(base, chuva=None if mm is None else mm / 6,
                              temp=base['temp'] if k == 0 else None,
                              tmax6=n6['details'].get('air_temperature_max'),
                              tmin6=n6['details'].get('air_temperature_min'),
                              simbolo=n6.get('summary', {}).get('symbol_code'), seis_horas=True)
    return out


def resumo_dia(serie: dict, dia: dt.date) -> dict | None:
    horas = {h: v for h, v in serie.items() if h.date() == dia}
    if len(horas) < 20:
        return None   # dia incompleto: não se afirma nada sobre ele
    temps = [v['temp'] for v in horas.values() if v.get('temp') is not None]
    temps += [v[k] for v in horas.values() for k in ('tmax6', 'tmin6') if v.get(k) is not None]
    chuvas = [v['chuva'] for v in horas.values()]
    if not temps or any(c is None for c in chuvas):
        return None
    uv = [v['uv'] for v in horas.values() if v.get('uv') is not None]
    vento = [v['vento'] for v in horas.values() if v.get('vento') is not None]
    return dict(min=round(min(temps)), max=round(max(temps)), chuva=round(sum(chuvas), 1),
                uv=round(max(uv)) if uv else None, vento=round(max(vento)) if vento else None,
                horario_confiavel=not any(v['seis_horas'] for v in horas.values()),
                periodos=[round(sum(horas[h]['chuva'] for h in horas if a <= h.hour < b), 1)
                          for a, b in ((0, 6), (6, 12), (12, 18), (18, 24))])


def coletar(dias: list[dt.date]) -> dict:
    """Cidades do mapa, praias e uma grade sobre PE, todos pela MET Norway."""
    cad, praias = cadastro()
    pontos = []
    for nome, rd in CIDADES:
        l = cad[nome]
        pontos.append(dict(tipo='cidade', nome=nome, rd=rd, lat=l['latitude'], lon=l['longitude'],
                           tz=TZ_FN if nome == 'Fernando de Noronha' else TZ))
    for p in praias:
        pontos.append(dict(tipo='praia', nome=p['name'], rd='praia', lat=p['latitude'], lon=p['longitude'], tz=TZ))
    grade = [(float(y), float(x)) for y in np.linspace(-9.35, -7.35, 6) for x in np.linspace(-41.2, -34.9, 15)]
    for y, x in grade:
        pontos.append(dict(tipo='grade', nome=f'{y:.2f},{x:.2f}', rd='', lat=y, lon=x, tz=TZ))
    falhas = []
    for p in pontos:
        try:
            s = serie_horaria(_met(p['lat'], p['lon']), p['tz'])
            p['serie'] = s
            p['dias'] = [resumo_dia(s, d) for d in dias]
        except Exception as exc:   # ponto sem dado fica fora; nada vira zero
            p['serie'], p['dias'] = {}, [None] * len(dias)
            falhas.append(f"{p['nome']}: {exc}")
    cidades = [p for p in pontos if p['tipo'] == 'cidade']
    if sum(1 for c in cidades if all(c['dias'])) < len(cidades) * 0.8:
        raise RuntimeError(f'dados insuficientes da MET Norway: {falhas[:5]}')
    return dict(pontos=pontos, dias=dias, falhas=falhas,
                coletado=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'))


# ------------------------------------------------------------------ mapa ---
def proj(lon: float, lat: float) -> tuple[float, float]:
    return (lon - LON0) / (LON1 - LON0) * BW, (LAT0 - lat) / (LAT0 - LAT1) * BH


def mapa_base(malha: dict, destaque_rd: str | None = None) -> Image.Image:
    img = Image.new('RGB', (BW, BH), '#0f2433')
    d = ImageDraw.Draw(img)
    for aneis in malha['vizinhas'].values():
        for a in aneis:
            d.polygon([proj(x, y) for x, y in a], fill='#22333e', outline='#3c5160')
    for rd, aneis in malha['regioes'].items():
        cor = '#3a5566' if rd == destaque_rd else '#2d4352'
        for a in aneis:
            d.polygon([proj(x, y) for x, y in a], fill=cor)
    for cod, aneis in malha['municipios'].items():
        if cod == '2605459':
            continue
        for a in aneis:
            d.line([proj(x, y) for x, y in a], fill='#466170', width=1)
    for rd, aneis in malha['regioes'].items():
        for a in aneis:
            d.line([proj(x, y) for x, y in a], fill='#8fb0c2' if rd != destaque_rd else '#ffd479',
                   width=3 if rd != destaque_rd else 5)
    for a in malha['contorno']:
        d.line([proj(x, y) for x, y in a], fill='#e6f2f8', width=5)
    return img


def camada_chuva(base: Image.Image, dados: dict, valores: list[float | None]) -> Image.Image:
    """Chuva prevista interpolada entre pontos MET (não é radar), só dentro de PE."""
    from scipy.interpolate import griddata
    pts = [(p['lon'], p['lat']) for p, v in zip(dados['pontos'], valores)
           if v is not None and p['nome'] != 'Fernando de Noronha']
    vals = [v for p, v in zip(dados['pontos'], valores) if v is not None and p['nome'] != 'Fernando de Noronha']
    if len(pts) < 10:
        return base
    xs = np.linspace(LON0, LON1, 270); ys = np.linspace(LAT0, LAT1, int(270 * BH / BW))
    X, Y = np.meshgrid(xs, ys)
    campo = griddata(np.array(pts), np.array(vals), (X, Y), method='linear')
    niveis = np.array([0, 1, 5, 10, 20, 35, 50, 80])
    cores = np.array([[0, 0, 0], [40, 120, 170], [36, 170, 196], [42, 180, 114], [198, 207, 62],
                      [255, 170, 52], [228, 67, 68], [184, 58, 168]], float)
    a = np.nan_to_num(campo, nan=0.0)
    rgb = np.stack([np.interp(a, niveis, cores[:, c]) for c in range(3)], axis=-1)
    alfa = np.clip((a - 0.5) / 6, 0, 0.72)[..., None]
    lay = Image.fromarray(rgb.astype(np.uint8)).resize((BW, BH), Image.Resampling.BILINEAR)
    al = Image.fromarray((alfa[..., 0] * 255).astype(np.uint8)).resize((BW, BH), Image.Resampling.BILINEAR)
    mask = Image.new('L', (BW, BH), 0)
    md = ImageDraw.Draw(mask)
    malha = carregar_malha()
    for a2 in malha['contorno']:
        md.polygon([proj(x, y) for x, y in a2], fill=255)
    al = Image.fromarray(np.minimum(np.array(al), np.array(mask)))
    out = base.copy(); out.paste(lay, (0, 0), al)
    d = ImageDraw.Draw(out)
    for a2 in malha['contorno']:
        d.line([proj(x, y) for x, y in a2], fill='#e6f2f8', width=5)
    return out


_MALHA = None


def carregar_malha() -> dict:
    global _MALHA
    if _MALHA is None:
        from scripts.pe.malha_ibge import carregar
        _MALHA = carregar()
    return _MALHA


def janela(foco: tuple[float, float] | None, z: float) -> tuple[float, float, float, float]:
    """Recorte do mapa-base (câmera): z=1 mostra PE inteiro."""
    cw, ch = BW / z, BH / z
    if foco is None:
        cx, cy = BW / 2, BH / 2
    else:
        cx, cy = proj(*foco)
    left = float(np.clip(cx - cw / 2, 0, BW - cw)); top = float(np.clip(cy - ch / 2, 0, BH - ch))
    return left, top, cw, ch


def quadro_noronha(im: Image.Image, malha: dict, info: str, ativo: bool, t: float) -> None:
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = FN_BOX
    d.rounded_rectangle(FN_BOX, radius=16, fill='#10283a', outline='#ffd479' if ativo else '#5e7e90',
                        width=4 if ativo else 2)
    txt(d, (x0 + 12, y0 + 8), 'FERNANDO DE NORONHA', 17)
    txt(d, (x0 + 12, y0 + 30), 'UTC-2 · +1 h do Recife', 15, '#a9c2cf', negrito=False)
    anel = malha['municipios'].get('2605459') or []
    bx0, by0, bx1, by1 = x0 + 20, y0 + 52, x1 - 20, y1 - 52
    def p(lon, lat):
        return (bx0 + (lon - FN_LON[0]) / (FN_LON[1] - FN_LON[0]) * (bx1 - bx0),
                by0 + (lat - FN_LAT[0]) / (FN_LAT[1] - FN_LAT[0]) * (by1 - by0))
    for a in anel:
        d.polygon([p(x, y) for x, y in a], fill='#3a5566', outline='#e6f2f8')
    if ativo:
        r = 8 + 4 * (1 + math.sin(t * 5))
        cx, cy = p(-32.42, -3.85)
        d.ellipse((cx - r, cy - r, cx + r, cy + r), outline='#ffd479', width=3)
    txt(d, (x0 + 12, y1 - 40), info, 20, '#ffdc85')


# ----------------------------------------------------------------- vozes ---
def narrar(frases: list[str], quem: list[str]):
    """Kokoro com as vozes de Bia e Bira do Previsão RJ; devolve áudio e tempos."""
    from kokoro_onnx import Kokoro
    from src.previsao.render.characters.kokoro import (estilo, garantir_modelo,
                                                       normalizar_horario_para_voz, resample_44100)
    from src.previsao.render.characters.pipeline import PRESETS
    modelo = Kokoro(*garantir_modelo())
    blocos, limites = [], [0.0]
    for i, (frase, q) in enumerate(zip(frases, quem)):
        pr = PRESETS[q]
        v, sr = modelo.create(normalizar_horario_para_voz(frase), voice=estilo(modelo, pr['voice']),
                              speed=pr['speed'], lang='pt-br')
        v = resample_44100(np.asarray(v, dtype=np.float32), sr)
        minimo = 4.5 if i in (0, len(frases) - 1) else 6.0
        quadros = max(int(math.ceil((len(v) / SR + 0.35) * FPS)), int(minimo * FPS))
        blocos.append(np.pad(v, (0, quadros * (SR // FPS) - len(v))))
        limites.append(limites[-1] + quadros / FPS)
    audio = np.concatenate(blocos)
    return audio, limites


def gravar_wav(caminho: Path, audio: np.ndarray) -> None:
    with wave.open(str(caminho), 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(audio, -1, 1) * 30000).astype(np.int16).tobytes())


def elenco() -> dict:
    import cairosvg
    import sys
    sys.path.insert(0, str(RAIZ / 'hyperframes'))
    from compor import apresentador_svg
    out = {}
    for nome in ('bia', 'bira'):
        fonte_svg = apresentador_svg(nome).strip()
        for k in range(5):
            esc = 0.06 + 0.23 * k
            svg = fonte_svg.replace('id="ap-boca-abre"', f'id="ap-boca-abre" transform="scale(1,{esc})"')
            out[nome, k] = Image.open(io.BytesIO(cairosvg.svg2png(
                bytestring=svg.encode(), output_width=150, output_height=202))).convert('RGBA')
    return out


def legenda_sincronizada(frase: str, frac: float, largura: int = 30) -> list[str]:
    """Trecho da fala que está sendo dito agora (blocos de ~6 palavras)."""
    palavras = frase.split()
    blocos, atual = [], []
    for p in palavras:
        atual.append(p)
        if len(' '.join(atual)) >= largura or p.endswith(('.', '?', '!')):
            blocos.append(' '.join(atual)); atual = []
    if atual:
        blocos.append(' '.join(atual))
    pesos = np.cumsum([len(b) + 1 for b in blocos]) / sum(len(b) + 1 for b in blocos)
    i = int(np.searchsorted(pesos, frac, side='right'))
    i = min(i, len(blocos) - 1)
    return blocos[i:i + 2]


def codificar(saida: Path, wav: Path, total_quadros: int, desenhar) -> None:
    cmd = ['ffmpeg', '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}',
           '-r', str(FPS), '-i', '-', '-i', str(wav), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-b:a', '160k', '-ar', '48000',
           '-t', f'{total_quadros / FPS:.6f}', '-movflags', '+faststart', str(saida)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for q in range(total_quadros):
        proc.stdin.write(desenhar(q).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError('ffmpeg falhou')
    probe = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries',
                       'format=duration:stream=codec_type,width,height', '-of', 'json', str(saida)]))
    assert any(s['codec_type'] == 'video' and s['width'] == 1080 and s['height'] == 1920 for s in probe['streams'])
    assert any(s['codec_type'] == 'audio' for s in probe['streams'])
    assert abs(float(probe['format']['duration']) - total_quadros / FPS) < 0.2


def mm(v: float) -> str:
    if v >= 10 or float(v).is_integer():
        return f'{v:.0f} mm'
    return f'{v:.1f} mm'.replace('.', ',')


def em(nome: str) -> str:
    from src.previsao.geo.preposicao import em_local
    return em_local(nome)
