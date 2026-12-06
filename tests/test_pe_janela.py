"""Pausa preventiva de 96 h e bloqueio de simulações."""
from datetime import datetime, timedelta, timezone

import pytest

from src.previsao.publish import janela

T0 = datetime(2026, 12, 7, 18, 0, tzinfo=timezone.utc)


def test_sem_conexao_bloqueia():
    ok, motivo = janela.avaliar('', T0)
    assert not ok and 'IG_CONNECTED_AT' in motivo


def test_dentro_das_96h_bloqueia():
    ok, motivo = janela.avaliar(T0.isoformat(), T0 + timedelta(hours=95, minutes=59))
    assert not ok and '96 h' in motivo


def test_apos_96h_libera():
    assert janela.avaliar(T0.isoformat(), T0 + timedelta(hours=96))[0]


def test_antecipacao_so_com_autorizacao_expressa():
    assert not janela.avaliar(T0.isoformat(), T0 + timedelta(hours=1), 'sim')[0]
    assert janela.avaliar(T0.isoformat(), T0 + timedelta(hours=1), 'autorizada')[0]


def test_simulacao_nunca_publica():
    assert not janela.avaliar(T0.isoformat(), T0 + timedelta(days=30), 'autorizada', '1')[0]


def test_fuso_obrigatorio_e_nao_futuro():
    assert not janela.avaliar('2026-12-07T15:00:00', T0)[0]
    assert not janela.avaliar((T0 + timedelta(days=1)).isoformat(), T0)[0]


def test_create_reel_respeita_a_pausa(monkeypatch):
    from src.previsao.publish import instagram
    monkeypatch.setenv('IG_CONNECTED_AT', datetime.now(timezone.utc).isoformat())
    monkeypatch.delenv('IG_LIBERACAO_ANTECIPADA', raising=False)
    chamadas = []
    monkeypatch.setattr(instagram, 'chamar', lambda *a, **k: chamadas.append(a) or {'id': '1'})
    with pytest.raises(SystemExit):
        instagram.create_reel('https://x/v.mp4', 'legenda @previsaope')
    with pytest.raises(SystemExit):
        instagram.create_story('https://x/v.mp4')
    assert chamadas == []
