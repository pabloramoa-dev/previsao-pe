"""Roteiro do alerta (Bia e Bira) a partir da consulta oficial do plantão PE.

Só aviso oficial vigente vira roteiro: o mais grave (vermelho > laranja >
amarelo), até dez municípios nomeados, validade em linguagem natural, fonte
identificada, orientações e 199/193. Aviso vencido ou consulta velha param.
"""
import datetime as dt
import json
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

OUT = Path("output/plantao_pe")
TZ = ZoneInfo("America/Recife")


def roteiro(rel, agora=None):
    agora = agora or dt.datetime.now(TZ)
    if not dt.timedelta(0) <= agora - dt.datetime.fromisoformat(rel["emitido_em"]) <= dt.timedelta(hours=2):
        raise ValueError("Consulta vencida")
    oficiais = [a for a in (rel.get("avisos_oficiais") or [])
                if dt.datetime.fromisoformat(a["fim"]) > agora]
    if not oficiais:
        raise ValueError("Sem aviso oficial vigente: nada a gerar")
    from padrao_alertas import montar as padrao, cartazes
    beats, legenda, lista = padrao(oficiais, "Pernambuco", "@previsaope", agora, TZ)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "LISTA_COMPLETA.txt").write_text(lista, encoding="utf-8")
    fim = min(a["fim"] for a in oficiais)
    fontes = sorted({a["fonte"] for a in oficiais})
    legenda += "\n#PrevisaoPE #Pernambuco #AlertaPE #PrevisaoDoTempo"
    return dict(tipo="alerta", apresenta="bia", validade=fim,
                titulo=beats[0]["dados"]["titulo"].upper(), etiquetas=["AVISO OFICIAL"],
                selo="TESTE · SIMULAÇÃO" if rel.get("simulacao") else "ALERTA", ceu="tempestade", trilha=False, fonte=" / ".join(fontes),
                ticker=["DEFESA CIVIL 199", "BOMBEIROS 193"], falas=cartazes(beats), legenda=legenda,
                simulacao=bool(rel.get("simulacao")))


if __name__ == "__main__":
    rel = json.loads((OUT / "consulta.json").read_text(encoding="utf-8"))
    r = roteiro(rel)
    (OUT / "roteiro.yaml").write_text(yaml.safe_dump(r, allow_unicode=True, sort_keys=False), encoding="utf-8")
    (OUT / "LEGENDA.txt").write_text(r["legenda"], encoding="utf-8")
    print("roteiro pronto:", r["titulo"], "| validade:", r["validade"])
