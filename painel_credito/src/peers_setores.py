# ─────────────────────────────────────────────
# painel_credito/src/peers_setores.py
# Peers e Setores do painel de crédito: retorno, PL e captação dos fundos de cada peer (grupo de pares), com os
# índices de referência do peer, numa data. Roda a consulta peers_setores.sql no DBSX337, grava
# output/peers_setores.html com o template.py e refaz o painel no fim.
#
# Uso (a partir de itau_asset/):
#   python painel_credito/src/peers_setores.py                    (máquina do banco; a data mais recente completa)
#   python painel_credito/src/peers_setores.py --data 30/11/2026
#   python painel_credito/src/peers_setores.py --demo             (dados sintéticos, sem banco)
#
# Escrito sem acesso ao banco: as colunas de retorno que o a.* traz do FUNDOS_DADOS_RETORNO não eram conhecidas. O
# script usa as colunas numéricas dessa tabela (ou as da lista RETORNOS, abaixo) e mostra no terminal quais usou.
# ─────────────────────────────────────────────

import argparse
import math
import numbers
import os
import random
import re
import statistics
import sys
import unicodedata
from datetime import date, datetime, timedelta

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import painel  # noqa: E402
from template import (ITAU_ORANGE, br, data_br, esc, filtros, gravar, kpi, pagina, plural, rs,  # noqa: E402
                      secao, tabela, vazio)

CHAVE = "peers_setores"  # a mesma chave da lista MODULOS do painel.py
CONSULTA = os.path.join(AQUI, "peers_setores.sql")  # a consulta; o filtro da data entra no fim (montar_sql)

# Índices de referência que a consulta põe nos peers: codigo_IAM_1 -> nome na página.
INDICES = {"CDI": "CDI", "IDA-DI": "IDA-DI", "IMA_B": "IMA-B", "IMA_B5": "IMA-B 5",
           "IDA_IPCA_INFRAESTRUTURA": "IDA-IPCA Infraestrutura", "IFIX": "IFIX"}

# Colunas de retorno na página, na ordem: [("coluna", "título")]. Vazia: as colunas numéricas que o a.* traz do
# FUNDOS_DADOS_RETORNO, menos as chaves, com o título pela janela do fim do nome (ret_mtd -> Mês, ret_12m -> 12 meses).
RETORNOS = []
RETORNO_EM_FRACAO = True  # 0,0123 = 1,23%, como os _perc do FUNDOS_DADOS_INDICES; False se já vierem em %
CAPTACAO_UNIDADE = 1  # quantos reais vale 1 na captação (acum_*): 1 em R$, 1e3 em R$ mil, 1e6 em R$ milhões
CASA = ("ITAU",)  # fundos da casa, com a barra laranja: gestor ou nome com um destes textos (sem acento)

# Data padrão: das DATAS_OLHADAS datas mais recentes do FUNDOS_DADOS_RETORNO, a mais recente com pelo menos
# MINIMO_COMPLETA dos fundos com retorno da data mais cheia. A última data pode vir só com os índices e parte dos
# fundos, quando o informe diário da CVM chega depois (a conferir na primeira rodada no banco).
DATAS_OLHADAS = 10
MINIMO_COMPLETA = 0.9

# Colunas da consulta que não são retorno (em minúsculas); a captação vem como fluxo_* (peers_setores.sql).
NAO_RETORNO = {"vl_patrim_liq", "fundo_nome", "prazo", "peer", "peer_macro", "vl_quota", "gestor",
               "codigo_iam_1", "codigo_iam_2", "tipo_iam", "date"}
JANELAS = {"d1": "Dia", "1d": "Dia", "dia": "Dia", "wtd": "Semana", "semana": "Semana", "mtd": "Mês",
           "mes": "Mês", "ytd": "Ano", "ano": "Ano"}


# ── Valores ──────────────────────────────────────────────────────────────────
def numero(v):
    """O valor como float (int, float, Decimal, numpy); None se vazio, NaN ou se não for número."""
    if isinstance(v, bool) or vazio(v) or not isinstance(v, numbers.Number):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(x) or math.isinf(x) else x


def texto(v):
    return None if vazio(v) else str(v).strip()


def sem_acento(s):
    """Maiúsculas sem acento, para comparar e ordenar nomes."""
    return unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().upper()


def soma(valores):
    v = [x for x in valores if x is not None]
    return sum(v) if v else None


def mediana(valores):
    v = [x for x in valores if x is not None]
    return statistics.median(v) if v else None


def titulo_janela(coluna):
    """Título pela janela do fim do nome (ret_mtd -> Mês, acum_12m -> 12 meses); sem janela, o próprio nome."""
    fim = sem_acento(coluna).lower().rsplit("_", 1)[-1]
    if fim in JANELAS:
        return JANELAS[fim]
    m = re.fullmatch(r"(\d+)m", fim)
    if m:
        return "1 mês" if int(m.group(1)) == 1 else f"{int(m.group(1))} meses"
    return coluna


