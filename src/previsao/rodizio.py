"""Rodízio persistente dos municípios no quadro do Reel (Previsão PE).

Regras (pedido do titular, 06/12/2026):
* todas as 12 Regiões de Desenvolvimento e Fernando de Noronha aparecem todo
  dia: o quadro da manhã traz o Grande Recife, as Matas e os Agrestes; o da
  noite, os seis Sertões e Noronha (config/estado.yaml, quadro_por_turno);
* em cada região entra a cidade há mais tempo sem aparecer — nenhum
  município fica de fora para sempre;
* as cidades de destaque voltam com mais frequência: cada uma tem um
  intervalo máximo (dias) depois do qual passa na frente das demais;
* a última aparição de cada município fica em data/rodizio_municipios.json,
  gravada só depois de o Reel ser publicado e confirmado (ou à mão).

A escolha é determinística: mesmo estado do arquivo + mesma data e turno =
mesmo quadro, então uma reexecução não muda as cidades.
"""
from __future__ import annotations

import hashlib
import json
import os
from datetime import date, datetime
from pathlib import Path
from typing import Any

from . import estado

RAIZ = Path(__file__).resolve().parents[2]
ARQUIVO = Path(os.environ.get('PREVISAO_RODIZIO_PATH') or RAIZ / 'data' / 'rodizio_municipios.json')


def turno_atual() -> str:
    alvo = os.environ.get('PREVISAO_HORA_ALVO', '').strip()
    hora = int(alvo) if alvo.isdigit() else datetime.now(estado.fuso()).hour
    return 'noite' if hora >= 12 else 'manha'


def ativo() -> bool:
    return bool(estado.carregar().get('rodizio_persistente'))


def ler(caminho: Path | None = None) -> dict[str, Any]:
    p = caminho or ARQUIVO
    try:
        doc = json.loads(p.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        doc = {}
    doc.setdefault('versao', 1)
    doc.setdefault('municipios', {})
    return doc


def destaques() -> dict[str, int]:
    """id -> intervalo máximo em dias entre duas aparições."""
    return {str(k): int(v) for k, v in (estado.carregar().get('destaques') or {}).items()}


def _dias_sem_aparecer(reg: dict[str, Any], mid: str, hoje: date) -> float:
    ultima = (reg.get(mid) or {}).get('ultima')
    if not ultima:
        return float('inf')
    return (hoje - date.fromisoformat(ultima[:10])).days


def _desempate(mid: str, semente: str) -> str:
    return hashlib.sha256(f'{semente}:{mid}'.encode()).hexdigest()


def escolher(regioes, hoje: date | None = None, turno: str | None = None,
             registro: dict[str, Any] | None = None) -> dict[str, str]:
    """{rótulo da região: id do município} para o quadro deste turno."""
    hoje = hoje or datetime.now(estado.fuso()).date()
    turno = turno or turno_atual()
    reg = (registro or ler())['municipios']
    dest = destaques()
    semente = f'{hoje.isoformat()}:{turno}'
    escolha: dict[str, str] = {}
    for rotulo, ids, _ in regioes:
        def chave(mid: str):
            dias = _dias_sem_aparecer(reg, mid, hoje)
            limite = dest.get(mid)
            vencido = limite is not None and dias >= limite
            # 1º destaque vencido; 2º quem está há mais tempo fora; 3º sorteio estável
            return (0 if vencido else 1, -dias if dias != float('inf') else -10**9, _desempate(mid, semente))
        escolha[rotulo] = min(ids, key=chave)
    return escolha


def registrar(ids: list[str], quando: date, turno: str, origem: str,
              caminho: Path | None = None) -> dict[str, Any]:
    p = caminho or ARQUIVO
    doc = ler(p)
    for mid in ids:
        item = doc['municipios'].setdefault(mid, {'vezes': 0})
        item['ultima'] = quando.isoformat()
        item['turno'] = turno
        item['vezes'] = int(item.get('vezes', 0)) + 1
        item['origem'] = origem
    doc['atualizado_em'] = datetime.now(estado.fuso()).isoformat(timespec='seconds')
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')
    return doc


def relatorio(hoje: date | None = None) -> dict[str, Any]:
    """Quem nunca apareceu e quem está há mais tempo fora (para o resumo do Actions)."""
    from . import config
    hoje = hoje or datetime.now(estado.fuso()).date()
    reg = ler()['municipios']
    locs = [l for l in config.load_places()['locations'] if l.get('type') == 'city']
    nunca = sorted(l['name'] for l in locs if l['id'] not in reg)
    fora = sorted(((_dias_sem_aparecer(reg, l['id'], hoje), l['name']) for l in locs if l['id'] in reg),
                  reverse=True)[:10]
    return {'total': len(locs), 'ja_apareceram': len(locs) - len(nunca), 'nunca': nunca,
            'mais_tempo_fora': [{'municipio': n, 'dias': d} for d, n in fora]}
