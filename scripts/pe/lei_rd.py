"""Regiões de Desenvolvimento de Pernambuco, conforme a lei estadual vigente.

Fonte: Lei Complementar estadual nº 388, de 27/04/2018 (texto anotado da ALEPE,
legis.alepe.pe.gov.br/texto.aspx?id=37664), com as alterações:
  * LC nº 397, de 30/11/2018 — Pombos sai da Mata Sul (RD 10) e passa ao
    Agreste Central (RD 08);
  * LC nº 426, de 03/04/2020 — Goiana sai da Metropolitana (RD 12) e passa à
    Mata Norte (RD 11).
Fernando de Noronha consta da RD 12 na lei; no canal ele é tratado também
como área própria de cobertura (fuso, mar e turismo diferentes).

Os nomes abaixo são os do texto legal. Quatro diferem da grafia oficial do IBGE
e são mapeados em GRAFIA_IBGE.
"""
LEI = "LC estadual 388/2018 (alterada pelas LC 397/2018 e LC 426/2020)"
FONTE_URL = "https://legis.alepe.pe.gov.br/texto.aspx?id=37664"

RD = {
 "RD01": ("Sertão de Itaparica", "Belém do São Francisco, Carnaubeira da Penha, Floresta, Itacuruba, Jatobá, Petrolândia, Tacaratu"),
 "RD02": ("Sertão do São Francisco", "Afrânio, Cabrobó, Dormentes, Orocó, Petrolina, Santa Maria da Boa Vista, Lagoa Grande"),
 "RD03": ("Sertão do Araripe", "Araripina, Bodocó, Exu, Granito, Ipubi, Moreilândia, Ouricuri, Santa Cruz, Santa Filomena, Trindade"),
 "RD04": ("Sertão Central", "Cedro, Mirandiba, Parnamirim, Salgueiro, São José do Belmonte, Serrita, Terra Nova, Verdejante"),
 "RD05": ("Sertão do Pajeú", "Afogados da Ingazeira, Brejinho, Calumbi, Carnaíba, Flores, Iguaracy, Ingazeira, Itapetim, Quixaba, Santa Cruz da Baixa Verde, Santa Terezinha, São José do Egito, Serra Talhada, Solidão, Tabira, Triunfo, Tuparetama"),
 "RD06": ("Sertão do Moxotó", "Arcoverde, Betânia, Custódia, Ibimirim, Inajá, Manari, Sertânia"),
 "RD07": ("Agreste Meridional", "Águas Belas, Angelim, Bom Conselho, Brejão, Buíque, Caetés, Calçado, Canhotinho, Capoeiras, Correntes, Garanhuns, Iati, Itaíba, Jucati, Jupi, Jurema, Lagoa do Ouro, Lajedo, Palmeirina, Paranatama, Pedra, Saloá, São João, Terezinha, Tupanatinga, Venturosa"),
 "RD08": ("Agreste Central", "Agrestina, Alagoinha, Altinho, Barra de Guabiraba, Belo Jardim, Bezerros, Bonito, Brejo da Madre de Deus, Cachoeirinha, Camocim de São Félix, Caruaru, Cupira, Gravatá, Ibirajuba, Jataúba, Lagoa dos Gatos, Panelas, Pesqueira, Poção, Pombos, Riacho das Almas, Sairé, Sanharó, São Bento do Una, São Caitano, São Joaquim do Monte, Tacaimbó"),
 "RD09": ("Agreste Setentrional", "Bom Jardim, Casinhas, Cumaru, Feira Nova, Frei Miguelinho, João Alfredo, Limoeiro, Machados, Orobó, Passira, Salgadinho, São Vicente Férrer, Santa Cruz do Capibaribe, Santa Maria do Cambucá, Surubim, Taquaritinga do Norte, Toritama, Vertente do Lério, Vertentes"),
 "RD10": ("Mata Sul", "Água Preta, Amaraji, Barreiros, Belém de Maria, Catende, Chã Grande, Cortês, Escada, Gameleira, Jaqueira, Joaquim Nabuco, Maraial, Palmares, Primavera, Quipapá, Ribeirão, Rio Formoso, São Benedito do Sul, São José da Coroa Grande, Sirinhaém, Tamandaré, Vitória de Santo Antão, Xexéu"),
 "RD11": ("Mata Norte", "Aliança, Buenos Aires, Camutanga, Carpina, Chã de Alegria, Condado, Ferreiros, Glória de Goitá, Goiana, Itaquitinga, Itambé, Lagoa do Carro, Lagoa de Itaenga, Macaparana, Nazaré da Mata, Paudalho, Timbaúba, Tracunhaém, Vicência"),
 "RD12": ("Metropolitana", "Abreu e Lima, Araçoiaba, Cabo de Santo Agostinho, Camaragibe, Igarassu, Ipojuca, Itamaracá, Itapissuma, Jaboatão dos Guararapes, Moreno, Olinda, Paulista, Recife, São Lourenço da Mata, Fernando de Noronha"),
}

# grafia da lei -> grafia oficial do IBGE
GRAFIA_IBGE = {"São Caitano": "São Caetano", "Glória de Goitá": "Glória do Goitá",
               "Itamaracá": "Ilha de Itamaracá",
               "São Vicente Férrer": "São Vicente Ferrer"}

# IBGE, Municípios Defrontantes com o Mar 2024 (geoftp.ibge.gov.br, lista .ods):
# os 14 de PE. Rio Formoso e Itapissuma são estuarinos, não defrontantes.
DEFRONTANTES_MAR_IBGE_2024 = {
    2601409, 2602902, 2605459, 2606200, 2606804, 2607208, 2607604,
    2607901, 2609600, 2610707, 2611606, 2613404, 2614204, 2614857,
}
ESTUARINOS = {"Rio Formoso", "Itapissuma"}


def municipios_por_rd() -> dict[str, list[str]]:
    return {k: [GRAFIA_IBGE.get(m.strip(), m.strip()) for m in lista.split(",")]
            for k, (_, lista) in RD.items()}