def com_titulos(colunas):
    """[(coluna, título)]; um título repetido (ex.: ret_mtd e excesso_mtd) fica com o nome da coluna."""
    titulos = [titulo_janela(c) for c in colunas]
    return [(c, t if titulos.count(t) == 1 else c) for c, t in zip(colunas, titulos)]


# ── Dados ────────────────────────────────────────────────────────────────────
def montar_sql(filtro):
    """O peers_setores.sql com o filtro da data no fim (filtro: "= '20261130'" ou ">= '20261117'")."""
    with open(CONSULTA, encoding="utf-8-sig") as f:
        consulta = f.read().rstrip().rstrip(";").rstrip()
    return f"{consulta}\nwhere a.date {filtro}\n"


def carregar(data_ref=None, demo=False):
    """(linhas, colunas) da consulta: com data_ref, só essa data; sem, as DATAS_OLHADAS datas mais recentes, para o
    escolher_data() achar a mais recente completa. Sem linhas ou com erro na consulta: ([], [])."""
    if demo:
        return dados_demo(data_ref)
    import pandas as pd
    import sql_connection  # cópia do taxa_media/sql_connection.py nesta pasta (máquina do banco)
    try:
        if data_ref:
            filtro = f"= '{data_ref:%Y%m%d}'"
        else:
            datas = sql_connection.query(f"""
                SELECT TOP {DATAS_OLHADAS} [date]
                FROM FUNDOS_DADOS_RETORNO WITH (NOLOCK)
                WHERE codigo_IAM_2 = 'PM' AND tipo_iam = 'peers_mercado'
                GROUP BY [date]
                ORDER BY [date] DESC""")
            if datas.empty:
                return [], []
            filtro = f">= '{pd.to_datetime(datas.iloc[:, 0]).min():%Y%m%d}'"
        df = sql_connection.query(montar_sql(filtro))
    finally:
        sql_connection.disconnect()
    return df.to_dict("records"), [str(c) for c in df.columns]


