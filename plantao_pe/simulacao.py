"""Gera uma consulta FICTÍCIA para o piloto de alerta quando não há aviso real.

O resultado é marcado `simulacao: true`, o roteiro leva o selo TESTE e o
workflow exporta PREVISAO_SIMULACAO=1 — a trava de publicação recusa o vídeo.
"""
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("America/Recife")


def consulta_simulada(agora=None):
    agora = agora or dt.datetime.now(TZ)
    fim = (agora + dt.timedelta(hours=30)).replace(minute=0, second=0, microsecond=0)
    aviso = dict(tipo="chuva", evento="SIMULAÇÃO — Chuvas Intensas", severidade="Severe",
                 inicio=agora.isoformat(), fim=fim.isoformat(), fonte="TESTE (não é aviso real)",
                 cidades=["Recife", "Olinda", "Jaboatão dos Guararapes", "Paulista", "Cabo de Santo Agostinho",
                          "Ipojuca", "Goiana", "Palmares", "Vitória de Santo Antão", "Escada", "Moreno"],
                 aviso_id="SIMULACAO", url="https://github.com/pabloramoa-dev/previsao-pe",
                 descricao="Simulação de teste do pipeline. Chuva entre 50 e 100 mm/dia.")
    return {"emitido_em": agora.isoformat(), "data": agora.date().isoformat(), "canal": "@previsaope",
            "simulacao": True, "eventos": [aviso], "avisos_oficiais": [aviso], "publicar": True,
            "publicacao_real": False, "fontes": {}, "decisao": "SIMULAÇÃO — bloqueada para publicação"}


if __name__ == "__main__":
    p = Path("output/plantao_pe/consulta.json")
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(consulta_simulada(), ensure_ascii=False, indent=2), encoding="utf-8")
    print("consulta SIMULADA gravada (não publicável)")
