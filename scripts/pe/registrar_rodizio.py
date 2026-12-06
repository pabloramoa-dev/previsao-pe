"""Grava a última aparição dos municípios do quadro, depois da publicação.

    python -m scripts.pe.registrar_rodizio output/REEL.json --turno manha
"""
import argparse
import json
from datetime import date

from src.previsao import rodizio


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument('manifesto')
    ap.add_argument('--turno', choices=('manha', 'noite'), required=True)
    ap.add_argument('--origem', default='reel')
    a = ap.parse_args()
    m = json.load(open(a.manifesto, encoding='utf-8'))
    ids = [i for i in m.get('municipios_quadro') or [] if i]
    if not ids:
        raise SystemExit('manifesto sem municipios_quadro')
    quando = date.fromisoformat(str(m.get('data_previsao'))[:10])
    rodizio.registrar(ids, quando, a.turno, a.origem)
    print('registrados:', ', '.join(ids))


if __name__ == '__main__':
    main()