def dados_demo(data_ref=None):
    """Linhas inventadas no formato da consulta, em três dias úteis antes de hoje; o mais recente só com os índices e
    um quarto dos fundos, para exercitar a escolha da data. Os peers e os índices de cada um seguem a consulta; as
    colunas de retorno (ret_*, em fração) e as técnicas (id, data_carga), que a detecção dos retornos deixa de fora,
    não."""
    sorteio = random.Random(2026)
    dias, dia = [], date.today()
    while len(dias) < 3:
        dia -= timedelta(days=1)
        if dia.weekday() < 5:
            dias.append(dia)
    janelas = ("wtd", "mtd", "ytd", "3m", "6m", "12m")
    ret_indices = {"CDI": (0.0026, 0.0105, 0.1290, 0.0335, 0.0690, 0.1410),
                   "IDA-DI": (0.0029, 0.0118, 0.1420, 0.0370, 0.0760, 0.1550),
                   "IMA_B": (0.0041, 0.0095, 0.1050, 0.0280, 0.0520, 0.0980),
                   "IMA_B5": (0.0030, 0.0098, 0.1180, 0.0310, 0.0610, 0.1120),
                   "IDA_IPCA_INFRAESTRUTURA": (0.0045, 0.0110, 0.1210, 0.0320, 0.0580, 0.1090),
                   "IFIX": (-0.0031, 0.0082, 0.0650, 0.0120, 0.0310, 0.0520)}
    niveis = {"CDI": 4123.456789, "IDA-DI": 2987.654321, "IMA_B": 10234.5678, "IMA_B5": 9876.5432, "IFIX": 3345.67}
    peers = [("Abertos", "Dual", ("CDI", "IDA-DI"), "CRÉDITO PRIVADO"),
             ("Abertos", "Precision", ("CDI", "IDA-DI"), "HIGH GRADE"),
             ("Abertos", "Infra - Inflação", ("IMA_B", "IDA_IPCA_INFRAESTRUTURA"), "INFRA IPCA"),
             ("Abertos", "Infra - Macro", ("CDI",), "INFRA MACRO"),
             ("Abertos", "Infra - CDI", ("CDI",), "INFRA CDI"),
             ("Abertos", "Prev", ("CDI",), "PREVIDÊNCIA CRÉDITO"),
             ("Listados", "Infra - CDI", ("CDI",), None),
             ("Listados", "Infra - Inflação", ("IMA_B", "IDA_IPCA_INFRAESTRUTURA"), None),
             ("Listados", "RURA", ("CDI",), None),
             ("Listados", "ICRI", ("IMA_B", "IMA_B5"), None),
             ("Listados", "ITRI", ("IFIX",), None),
             ("Listados", "ICDI", ("CDI",), None)]
    gestores = [f"GESTORA DEMO {letra}" for letra in "ABCDEFGH"]
    escala_fluxo = (0.01, 0.03, 0.20, 0.08, 0.12, 0.25)  # captação / PL, desvio por janela
    base, n = [], 0  # (campos, retornos, captação, é índice): iguais nos três dias
    for macro, peer, refs, rotulo in peers:
        for cod in refs:
            base.append(({"VL_PATRIM_LIQ": None, "FUNDO_NOME": cod, "prazo": None, "PEER": peer, "PEER_MACRO": macro,
                          "VL_QUOTA": niveis.get(cod), "gestor": None, "codigo_IAM_1": cod},
                         ret_indices[cod], None, True))
        for i in range(sorteio.randint(4, 8)):
            n += 1
            da_casa = i == 0 and sorteio.random() < 0.6
            if macro == "Abertos":
                codigo = (f"{sorteio.randint(10, 59)}.{sorteio.randint(100, 999)}.{sorteio.randint(100, 999)}"
                          f"/0001-{sorteio.randint(10, 99)}")
                nome = f"{'ITAÚ' if da_casa else 'FUNDO'} DEMO {n:02d} {rotulo} FIC FI"
                prazo, cota = sorteio.choice((0, 1, 30, 60, 90, 180, 360)), round(sorteio.uniform(1, 4), 6)
                pl = math.exp(sorteio.uniform(math.log(50e6), math.log(8e9)))
            else:
                codigo = nome = f"DM{chr(65 + n % 26)}{chr(65 + n // 26)}11"  # ticker inventado
                prazo, cota = None, round(sorteio.uniform(80, 110), 2)
                pl = math.exp(sorteio.uniform(math.log(100e6), math.log(3e9)))
            premio, ruido = sorteio.gauss(0.06, 0.08), 0.03 if peer == "ITRI" else 0.004
            ret = tuple(r * (1 + premio) + sorteio.gauss(0, ruido) * (1 + j)
                        for j, r in enumerate(ret_indices[refs[0]]))
            fluxo = tuple(pl * sorteio.gauss(0.02 * (j > 1), s) for j, s in enumerate(escala_fluxo))
            base.append(({"VL_PATRIM_LIQ": round(pl, 2), "FUNDO_NOME": nome, "prazo": prazo, "PEER": peer,
                          "PEER_MACRO": macro, "VL_QUOTA": cota,
                          "gestor": "ITAU UNIBANCO ASSET MANAGEMENT LTDA." if da_casa else sorteio.choice(gestores),
                          "codigo_IAM_1": codigo}, ret, fluxo, False))
    colunas = (["VL_PATRIM_LIQ", "FUNDO_NOME", "prazo", "PEER", "PEER_MACRO", "VL_QUOTA", "gestor", "id",
                "codigo_IAM_1", "codigo_IAM_2", "tipo_iam", "date"] + [f"ret_{j}" for j in janelas]
               + ["data_carga"] + [f"fluxo_{j}" for j in janelas])
    linhas, ident = [], 0
    for k, dia in enumerate(dias):
        for campos, ret, fluxo, indice in base:
            if k == 0 and not indice and sorteio.random() > 0.25:  # o dia mais recente: um quarto dos fundos
                continue
            ident += 1
            r = dict(campos, id=ident, codigo_IAM_2="PM", tipo_iam="peers_mercado", date=dia,
                     data_carga=datetime(dia.year, dia.month, dia.day, 7) + timedelta(days=1))
            r.update({f"ret_{j}": round(v, 6) for j, v in zip(janelas, ret)})
            r.update({f"fluxo_{j}": None if fluxo is None else round(fluxo[i], 2) for i, j in enumerate(janelas)})
            linhas.append({c: r[c] for c in colunas})
    if data_ref:
        linhas = [r for r in linhas if r["date"] == data_ref]
    return linhas, colunas


def colunas_retorno(colunas, linhas):
    """[(coluna, título)] dos retornos: os de RETORNOS ou, com ela vazia, as colunas numéricas do a.* (as do
    FUNDOS_DADOS_RETORNO), menos as chaves e as de id."""
    por_nome = {c.lower(): c for c in colunas}
    if RETORNOS:
        faltam = [c for c, _ in RETORNOS if c.lower() not in por_nome]
        if faltam:
            print(f"[AVISO] RETORNOS: a consulta não trouxe {', '.join(faltam)}")
        return [(por_nome[c.lower()], t) for c, t in RETORNOS if c.lower() in por_nome]

    def numerica(c):
        valores = [r.get(c) for r in linhas]
        return (any(numero(v) is not None for v in valores)
                and all(vazio(v) or numero(v) is not None for v in valores))

    return com_titulos([c for c in colunas if c.lower() not in NAO_RETORNO and not c.lower().startswith("fluxo_")
                        and not re.search(r"^id$|^id_|_id$", c.lower()) and numerica(c)])


