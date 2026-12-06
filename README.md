# Previsão Pernambuco — @previsaope

Previsão automatizada do tempo para todos os municípios de Pernambuco, em Reels
verticais (1080×1920) com **Bia** e **Bira** conversando — mesmos personagens,
vozes neurais Kokoro e estúdio HyperFrames do Previsão RJ. Gerado do
`pabloramoa-dev/previsao-modelo` (motor do Previsão RJ) e ampliado para PE.

## Cobertura territorial

- **185 localidades**: os 184 municípios + o Distrito Estadual de Fernando de
  Noronha (cadastro do IBGE, código, sede e fuso) — `config/pe_territorio.yaml`.
- **12 Regiões de Desenvolvimento** pela LC estadual 388/2018 com as alterações
  vigentes: **Pombos no Agreste Central** (LC 397/2018) e **Goiana na Mata
  Norte** (LC 426/2020). Noronha também como área própria (UTC-2).
- Litoral pela lista oficial do IBGE (Municípios Defrontantes com o Mar 2024:
  14 em PE); praias com ponto próprio (Porto de Galinhas, Maracaípe, Carneiros,
  Boa Viagem, Forte Orange/Itamaracá, Maria Farinha).
- Regenerar/conferir: `python -m scripts.pe.gerar_territorio [--check]`.
  Testes: `tests/test_pe_territorio.py` (185, sem duplicidade nem ausência).

## Rodízio das cidades

O quadro tem 7 linhas por turno, e **todas as regiões aparecem todo dia**:

| Turno | Regiões no quadro |
| --- | --- |
| 06h (Bira, hoje) | Recife · Região Metropolitana · Mata Norte · Mata Sul · Agreste Setentrional · Agreste Central · Agreste Meridional |
| 18h (Bia, amanhã) | Sertão do Moxotó · Sertão do Pajeú · Sertão de Itaparica · Sertão Central · Sertão do Araripe · São Francisco · Fernando de Noronha |

Em cada região entra a cidade há mais tempo sem aparecer; as cidades de
destaque têm intervalo máximo (`destaques` em `config/estado.yaml`). A última
aparição fica em `data/rodizio_municipios.json`, gravada só depois de o Reel ser
confirmado pela Meta. Simulação de 120 dias em `tests/test_pe_rodizio.py`.
As 185 localidades são coletadas todo dia (workflow **Monitoramento diário**).

## Programação (America/Recife)

| Horário | Workflow | Conteúdo |
| --- | --- | --- |
| todo dia 06h | `reel_manha.yml` | previsão de hoje (Bira) + Stories |
| todo dia 07h e 19h | `extraordinarias.yml` | ocorrências confirmadas por fonte oficial (modo simulação até `EXTRA_MODO=publicar`) |
| todo dia 10h | `alertas_10h.yml` | avisos oficiais vigentes (INMET, Defesa Civil/APAC via IDAP) |
| todo dia 18h | `reel_noite.yml` | previsão de amanhã (Bia) + Stories |
| sexta 18h40 | `especial_fim_de_semana.yml` | praia, viagem, corrida e passeios no sábado e domingo, com mapa |
| domingo 19h | `especial_semana.yml` | evolução de segunda a domingo, com mapa |

Não existem alertas às 11h ou 14h neste canal. Cada horário tem gatilho
principal no cron-job.org (`repository_dispatch`) e reserva no cron do GitHub;
a publicação confere o estado antes (fila, `media_id`, registros em `data/`)
e nunca reenvia às cegas. `resgate_publicacao.yml` cobre turnos perdidos.

## Pausa preventiva de 96 h

Política interna da rede (não é exigência da Meta). Depois que o Health
confirmar a conta `previsaope`, grave a variável `IG_CONNECTED_AT` com a data e
hora (ISO, com fuso). Por 96 h nada é publicado — Reel, Story, alerta, teste ou
recuperação: os vídeos ficam só nos artifacts. Liberação antecipada só com
`IG_LIBERACAO_ANTECIPADA=autorizada`, por decisão do titular. A trava está na
criação do container (`src/previsao/publish/janela.py`), então vale para todos
os workflows. Vídeos de simulação (`PREVISAO_SIMULACAO=1`) nunca publicam.

## Colocar no ar

1. Settings → Actions → General → Workflow permissions: **Read and write**.
2. Variables: `AUTOMATION_ENABLED=true` (gera vídeos; a pausa segura a
   publicação), `EXPECTED_IG_USERNAME=previsaope`, `META_GRAPH_VERSION=v26.0`.
3. Rodar **CI**, **Malha do IBGE** e **Pilotos**; assistir aos MP4.
4. Conectar o @previsaope (conta profissional) pelo fluxo oficial da Meta, app
   próprio ligado ao BM01; Secrets `IG_USER_ID` e `IG_ACCESS_TOKEN` (o titular
   cola os valores). Nunca em código, log ou arquivo.
5. **Health — conexão com a Meta** → `verified` com `previsaope` → gravar
   `IG_CONNECTED_AT`.
6. cron-job.org (fuso America/Recife), POST
   `https://api.github.com/repos/pabloramoa-dev/previsao-pe/dispatches`:
   `reel_manha` 05:20 · `reel_noite` 17:20 · `especial_fim_de_semana` sexta 17:55 ·
   `especial_semana` domingo 18:15 · `alertas` 09:55 · `resgate` 06:40 e 18:40.
7. Após 96 h e validações aprovadas, a publicação sai sozinha.

## Fontes

MET Norway (CC BY 4.0, crédito em toda legenda) para previsão; INMET (CAP) e
Defesa Civil via IDAP (CAP) para avisos; malhas e cadastro do IBGE; leis da
ALEPE. Dado ausente nunca é apresentado como zero.

## Verificações

| Comando | O que confere |
| --- | --- |
| `python -m pytest -q` | motor, roteiro, rodízio, território, alertas, especiais, pausa de 96 h |
| `python -m scripts.validar_estado` | `estado.yaml`, `locais.yaml`, quadro por turno |
| `python -m scripts.pe.gerar_territorio --check` | 185 localidades e 12 RDs |
| `python scripts/isolation_guard.py` | nenhum identificador de outro canal |
