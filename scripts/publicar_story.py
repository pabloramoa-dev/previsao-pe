"""Publica o MP4 já publicado como Reel também nos Stories, uma vez por turno.

Estado próprio em data/stories_publicados.json, separado da fila do Reel: uma
falha aqui nunca reabre o Reel (que já está 'published' na fila) e uma
reexecução não manda o mesmo Story duas vezes. Antes de recriar, consulta o
registro: se já houver media_id para a chave, não faz nada.

    python -m scripts.publicar_story --video-url URL --chave 2026-12-07-manha
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

ARQ = Path('data/stories_publicados.json')


def ler() -> dict:
    try:
        return json.loads(ARQ.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def gravar(doc: dict) -> None:
    ARQ.parent.mkdir(parents=True, exist_ok=True)
    ARQ.write_text(json.dumps(doc, ensure_ascii=False, indent=1, sort_keys=True) + '\n', encoding='utf-8')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument('--video-url', required=True)
    ap.add_argument('--chave', required=True)
    a = ap.parse_args()
    doc = ler()
    if (doc.get(a.chave) or {}).get('media_id'):
        print('Story já publicado para', a.chave, '— nada a fazer')
        return 0
    if (doc.get(a.chave) or {}).get('status') == 'enviando':
        print('Story em estado incerto para', a.chave, '— não reenvia às cegas; conferir no perfil')
        return 0
    from src.previsao.publish.instagram import create_story, publish, wait_ready
    from src.previsao.publish.meta_guard import exigir_sem_trava
    exigir_sem_trava()
    container = create_story(a.video_url)
    wait_ready(container)
    doc[a.chave] = {'status': 'enviando', 'container': container,
                    'em': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    gravar(doc)
    media_id = publish(container)
    doc[a.chave] = {'status': 'published', 'media_id': media_id,
                    'em': datetime.now(timezone.utc).isoformat(timespec='seconds')}
    gravar(doc)
    print('story_media_id=', media_id)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