def colunas_fluxo(colunas):
    """[(coluna, título)] da captação: as fluxo_* do peers_setores.sql (acum_* do FUNDOS_DADOS_FLUXOS)."""
    return com_titulos([c for c in colunas if c.lower().startswith("fluxo_")])


def preparar(linhas, colunas, retornos, fluxos):
    """Uma linha da página por linha da consulta (um fundo ou índice num peer), com os campos das tabelas."""
    nome_de = {c.lower(): c for c in colunas}
    casa_sem_acento = [sem_acento(t) for t in CASA]

    def campo(r, nome):
        return r.get(nome_de.get(nome))

    saida = []
    for r in linhas:
        codigo = texto(campo(r, "codigo_iam_1")) or ""
        macro, peer = texto(campo(r, "peer_macro")) or "—", texto(campo(r, "peer")) or "—"
        indice = codigo in INDICES
        nome = INDICES[codigo] if indice else texto(campo(r, "fundo_nome")) or codigo
        gestor = texto(campo(r, "gestor"))
        casa = not indice and any(t in sem_acento(f"{nome} {gestor or ''}") for t in casa_sem_acento)
        pl = numero(campo(r, "vl_patrim_liq"))
        linha = {"fundo": nome, "codigo": codigo, "macro": macro, "peer": peer, "grupo": f"{macro} · {peer}",
                 "gestor": gestor, "prazo": numero(campo(r, "prazo")), "pl_rs": pl,
                 "pl": None if pl is None else pl / 1e6, "cota": numero(campo(r, "vl_quota")),
                 "data": campo(r, "date"), "indice": indice, "casa": casa,
                 "tipo": "Índice" if indice else "Casa" if casa else "Mercado",
                 "destaque": "ref" if indice else "casa" if casa else ""}
        for c, _ in retornos:
            x = numero(r.get(c))
            linha["r:" + c] = None if x is None else x * 100 if RETORNO_EM_FRACAO else x
        for c, _ in fluxos:
            x = numero(r.get(c))
            linha["f:" + c] = None if x is None else x * CAPTACAO_UNIDADE / 1e6
        linha["com_retorno"] = not retornos or any(linha["r:" + c] is not None for c, _ in retornos)
        saida.append(linha)
    return saida


def unificar_peers(linhas):
    """Junta os peers que só diferem em maiúsculas, acentos ou espaços (ex.: PREV no cadastro dos fundos e Prev no
    bloco dos índices): vale o nome dos fundos (o cadastro); sem fundos, o do bloco. Muda as linhas e devolve
    [(nome trocado, nome que ficou)], para o aviso."""
    def chave(r):
        return tuple(re.sub(r"\s+", "", sem_acento(r[c])) for c in ("macro", "peer"))

    nomes = {}
    for r in sorted(linhas, key=lambda r: r["indice"]):  # os fundos primeiro: o nome do cadastro ganha
        nomes.setdefault(chave(r), (r["macro"], r["peer"]))
    trocas = set()
    for r in linhas:
        macro, peer = nomes[chave(r)]
        if (macro, peer) != (r["macro"], r["peer"]):
            trocas.add((r["grupo"], f"{macro} · {peer}"))
            r.update(macro=macro, peer=peer, grupo=f"{macro} · {peer}")
    return sorted(trocas)


def escolher_data(linhas):
    """(data, [(data, fundos com retorno)], da mais recente à mais antiga): a mais recente com MINIMO_COMPLETA dos
    fundos com retorno da data mais cheia; com uma data só (--data), ela."""
    fundos = {}
    for r in linhas:
        com_retorno = fundos.setdefault(r["data"], set())
        if not r["indice"] and r["com_retorno"]:
            com_retorno.add(r["codigo"])
    contagem = [(d, len(fundos[d])) for d in sorted(fundos, reverse=True)]
    maior = max(n for _, n in contagem)
    data = next((d for d, n in contagem if maior and n >= MINIMO_COMPLETA * maior), contagem[0][0])
    return data, contagem


def agrupar(linhas):
    """(chaves, grupos): os peers (macro, peer) em ordem alfabética, Abertos antes de Listados, e as linhas de cada
    um: os índices primeiro, depois os fundos do maior PL para o menor."""
    grupos = {}
    for r in linhas:
        grupos.setdefault((r["macro"], r["peer"]), []).append(r)
    for g in grupos.values():
        g.sort(key=lambda r: (not r["indice"], -(r["pl"] or 0), sem_acento(r["fundo"])))
    return sorted(grupos, key=lambda k: (sem_acento(k[0]), sem_acento(k[1]))), grupos


