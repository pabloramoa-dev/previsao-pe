"""Pausa preventiva de 96 horas depois da conexão com o Instagram.

Política interna da rede (não é exigência da Meta): depois que o @previsaope
for conectado e a identidade confirmada pelo Health, nada é publicado por 96
horas — nem Reel, Story, alerta, teste ou recuperação. Durante a pausa os
vídeos são gerados e ficam só como artifacts do Actions; o que acumulou na
pausa não é publicado depois (os horários seguem para a frente).

Variáveis (Settings -> Variables do repositório):
  IG_CONNECTED_AT          ISO 8601 com fuso, gravado quando o Health deu
                           `verified` (ex.: 2026-12-07T15:20:00-03:00);
  IG_LIBERACAO_ANTECIPADA  `autorizada` só com autorização expressa do titular.

A trava fica no ponto mais baixo (criação do container na Meta), então vale
para todo workflow: manual, resgate, Story, alerta e edição extraordinária.
Vídeos de simulação (PREVISAO_SIMULACAO=1) nunca são publicados.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta, timezone

PAUSA = timedelta(hours=96)


def avaliar(conectado_em: str, agora: datetime, antecipada: str = '',
            simulacao: str = '') -> tuple[bool, str]:
    if simulacao.strip() in ('1', 'true', 'sim'):
        return False, 'vídeo de simulação/teste: publicação bloqueada'
    try:
        conectado = datetime.fromisoformat(conectado_em.strip())
    except (ValueError, AttributeError):
        return False, 'IG_CONNECTED_AT ausente ou inválido: conexão com o Instagram não confirmada'
    if conectado.tzinfo is None:
        return False, 'IG_CONNECTED_AT sem fuso horário'
    if conectado > agora + timedelta(minutes=5):
        return False, 'IG_CONNECTED_AT no futuro'
    libera = conectado + PAUSA
    if agora >= libera:
        return True, f'pausa de 96 h cumprida em {libera.isoformat()}'
    if antecipada.strip().lower() == 'autorizada':
        return True, 'liberação antecipada autorizada pelo titular'
    return False, f'pausa preventiva de 96 h até {libera.isoformat()}'


def exigir_liberacao(agora: datetime | None = None) -> str:
    ok, motivo = avaliar(os.environ.get('IG_CONNECTED_AT', ''),
                         agora or datetime.now(timezone.utc),
                         os.environ.get('IG_LIBERACAO_ANTECIPADA', ''),
                         os.environ.get('PREVISAO_SIMULACAO', ''))
    if not ok:
        raise SystemExit(f'PUBLICAÇÃO BLOQUEADA: {motivo}')
    return motivo


if __name__ == '__main__':
    # Usado pelos workflows: escreve liberada=true|false em GITHUB_OUTPUT.
    ok, motivo = avaliar(os.environ.get('IG_CONNECTED_AT', ''), datetime.now(timezone.utc),
                         os.environ.get('IG_LIBERACAO_ANTECIPADA', ''),
                         os.environ.get('PREVISAO_SIMULACAO', ''))
    print(('liberada: ' if ok else 'bloqueada: ') + motivo)
    saida = os.environ.get('GITHUB_OUTPUT')
    if saida:
        with open(saida, 'a', encoding='utf-8') as f:
            f.write(f"liberada={'true' if ok else 'false'}\n")