def relatar(linhas, contagem, data_ref, pedida, retornos, fluxos, chaves, juntados=()):
    """O terminal: as datas olhadas, as colunas usadas e os avisos para conferir."""
    if not pedida:
        print("  Datas olhadas (fundos com retorno):")
        for d, n in contagem:
            print(f"    {data_br(d)}  {n:>5}{'  <- a página' if d == data_ref else ''}")
    unidade = "em fração, mostrados em %" if RETORNO_EM_FRACAO else "já em %"
    print(f"  Retornos ({unidade}): " + (", ".join(f"{c} = {t}" for c, t in retornos) or "nenhum"))
    moeda = {1: "R$", 1e3: "R$ mil", 1e6: "R$ milhões"}.get(CAPTACAO_UNIDADE, f"{CAPTACAO_UNIDADE:g} reais")
    print(f"  Captação (em {moeda}, mostrada em R$ mi): "
          + (", ".join(f"{c} = {t}" for c, t in fluxos) or "nenhuma"))
    fundos = [r for r in linhas if not r["indice"]]
    print(f"  {data_br(data_ref)}: {plural(len({r['codigo'] for r in fundos}), 'fundo')} em "
          f"{plural(len(chaves), 'peer')}, {len({r['codigo'] for r in fundos if r['casa']})} da casa")
    if juntados:
        print("[AVISO] Peers escritos de jeitos diferentes, juntados na página: "
              + "; ".join(f"{trocado} -> {ficou}" for trocado, ficou in juntados))
    if not retornos:
        print("[AVISO] Nenhuma coluna de retorno: ponha as colunas do FUNDOS_DADOS_RETORNO em RETORNOS.")
    for c, _ in retornos:
        m = mediana(abs(r["r:" + c]) for r in fundos if r["r:" + c] is not None)
        if RETORNO_EM_FRACAO and m is not None and m > 100:
            print(f"[AVISO] {c}: mediana de {br(m, 1)}%. Ou os retornos já vêm em % (RETORNO_EM_FRACAO = False), ou "
                  "a coluna não é de retorno (RETORNOS).")
    vistos, repetidas = set(), []
    for r in fundos:
        if (r["grupo"], r["codigo"]) in vistos:
            repetidas.append((r["grupo"], r["codigo"]))
        vistos.add((r["grupo"], r["codigo"]))
    if repetidas:
        print(f"[AVISO] {plural(len(repetidas), 'linha repetida', 'linhas repetidas')} (o mesmo fundo de novo no "
              f"mesmo peer): " + "; ".join(f"{c} em {g}" for g, c in repetidas[:5]))
    sem_pl = len({r["codigo"] for r in fundos if r["pl"] is None})
    if sem_pl:
        print(f"[AVISO] {plural(sem_pl, 'fundo')} sem PL na data (sem cota na CVM, no RT2 ou no FUNDOS_COTAS_PL).")


# ── Página ───────────────────────────────────────────────────────────────────
COL_FUNDO = [("fundo", "Fundo", "longo", "Nome no cadastro ANBIMA (o ticker, nos listados); sem nome, o código"),
             ("codigo", "CNPJ / código", "texto", "codigo_IAM_1: CNPJ, ticker, código interno ou do índice"),
             ("peer", "Peer", "texto", "Grupo de pares (PEER)"),
             ("macro", "Macro", "texto", "PEER_MACRO: Abertos ou Listados"),
             ("gestor", "Gestor", "longo", "Gestor no cadastro ANBIMA")]
COL_PEER = [("peer", "Peer", "texto", "Grupo de pares (PEER)"),
            ("macro", "Macro", "texto", "PEER_MACRO: Abertos ou Listados"),
            ("fundos", "Fundos", "int", "Fundos do peer na data, sem os índices"),
            ("pl", "PL (R$ mi)", "t2", "Soma do PL dos fundos do peer, em R$ milhões")]
COL_PL = ("pl", "PL (R$ mi)", "t2", "VL_PATRIM_LIQ na data, em R$ milhões")
ATTRS = [("grupo", "grupo"), ("macro", "macro"), ("tipo", "tipo"), ("destaque", "destaque")]
ATTRS_PEER = [("filtra", "_filtra"), ("campo", "_campo"), ("valor", "_valor")]  # a linha do peer filtra a tabela
DICA_BUSCA = "Filtrar (fundo, CNPJ, gestor...)"


def linhas_peer(chaves, grupos, retornos, fluxos, tid):
    """Uma linha por peer: fundos e PL somados (cada fundo uma vez), a mediana dos retornos e a soma da captação dos
    fundos; o clique na linha filtra a tabela tid pelo peer."""
    saida = []
    for macro, peer in chaves:
        fundos = list({r["codigo"]: r for r in grupos[(macro, peer)] if not r["indice"]}.values())
        linha = {"peer": peer, "macro": macro, "fundos": len(fundos), "pl": soma(r["pl"] for r in fundos),
                 "indices": ", ".join(dict.fromkeys(r["fundo"] for r in grupos[(macro, peer)] if r["indice"])),
                 "_filtra": tid, "_campo": "grupo", "_valor": f"{macro} · {peer}"}
        for c, _ in retornos:
            linha["r:" + c] = mediana(r["r:" + c] for r in fundos)
        for c, _ in fluxos:
            linha["f:" + c] = soma(r["f:" + c] for r in fundos)
        saida.append(linha)
    return saida


def seletores(linhas, chaves):
    """Os seletores da barra de filtros (peer, macro e tipo), só com os valores que a tabela tem."""
    presentes = {(r["macro"], r["peer"]) for r in linhas}
    tipos = [t for t in ("Casa", "Mercado", "Índice") if any(r["tipo"] == t for r in linhas)]
    return [("grupo", "Peer", [f"{m} · {p}" for m, p in chaves if (m, p) in presentes]),
            ("macro", "Macro", sorted({m for m, _ in presentes}, key=sem_acento)),
            ("tipo", "Tipo", tipos)]


def aba_retorno(linhas, chaves, grupos, retornos, fluxos):
    tid = "tbl-retorno"
    fundos = list({r["codigo"]: r for r in linhas if not r["indice"]}.values())  # cada fundo uma vez
    casa = [r for r in fundos if r["casa"]]
    macros = sorted({m for m, _ in chaves}, key=sem_acento)
    cartoes = [kpi("Peers", str(len(chaves)), " · ".join(f"{sum(k[0] == m for k in chaves)} {m}" for m in macros)),
               kpi("Fundos", br(len(fundos), 0), "sem os índices; cada fundo conta uma vez"),
               kpi("PL dos fundos", rs(soma(r["pl_rs"] for r in fundos)),
                   f"{rs(soma(r['pl_rs'] for r in casa))} da casa" if casa else "")]
    if casa:
        filtra = f' data-filtra="{tid}" data-campo="tipo" data-valor="Casa" role="button" tabindex="0"'
        cartoes.append(kpi("Fundos da casa", str(len(casa)), "clique para ver só eles na tabela", cor=ITAU_ORANGE,
                           extra=filtra))
    col_ret = [(f"r:{c}", t, "pct", f"{c} do FUNDOS_DADOS_RETORNO, em %") for c, t in retornos]
    peers = tabela(linhas_peer(chaves, grupos, retornos, fluxos, tid),
                   COL_PEER + [("indices", "Índices", "texto", "Índices de referência do peer na consulta")]
                   + [(k, t, f, "Mediana dos fundos do peer: " + d) for k, t, f, d in col_ret], attrs=ATTRS_PEER)
    em_ordem = [r for k in chaves for r in grupos[k]]
    colunas = (COL_FUNDO + [("prazo", "Resgate (D+)", "int", "Prazo de resgate (D+n) no cadastro ANBIMA"), COL_PL]
               + col_ret + [("cota", "Cota", "pu", "VL_QUOTA na data: a cota; nos listados, o preço; nos índices, "
                                                   "o número-índice")])
    aviso = ("" if retornos else '<p class="aviso">A consulta não trouxe colunas de retorno do FUNDOS_DADOS_RETORNO '
                                 '(veja RETORNOS no peers_setores.py).</p>')
    return (f'<div class="kpis">{"".join(cartoes)}</div>{aviso}'
            + secao("Peers", peers, "Uma linha por peer: fundos e PL somam os fundos do peer na data, sem os índices; "
                    "os retornos são a mediana dos fundos. Clique numa linha para ver os fundos do peer na tabela de "
                    "baixo; outro clique tira o filtro.")
            + secao("Fundos e índices", filtros(tid, seletores(em_ordem, chaves), dica=DICA_BUSCA)
                    + tabela(em_ordem, colunas, tid, attrs=ATTRS, alta=True),
                    "Cada fundo no seu peer, com os índices de referência do peer em itálico e os fundos da casa com "
                    "a barra laranja. Retornos em %; clique no título de uma coluna para ordenar."))


def aba_captacao(linhas, chaves, grupos, retornos, fluxos):
    if not fluxos:
        return '<p class="aviso">A consulta não trouxe a captação (as colunas fluxo_* do peers_setores.sql).</p>'
    tid = "tbl-captacao"
    fundos = list({r["codigo"]: r for r in linhas if not r["indice"]}.values())
    casa = [r for r in fundos if r["casa"]]
    cartoes = []
    for c, t in fluxos:
        total, da_casa = soma(r["f:" + c] for r in fundos), soma(r["f:" + c] for r in casa)
        cartoes.append(kpi(f"Captação · {t}", rs(None if total is None else total * 1e6),
                           "soma dos fundos" + (f"; {rs(da_casa * 1e6)} da casa" if da_casa is not None else "")))
    col_flu = [(f"f:{c}", t, "t2", f"Captação líquida acumulada ({c}), em R$ milhões") for c, t in fluxos]
    com_fundos = [k for k in chaves if any(not r["indice"] for r in grupos[k])]
    peers = tabela(linhas_peer(com_fundos, grupos, retornos, fluxos, tid),
                   COL_PEER + [(k, t, f, "Soma dos fundos do peer: " + d) for k, t, f, d in col_flu], attrs=ATTRS_PEER)
    em_ordem = [r for k in com_fundos for r in grupos[k] if not r["indice"]]
    return (f'<div class="kpis">{"".join(cartoes)}</div>'
            + secao("Peers", peers, "Captação líquida somada dos fundos do peer em cada janela, em R$ milhões. Clique "
                    "numa linha para ver os fundos do peer na tabela de baixo; outro clique tira o filtro.")
            + secao("Fundos", filtros(tid, seletores(em_ordem, com_fundos), dica=DICA_BUSCA)
                    + tabela(em_ordem, COL_FUNDO + [COL_PL] + col_flu, tid, attrs=ATTRS, alta=True),
                    "Captação líquida acumulada de cada fundo, em R$ milhões; os índices ficam de fora. Clique no "
                    "título de uma coluna para ordenar."))


def aba_sobre(data_ref, contagem, pedida, retornos, fluxos, demo):
    if pedida:
        quando = f"{data_br(data_ref)}, pedida com <code>--data</code>."
    else:
        quando = (f"{data_br(data_ref)}: das {plural(len(contagem), 'data')} mais recentes do FUNDOS_DADOS_RETORNO, a "
                  f"mais recente com pelo menos {MINIMO_COMPLETA:.0%} dos fundos com retorno da data mais cheia. A "
                  "última data pode vir só com os índices e parte dos fundos, quando o informe diário da CVM chega "
                  "depois.")
    itens = [("Consulta", "<code>painel_credito/src/peers_setores.sql</code>, no DBSX337: o FUNDOS_DADOS_RETORNO "
                          "com <code>codigo_IAM_2 = 'PM'</code> e <code>tipo_iam = 'peers_mercado'</code>, em 12 "
                          "blocos. O bloco 1 traz os fundos, com o peer do cadastro (PEER_CE e PEER_CE_MACRO; sem "
                          "cadastro, Dual e Abertos); os blocos 2 a 12 põem os índices de referência em cada peer."),
             ("Data", quando),
             ("PL e cota", "o informe diário da CVM; nos listados, o preço do RT2_AI6_IMM9820_EIF_001 e o PL a esse "
                           "preço; nos fundos internos, o FUNDOS_COTAS_PL. Nome, prazo de resgate e gestor vêm do "
                           "cadastro ANBIMA."),
             ("Retornos", ("as colunas do FUNDOS_DADOS_RETORNO, lidas como fração e mostradas em %"
                           if RETORNO_EM_FRACAO else "as colunas do FUNDOS_DADOS_RETORNO, já em %")
              + "; no quadro dos peers, a mediana dos fundos, sem os índices."),
             ("Captação", "a captação líquida acumulada do FUNDOS_DADOS_FLUXOS em cada janela, em R$ milhões; no "
                          "quadro dos peers, a soma dos fundos."),
             ("Destaques", f"os índices saem em itálico; os fundos da casa (gestor ou nome com "
                           f"{esc(', '.join(CASA))}), com a barra laranja.")]
    if demo:
        itens.insert(0, ("Dados de demonstração", "fundos, gestores, CNPJs, tickers, números e as colunas de retorno "
                                                  "(ret_*) são inventados; só os peers e os índices de cada um seguem "
                                                  "a consulta."))
    lista = "".join(f"<li><b>{esc(titulo)}.</b> {html}</li>" for titulo, html in itens)
    origem = [{"pagina": "Fundo", "consulta": "FUNDO_NOME",
               "obs": "nome no cadastro ANBIMA (o ticker, nos listados); sem nome, o código; nos índices, o nome do "
                      "índice"},
              {"pagina": "CNPJ / código", "consulta": "codigo_IAM_1",
               "obs": "CNPJ, ticker, código interno ou do índice"},
              {"pagina": "Peer e Macro", "consulta": "PEER, PEER_MACRO",
               "obs": "nos fundos, o cadastro (PEER_CE e PEER_CE_MACRO); nos índices, o bloco da consulta"},
              {"pagina": "Gestor", "consulta": "gestor", "obs": "cadastro ANBIMA"},
              {"pagina": "Resgate (D+)", "consulta": "prazo", "obs": "o D+n do cadastro ANBIMA"},
              {"pagina": "PL (R$ mi)", "consulta": "VL_PATRIM_LIQ", "obs": "dividido por 1 milhão"},
              {"pagina": "Cota", "consulta": "VL_QUOTA",
               "obs": "a cota; nos listados, o preço; nos índices, o número-índice"}]
    origem += [{"pagina": f"Retorno: {t}", "consulta": c,
                "obs": "FUNDOS_DADOS_RETORNO" + (", vezes 100" if RETORNO_EM_FRACAO else "")} for c, t in retornos]
    em_reais = "" if CAPTACAO_UNIDADE == 1 else f", vezes {CAPTACAO_UNIDADE:g} (para reais)"
    origem += [{"pagina": f"Captação: {t}", "consulta": c,
                "obs": f"acum_{c.split('_', 1)[-1]} do FUNDOS_DADOS_FLUXOS{em_reais}, dividido por 1 milhão"}
               for c, t in fluxos]
    colunas = [("pagina", "Na página", "texto", "Coluna ou cartão da página"),
               ("consulta", "Na consulta", "texto", "Coluna que a consulta traz"),
               ("obs", "Observação", "longo", "De onde vem e a conta feita")]
    html = secao("Como ler", f'<ul class="lista">{lista}</ul>')
    if not pedida:
        datas = [{"data": d, "n": n, "pagina": "esta página" if d == data_ref else ""} for d, n in contagem]
        html += secao("Datas olhadas", tabela(datas, [("data", "Data", "data", "Data do FUNDOS_DADOS_RETORNO"),
                                                      ("n", "Fundos com retorno", "int",
                                                       "Fundos (sem os índices) com algum retorno na data"),
                                                      ("pagina", "Na página", "texto", "A data desta página")]),
                      "As datas mais recentes que a consulta trouxe e quantos fundos têm retorno em cada uma.")
    return html + secao("Colunas", tabela(origem, colunas), "De onde vem cada coluna da página.")


def data(texto_data):
    """dd/mm/aaaa -> date (o nome aparece na mensagem do argparse: "invalid data value")."""
    return datetime.strptime(texto_data, "%d/%m/%Y").date()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Peers e Setores do painel de crédito: grava output/peers_setores.html")
    ap.add_argument("--data", type=data,
                    help="data de referência, dd/mm/aaaa (padrão: a mais recente com os fundos completos)")
    ap.add_argument("--demo", action="store_true", help="dados sintéticos, sem banco")
    args = ap.parse_args(argv)
    brutas, colunas = carregar(args.data, args.demo)
    if not brutas:
        quando = f" em {data_br(args.data)}" if args.data else ""
        print(f"[ERRO] A consulta não trouxe linhas{quando}. A página anterior foi mantida.")
        return 1
    retornos, fluxos = colunas_retorno(colunas, brutas), colunas_fluxo(colunas)
    todas = preparar(brutas, colunas, retornos, fluxos)
    juntados = unificar_peers(todas)
    data_ref, contagem = escolher_data(todas)
    linhas = [r for r in todas if r["data"] == data_ref]
    chaves, grupos = agrupar(linhas)
    pedida = args.data is not None
    relatar(linhas, contagem, data_ref, pedida, retornos, fluxos, chaves, juntados)
    n_fundos = len({r["codigo"] for r in linhas if not r["indice"]})
    sub = (f"Painel de Crédito &nbsp;|&nbsp; Data: <strong>{data_br(data_ref)}</strong> &nbsp;|&nbsp; "
           f"{plural(n_fundos, 'fundo')} em {plural(len(chaves), 'peer')}")
    if args.demo:
        sub += " &nbsp;|&nbsp; <strong>DADOS DE DEMONSTRAÇÃO</strong>"
    abas = [("retorno", "RETORNO", aba_retorno(linhas, chaves, grupos, retornos, fluxos)),
            ("captacao", "CAPTAÇÃO", aba_captacao(linhas, chaves, grupos, retornos, fluxos)),
            ("sobre", "SOBRE", aba_sobre(data_ref, contagem, pedida, retornos, fluxos, args.demo))]
    fonte = ("Dados de demonstração (--demo)" if args.demo
             else "Consulta painel_credito/src/peers_setores.sql no DBSX337")
    html = pagina("PEERS E SETORES", sub, abas, voltar="index.html",
                  rodape=f"Painel de Crédito &nbsp;|&nbsp; {fonte} &nbsp;|&nbsp; "
                         f"Gerado em {datetime.now():%d/%m/%Y %H:%M}")
    print(f"[OK] {gravar(os.path.join(painel.SAIDA_DIR, CHAVE + '.html'), html)}")
    print(f"[OK] {painel.gerar_painel()[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
