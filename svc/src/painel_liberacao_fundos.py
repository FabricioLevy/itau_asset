"""
Painel Liberação Fundos: painel dinâmico em localhost sobre dbo.svc_fato_cota_dia / svc_fato_evento.

    python painel_liberacao_fundos.py                         -> http://127.0.0.1:8765
    python painel_liberacao_fundos.py --porta 9000 --sem-navegador
    python painel_liberacao_fundos.py --demo                  -> dados sintéticos, sem banco

Abas:
    Resumo        cards e tabela por mesa de gestão.
    Detalhamento  uma linha por data ref. + sistema + fundo; busca, ordenação e exportação CSV.
    Gráficos      KPIs e gráficos do período de detecção escolhido, com estatística descritiva:
                  percentis, curva KDE, curva acumulada por dia, box plot por mesa, média móvel,
                  tendência (MQO), z robusto para valores atípicos e concentração (Gini).
                  Gráficos em SVG/HTML gerados no navegador, sem bibliotecas externas (funciona
                  sem acesso à internet). Cada gráfico tem tooltip e alterna para tabela.

--demo serve fundos/dias sintéticos com a mesma estrutura da consulta, para ver o painel numa
máquina sem acesso ao DBSX337.
"""
import argparse
import base64
import gzip
import json
import os
import random
import threading
import time
import webbrowser
from datetime import date, datetime, timedelta
from decimal import Decimal
from functools import lru_cache
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse


from sql_connection import DB_DEFAULT, get_connection


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOGO_PATH = os.path.normpath(os.path.join(BASE_DIR, "..", "..", "relatorio_template", "input", "logo.png"))


# Gráficos da aba "Gráficos": True = mostra, False = oculta.
MOSTRAR_GRAFICOS = {
    "hora": True,          # Distribuição intradiária: histograma + curva KDE + P50/P90
    "acumulado": True,     # Alterações acumuladas ao longo do dia: último dia × dias anteriores
    "evolucao": True,      # Horário por dia de detecção: mediana e faixa P10–P90 + tendência
    "boxplot": True,       # Horário por mesa (box plot)
    "heat": True,          # Mapa de calor: mesa × hora
    "mesa": True,          # Fundos alterados por mesa (e % dos fundos da mesa)
    "top_fundos": True,    # Top 10 fundos com mais eventos + concentração (Gini)
    "data": True,          # Alterações por data ref. + média móvel, tendência e datas atípicas
    "defasagem": True,     # Defasagem data ref. → detecção (D+n, dias úteis)
    "eventos": True,       # Eventos por fundo/dia
    "campo": True,         # Alterações por campo
    "sistema": True,       # Alterações por sistema
    "transicoes": True,    # Matrizes de transição de STATUS COTA e STATUS BANDA
    "cota": True,          # Variação do valor da cota: histograma + atípicos (z robusto)
    "estatisticas": True,  # Tabela de estatísticas descritivas
}


# Uma linha por data ref. + sistema + fundo da svc_fato_cota_dia, com os eventos detectados desde
# @DATA_DETECCAO. Com mais de um evento do mesmo campo no período, *_anterior é o valor antes do
# primeiro evento e *_novo o valor depois do último (ROW_NUMBER por campo); MAX() sobre texto
# pegaria o maior em ordem alfabética, não o mais recente. n_* contam os eventos de cada campo.
SQL = """
DECLARE @DATA_DETECCAO DATE = ?;
DECLARE @DATA_REF_MIN DATE = ?;
DECLARE @FUNDO VARCHAR(50) = ?;
DECLARE @MESA_GESTAO VARCHAR(100) = ?;
DECLARE @ALTEROU BIT = ?;


;WITH EVT_ORD AS
(
    SELECT
        e.date_ref,
        e.sistema_id,
        e.fundo_id,
        e.detectado_em,
        e.campo,
        e.valor_anterior,
        e.valor_novo,
        ROW_NUMBER() OVER (PARTITION BY e.date_ref, e.sistema_id, e.fundo_id, e.campo
                           ORDER BY e.detectado_em ASC)  AS ordem_asc,
        ROW_NUMBER() OVER (PARTITION BY e.date_ref, e.sistema_id, e.fundo_id, e.campo
                           ORDER BY e.detectado_em DESC) AS ordem_desc
    FROM dbo.svc_fato_evento e WITH (NOLOCK)
    WHERE e.detectado_em >= @DATA_DETECCAO
      AND (@DATA_REF_MIN IS NULL OR e.date_ref >= @DATA_REF_MIN)
),
EVT AS
(
    SELECT
        date_ref,
        sistema_id,
        fundo_id,
        MIN(detectado_em) AS primeira_deteccao,
        MAX(detectado_em) AS detectado_em,
        COUNT(*) AS n_eventos,
        SUM(CASE WHEN campo = 'STATUS_COTA'  THEN 1 ELSE 0 END) AS n_status_cota,
        SUM(CASE WHEN campo = 'STATUS_BANDA' THEN 1 ELSE 0 END) AS n_status_banda,
        SUM(CASE WHEN campo = 'VALOR_COTA'   THEN 1 ELSE 0 END) AS n_cota,
        MAX(CASE WHEN campo = 'STATUS_COTA'  AND ordem_asc  = 1 THEN valor_anterior END) AS status_anterior,
        MAX(CASE WHEN campo = 'STATUS_COTA'  AND ordem_desc = 1 THEN valor_novo     END) AS status_novo,
        MAX(CASE WHEN campo = 'STATUS_BANDA' AND ordem_asc  = 1 THEN valor_anterior END) AS status_banda_anterior,
        MAX(CASE WHEN campo = 'STATUS_BANDA' AND ordem_desc = 1 THEN valor_novo     END) AS status_banda_novo,
        MAX(CASE WHEN campo = 'VALOR_COTA'   AND ordem_asc  = 1 THEN valor_anterior END) AS cota_anterior,
        MAX(CASE WHEN campo = 'VALOR_COTA'   AND ordem_desc = 1 THEN valor_novo     END) AS cota_novo
    FROM EVT_ORD
    GROUP BY
        date_ref,
        sistema_id,
        fundo_id
),
BASE AS
(
    SELECT DISTINCT
        f.date_ref,
        f.sistema_id,
        f.fundo_id
    FROM dbo.svc_fato_cota_dia f WITH (NOLOCK)
    WHERE (@DATA_REF_MIN IS NULL OR f.date_ref >= @DATA_REF_MIN)
),
RESULTADO AS
(
    SELECT
        e.detectado_em,
        e.primeira_deteccao,
        b.date_ref,
        si.codigo AS sistema,
        fu.sigla_sac AS fundo,
        fu.mesa_gestao,
        e.status_anterior,
        e.status_novo,
        e.status_banda_anterior,
        e.status_banda_novo,
        e.cota_anterior,
        e.cota_novo,
        e.n_eventos,
        e.n_status_cota,
        e.n_status_banda,
        e.n_cota,
        CASE
            WHEN e.detectado_em IS NULL THEN 0
            ELSE 1
        END AS alterou
    FROM BASE b
    INNER JOIN dbo.svc_dim_fundo fu WITH (NOLOCK)
        ON fu.fundo_id = b.fundo_id
    INNER JOIN dbo.svc_dim_sistema si WITH (NOLOCK)
        ON si.sistema_id = b.sistema_id
    LEFT JOIN EVT e
        ON e.date_ref = b.date_ref
       AND e.sistema_id = b.sistema_id
       AND e.fundo_id = b.fundo_id
)
SELECT
    detectado_em,
    primeira_deteccao,
    date_ref,
    sistema,
    fundo,
    mesa_gestao,
    status_anterior,
    status_novo,
    status_banda_anterior,
    status_banda_novo,
    cota_anterior,
    cota_novo,
    n_eventos,
    n_status_cota,
    n_status_banda,
    n_cota,
    alterou
FROM RESULTADO
WHERE
    (@FUNDO IS NULL OR fundo = @FUNDO)
    AND (@MESA_GESTAO IS NULL OR mesa_gestao = @MESA_GESTAO)
    AND (@ALTEROU IS NULL OR alterou = @ALTEROU)
ORDER BY
    date_ref DESC,
    detectado_em DESC,
    mesa_gestao,
    fundo,
    sistema
OPTION (RECOMPILE);
"""


SQL_FUNDOS = "SELECT DISTINCT sigla_sac FROM dbo.svc_dim_fundo WITH (NOLOCK) ORDER BY sigla_sac"
SQL_MESAS = ("SELECT DISTINCT mesa_gestao FROM dbo.svc_dim_fundo WITH (NOLOCK) "
             "WHERE mesa_gestao IS NOT NULL ORDER BY mesa_gestao")


DEMO = False  # --demo: dados sintéticos (ver _dados_demo), sem consultar o banco



def _consulta(sql, params=()):
    conn = get_connection(DB_DEFAULT).nova_conexao()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        cols = [c[0] for c in cur.description]
        return [dict(zip(cols, r)) for r in cur.fetchall()]
    finally:
        conn.close()



_cache = {}
_cache_lock = threading.Lock()
CACHE_TTL = 60



def _cacheado(chave, fn):
    agora = time.time()
    with _cache_lock:
        hit = _cache.get(chave)
    if hit and agora - hit[0] < CACHE_TTL:
        return hit[1]
    valor = fn()
    with _cache_lock:
        if len(_cache) > 50:
            _cache.clear()
        _cache[chave] = (time.time(), valor)
    return valor



def _param(q, nome):
    return (q.get(nome, [""])[0] or "").strip() or None



def _data(valor):
    return datetime.strptime(valor, "%Y-%m-%d").date() if valor else None



def _mudou(l, contagem, valor):
    """O campo mudou no fundo/dia? Pela contagem de eventos (n_*); sem ela, pelo valor novo."""
    n = l.get(contagem)
    return bool(n) if n is not None else l.get(valor) is not None



def _resumo(linhas):
    mesas = {}
    for l in linhas:
        nome = l["mesa_gestao"] or "(sem mesa)"
        m = mesas.setdefault(nome, {"mesa": nome, "registros": 0, "com_alteracao": 0})
        m["registros"] += 1
        m["com_alteracao"] += l["alterou"] or 0
    for m in mesas.values():
        m["sem_alteracao"] = m["registros"] - m["com_alteracao"]
        m["pct"] = round(100 * m["com_alteracao"] / m["registros"], 1)
    return {
        "total": len(linhas),
        "com_alteracao": sum(l["alterou"] or 0 for l in linhas),
        "sem_alteracao": sum(1 for l in linhas if not l["alterou"]),
        "fundos": len({l["fundo"] for l in linhas}),
        "status_cota": sum(1 for l in linhas if _mudou(l, "n_status_cota", "status_novo")),
        "status_banda": sum(1 for l in linhas if _mudou(l, "n_status_banda", "status_banda_novo")),
        "cota": sum(1 for l in linhas if _mudou(l, "n_cota", "cota_novo")),
        "mesas": sorted(mesas.values(), key=lambda m: m["mesa"]),
    }



def dados(q):
    data = _data(_param(q, "data")) or date.today()
    data_ref_min = _data(_param(q, "data_ref_min"))
    fundo = _param(q, "fundo")
    mesa = _param(q, "mesa")
    alterou = _param(q, "alterou")
    alterou = int(alterou) if alterou is not None else None
    params = (data, data_ref_min, fundo, mesa, alterou)
    consulta = (lambda: _dados_demo(*params)) if DEMO else (lambda: _consulta(SQL, params))
    linhas = _cacheado(("dados",) + params, consulta)
    return {
        "data_deteccao": data,
        "data_ref_min": data_ref_min,
        "linhas": linhas,
        "resumo": _resumo(linhas),
    }



def opcoes():
    if DEMO:
        universo = _universo_demo(date.today())
        return {"fundos": sorted({l["fundo"] for l in universo}),
                "mesas": sorted({l["mesa_gestao"] for l in universo})}
    return _cacheado("opcoes", lambda: {
        "fundos": [r["sigla_sac"] for r in _consulta(SQL_FUNDOS)],
        "mesas": [r["mesa_gestao"] for r in _consulta(SQL_MESAS)],
    })



def _json_default(o):
    if isinstance(o, (date, datetime)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return float(o)
    raise TypeError(f"{type(o)} nao serializavel")



@lru_cache(maxsize=1)
def _logo_tag():
    if not os.path.exists(LOGO_PATH):
        return ""
    with open(LOGO_PATH, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f'<img src="data:image/png;base64,{b64}" class="logo-img" alt="Itaú">'



# ── --demo: fundos/dias sintéticos com a mesma estrutura da consulta ───────────────────────────
_MESAS_DEMO = (  # mesa, prefixo dos fundos, nº de fundos, horário típico de liberação (h)
    ("Renda Fixa", "RF", 46, 9.0), ("Crédito Privado", "CP", 34, 9.6),
    ("Multimercado", "MM", 28, 10.2), ("Ações", "AC", 24, 10.6), ("Previdência", "PV", 30, 9.3),
    ("Indexados", "IX", 18, 8.6), ("Internacional", "IN", 14, 11.4), ("FIDC", "FD", 12, 12.1),
    ("Imobiliário", "IM", 10, 10.9), ("Exclusivos", "EX", 22, 9.9),
)
_CAMPOS_EVENTO = ("detectado_em", "primeira_deteccao", "status_anterior", "status_novo",
                  "status_banda_anterior", "status_banda_novo", "cota_anterior", "cota_novo",
                  "n_eventos", "n_status_cota", "n_status_banda", "n_cota")



@lru_cache(maxsize=1)
def _universo_demo(hoje):
    """Último evento de cada data ref. + sistema + fundo nos 25 dias úteis até ontem.
    Determinístico (sementes fixas): o mesmo dia gera sempre os mesmos dados."""
    dias, d = [], hoje
    while len(dias) < 25:
        d -= timedelta(days=1)
        if d.weekday() < 5:
            dias.append(d)
    linhas = []
    for mesa, prefixo, n_fundos, hora in _MESAS_DEMO:
        for i in range(n_fundos):
            fundo = f"{prefixo}{i + 1:03d}"
            cota = 1 + random.Random(fundo).random() * 5000
            for dref in reversed(dias):
                nova = cota
                for sistema in (("LZ", "XZ") if i % 3 == 0 else ("LZ",)):
                    r = random.Random(f"{fundo}|{sistema}|{dref}")
                    ddet = dref
                    for _ in range(r.choices((1, 2, 3, 5), (90, 7, 2, 1))[0]):
                        ddet += timedelta(days=3 if ddet.weekday() == 4 else 1)
                    if r.random() < 0.05:
                        minutos = r.uniform(13 * 60, 19 * 60)
                    else:  # cauda à direita: atrasos são mais longos que adiantamentos
                        minutos = (hora - 0.75) * 60 + (dref.toordinal() % 5) * 6 + r.lognormvariate(3.8, 0.55)
                    detectado = datetime.combine(ddet, datetime.min.time()) + timedelta(minutes=round(minutos, 2))
                    n_status = r.choices((1, 2), (85, 15))[0]
                    n_banda = r.choices((0, 1), (12, 88))[0]
                    n_cota = r.choices((0, 1, 2, 3), (8, 78, 11, 3))[0]
                    variacao = r.gauss(0.0003, 0.003) if r.random() > 0.015 else r.gauss(0, 0.05)
                    nova = cota * (1 + variacao)
                    n_eventos = n_status + n_banda + n_cota
                    detectado = detectado.replace(microsecond=0)
                    linhas.append({
                        "detectado_em": detectado,
                        "primeira_deteccao": detectado - timedelta(minutes=round(r.uniform(5, 120)))
                        if n_eventos > 1 else detectado,
                        "date_ref": dref, "sistema": sistema, "fundo": fundo, "mesa_gestao": mesa,
                        "status_anterior": None if r.random() < 0.08 else "Pendente",
                        "status_novo": r.choices(("Enviada FY", "Validada", "Em Análise", "Rejeitada"),
                                                 (88, 7, 3, 2))[0],
                        "status_banda_anterior": "Bloqueada" if n_banda else None,
                        "status_banda_novo": r.choices(("Liberada", "Fora da Banda"), (93, 7))[0]
                        if n_banda else None,
                        "cota_anterior": f"{cota:.8f}" if n_cota else None,
                        "cota_novo": f"{nova:.8f}" if n_cota else None,
                        "n_eventos": n_eventos, "n_status_cota": n_status,
                        "n_status_banda": n_banda, "n_cota": n_cota,
                    })
                cota = nova
    return linhas



def _dados_demo(data, data_ref_min, fundo, mesa, alterou):
    """Aplica os filtros da consulta ao universo sintético: o fundo/dia "alterou" se o último
    evento foi detectado a partir de `data` e já aconteceu (o dia de hoje fica parcial)."""
    agora = datetime.now()
    sem_evento = dict.fromkeys(_CAMPOS_EVENTO)
    saida = []
    for l in _universo_demo(date.today()):
        if ((data_ref_min and l["date_ref"] < data_ref_min) or (fundo and l["fundo"] != fundo)
                or (mesa and l["mesa_gestao"] != mesa)):
            continue
        visto = int(data <= l["detectado_em"].date() and l["detectado_em"] <= agora)
        if alterou is None or alterou == visto:
            saida.append({**l, "alterou": 1} if visto else {**l, **sem_evento, "alterou": 0})
    saida.sort(key=lambda l: (l["date_ref"], l["detectado_em"] or datetime.min), reverse=True)
    return saida



CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Segoe UI', Arial, sans-serif; background: #f0f3fa; color: #1a1a2e; }
.hdr { background: #000D3C; padding: 24px 40px 0; }
.hdr::after { content: ''; display: block; height: 4px; background: #EC7000; margin-top: 20px; }
.hdr-inner { display: flex; align-items: center; justify-content: space-between; gap: 20px; }
.hdr h1 { color: #fff; font-size: 1.7rem; font-weight: 700; letter-spacing: .06em; }
.hdr .sub { color: #aaaaaa; font-size: .88rem; margin-top: 5px; }
.hdr .sub strong { color: #fff; }
.brand { display: flex; align-items: center; gap: 12px; }
.brand span { color: #aaaaaa; font-size: 2.1rem; font-weight: 700; letter-spacing: .04em; white-space: nowrap; }
.logo-img { height: 52px; width: auto; object-fit: contain; }
.demo { background: #EC7000; color: #fff; text-align: center; font-weight: 700; font-size: .8rem;
        padding: 6px 16px; letter-spacing: .04em; }
.nav-wrapper { position: sticky; top: 0; z-index: 100; box-shadow: 0 3px 10px rgba(0,0,0,.09); }
.nav-main { background: #000D3C; padding: 0 40px; display: flex; align-items: center; overflow-x: auto; }
.main-btn { padding: 13px 28px; background: none; border: none; border-bottom: 3px solid transparent;
            color: #aaaaaa; font-weight: 700; font-size: .88rem; letter-spacing: .06em;
            cursor: pointer; transition: all .18s; white-space: nowrap; font-family: inherit; }
.main-btn:hover { color: #fff; }
.main-btn.active { color: #fff; border-bottom-color: #EC7000; }
.content { padding: 28px 40px 50px; }
.pane { display: none; animation: fadeIn .2s; transition: opacity .2s; }
.pane.active { display: block; }
body.carregando .pane { opacity: .55; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: none; } }
.aba-title { font-size: 1rem; font-weight: 700; color: #EC7000; margin-bottom: 14px;
             text-transform: uppercase; letter-spacing: .08em; }


.filtros { display: flex; flex-wrap: wrap; gap: 14px; align-items: flex-end; background: #fff; border-radius: 10px;
           padding: 14px 18px; margin-bottom: 24px; box-shadow: 0 2px 12px rgba(0,0,0,.08); }
.filtros label { display: flex; flex-direction: column; gap: 4px; font-size: .72rem; color: #555;
                 text-transform: uppercase; letter-spacing: .06em; font-weight: 600; }
.filtros input, .filtros select { padding: 7px 10px; border: 1.5px solid #e0e0e0; border-radius: 8px;
                                  font-size: .85rem; font-family: inherit; min-width: 170px; outline: none; }
.filtros input:focus, .filtros select:focus { border-color: #EC7000; box-shadow: 0 0 0 3px #EC700022; }
.filtros label.auto { flex-direction: row; align-items: center; gap: 6px; text-transform: none;
                      letter-spacing: 0; font-size: .8rem; align-self: center; cursor: pointer; }
.filtros label.auto input { min-width: 0; width: 15px; height: 15px; accent-color: #EC7000; }
.btn { padding: 8px 16px; border: none; border-radius: 8px; background: #000D3C; color: #fff; font-weight: 700;
       font-size: .8rem; letter-spacing: .05em; cursor: pointer; font-family: inherit; }
.btn.sec { background: #fff; color: #000D3C; border: 1.5px solid #000D3C; }
.btn:hover { opacity: .88; }
.status { font-size: .8rem; color: #555; align-self: center; margin-left: auto; }
.status.erro { color: #c0392b; font-weight: 600; }
.presets { display: inline-flex; border: 1.5px solid #e0e0e0; border-radius: 8px; overflow: hidden; }
.presets button { border: 0; border-right: 1px solid #e0e0e0; background: #fff; padding: 7px 12px; font: inherit;
                  font-size: .78rem; font-weight: 600; color: #000D3C; cursor: pointer; }
.presets button:last-child { border-right: 0; }
.presets button:hover { background: #fff1dc; }
.presets button.ativo { background: #000D3C; color: #fff; }


.cards { display: flex; gap: 14px; flex-wrap: wrap; margin-bottom: 24px; }
.card { background: #fff; border-radius: 10px; padding: 14px 18px; min-width: 150px; flex: 1;
        box-shadow: 0 2px 12px rgba(0,0,0,.08); }
.card-lbl { font-size: .72rem; color: #aaaaaa; text-transform: uppercase; letter-spacing: .06em;
            font-weight: 600; margin-bottom: 5px; }
.card-val { font-size: 1.15rem; font-weight: 700; line-height: 1.2; }


.bloco { margin-bottom: 28px; }
.bloco-titulo { font-size: .9rem; font-weight: 700; color: #000D3C; text-transform: uppercase;
                letter-spacing: .05em; margin-bottom: 10px; }
.search-box { margin-bottom: 12px; padding: 8px 16px; border: 1.5px solid #e0e0e0; border-radius: 8px;
              font-size: .85rem; width: 300px; max-width: 100%; outline: none; transition: border .2s; }
.search-box:focus { border-color: #EC7000; box-shadow: 0 0 0 3px #EC700022; }
.det-barra { display: flex; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
.tbl-wrap { overflow-x: auto; border-radius: 10px; box-shadow: 0 2px 16px rgba(0,0,0,.10); max-height: 70vh; overflow-y: auto; }
.exp-table { border-collapse: collapse; width: 100%; font-size: .83rem; background: #fff; min-width: 700px; }
.exp-table thead tr { background: #000D3C; position: sticky; top: 0; z-index: 1; }
.exp-table th { color: #fff; font-weight: 600; padding: 11px 14px; white-space: nowrap; text-align: center;
                cursor: pointer; user-select: none; border-right: 1px solid #ffffff1a; }
.exp-table th:hover { background: #112070; }
.exp-table th.asc::after  { content: ' ▲'; font-size: .6em; opacity: .8; }
.exp-table th.desc::after { content: ' ▼'; font-size: .6em; opacity: .8; }
.exp-table td { padding: 9px 14px; text-align: center; border-bottom: 1px solid #e0e0e0;
                border-right: 1px solid #e0e0e0; white-space: nowrap; font-variant-numeric: tabular-nums; }
.exp-table td:first-child { text-align: left; font-weight: 600; }
.exp-table td:last-child, .exp-table th:last-child { border-right: none; }
.exp-table tbody tr:nth-child(even) { background: #eaf0fb; }
.exp-table tbody tr:hover { background: #d6e4ff !important; }
.exp-table.mini { font-size: .78rem; min-width: 0; }
.exp-table.mini th, .exp-table.mini td { padding: 6px 10px; }
.tbl-wrap.mini { max-height: 440px; box-shadow: none; border: 1px solid #e6e8ee; }
.com-alteracao { background: #fff1dc !important; }
.com-alteracao:hover { background: #ffe0b0 !important; }
.vazio { padding: 20px; color: #555; font-style: italic; }
.nota-tabela { font-size: .8rem; color: #555; margin-top: 10px; }


/* ── aba Gráficos ── */
.kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px; margin-bottom: 20px; }
.kpi { background: #fff; border-radius: 10px; padding: 12px 16px; box-shadow: 0 2px 12px rgba(0,0,0,.08);
       border-top: 3px solid #000D3C; min-width: 0; }
.kpi-lbl { font-size: .7rem; color: #6f6e78; text-transform: uppercase; letter-spacing: .06em; font-weight: 600; }
.kpi-val { font-size: 1.55rem; font-weight: 600; color: #1a1a2e; margin-top: 4px; line-height: 1.15; }
.kpi-sub { font-size: .74rem; color: #6f6e78; margin-top: 3px; line-height: 1.35; }
.kpi-delta { font-size: .74rem; font-weight: 600; margin-top: 5px; line-height: 1.35; }
.kpi-delta.bom { color: #006300; }
.kpi-delta.ruim { color: #d03b3b; }
.grid2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); grid-auto-flow: row dense; gap: 20px; }
.chart-card { background: #fff; border-radius: 10px; padding: 16px 18px 14px; min-width: 0;
              box-shadow: 0 2px 12px rgba(0,0,0,.08); }
.chart-card.wide { grid-column: 1 / -1; }
.card-cab { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; margin-bottom: 8px; }
.chart-card h3 { font-size: .85rem; color: #000D3C; text-transform: uppercase; letter-spacing: .05em; }
.chart-card .desc { font-size: .74rem; color: #6f6e78; margin-top: 3px; line-height: 1.4; }
.tbl-toggle { flex: none; padding: 4px 10px; border: 1px solid #d5d8e0; border-radius: 6px; background: #fff;
              color: #000D3C; font: inherit; font-size: .72rem; font-weight: 600; cursor: pointer; }
.tbl-toggle:hover { border-color: #EC7000; }
.tbl-toggle[aria-pressed="true"] { background: #000D3C; color: #fff; border-color: #000D3C; }
.g-tabela { display: none; }
.ver-tabela .g-corpo { display: none; }
.ver-tabela .g-tabela { display: block; }
.chart-card .nota { font-size: .78rem; color: #3d3d4a; margin-top: 10px; line-height: 1.55; }
.chart-card .nota:empty { display: none; }
.chart-card .nota b { color: #1a1a2e; }
.legenda { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: .74rem; color: #52514e; margin: 2px 0 6px; }
.legenda span { display: inline-flex; align-items: center; gap: 6px; }
.legenda i { display: inline-block; flex: none; }
.lg-barra { width: 10px; height: 10px; border-radius: 3px; background: var(--c); }
.lg-linha { width: 16px; height: 3px; border-radius: 2px; background: var(--c); }
.lg-faixa { width: 16px; height: 10px; border-radius: 2px; background: var(--c); opacity: .25; }
.lg-tracejada { width: 16px; border-top: 2px dashed var(--c); }
.svg { display: block; max-width: 100%; height: auto; overflow: visible; font-family: 'Segoe UI', Arial, sans-serif; }
.svg .grid { stroke: #e8e9ee; stroke-width: 1; shape-rendering: crispEdges; }
.svg .base { stroke: #c3c2b7; stroke-width: 1; shape-rendering: crispEdges; }
.svg .axis { font-size: 11px; fill: #6f6e78; font-variant-numeric: tabular-nums; }
.svg .axis.forte, .svg .axis.valor { fill: #1a1a2e; font-weight: 600; }
.svg .axis.rot { fill: #3d3d4a; }
.svg .axis.alerta { fill: #d03b3b; font-size: 12px; font-weight: 700; }
.svg .linha { fill: none; stroke-width: 2; stroke-linejoin: round; stroke-linecap: round; pointer-events: none; }
.svg .linha.fina { stroke-width: 1.25; }
.svg .linha.grossa { stroke-width: 2.5; }
.svg .tendencia { stroke: #52514e; stroke-width: 1.5; stroke-dasharray: 6 4; fill: none; pointer-events: none; }
.svg .ref { stroke: #1a1a2e; stroke-opacity: .5; stroke-width: 1; pointer-events: none; }
.svg .ref.acento { stroke: #EC7000; stroke-opacity: 1; stroke-width: 1.5; }
.svg .ponto { stroke: #fff; stroke-width: 2; pointer-events: none; }
.svg .ponto.vazado { fill: #fff; stroke: #1c5cab; }
.svg .haste { stroke: #52514e; stroke-width: 1.2; }
.svg .mediana { stroke: #1a1a2e; stroke-width: 2.5; }
.svg .atipico { fill: none; stroke: #6f6e78; stroke-width: 1; }
.svg .hit, .svg .hit-row { fill: transparent; }
.svg .cross, .svg .cross-line, .svg .cross-dot { pointer-events: none; }
.svg .cross-line { stroke: #1a1a2e; stroke-opacity: .35; stroke-width: 1; }
.svg .cross-dot { stroke: #fff; stroke-width: 2; }
.svg [data-tip] { outline: none; }
.svg g.realce .hit-row, .svg g:focus-visible .hit-row, .svg g.realce .hit, .svg g:focus-visible .hit { fill: rgba(0,13,60,.05); }
.svg g.realce path, .svg g:focus-visible path { opacity: .82; }
.tip { position: fixed; z-index: 1000; pointer-events: none; background: #fff; color: #1a1a2e;
       border: 1px solid rgba(11,11,11,.1); border-radius: 8px; box-shadow: 0 6px 24px rgba(0,13,60,.16);
       padding: 8px 11px; font-size: .78rem; max-width: 340px; }
.tip[hidden] { display: none; }
.tip-t { color: #6f6e78; font-size: .72rem; font-weight: 600; margin-bottom: 4px; }
.tip-l { display: flex; align-items: center; gap: 7px; line-height: 1.6; white-space: nowrap; }
.tip-l b { font-variant-numeric: tabular-nums; }
.tip-l span { color: #52514e; }
.tip-k { width: 12px; height: 3px; border-radius: 2px; flex: none; }
.heat-wrap { overflow-x: auto; }
.heat { border-collapse: separate; border-spacing: 2px; font-size: .74rem; width: 100%; font-variant-numeric: tabular-nums;
        table-layout: fixed; }
.heat th { color: #6f6e78; font-weight: 600; padding: 4px 2px; text-align: center; white-space: nowrap; }
.heat td { padding: 6px 3px; text-align: center; border-radius: 3px; min-width: 28px; }
.heat td.zero { background: #f4f5f8; }
.heat th, .heat td { overflow: hidden; text-overflow: ellipsis; }
.heat .rot { text-align: left; white-space: nowrap; font-weight: 600; padding-right: 10px; color: #3d3d4a; }
.calor-wrap { overflow-x: auto; }
.calor { border-collapse: separate; border-spacing: 0; table-layout: fixed; font-size: 11px; font-variant-numeric: tabular-nums; }
.calor th, .calor td { height: 22px; padding: 0 2px; text-align: center; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.calor thead th { height: 26px; background: #000D3C; background-clip: padding-box; border-bottom: 2px solid #fff;
                  color: #fff; font-weight: 600; cursor: default; }
.calor thead th:first-child { border-radius: 6px 0 0 6px; }
.calor thead th:last-child { border-radius: 0 6px 6px 0; }
.calor thead th.realce { background: #112070; }
.calor .rot { text-align: left; padding: 0 6px 0 8px; }
.calor tbody th.rot { font-size: 11.5px; font-weight: 600; color: #3d3d4a; }
.calor td { border: 1px solid #fff; border-radius: 4px; background-clip: padding-box; font-weight: 600; }
.calor td.z { background: #f3f4f7; }
.calor td.realce { box-shadow: inset 0 0 0 2px #1a1a2e; }
.calor .tot { text-align: right; padding: 0 6px 0 4px; }
.calor tbody td.tot { font-size: 11.5px; font-weight: 700; color: #1a1a2e; }
.calor-leg { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: .72rem; color: #6f6e78; margin-top: 8px; }
.calor-leg .calor-sw { width: 14px; height: 10px; border-radius: 2px; background: #f3f4f7; box-shadow: inset 0 0 0 1px #e3e5ea; }
.calor-leg .calor-sw + span { margin-right: 10px; }
.calor-faixa { display: inline-flex; gap: 2px; }
.calor-faixa i { display: block; width: 14px; height: 10px; border-radius: 2px; }
.matrizes { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 22px; }
.matriz h4 { font-size: .78rem; color: #000D3C; margin-bottom: 6px; text-transform: uppercase; letter-spacing: .04em; }
.matriz .nota-m { font-size: .76rem; color: #3d3d4a; margin-top: 6px; }
.mudo { color: #6f6e78; font-weight: 400; text-transform: none; letter-spacing: 0; }
.atipicos-titulo { font-size: .8rem; font-weight: 700; color: #d03b3b; margin: 14px 0 6px; }
@media (max-width: 900px) { .grid2 { grid-template-columns: minmax(0, 1fr); } }


.footer { background: #fff; border-top: 3px solid #000D3C; padding: 16px 40px; font-size: .78rem;
          color: #aaaaaa; font-style: italic; text-align: center; }


@media (max-width: 720px) {
  .hdr, .nav-main, .content, .footer { padding-left: 16px; padding-right: 16px; }
  .brand span { display: none; }
}
"""


JS = r"""
'use strict';
let seq = 0;
const $ = id => document.getElementById(id);


// ════════════════════════════════════════════ formatação
function esc(s) {
  return String(s == null ? '' : s).replace(/[&<>"']/g, ch => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'}[ch]));
}
function c(t, v) { return {t: t == null ? '' : String(t), v: v}; }
function fmtData(iso) {
  if (!iso) return '';
  const [d, h] = String(iso).split('T');
  const [y, m, dd] = d.split('-');
  return dd + '/' + m + '/' + y + (h ? ' ' + h.slice(0, 8) : '');
}
const _nf = {};
function fmtNum(n, casas = 0) {
  if (n == null || !isFinite(n)) return '—';
  const f = _nf[casas] || (_nf[casas] = new Intl.NumberFormat('pt-BR', {minimumFractionDigits: casas, maximumFractionDigits: casas}));
  return f.format(n);
}
const _nfCompacto = new Intl.NumberFormat('pt-BR', {notation: 'compact', maximumFractionDigits: 1});
const _nfCota = new Intl.NumberFormat('pt-BR', {maximumFractionDigits: 10});
const fmtEixo = n => Math.abs(n) >= 10000 ? _nfCompacto.format(n) : fmtNum(n, Number.isInteger(n) ? 0 : 1);
const fmtInt = n => n == null || !isFinite(n) ? '—' : fmtNum(n, Number.isInteger(n) ? 0 : 2);
const fmtPct = (x, casas = 1) => x == null || !isFinite(x) ? '—' : fmtNum(x, casas) + '%';
const casasVar = x => { const a = Math.abs(x); return a >= 10 ? 1 : a >= 1 ? 2 : a >= 0.1 ? 3 : 4; };
const fmtVar = (x, casas) => x == null || !isFinite(x) ? '—' : (x > 0 ? '+' : '') + fmtNum(x, casas ?? casasVar(x)) + '%';
const fmtCota = v => { const n = numero(v); return n == null ? (v == null ? '' : String(v)) : _nfCota.format(n); };
function fmtHora(m) {
  if (m == null || !isFinite(m)) return '—';
  const t = Math.round(m);
  return String(Math.floor(t / 60)).padStart(2, '0') + ':' + String(t % 60).padStart(2, '0');
}
function fmtDur(m) {
  if (m == null || !isFinite(m)) return '—';
  const t = Math.round(Math.abs(m)), h = Math.floor(t / 60), mm = t % 60;
  return (m < 0 ? '−' : '') + (h ? h + 'h' + (mm ? String(mm).padStart(2, '0') : '') : mm + ' min');
}
const DIAS_SEM = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];
const isoDe = d => d.getFullYear() + '-' + String(d.getMonth() + 1).padStart(2, '0') + '-' + String(d.getDate()).padStart(2, '0');
function dataDe(iso) { const [y, m, d] = iso.slice(0, 10).split('-').map(Number); return new Date(y, m - 1, d, 12); }
const diaSemana = iso => DIAS_SEM[dataDe(iso).getDay()];
const fmtDiaCurto = iso => iso ? iso.slice(8, 10) + '/' + iso.slice(5, 7) : '';
const hojeIso = () => isoDe(new Date());
function minutosAgora() { const d = new Date(); return d.getHours() * 60 + d.getMinutes() + d.getSeconds() / 60; }
function minutosDoDia(iso) { const p = iso.slice(11, 19).split(':').map(Number); return (p[0] || 0) * 60 + (p[1] || 0) + (p[2] || 0) / 60; }
function msDe(iso) {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number), p = iso.slice(11, 19).split(':').map(Number);
  return Date.UTC(y, m - 1, d, p[0] || 0, p[1] || 0, p[2] || 0);
}
function diasUteis(d0, d1) {  // dias úteis de d0 até d1: seg-sex, sem feriados
  const a = dataDe(d0), b = dataDe(d1);
  let n = 0;
  while (a < b) { a.setDate(a.getDate() + 1); if (a.getDay() % 6) n++; }
  return n;
}
function proxDiaUtil(iso) { const d = dataDe(iso); do d.setDate(d.getDate() + 1); while (!(d.getDay() % 6)); return isoDe(d); }
function numero(v) {  // cota em texto: aceita 1234.5678, 1.234,5678 e 1,5
  if (v == null || v === '') return null;
  if (typeof v === 'number') return isFinite(v) ? v : null;
  let s = String(v).trim().replace(/\s/g, '');
  if (s.includes(',')) s = s.includes('.') && s.lastIndexOf('.') > s.lastIndexOf(',') ? s.replace(/,/g, '') : s.replace(/\./g, '').replace(',', '.');
  const n = Number(s);
  return s !== '' && isFinite(n) ? n : null;
}


// ════════════════════════════════════════════ estatística
const Est = {
  quantil(ord, p) {  // ord em ordem crescente; interpolação linear (PERCENTIL.INC do Excel)
    const n = ord.length;
    if (!n) return NaN;
    const h = (n - 1) * p, i = Math.floor(h), j = Math.min(i + 1, n - 1);
    return ord[i] + (h - i) * (ord[j] - ord[i]);
  },
  mediana(xs) { return Est.quantil(xs.slice().sort((a, b) => a - b), 0.5); },
  resumo(xs) {
    const v = xs.filter(x => x != null && isFinite(x)).sort((a, b) => a - b), n = v.length;
    if (!n) return null;
    let soma = 0;
    for (const x of v) soma += x;
    const media = soma / n;
    let m2 = 0, m3 = 0, m4 = 0;
    for (const x of v) { const d = x - media, d2 = d * d; m2 += d2; m3 += d2 * d; m4 += d2 * d2; }
    const dp = n > 1 ? Math.sqrt(m2 / (n - 1)) : 0;
    // DISTORÇÃO e CURT do Excel (amostrais; curtose = excesso sobre a normal)
    const assim = n > 2 && dp > 0 ? n / ((n - 1) * (n - 2)) * m3 / dp ** 3 : NaN;
    const curt = n > 3 && dp > 0 ? n * (n + 1) / ((n - 1) * (n - 2) * (n - 3)) * m4 / dp ** 4 - 3 * (n - 1) ** 2 / ((n - 2) * (n - 3)) : NaN;
    const q = p => Est.quantil(v, p), mediana = q(0.5);
    const mad = Est.quantil(v.map(x => Math.abs(x - mediana)).sort((a, b) => a - b), 0.5);
    return {n, media, dp, min: v[0], p05: q(0.05), p10: q(0.1), q1: q(0.25), mediana, q3: q(0.75),
            p90: q(0.9), p95: q(0.95), max: v[n - 1], iqr: q(0.75) - q(0.25), mad, assim, curt, ord: v};
  },
  // z robusto (Iglewicz e Hoaglin): 0,6745·(x − mediana)/MAD; com MAD = 0 usa o desvio absoluto médio
  zRobusto(xs) {
    const r = Est.resumo(xs);
    if (!r) return () => 0;
    if (r.mad > 0) return x => 0.6745 * (x - r.mediana) / r.mad;
    const dam = r.ord.reduce((s, x) => s + Math.abs(x - r.mediana), 0) / r.n;
    return dam > 0 ? x => (x - r.mediana) / (1.253314 * dam) : () => 0;
  },
  regressao(xs, ys) {  // mínimos quadrados: y = a + b·x
    const n = xs.length;
    if (n < 2) return null;
    let sx = 0, sy = 0;
    for (let i = 0; i < n; i++) { sx += xs[i]; sy += ys[i]; }
    const mx = sx / n, my = sy / n;
    let sxx = 0, sxy = 0, syy = 0;
    for (let i = 0; i < n; i++) { const dx = xs[i] - mx, dy = ys[i] - my; sxx += dx * dx; sxy += dx * dy; syy += dy * dy; }
    if (!sxx) return null;
    const b = sxy / sxx;
    return {a: my - b * mx, b, r2: syy ? sxy * sxy / (sxx * syy) : 0};
  },
  silverman(r) { return 0.9 * (Math.min(r.dp, r.iqr / 1.34) || r.dp) * Math.pow(r.n, -0.2); },
  gini(xs) {
    const v = xs.filter(x => x > 0).sort((a, b) => a - b), n = v.length;
    if (n < 2) return NaN;
    let s = 0, sp = 0;
    v.forEach((x, i) => { s += x; sp += (i + 1) * x; });
    return 2 * sp / (n * s) - (n + 1) / n;
  },
};
function criarKde(xs, h) {  // densidade por minuto × n (kernel gaussiano), agrupando por minuto
  const cont = new Map();
  for (const x of xs) { const k = Math.round(x); cont.set(k, (cont.get(k) || 0) + 1); }
  const pts = [...cont], k = 1 / (h * Math.sqrt(2 * Math.PI));
  return t => { let y = 0; for (const [m, n] of pts) { const z = (t - m) / h; if (z > -6 && z < 6) y += n * Math.exp(-0.5 * z * z); } return y * k; };
}
function contarAte(ord, t) { let lo = 0, hi = ord.length; while (lo < hi) { const m = (lo + hi) >> 1; if (ord[m] <= t) lo = m + 1; else hi = m; } return lo; }
function contar(itens, chave) { const m = new Map(); for (const i of itens) { const k = chave(i); m.set(k, (m.get(k) || 0) + 1); } return m; }
function topo(mapa, n) { return Array.from(mapa, ([label, v]) => ({label, v})).sort((a, b) => b.v - a.v).slice(0, n); }
function agrupar(itens, chave) { const m = new Map(); for (const i of itens) { const k = chave(i); let a = m.get(k); if (!a) m.set(k, a = []); a.push(i); } return m; }
const mesaDe = l => l.mesa_gestao || '(sem mesa)';
const mudou = (l, n, v) => l[n] != null ? l[n] > 0 : l[v] != null;
const SEP = '\u0001';


// ════════════════════════════════════════════ tooltip e crosshair
const TIPS = new Map(), CROSS = new Map();
let tipSeq = 0;
function tip(conteudo) { const k = 'k' + (++tipSeq); TIPS.set(k, conteudo); return ` data-tip="${k}"`; }
const tipEl = document.createElement('div');
tipEl.className = 'tip';
tipEl.setAttribute('role', 'tooltip');
tipEl.hidden = true;
document.body.appendChild(tipEl);
function mostrarTip(cont, x, y) {
  tipEl.replaceChildren();
  if (cont.t) { const d = document.createElement('div'); d.className = 'tip-t'; d.textContent = cont.t; tipEl.appendChild(d); }
  for (const [valor, rotulo, cor] of cont.l || []) {
    const r = document.createElement('div'), k = document.createElement('i'), b = document.createElement('b'), s = document.createElement('span');
    r.className = 'tip-l'; k.className = 'tip-k';
    if (cor) k.style.background = cor; else k.style.visibility = 'hidden';
    b.textContent = valor; s.textContent = rotulo;
    r.append(k, b, s);
    tipEl.appendChild(r);
  }
  tipEl.hidden = false;
  const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
  let left = x + 14, top = y + 14;
  if (left + w > innerWidth - 8) left = x - w - 14;
  if (top + h > innerHeight - 8) top = y - h - 14;
  tipEl.style.left = Math.max(8, left) + 'px';
  tipEl.style.top = Math.max(8, top) + 'px';
}
function esconderTip() { tipEl.hidden = true; }
// crosshair: xs = posições (px) em ordem crescente; cada série desenha um ponto na posição escolhida
function cruz(id, xs, series, conteudo, y0, y1) {
  CROSS.set(id, {
    mover(px) {
      let lo = 0, hi = xs.length - 1;
      while (lo < hi) { const m = (lo + hi) >> 1; if (xs[m] < px) lo = m + 1; else hi = m; }
      const i = lo > 0 && Math.abs(xs[lo - 1] - px) <= Math.abs(xs[lo] - px) ? lo - 1 : lo;
      const g = document.getElementById(id);
      if (!g) return null;
      g.style.display = '';
      const ln = g.firstElementChild;
      ln.setAttribute('x1', xs[i]); ln.setAttribute('x2', xs[i]);
      const dots = g.querySelectorAll('circle');
      series.forEach((s, k) => {
        const y = s.ys[i], d = dots[k];
        if (y == null || !isFinite(y)) { d.style.display = 'none'; return; }
        d.style.display = ''; d.setAttribute('cx', xs[i]); d.setAttribute('cy', y);
      });
      return conteudo(i);
    },
    limpar() { const g = document.getElementById(id); if (g) g.style.display = 'none'; },
  });
  return `<g class="cross" id="${id}" style="display:none"><line x1="0" x2="0" y1="${y0}" y2="${y1}" class="cross-line"/>` +
    series.map(s => `<circle r="4.5" fill="${s.cor}" class="cross-dot"/>`).join('') + '</g>';
}
function ligarInteracao(raiz) {
  let marca = null;
  const soltar = () => { if (marca) marca.classList.remove('realce'); marca = null; };
  const limpar = () => { esconderTip(); soltar(); CROSS.forEach(cr => cr.limpar()); };
  raiz.addEventListener('pointermove', e => {
    const alvo = e.target.closest('[data-cross]');
    if (alvo) {
      soltar();
      const cr = CROSS.get(alvo.dataset.cross), svg = alvo.ownerSVGElement, m = svg && svg.getScreenCTM();
      if (!cr || !m) return;
      const p = new DOMPoint(e.clientX, e.clientY).matrixTransform(m.inverse());
      const cont = cr.mover(p.x);
      if (cont) mostrarTip(cont, e.clientX, e.clientY);
      return;
    }
    CROSS.forEach(cr => cr.limpar());
    const t = e.target.closest('[data-tip]');
    if (!t) { esconderTip(); soltar(); return; }
    if (marca !== t) { soltar(); marca = t; t.classList.add('realce'); }
    mostrarTip(TIPS.get(t.dataset.tip) || {}, e.clientX, e.clientY);
  });
  raiz.addEventListener('pointerleave', limpar);
  raiz.addEventListener('focusin', e => {
    const t = e.target.closest('[data-tip]');
    if (!t) return;
    const r = t.getBoundingClientRect();
    mostrarTip(TIPS.get(t.dataset.tip) || {}, r.left + Math.min(r.width, 260) / 2, r.top + r.height / 2);
  });
  raiz.addEventListener('focusout', limpar);
}


// ════════════════════════════════════════════ peças de SVG
const COR = {serie: '#1c5cab', acento: '#EC7000', cinza: '#c9c8c0', tinta: '#1a1a2e', tinta2: '#52514e', critico: '#d03b3b'};
// rampa sequencial azul (magnitude) e rampa ordinal de 5 passos (validadas: tom único, claridade monotônica)
const RAMPA = ['#cde2fb', '#b7d3f6', '#9ec5f4', '#86b6ef', '#6da7ec', '#5598e7', '#3987e5', '#2a78d6', '#256abf', '#1c5cab', '#184f95', '#104281', '#0d366b'];
const RAMPA_TEXTO_BRANCO = 5;  // a partir deste passo o texto dentro da célula fica branco (contraste APCA)
const ORDINAL = ['#86b6ef', '#5598e7', '#2a78d6', '#1c5cab', '#104281'];
const f1 = v => Math.round(v * 10) / 10;
const _cv = document.createElement('canvas').getContext('2d');
function largTexto(s, px = 11, peso = 400) { _cv.font = `${peso} ${px}px "Segoe UI", Arial, sans-serif`; return _cv.measureText(String(s)).width; }
function encurtar(s, max, px = 11) {
  s = String(s);
  if (largTexto(s, px) <= max) return s;
  let lo = 0, hi = s.length;
  while (lo < hi) { const m = (lo + hi + 1) >> 1; if (largTexto(s.slice(0, m) + '…', px) <= max) lo = m; else hi = m - 1; }
  return s.slice(0, lo) + '…';
}
function svgAbre(w, h, rotulo) { return `<svg class="svg" width="${w}" height="${h}" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(rotulo)}">`; }
function txt(x, y, s, o = {}) {
  return `<text x="${f1(x)}" y="${f1(y)}" class="${o.cls || 'axis'}"${o.anc ? ` text-anchor="${o.anc}"` : ''}>${esc(s)}</text>`;
}
function txtDentro(x, y, s, anc, W, cls = 'axis forte') {  // rótulo que não sai do SVG
  const w = largTexto(s, 11, 600);
  if (anc === 'end' && x - w < 2) anc = 'start';
  else if (anc === 'start' && x + w > W - 2) anc = 'end';
  else if (anc === 'middle') x = Math.min(Math.max(x, w / 2 + 2), W - w / 2 - 2);
  return txt(x + (anc === 'end' ? -5 : anc === 'start' ? 5 : 0), y, s, {anc, cls});
}
function escala(d0, d1, r0, r1) { const k = d1 === d0 ? 0 : (r1 - r0) / (d1 - d0); return v => r0 + (v - d0) * k; }
function ticks(min, max, alvo = 4, inteiro = true) {
  if (!(max > min)) max = min + 1;
  const bruto = (max - min) / alvo, mag = Math.pow(10, Math.floor(Math.log10(bruto))), n = bruto / mag;
  let passo = (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * mag;
  if (inteiro) passo = Math.max(1, Math.round(passo));
  const ini = Math.floor(min / passo) * passo, t = [];
  for (let k = 0; k < 60; k++) { const v = +(ini + k * passo).toFixed(10); t.push(v); if (v >= max - 1e-9) break; }
  return t;
}
function casasPasso(tk) { return tk.length < 2 ? 2 : Math.max(0, Math.min(6, -Math.floor(Math.log10(Math.abs(tk[1] - tk[0])) + 1e-9))); }
function gradeY(tk, y, x0, x1, fmt = fmtEixo) {
  return tk.map((v, i) => `<line x1="${x0}" x2="${x1}" y1="${f1(y(v))}" y2="${f1(y(v))}" class="${i ? 'grid' : 'base'}"/>` +
    txt(x0 - 6, y(v) + 4, fmt(v), {anc: 'end'})).join('');
}
function eixoHoras(m0, m1, x, yb, pw, grade = 0) {  // grade > 0: linhas verticais até essa altura
  const pxH = pw * 60 / (m1 - m0), passo = [1, 2, 3, 4, 6].find(p => p * pxH >= 36) || 6;
  let s = '';
  for (let h = Math.ceil(m0 / 60); h * 60 <= m1; h++) {
    if (h % passo) continue;
    const xv = f1(x(h * 60));
    if (grade) s += `<line x1="${xv}" x2="${xv}" y1="${grade}" y2="${yb}" class="grid"/>`;
    s += `<line x1="${xv}" x2="${xv}" y1="${yb}" y2="${yb + 4}" class="base"/>` + txt(xv, yb + 16, String(h).padStart(2, '0') + 'h', {anc: 'middle'});
  }
  return s;
}
function barraV(x, y, w, h, r = 4) {  // coluna com ponta arredondada (4px) e base reta
  if (!(h > 0) || !(w > 0)) return '';
  r = Math.min(r, w / 2, h);
  const b = f1(y + h);
  return `M${f1(x)},${b}V${f1(y + r)}A${r},${r} 0 0 1 ${f1(x + r)},${f1(y)}H${f1(x + w - r)}A${r},${r} 0 0 1 ${f1(x + w)},${f1(y + r)}V${b}Z`;
}
function barraH(x, y, w, h, r = 4) {
  if (!(h > 0) || !(w > 0)) return '';
  r = Math.min(r, h / 2, w);
  return `M${f1(x)},${f1(y)}H${f1(x + w - r)}A${r},${r} 0 0 1 ${f1(x + w)},${f1(y + r)}V${f1(y + h - r)}A${r},${r} 0 0 1 ${f1(x + w - r)},${f1(y + h)}H${f1(x)}Z`;
}
function legenda(itens) {
  return '<div class="legenda">' + itens.map(([r, cor, tipo]) => `<span><i class="lg-${tipo || 'barra'}" style="--c:${cor}"></i>${esc(r)}</span>`).join('') + '</div>';
}
function corSeq(fr) {
  const i = Math.max(0, Math.min(RAMPA.length - 1, Math.round(fr * (RAMPA.length - 1))));
  return [RAMPA[i], i >= RAMPA_TEXTO_BRANCO ? '#ffffff' : '#1a1a2e'];
}
function tabelaHtml(cabs, linhas) {
  if (!linhas.length) return '<p class="vazio">Sem dados</p>';
  const head = cabs.map(t => `<th onclick="sortTable(this)" title="Clique para ordenar">${esc(t)}</th>`).join('');
  const corpo = linhas.map(l => '<tr>' + l.map(x => {
    const o = x !== null && typeof x === 'object' ? x : c(x);
    return `<td${o.v !== undefined && o.v !== null ? ` data-v="${esc(o.v)}"` : ''}>${esc(o.t)}</td>`;
  }).join('') + '</tr>').join('');
  return `<div class="tbl-wrap mini"><table class="exp-table mini"><thead><tr>${head}</tr></thead><tbody>${corpo}</tbody></table></div>`;
}
function vazio(msg = 'Sem alterações no período e filtros escolhidos.') { return {html: `<p class="vazio">${esc(msg)}</p>`}; }
function colunasFixas(rotulos, n, ultima = 0, minCol = 34) {  // 1ª coluna do tamanho do maior rótulo, n colunas iguais
  const primeira = Math.ceil(Math.min(230, Math.max(80, ...rotulos.map(r => largTexto(r, 12, 600)))) + 18);
  return {col: `<colgroup><col style="width:${primeira}px">${'<col>'.repeat(n)}${ultima ? `<col style="width:${ultima}px">` : ''}</colgroup>`,
          min: primeira + ultima + n * minCol};
}
function barrasH(itens, W, rotulo) {  // barras horizontais com rótulo à esquerda e valor na ponta
  if (!itens.length) return '<p class="vazio">Sem dados</p>';
  const rowH = 28, esp = 14, H = itens.length * rowH + 4;
  const Lw = Math.min(W * 0.4, 260, Math.max(48, ...itens.map(i => largTexto(i.rotulo) + 12)));
  const Rw = Math.max(...itens.map(i => largTexto(i.txt, 11, 600))) + 12;
  const max = Math.max(1, ...itens.map(i => i.v)), x = escala(0, max, Lw, Math.max(Lw + 40, W - Rw));
  let s = svgAbre(W, H, rotulo);
  itens.forEach((it, k) => {
    const y0 = 2 + k * rowH, yc = y0 + rowH / 2, w = Math.max(0, x(it.v) - Lw);
    s += `<g${tip(it.tip)} tabindex="0"><rect x="0" y="${y0}" width="${W}" height="${rowH}" class="hit-row"/>` +
      txt(Lw - 8, yc + 4, encurtar(it.rotulo, Lw - 12), {anc: 'end', cls: 'axis rot'}) +
      (it.v > 0 ? `<path d="${barraH(Lw, yc - esp / 2, Math.max(2, w), esp)}" fill="${it.cor || COR.serie}"/>` : '') +
      txt(Lw + w + 6, yc + 4, it.txt, {cls: 'axis valor'}) + '</g>';
  });
  return s + `<line x1="${f1(Lw)}" x2="${f1(Lw)}" y1="0" y2="${H}" class="base"/></svg>`;
}
function colunas(itens, W, rotulo) {  // poucas colunas, cada uma com valor e % em cima
  const H = 240, P = {t: 38, b: 30, l: 8, r: 8}, pw = W - P.l - P.r, ph = H - P.t - P.b;
  const max = Math.max(1, ...itens.map(i => i.v)), bw = pw / itens.length, larg = Math.min(24, bw - 2);
  const y = escala(0, max, P.t + ph, P.t);
  let s = svgAbre(W, H, rotulo) + `<line x1="${P.l}" x2="${P.l + pw}" y1="${P.t + ph}" y2="${P.t + ph}" class="base"/>`;
  itens.forEach((it, i) => {
    const xc = P.l + (i + 0.5) * bw;
    s += `<g${tip(it.tip)} tabindex="0"><rect x="${f1(P.l + i * bw)}" y="0" width="${f1(bw)}" height="${H}" class="hit"/>` +
      (it.v ? `<path d="${barraV(xc - larg / 2, y(it.v), larg, y(0) - y(it.v))}" fill="${it.cor || COR.serie}"/>` : '') +
      txt(xc, y(it.v) - 20, it.txt, {anc: 'middle', cls: 'axis valor'}) + txt(xc, y(it.v) - 7, it.sub, {anc: 'middle'}) +
      txt(xc, P.t + ph + 16, it.rotulo, {anc: 'middle', cls: 'axis rot'}) + '</g>';
  });
  return s + '</svg>';
}


// ════════════════════════════════════════════ gráficos
// Cada gráfico recebe o contexto (alterações do período) e a largura em px; devolve
// {html, nota, tabela: [cabeçalhos, linhas]} — a tabela é a versão acessível/copiável do gráfico.
function contexto(L, universo) {
  const mins = L.map(l => l._min), est = Est.resumo(mins);
  const dias = Array.from(agrupar(L, l => l._dia), ([dia, ls]) => ({dia, ord: ls.map(l => l._min).sort((a, b) => a - b)}))
    .sort((a, b) => a.dia < b.dia ? -1 : 1);
  let dom = [0, 1440];
  if (est) {  // horas cheias que cobrem os dados, com no mínimo 4 h
    let a = Math.floor(est.min / 60) * 60, b = Math.min(1440, Math.floor(est.max / 60) * 60 + 60);
    while (b - a < 240 && (a > 0 || b < 1440)) { if (a > 0) a -= 60; if (b - a < 240 && b < 1440) b += 60; }
    dom = [a, b];
  }
  // data ref. "completa": o dia útil seguinte (quando a cota costuma sair) está inteiro no período de
  // detecção. As de antes do início só têm reprocessamentos; a de ontem, com hoje em andamento, está parcial.
  const hoje = hojeIso(), ini = dias.length ? dias[0].dia : '', fim = dias.length ? dias[dias.length - 1].dia : '';
  const completa = d => { const p = proxDiaUtil(d); return !!ini && p >= ini && (fim === hoje ? p < fim : p <= fim); };
  return {L, universo, mins, est, dias, dom, temEventos: L.some(l => l.n_eventos != null), hoje, completa};
}


function grafHora(ctx, W) {
  const r = ctx.est, [m0, m1] = ctx.dom, span = m1 - m0;
  const bin = span <= 360 ? 15 : span <= 900 ? 30 : 60, nb = Math.ceil(span / bin);
  const cont = new Array(nb).fill(0);
  for (const m of ctx.mins) cont[Math.min(nb - 1, Math.max(0, Math.floor((m - m0) / bin)))]++;
  const banda = r.n >= 5 ? Math.min(60, Math.max(10, Est.silverman(r))) : null;  // minutos
  const kde = banda ? criarKde(ctx.mins, banda) : null;
  const passoG = Math.max(1, span / 320), grade = [];
  for (let t = m0; t <= m1 + 1e-9; t += passoG) grade.push(t);
  const curva = kde ? grade.map(t => kde(t) * bin) : [];  // na escala das barras: n·largura·densidade
  const H = 300, P = {t: 26, r: 16, b: 32, l: 46}, pw = W - P.l - P.r, ph = H - P.t - P.b;
  const tk = ticks(0, Math.max(1, ...cont, ...curva)), yMax = tk[tk.length - 1];
  const x = escala(m0, m1, P.l, P.l + pw), y = escala(0, yMax, P.t + ph, P.t), bw = pw / nb;
  let s = svgAbre(W, H, 'Distribuição intradiária das alterações') + gradeY(tk, y, P.l, P.l + pw);
  cont.forEach((v, i) => { if (v) s += `<path d="${barraV(P.l + i * bw + 1, y(v), Math.max(1, bw - 2), y(0) - y(v))}" fill="${COR.serie}"/>`; });
  if (kde) s += `<path d="M${grade.map((t, i) => f1(x(t)) + ',' + f1(y(curva[i]))).join('L')}" class="linha" stroke="${COR.acento}"/>`;
  for (const [rot, v, anc] of [['P50', r.mediana, 'end'], ['P90', r.p90, 'start']]) {
    const xv = f1(x(v));
    s += `<line x1="${xv}" x2="${xv}" y1="${P.t - 8}" y2="${P.t + ph}" class="ref"/>` + txtDentro(x(v), P.t - 12, `${rot} ${fmtHora(v)}`, anc, W);
  }
  s += eixoHoras(m0, m1, x, P.t + ph, pw);
  let acum = 0;
  const acums = cont.map(v => acum += v), xs = cont.map((_, i) => P.l + (i + 0.5) * bw);
  const kc = cont.map((_, i) => kde ? kde(m0 + (i + 0.5) * bin) * bin : null);
  const faixa = i => `${fmtHora(m0 + i * bin)}–${fmtHora(m0 + (i + 1) * bin)}`;
  s += cruz('cr-hora', xs, kde ? [{cor: COR.acento, ys: kc.map(v => y(v))}] : [], i => ({t: faixa(i), l: [
    [fmtNum(cont[i]), 'alterações', COR.serie],
    [fmtPct(100 * acums[i] / r.n), `acumulado (${fmtNum(acums[i])})`],
    ...(kde ? [[fmtNum(kc[i], 1), 'curva KDE', COR.acento]] : [])]}), P.t, P.t + ph);
  s += `<rect class="hit" data-cross="cr-hora" x="${P.l}" y="${P.t}" width="${pw}" height="${ph}"/></svg>`;
  let pico = null;
  if (kde) { let k = 0; curva.forEach((v, i) => { if (v > curva[k]) k = i; }); pico = grade[k]; }
  const assim = !isFinite(r.assim) ? '' : r.assim > 0.5 ? 'cauda à direita: alterações tardias' : r.assim < -0.5 ? 'cauda à esquerda' : 'aproximadamente simétrica';
  const nota = [pico != null && `Pico da curva: <b>${fmtHora(pico)}</b>`, `Mediana: <b>${fmtHora(r.mediana)}</b>`, `P90: <b>${fmtHora(r.p90)}</b>`,
    `Média: <b>${fmtHora(r.media)}</b> ± ${fmtDur(r.dp)} (DP)`, `Intervalo interquartil (P25–P75): ${fmtHora(r.q1)}–${fmtHora(r.q3)}`,
    assim && `Assimetria ${fmtNum(r.assim, 2)} (${assim})`].filter(Boolean).join(' · ');
  const leg = legenda([[`Alterações por faixa de ${bin} min`, COR.serie, 'barra'], ...(kde ? [[`Curva KDE (banda de ${fmtNum(banda)} min)`, COR.acento, 'linha']] : [])]);
  return {html: leg + s, nota, tabela: [['Faixa', 'Alterações', '% do total', '% acumulado'],
    cont.map((v, i) => [faixa(i), c(fmtNum(v), v), c(fmtPct(100 * v / r.n), v), c(fmtPct(100 * acums[i] / r.n), acums[i])])]};
}


function grafAcumulado(ctx, W) {
  const [m0, m1] = ctx.dom, grade = [];
  for (let t = m0; t <= m1; t += 5) grade.push(t);
  const ult = ctx.dias[ctx.dias.length - 1], ant = ctx.dias.slice(0, -1).slice(-20);
  const parcial = ult.dia === ctx.hoje, agora = parcial ? minutosAgora() : Infinity;
  const yUlt = grade.map(t => t <= agora ? contarAte(ult.ord, t) : null);
  const yAnt = ant.map(d => grade.map(t => contarAte(d.ord, t)));
  const yMed = ant.length >= 2 ? grade.map((_, i) => Est.mediana(yAnt.map(v => v[i]))) : null;
  const H = 300, P = {t: 14, r: 46, b: 32, l: 46}, pw = W - P.l - P.r, ph = H - P.t - P.b;
  const tk = ticks(0, Math.max(1, ult.ord.length, ...ant.map(d => d.ord.length))), yMax = tk[tk.length - 1];
  const x = escala(m0, m1, P.l, P.l + pw), y = escala(0, yMax, P.t + ph, P.t);
  const caminho = ys => { let d = '', pen = false; ys.forEach((v, i) => { if (v == null) { pen = false; return; } d += (pen ? 'L' : 'M') + f1(x(grade[i])) + ',' + f1(y(v)); pen = true; }); return d; };
  let s = svgAbre(W, H, 'Alterações acumuladas ao longo do dia') + gradeY(tk, y, P.l, P.l + pw);
  for (const v of yAnt) s += `<path d="${caminho(v)}" class="linha fina" stroke="${COR.cinza}"/>`;
  if (yMed) s += `<path d="${caminho(yMed)}" class="linha" stroke="${COR.serie}"/>`;
  s += `<path d="${caminho(yUlt)}" class="linha grossa" stroke="${COR.acento}"/>`;
  if (parcial && agora >= m0 && agora <= m1) {
    const v = contarAte(ult.ord, agora);
    s += `<circle cx="${f1(x(agora))}" cy="${f1(y(v))}" r="4.5" fill="${COR.acento}" class="ponto"/>` + txt(x(agora) + 8, y(v) + 4, 'agora', {cls: 'axis forte'});
  }
  s += eixoHoras(m0, m1, x, P.t + ph, pw);
  const rotUlt = (parcial ? 'Hoje' : 'Último dia') + ` (${fmtDiaCurto(ult.dia)})`;
  const series = [{cor: COR.acento, ys: yUlt.map(v => v == null ? null : y(v))}];
  if (yMed) series.push({cor: COR.serie, ys: yMed.map(v => y(v))});
  s += cruz('cr-acum', grade.map(t => x(t)), series, i => {
    const l = [];
    if (yUlt[i] != null) l.push([fmtNum(yUlt[i]), rotUlt + (parcial ? '' : ` · ${fmtPct(100 * yUlt[i] / ult.ord.length, 0)} do dia`), COR.acento]);
    if (yMed) l.push([fmtNum(yMed[i]), `mediana dos ${ant.length} dias anteriores`, COR.serie]);
    if (yMed && yUlt[i] != null) { const d = yUlt[i] - yMed[i]; l.push([(d > 0 ? '+' : '') + fmtNum(d), 'diferença']); }
    return {t: fmtHora(grade[i]), l};
  }, P.t, P.t + ph);
  s += `<rect class="hit" data-cross="cr-acum" x="${P.l}" y="${P.t}" width="${pw}" height="${ph}"/></svg>`;
  let nota = '';
  if (parcial && ant.length && agora >= m0) {
    const v = contarAte(ult.ord, agora), med = Est.mediana(ant.map(d => contarAte(d.ord, agora))), d = med ? 100 * (v / med - 1) : null;
    nota = `Hoje, até ${fmtHora(agora)}: <b>${fmtNum(v)}</b> alterações. Nos dias anteriores, a mediana até este horário era <b>${fmtNum(med)}</b>` +
      (d == null ? '.' : ` (${d >= 0 ? '+' : ''}${fmtPct(d, 0)}).`);
  } else if (ant.length) {
    const p50u = Est.quantil(ult.ord, 0.5), p50a = Est.mediana(ant.map(d => Est.quantil(d.ord, 0.5))), d = p50u - p50a;
    nota = `O último dia (${fmtDiaCurto(ult.dia)}) chegou a 50% das alterações às <b>${fmtHora(p50u)}</b>; mediana dos dias anteriores: <b>${fmtHora(p50a)}</b> ` +
      `(${Math.abs(d) < 1 ? 'mesmo horário' : fmtDur(Math.abs(d)) + (d > 0 ? ' mais tarde' : ' mais cedo')}).`;
  }
  if (ant.length) nota += ` Total diário: mediana de ${fmtNum(Est.mediana(ant.map(d => d.ord.length)))} nos dias anteriores` + (parcial ? '.' : `; ${fmtNum(ult.ord.length)} no último dia.`);
  const leg = [[rotUlt + (parcial ? ', em andamento' : ''), COR.acento, 'linha']];
  if (yMed) leg.push([`Mediana dos ${ant.length} dias anteriores`, COR.serie, 'linha']);
  if (ant.length) leg.push(['Cada dia anterior', COR.cinza, 'linha']);
  return {html: legenda(leg) + s, nota, tabela: [['Horário', rotUlt, 'Mediana dos dias anteriores'],
    grade.filter(t => t % 30 === 0).map(t => { const i = (t - m0) / 5; return [fmtHora(t), c(fmtNum(yUlt[i]), yUlt[i] ?? ''), c(yMed ? fmtNum(yMed[i]) : '—', yMed ? yMed[i] : '')]; })]};
}


function grafEvolucao(ctx, W) {
  const dias = ctx.dias.map(d => ({dia: d.dia, n: d.ord.length, p10: Est.quantil(d.ord, 0.1), p50: Est.quantil(d.ord, 0.5),
    p90: Est.quantil(d.ord, 0.9), max: d.ord[d.ord.length - 1], parcial: d.dia === ctx.hoje}));
  if (dias.length < 2) return vazio('São necessários 2 ou mais dias de detecção no período: escolha uma "Data detecção" mais antiga nos filtros.');
  const H = 300, P = {t: 14, r: 16, b: 32, l: 50}, pw = W - P.l - P.r, ph = H - P.t - P.b;
  let lo = Math.floor(Math.min(...dias.map(d => d.p10)) / 60) * 60, hi = Math.ceil(Math.max(...dias.map(d => d.p90)) / 60) * 60;
  if (hi - lo < 120) { lo = Math.max(0, lo - 60); hi = Math.min(1440, hi + 60); }
  const passoH = [1, 2, 3, 4, 6].find(p => p * 60 * ph / (hi - lo) >= 26) || 6, tk = [];
  for (let m = lo; ; m += passoH * 60) { tk.push(m); if (m >= hi) break; }
  hi = tk[tk.length - 1];
  const bw = pw / dias.length, x = i => P.l + (i + 0.5) * bw, y = escala(lo, hi, P.t + ph, P.t);
  const pts = k => dias.map((d, i) => f1(x(i)) + ',' + f1(y(d[k])));
  let s = svgAbre(W, H, 'Horário de liberação por dia') + gradeY(tk, y, P.l, P.l + pw, fmtHora);
  s += `<path d="M${pts('p90').join('L')}L${pts('p10').reverse().join('L')}Z" fill="${COR.serie}" fill-opacity=".12" style="pointer-events:none"/>`;
  s += `<path d="M${pts('p50').join('L')}" class="linha" stroke="${COR.serie}"/>`;
  dias.forEach((d, i) => { s += `<circle cx="${f1(x(i))}" cy="${f1(y(d.p50))}" r="4" fill="${COR.serie}" class="ponto${d.parcial ? ' vazado' : ''}"/>`; });
  const cada = Math.max(1, Math.ceil(dias.length * 44 / pw));
  dias.forEach((d, i) => { if ((dias.length - 1 - i) % cada === 0) s += txt(x(i), P.t + ph + 16, fmtDiaCurto(d.dia), {anc: 'middle'}); });
  s += cruz('cr-evol', dias.map((_, i) => x(i)), [{cor: COR.serie, ys: dias.map(d => y(d.p50))}], i => {
    const d = dias[i];
    return {t: `${diaSemana(d.dia)} ${fmtData(d.dia)}${d.parcial ? ' (em andamento)' : ''}`, l: [[fmtHora(d.p50), 'mediana (P50)', COR.serie],
      [`${fmtHora(d.p10)}–${fmtHora(d.p90)}`, 'faixa P10–P90'], [fmtNum(d.n), 'alterações'], [fmtHora(d.max), 'último evento']]};
  }, P.t, P.t + ph);
  s += `<rect class="hit" data-cross="cr-evol" x="${P.l}" y="${P.t}" width="${pw}" height="${ph}"/></svg>`;
  const comp = dias.filter(d => !d.parcial), notas = [];
  if (comp.length >= 3) {
    const reg = Est.regressao(comp.map((_, i) => i), comp.map(d => d.p50));
    if (reg) notas.push(`Tendência da mediana (MQO): <b>${reg.b >= 0 ? '+' : '−'}${fmtNum(Math.abs(reg.b), 1)} min por dia</b> (R² = ${fmtNum(reg.r2, 2)}${reg.r2 < 0.3 ? ', tendência fraca' : ''})`);
    const tarde = comp.reduce((a, b) => b.p50 > a.p50 ? b : a), cedo = comp.reduce((a, b) => b.p50 < a.p50 ? b : a);
    notas.push(`Dia mais tarde: ${fmtDiaCurto(tarde.dia)} (mediana ${fmtHora(tarde.p50)}); mais cedo: ${fmtDiaCurto(cedo.dia)} (${fmtHora(cedo.p50)})`);
  }
  if (dias.some(d => d.parcial)) notas.push('Ponto vazado: dia em andamento');
  return {html: legenda([['Mediana (P50)', COR.serie, 'linha'], ['Faixa P10–P90', COR.serie, 'faixa']]) + s, nota: notas.join(' · '),
    tabela: [['Dia', 'Alterações', 'P10', 'Mediana', 'P90', 'Último evento'], dias.map(d => [c(`${diaSemana(d.dia)} ${fmtData(d.dia)}`, d.dia),
      c(fmtNum(d.n), d.n), c(fmtHora(d.p10), d.p10), c(fmtHora(d.p50), d.p50), c(fmtHora(d.p90), d.p90), c(fmtHora(d.max), d.max)])]};
}


function grafBoxplot(ctx, W) {
  const todas = Array.from(agrupar(ctx.L, mesaDe), ([mesa, ls]) => ({mesa, r: Est.resumo(ls.map(l => l._min))})).filter(g => g.r);
  const mesas = todas.slice().sort((a, b) => b.r.n - a.r.n).slice(0, 15);
  for (const g of mesas) {  // hastes de Tukey: até o último ponto dentro de 1,5 × IQR
    const r = g.r, lo = r.q1 - 1.5 * r.iqr, hi = r.q3 + 1.5 * r.iqr;
    g.wLo = r.ord.find(v => v >= lo);
    g.wHi = r.ord[r.ord.length - 1];
    for (let k = r.ord.length - 1; k >= 0; k--) if (r.ord[k] <= hi) { g.wHi = r.ord[k]; break; }
    g.out = r.ord.filter(v => v < lo || v > hi);
  }
  mesas.sort((a, b) => a.r.mediana - b.r.mediana);
  const d0 = Math.floor(Math.min(...mesas.map(g => g.r.min)) / 60) * 60, d1 = Math.min(1440, Math.floor(Math.max(...mesas.map(g => g.r.max)) / 60) * 60 + 60);
  const rowH = 28, P = {t: 24, b: 30}, yB = P.t + mesas.length * rowH, H = yB + P.b;
  const Lw = Math.min(W * 0.35, 240, Math.max(80, ...mesas.map(g => largTexto(g.mesa) + 12))), x0 = Lw + 8, x1 = W - 58;
  const x = escala(d0, d1, x0, x1);
  let s = svgAbre(W, H, 'Horário por mesa') + eixoHoras(d0, d1, x, yB, x1 - x0, P.t) + `<line x1="${f1(x0)}" x2="${f1(x1)}" y1="${yB}" y2="${yB}" class="base"/>`;
  const geral = ctx.est.mediana, xg = f1(x(geral));
  s += `<line x1="${xg}" x2="${xg}" y1="${P.t - 8}" y2="${yB}" class="ref acento"/>` + txtDentro(x(geral), P.t - 12, `mediana geral ${fmtHora(geral)}`, 'middle', W);
  mesas.forEach((g, i) => {
    const r = g.r, yc = P.t + i * rowH + rowH / 2, X = v => f1(x(v));
    s += `<g${tip({t: g.mesa, l: [[fmtHora(r.mediana), 'mediana', COR.serie], [`${fmtHora(r.q1)} a ${fmtHora(r.q3)}`, 'caixa: P25 a P75'],
      [`${fmtHora(g.wLo)} a ${fmtHora(g.wHi)}`, 'hastes (1,5 × IQR)'], [fmtHora(r.media), 'média'], [fmtNum(r.n), 'alterações'], [fmtNum(g.out.length), 'atípicos']]})} tabindex="0">` +
      `<rect x="0" y="${yc - rowH / 2}" width="${W}" height="${rowH}" class="hit-row"/>` + txt(Lw, yc + 4, encurtar(g.mesa, Lw - 4), {anc: 'end', cls: 'axis rot'}) +
      `<line x1="${X(g.wLo)}" x2="${X(r.q1)}" y1="${yc}" y2="${yc}" class="haste"/><line x1="${X(r.q3)}" x2="${X(g.wHi)}" y1="${yc}" y2="${yc}" class="haste"/>` +
      `<line x1="${X(g.wLo)}" x2="${X(g.wLo)}" y1="${yc - 5}" y2="${yc + 5}" class="haste"/><line x1="${X(g.wHi)}" x2="${X(g.wHi)}" y1="${yc - 5}" y2="${yc + 5}" class="haste"/>` +
      `<rect x="${X(r.q1)}" y="${yc - 8}" width="${f1(Math.max(2, x(r.q3) - x(r.q1)))}" height="16" rx="3" fill="${COR.serie}" fill-opacity=".2" stroke="${COR.serie}" stroke-width="1.5"/>` +
      `<line x1="${X(r.mediana)}" x2="${X(r.mediana)}" y1="${yc - 8}" y2="${yc + 8}" class="mediana"/>` +
      g.out.slice(0, 200).map(v => `<circle cx="${X(v)}" cy="${yc}" r="2.5" class="atipico"/>`).join('') +
      txt(W - 4, yc + 4, 'n = ' + fmtNum(r.n), {anc: 'end'}) + '</g>';
  });
  s += '</svg>';
  const pri = mesas[0], ult = mesas[mesas.length - 1], disp = mesas.reduce((a, b) => b.r.iqr > a.r.iqr ? b : a);
  const nota = (mesas.length > 1 ? `Mais cedo: <b>${esc(pri.mesa)}</b> (mediana ${fmtHora(pri.r.mediana)}); mais tarde: <b>${esc(ult.mesa)}</b> (${fmtHora(ult.r.mediana)}) — ${fmtDur(ult.r.mediana - pri.r.mediana)} entre as medianas. ` : '') +
    `Maior dispersão (IQR): <b>${esc(disp.mesa)}</b> (${fmtDur(disp.r.iqr)}).` + (todas.length > 15 ? ` ${todas.length - 15} mesa(s) com menos alterações fora do gráfico (estão na tabela).` : '');
  return {html: legenda([['Caixa P25–P75 e mediana', COR.serie, 'faixa'], ['Mediana geral', COR.acento, 'linha']]) + s, nota,
    tabela: [['Mesa', 'Alterações', 'Mín.', 'P25', 'Mediana', 'P75', 'Máx.', 'Média', 'IQR'], todas.sort((a, b) => a.r.mediana - b.r.mediana).map(g => [g.mesa,
      c(fmtNum(g.r.n), g.r.n), c(fmtHora(g.r.min), g.r.min), c(fmtHora(g.r.q1), g.r.q1), c(fmtHora(g.r.mediana), g.r.mediana), c(fmtHora(g.r.q3), g.r.q3),
      c(fmtHora(g.r.max), g.r.max), c(fmtHora(g.r.media), g.r.media), c(fmtDur(g.r.iqr), g.r.iqr)])]};
}


// Mapa de calor no formato da versão anterior (tabela compacta, cabeçalho azul-marinho, laranja da marca),
// em meia largura: 15 mesas com mais alterações, da mais cedo para a mais tarde (mesma ordem do box plot).
const RAMPA_CALOR = ['#fee6d3', '#ffc9a3', '#ffaa74', '#f98b43', '#ec7000', '#c75d21', '#a34c22', '#813c1f'];  // tom único, claro → escuro
const CALOR_TEXTO_BRANCO = 4;  // a partir deste passo (#EC7000) o número fica branco (contraste APCA)
function corCalor(v, max) {  // escala linear em 8 faixas iguais de 0 ao máximo
  const i = Math.max(0, Math.min(RAMPA_CALOR.length - 1, Math.ceil(v / max * RAMPA_CALOR.length) - 1));
  return [RAMPA_CALOR[i], i >= CALOR_TEXTO_BRANCO ? '#ffffff' : '#1a1a2e'];
}
function grafHeat(ctx, W) {
  const todas = Array.from(agrupar(ctx.L, mesaDe), ([mesa, ls]) => {
    const ord = ls.map(l => l._min).filter(Number.isFinite).sort((a, b) => a - b);
    return {mesa, ord, n: ord.length, med: Est.quantil(ord, 0.5)};
  }).filter(g => g.n);
  // mesmo critério do box plot (mesmas mesas, mesma ordem): as 15 com mais alterações, pela mediana do horário
  const cedo = (a, b) => a.med - b.med;
  const mesas = todas.slice().sort((a, b) => b.n - a.n).slice(0, 15).sort(cedo);
  // colunas: horas cheias com dados das mesas do mapa (no mínimo 6); acima de 12, os horários raros
  // (fora de P1–P99) vão para uma coluna "antes" / "depois" nas pontas, em vez de abrir colunas vazias
  const mins = mesas.flatMap(g => g.ord).sort((a, b) => a - b), nMapa = mins.length;
  const hora = m => Math.min(23, Math.floor(m / 60));
  let h0 = hora(mins[0]), h1 = hora(mins[nMapa - 1]);
  if (h1 - h0 + 1 > 12) {
    h0 = Math.max(h0, hora(Est.quantil(mins, 0.01)));
    h1 = Math.max(h0, Math.min(h1, hora(Est.quantil(mins, 0.99))));
  }
  while (h1 - h0 < 5 && (h0 > 0 || h1 < 23)) { if (h0 > 0) h0--; if (h1 - h0 < 5 && h1 < 23) h1++; }
  const antes = hora(mins[0]) < h0, depois = hora(mins[nMapa - 1]) > h1, cols = [];
  if (antes) cols.push({rot: `<${h0}h`, tit: `antes das ${h0}h`, ponta: true});
  for (let h = h0; h <= h1; h++) cols.push({rot: `${h}h`, tit: `${h}h às ${h + 1}h`});
  if (depois) cols.push({rot: `≥${h1 + 1}h`, tit: `a partir das ${h1 + 1}h`, ponta: true});
  const nc = cols.length, colDe = m => { const h = hora(m); return h < h0 ? 0 : (antes ? 1 : 0) + Math.min(h, h1 + 1) - h0; };
  const cel = new Map(), totCol = new Array(nc).fill(0);
  for (const g of mesas) {
    const v = new Array(nc).fill(0);
    for (const m of g.ord) { const j = colDe(m); v[j]++; totCol[j]++; }
    cel.set(g.mesa, v);
  }
  let max = 0, quente = null;
  for (const g of mesas) cel.get(g.mesa).forEach((v, j) => { if (v > max) { max = v; quente = {g, j, v}; } });
  // larguras: mesa do tamanho do maior nome (com teto), total e pontas do que precisam, horas iguais (até 64 px).
  // Hora estreita perde o "h" ("10"); se nem assim cabe (celular), a tabela rola na horizontal. O número só
  // aparece se couber em todas as horas; senão a célula fica só com a cor (valor na dica e na tabela).
  let Lw = Math.ceil(Math.min(Math.min(160, Math.max(90, W * 0.28)), Math.max(56, ...mesas.map(g => largTexto(g.mesa, 11.5, 600))) + 14));
  const Tw = Math.ceil(Math.max(largTexto('Total', 11, 600), largTexto(fmtNum(Math.max(...mesas.map(g => g.n))), 11.5, 700)) + 16);
  const maxDe = j => Math.max(...mesas.map(g => cel.get(g.mesa)[j]));
  const lPonta = cols.map((cl, j) => cl.ponta ? Math.ceil(Math.max(largTexto(cl.rot, 11, 600) + 8, largTexto(fmtNum(maxDe(j)), 11, 600) + 6)) : 0);
  const horas = cols.filter(cl => !cl.ponta), nh = horas.length, somaPontas = lPonta.reduce((a, b) => a + b, 0);
  const rotCom = Math.max(...horas.map(cl => largTexto(cl.rot, 11, 600))), rotSem = Math.max(...horas.map(cl => largTexto(cl.rot.replace('h', ''), 11, 600)));
  const livre = () => Math.min(64, (W - Lw - Tw - somaPontas) / nh);
  let colW = livre();
  const semH = colW < rotCom + 6, minCol = (semH ? rotSem : rotCom) + 6;
  if (colW < minCol) {  // tira do nome da mesa (até 80 px) antes de deixar a tabela rolar
    Lw = Math.max(Math.min(Lw, 80), Math.floor(Lw - (minCol - colW) * nh));
    colW = Math.max(minCol, livre());
  }
  const larg = Math.floor(Lw + Tw + somaPontas + colW * nh);
  const comNum = colW >= largTexto(fmtNum(Math.max(...cols.map((cl, j) => cl.ponta ? 0 : maxDe(j)))), 11, 600) + 6;
  let html = `<div class="calor-wrap"><table class="calor" style="width:${larg}px" aria-label="Alterações por mesa e hora do último evento">` +
    `<colgroup><col style="width:${Lw}px">${cols.map((cl, j) => cl.ponta ? `<col style="width:${lPonta[j]}px">` : '<col>').join('')}<col style="width:${Tw}px"></colgroup>` +
    '<thead><tr><th class="rot" scope="col">Mesa</th>' +
    cols.map((cl, j) => `<th scope="col"${tip({t: cl.tit, l: [[fmtNum(totCol[j]), 'alterações nas mesas do mapa'], [fmtPct(100 * totCol[j] / nMapa), 'do total do mapa']]})}>${esc(semH && !cl.ponta ? cl.rot.replace('h', '') : cl.rot)}</th>`).join('') +
    '<th class="tot" scope="col">Total</th></tr></thead><tbody>';
  for (const g of mesas) {
    html += `<tr><th class="rot" scope="row" title="${esc(g.mesa)}">${esc(g.mesa)}</th>`;
    cel.get(g.mesa).forEach((v, j) => {
      if (!v) { html += '<td class="z"></td>'; return; }
      const [bg, fg] = corCalor(v, max);
      html += `<td style="background:${bg};color:${fg}"${tip({t: `${g.mesa} · ${cols[j].tit}`, l: [[fmtNum(v), 'alterações', bg], [fmtPct(100 * v / g.n), 'das alterações da mesa']]})}>${comNum ? fmtNum(v) : ''}</td>`;
    });
    html += `<td class="tot">${fmtNum(g.n)}</td></tr>`;
  }
  html += '</tbody></table></div><div class="calor-leg"><span class="calor-sw"></span><span>nenhuma</span>' +
    `<span>1</span><span class="calor-faixa">${RAMPA_CALOR.map(cor => `<i style="background:${cor}"></i>`).join('')}</span><span>${fmtNum(max)} alterações</span></div>`;
  const jPico = totCol.indexOf(Math.max(...totCol)), fora = todas.length - mesas.length;
  const nota = `Maior concentração: <b>${esc(quente.g.mesa)}</b>, ${cols[quente.j].tit} (${fmtNum(quente.v)} alterações, ${fmtPct(100 * quente.v / quente.g.n, 0)} da mesa). ` +
    `Hora com mais alterações: <b>${cols[jPico].tit}</b> (${fmtPct(100 * totCol[jPico] / nMapa, 0)} do mapa).` +
    (antes || depois ? ` As colunas das pontas reúnem os horários raros (${fmtNum((antes ? totCol[0] : 0) + (depois ? totCol[nc - 1] : 0))} alterações).` : '') +
    (fora > 0 ? ` ${fmtNum(fora)} mesa(s) com menos alterações fora do mapa (estão na tabela).` : '');
  const linhas = [];
  for (const g of todas.slice().sort(cedo)) {
    for (const [h, v] of [...contar(g.ord, hora)].sort((a, b) => a[0] - b[0])) {
      linhas.push([g.mesa, c(`${h}h às ${h + 1}h`, h), c(fmtNum(v), v), c(fmtPct(100 * v / g.n), v / g.n)]);
    }
  }
  return {html, nota, tabela: [['Mesa', 'Hora', 'Alterações', '% da mesa'], linhas]};
}


function grafMesa(ctx, W) {
  const conj = ls => { const m = new Map(); for (const l of ls) { const k = mesaDe(l); let s = m.get(k); if (!s) m.set(k, s = new Set()); s.add(l.fundo); } return m; };
  const alt = conj(ctx.L), uni = conj(ctx.universo), temSem = ctx.universo.some(l => !l.alterou);
  const itens = Array.from(alt, ([mesa, s]) => ({mesa, n: s.size, tot: (uni.get(mesa) || s).size})).sort((a, b) => b.n - a.n);
  const html = barrasH(itens.slice(0, 20).map(i => ({rotulo: i.mesa, v: i.n, txt: fmtNum(i.n) + (temSem ? ` (${fmtPct(100 * i.n / i.tot, 0)})` : ''),
    tip: {t: i.mesa, l: [[fmtNum(i.n), 'fundos com alteração', COR.serie], ...(temSem ? [[fmtNum(i.tot), 'fundos da mesa na consulta'], [fmtPct(100 * i.n / i.tot), 'com alteração']] : [])]}})), W, 'Fundos alterados por mesa');
  const fAlt = new Set(ctx.L.map(l => l.fundo)).size, fUni = new Set(ctx.universo.map(l => l.fundo)).size;
  const nota = `${fmtNum(fAlt)} fundos distintos com alteração` + (temSem ? ` de ${fmtNum(fUni)} na consulta (<b>${fmtPct(100 * fAlt / fUni)}</b>).` : '.') +
    (itens.length > 20 ? ` ${itens.length - 20} mesa(s) fora do gráfico (estão na tabela).` : '');
  return {html, nota, tabela: [['Mesa', 'Fundos com alteração', 'Fundos na consulta', '% com alteração'],
    itens.map(i => [i.mesa, c(fmtNum(i.n), i.n), c(fmtNum(i.tot), i.tot), c(fmtPct(100 * i.n / i.tot), i.n / i.tot)])]};
}


function grafTop(ctx, W) {
  const por = new Map();
  for (const l of ctx.L) {
    let f = por.get(l.fundo);
    if (!f) por.set(l.fundo, f = {fundo: l.fundo, mesa: mesaDe(l), ev: 0, fd: 0, cota: 0});
    f.ev += l.n_eventos ?? 1; f.fd++; f.cota += l.n_cota || 0;
  }
  const todos = [...por.values()].sort((a, b) => b.ev - a.ev || b.fd - a.fd || (a.fundo < b.fundo ? -1 : 1));
  const unid = ctx.temEventos ? 'eventos' : 'fundo/dias';
  const html = barrasH(todos.slice(0, 10).map(f => ({rotulo: f.fundo, v: f.ev, txt: fmtNum(f.ev), tip: {t: `${f.fundo} · ${f.mesa}`, l: [[fmtNum(f.ev), unid, COR.serie],
    [fmtNum(f.fd), 'fundo/dias com alteração'], ...(ctx.temEventos ? [[fmtNum(f.cota), 'mudanças no valor da cota']] : [])]}})), W, 'Top 10 fundos');
  const evs = todos.map(f => f.ev), total = evs.reduce((a, b) => a + b, 0), k = Math.max(1, Math.round(todos.length * 0.1));
  const topK = evs.slice(0, k).reduce((a, b) => a + b, 0), g = Est.gini(evs);
  const nota = `${fmtNum(todos.length)} fundos, ${fmtNum(total)} ${unid}. Os ${fmtNum(k)} fundos do topo (10%) concentram <b>${fmtPct(100 * topK / total)}</b> dos ${unid}` +
    (isFinite(g) ? `; índice de Gini = <b>${fmtNum(g, 2)}</b> (0 = todos com o mesmo número, 1 = tudo em um fundo).` : '.');
  return {html, nota, tabela: [['Fundo', 'Mesa', unid[0].toUpperCase() + unid.slice(1), 'Fundo/dias', 'Mudanças de valor'],
    todos.slice(0, 300).map(f => [f.fundo, f.mesa, c(fmtNum(f.ev), f.ev), c(fmtNum(f.fd), f.fd), c(fmtNum(f.cota), f.cota)])]};
}


function grafData(ctx, W) {
  const itens = Array.from(contar(ctx.L, l => (l.date_ref || '').slice(0, 10)), ([d, v]) => ({d, v, ok: ctx.completa(d), z: null, mm: null}))
    .filter(i => i.d).sort((a, b) => a.d < b.d ? -1 : 1);
  if (!itens.length) return vazio();
  // média móvel, tendência e z robusto só com as datas cobertas por inteiro (as parciais distorceriam tudo)
  const n = itens.length, comp = itens.filter(i => i.ok), vs = comp.map(i => i.v), pos = new Map(itens.map((it, i) => [it, i]));
  const r = Est.resumo(vs), zf = comp.length >= 5 ? Est.zRobusto(vs) : null, k = 5;
  comp.forEach((it, j) => {
    it.z = zf ? zf(it.v) : null;
    it.atip = zf != null && Math.abs(it.z) >= 3.5;
    if (j >= k - 1) it.mm = vs.slice(j - k + 1, j + 1).reduce((a, b) => a + b, 0) / k;
  });
  const reg = comp.length >= 4 ? Est.regressao(comp.map(it => pos.get(it)), vs) : null, comMm = comp.filter(it => it.mm != null);
  const H = 300, P = {t: 22, r: 16, b: 32, l: 46}, pw = W - P.l - P.r, ph = H - P.t - P.b;
  const tk = ticks(0, Math.max(1, ...itens.map(i => i.v))), yMax = tk[tk.length - 1];
  const bw = pw / n, larg = Math.max(1, Math.min(24, bw - 2)), xc = i => P.l + (i + 0.5) * bw, y = escala(0, yMax, P.t + ph, P.t);
  const corDe = it => !it.ok ? COR.cinza : it.atip ? COR.critico : COR.serie;
  let s = svgAbre(W, H, 'Alterações por data de referência') + `<defs><clipPath id="clip-data"><rect x="${P.l}" y="${P.t}" width="${pw}" height="${ph}"/></clipPath></defs>` + gradeY(tk, y, P.l, P.l + pw);
  itens.forEach((it, i) => {
    const l = [[fmtNum(it.v), 'fundo/dias com alteração', corDe(it)]];
    if (!it.ok) l.push(['—', 'coberta só em parte pelo período: fora das estatísticas']);
    if (it.mm != null) l.push([fmtNum(it.mm, 1), 'média móvel (5 datas)', COR.acento]);
    if (it.z != null) l.push([fmtNum(it.z, 2), 'z robusto' + (it.atip ? ' · ⚠ atípica' : '')]);
    s += `<g${tip({t: `${diaSemana(it.d)} ${fmtData(it.d)}`, l})} tabindex="0"><rect x="${f1(P.l + i * bw)}" y="${P.t}" width="${f1(bw)}" height="${ph}" class="hit"/>` +
      `<path d="${barraV(xc(i) - larg / 2, y(it.v), larg, y(0) - y(it.v))}" fill="${corDe(it)}"/></g>`;
    if (it.atip) s += txt(xc(i), y(it.v) - 6, '⚠', {anc: 'middle', cls: 'axis alerta'});
  });
  if (comMm.length > 1) s += `<path d="M${comMm.map(it => f1(xc(pos.get(it))) + ',' + f1(y(it.mm))).join('L')}" class="linha" stroke="${COR.acento}"/>`;
  if (reg) {
    const x0 = pos.get(comp[0]), x1 = pos.get(comp[comp.length - 1]);
    s += `<line x1="${f1(xc(x0))}" x2="${f1(xc(x1))}" y1="${f1(y(reg.a + reg.b * x0))}" y2="${f1(y(reg.a + reg.b * x1))}" class="tendencia" clip-path="url(#clip-data)"/>`;
  }
  const cada = Math.max(1, Math.ceil(n * 44 / pw));
  itens.forEach((it, i) => { if ((n - 1 - i) % cada === 0) s += txt(xc(i), P.t + ph + 16, fmtDiaCurto(it.d), {anc: 'middle'}); });
  s += '</svg>';
  const atip = comp.filter(i => i.atip), parciais = n - comp.length, leg = [['Fundo/dias com alteração', COR.serie, 'barra']];
  if (comMm.length > 1) leg.push(['Média móvel (5 datas)', COR.acento, 'linha']);
  if (reg) leg.push(['Tendência linear (MQO)', COR.tinta2, 'tracejada']);
  if (atip.length) leg.push(['Data atípica (|z robusto| ≥ 3,5)', COR.critico, 'barra']);
  if (parciais) leg.push(['Coberta só em parte pelo período', COR.cinza, 'barra']);
  const notas = [];
  if (r) {
    notas.push(`${comp.length} data(s) completa(s): média <b>${fmtNum(r.media, 1)}</b>`, `mediana ${fmtNum(r.mediana, 1)}`, `DP ${fmtNum(r.dp, 1)}`);
    if (r.media) notas.push(`coef. de variação ${fmtPct(100 * r.dp / r.media, 0)}`);
    if (reg) notas.push(`Tendência: <b>${reg.b >= 0 ? '+' : '−'}${fmtNum(Math.abs(reg.b), 1)} por data</b> (R² = ${fmtNum(reg.r2, 2)})`);
    if (atip.length) notas.push(`⚠ Atípicas: ${atip.map(i => `${fmtDiaCurto(i.d)} (${fmtNum(i.v)}; z = ${fmtNum(i.z, 1)})`).join(', ')}`);
    else if (zf) notas.push('Nenhuma data atípica (|z robusto| ≥ 3,5)');
  } else {
    notas.push('Nenhuma data ref. coberta por inteiro pelo período de detecção: escolha uma "Data detecção" mais antiga para ter média móvel, tendência e datas atípicas');
  }
  if (parciais) notas.push(`${parciais} data(s) em cinza: o dia útil seguinte (quando a cota costuma sair) não está inteiro no período`);
  return {html: legenda(leg) + s, nota: notas.join(' · '), tabela: [['Data ref.', 'Fundo/dias', 'Completa', 'Média móvel 5', 'z robusto'],
    itens.map(it => [c(`${diaSemana(it.d)} ${fmtData(it.d)}`, it.d), c(fmtNum(it.v), it.v), it.ok ? 'sim' : 'parcial',
      c(it.mm != null ? fmtNum(it.mm, 1) : '—', it.mm), c(it.z == null ? '—' : fmtNum(it.z, 2), it.z)])]};
}


function grafDefasagem(ctx, W) {
  const L = ctx.L.filter(l => l._def != null);
  if (!L.length) return vazio();
  const rot = ['D+0', 'D+1', 'D+2', 'D+3', 'D+4 ou +'], cont = [0, 0, 0, 0, 0];
  for (const l of L) cont[Math.min(4, Math.max(0, l._def))]++;
  const itens = rot.map((r, i) => ({rotulo: r, v: cont[i], txt: fmtNum(cont[i]), sub: fmtPct(100 * cont[i] / L.length, 0), cor: ORDINAL[i],
    tip: {t: r, l: [[fmtNum(cont[i]), 'fundo/dias', ORDINAL[i]], [fmtPct(100 * cont[i] / L.length), 'do total']]}}));
  const r = Est.resumo(L.map(l => l._def)), d2 = L.filter(l => l._def >= 2).length;
  const nota = `Mediana: <b>D+${fmtNum(r.mediana, Number.isInteger(r.mediana) ? 0 : 1)}</b> · Média: ${fmtNum(r.media, 2)} dias úteis · ` +
    `<b>${fmtPct(100 * d2 / L.length)}</b> em D+2 ou mais (data ref. antiga: reprocessamento ou atraso).`;
  return {html: colunas(itens, W, 'Defasagem entre data ref. e detecção'), nota, tabela: [['Defasagem', 'Fundo/dias', '% do total'], itens.map(i => [i.rotulo, c(fmtNum(i.v), i.v), c(i.sub, i.v)])]};
}


function grafEventos(ctx, W) {
  const L = ctx.L.filter(l => l.n_eventos != null);
  if (!L.length) return vazio('A consulta não trouxe a contagem de eventos (n_eventos).');
  const rot = ['1', '2', '3', '4', '5 ou +'], cont = [0, 0, 0, 0, 0];
  for (const l of L) cont[Math.min(4, Math.max(1, l.n_eventos) - 1)]++;
  const itens = rot.map((r, i) => ({rotulo: r, v: cont[i], txt: fmtNum(cont[i]), sub: fmtPct(100 * cont[i] / L.length, 0), cor: ORDINAL[i],
    tip: {t: `${r} evento(s)`, l: [[fmtNum(cont[i]), 'fundo/dias', ORDINAL[i]], [fmtPct(100 * cont[i] / L.length), 'do total']]}}));
  const r = Est.resumo(L.map(l => l.n_eventos)), tres = L.filter(l => l.n_eventos >= 3).length, rep = L.filter(l => (l.n_cota || 0) >= 2).length;
  const nota = `Média: <b>${fmtNum(r.media, 2)}</b> eventos · Mediana: ${fmtInt(r.mediana)} · P90: ${fmtInt(r.p90)} · Máximo: ${fmtNum(r.max)} · ` +
    `${fmtPct(100 * tres / L.length)} com 3 ou mais · <b>${fmtNum(rep)}</b> fundo/dias com o valor da cota alterado 2 ou mais vezes (reprocessamento).`;
  return {html: colunas(itens, W, 'Eventos por fundo/dia'), nota, tabela: [['Eventos', 'Fundo/dias', '% do total'], itens.map((i, k) => [c(i.rotulo, k + 1), c(fmtNum(i.v), i.v), c(i.sub, i.v)])]};
}


function grafCampo(ctx, W) {
  const L = ctx.L, n = L.length;
  const campos = [['Status Cota', 'n_status_cota', 'status_novo'], ['Status Banda', 'n_status_banda', 'status_banda_novo'], ['Valor da cota', 'n_cota', 'cota_novo']];
  const marca = L.map(l => campos.map(([, kn, kv]) => mudou(l, kn, kv)));
  const itens = campos.map(([rot, kn], j) => {
    const ls = L.filter((_, i) => marca[i][j]), ev = ls.reduce((s, l) => s + (l[kn] || 0), 0);
    return {rotulo: rot, v: ls.length, ev, txt: `${fmtNum(ls.length)} (${fmtPct(100 * ls.length / n, 0)})`,
      tip: {t: rot, l: [[fmtNum(ls.length), 'fundo/dias', COR.serie], [fmtPct(100 * ls.length / n), 'das alterações'], ...(ctx.temEventos ? [[fmtNum(ev), 'eventos']] : [])]}};
  });
  const combos = topo(contar(marca, m => campos.filter((_, j) => m[j]).map(x => x[0]).join(' + ') || 'Outros campos'), 3);
  const nota = 'Combinações mais comuns no mesmo fundo/dia: ' + combos.map(k => `${esc(k.label)} (<b>${fmtPct(100 * k.v / n, 0)}</b>)`).join(' · ');
  return {html: barrasH(itens, W, 'Alterações por campo'), nota, tabela: [['Campo', 'Fundo/dias', '% das alterações', 'Eventos'],
    itens.map(i => [i.rotulo, c(fmtNum(i.v), i.v), c(fmtPct(100 * i.v / n), i.v), c(ctx.temEventos ? fmtNum(i.ev) : '—', i.ev)])]};
}


function grafSistema(ctx, W) {
  const n = ctx.L.length;
  const itens = Array.from(agrupar(ctx.L, l => l.sistema || '(sem sistema)'), ([sis, ls]) => {
    const r = Est.resumo(ls.map(l => l._min));
    return {rotulo: sis, v: ls.length, r, txt: `${fmtNum(ls.length)} (${fmtPct(100 * ls.length / n, 0)}) · mediana ${fmtHora(r.mediana)}`,
      tip: {t: sis, l: [[fmtNum(ls.length), 'fundo/dias', COR.serie], [fmtPct(100 * ls.length / n), 'das alterações'], [fmtHora(r.mediana), 'horário mediano'], [fmtHora(r.p90), 'P90']]}};
  }).sort((a, b) => b.v - a.v);
  return {html: barrasH(itens, W, 'Alterações por sistema'), tabela: [['Sistema', 'Fundo/dias', '% das alterações', 'Mediana', 'P90'],
    itens.map(i => [i.rotulo, c(fmtNum(i.v), i.v), c(fmtPct(100 * i.v / n), i.v), c(fmtHora(i.r.mediana), i.r.mediana), c(fmtHora(i.r.p90), i.r.p90)])]};
}


function matrizTransicao(L, titulo, kn, ka, kv, linhasTab) {
  const ls = L.filter(l => mudou(l, kn, kv));
  if (!ls.length) return `<div class="matriz"><h4>${esc(titulo)}</h4><p class="vazio">Sem mudanças no período.</p></div>`;
  const de = l => l[ka] ?? '(sem anterior)', para = l => l[kv] ?? '(vazio)';
  const freq = new Map();
  for (const l of ls) for (const s of [de(l), para(l)]) freq.set(s, (freq.get(s) || 0) + 1);
  const ordem = [...freq].sort((a, b) => b[1] - a[1]).map(x => x[0]);
  const outros = ordem.length > 8 ? new Set(ordem.slice(7)) : null;  // até 8 estados por eixo; o resto vira "Outros"
  const nm = s => outros && outros.has(s) ? 'Outros' : s, pos = s => s === 'Outros' ? 99 : ordem.indexOf(s);
  const lin = [...new Set(ls.map(l => nm(de(l))))].sort((a, b) => pos(a) - pos(b)), col = [...new Set(ls.map(l => nm(para(l))))].sort((a, b) => pos(a) - pos(b));
  const m = contar(ls, l => nm(de(l)) + SEP + nm(para(l))), totLin = contar(ls, l => nm(de(l))), totCol = contar(ls, l => nm(para(l)));
  const max = Math.max(...m.values()), fx = colunasFixas(['De ↓ · Para →', ...lin], col.length, 0, 64);
  let h = `<div class="matriz"><h4>${esc(titulo)} <span class="mudo">· ${fmtNum(ls.length)} fundo/dias</span></h4><div class="heat-wrap">` +
    `<table class="heat" style="min-width:${fx.min}px">${fx.col}<thead><tr><th class="rot">De ↓ · Para →</th>` +
    col.map(b => `<th title="${esc(b)}">${esc(b)}</th>`).join('') + '</tr></thead><tbody>';
  for (const a of lin) {
    h += `<tr><td class="rot" title="${esc(a)}">${esc(a)}</td>`;
    for (const b of col) {
      const v = m.get(a + SEP + b) || 0;
      if (!v) { h += '<td class="zero"></td>'; continue; }
      const [bg, fg] = corSeq(v / max);
      h += `<td style="background:${bg};color:${fg}"${tip({t: `${titulo}: ${a} → ${b}`, l: [[fmtNum(v), 'fundo/dias', bg], [fmtPct(100 * v / totLin.get(a)), `de quem estava em “${a}”`], [fmtPct(100 * v / ls.length), 'do total']]})}>${fmtNum(v)}</td>`;
      linhasTab.push([titulo, a, b, c(fmtNum(v), v), c(fmtPct(100 * v / ls.length), v)]);
    }
    h += '</tr>';
  }
  const fim = topo(totCol, 1)[0];
  return h + `</tbody></table></div><p class="nota-m">${fmtPct(100 * fim.v / ls.length, 0)} terminaram em <b>${esc(fim.label)}</b>.</p></div>`;
}
function grafTransicoes(ctx) {
  const linhas = [];
  const html = '<div class="matrizes">' + matrizTransicao(ctx.L, 'Status Cota', 'n_status_cota', 'status_anterior', 'status_novo', linhas) +
    matrizTransicao(ctx.L, 'Status Banda', 'n_status_banda', 'status_banda_anterior', 'status_banda_novo', linhas) + '</div>';
  return {html, tabela: [['Campo', 'De', 'Para', 'Fundo/dias', '% do campo'], linhas]};
}


function grafCota(ctx, W) {
  const L = ctx.L.filter(l => l._var != null);
  const semAnt = ctx.L.filter(l => numero(l.cota_novo) != null && numero(l.cota_anterior) == null).length;
  if (L.length < 3) return vazio((L.length ? 'Poucas mudanças de valor de cota com valor anterior para analisar.' : 'Nenhuma mudança de valor de cota com valor anterior no período.') +
    (semAnt ? ` ${fmtNum(semAnt)} fundo/dias sem valor anterior.` : ''));
  const vs = L.map(l => l._var), r = Est.resumo(vs), zf = Est.zRobusto(vs);
  for (const l of L) l._z = zf(l._var);
  const atip = L.filter(l => Math.abs(l._z) >= 3.5).sort((a, b) => Math.abs(b._z) - Math.abs(a._z));
  // faixa central: mediana ± 6 desvios robustos (1,4826·MAD); o que sobra vai para as faixas "abaixo" e "acima"
  const sr = 1.4826 * r.mad || r.dp || 1e-6;
  let lo = Math.max(r.min, r.mediana - 6 * sr), hi = Math.min(r.max, r.mediana + 6 * sr);
  if (!(hi > lo)) { lo = r.min; hi = r.max > r.min ? r.max : r.min + 1e-6; }
  const fd = 2 * r.iqr * Math.pow(r.n, -1 / 3);  // largura de Freedman–Diaconis
  const nb = Math.max(8, Math.min(40, fd > 0 ? Math.ceil((hi - lo) / fd) : Math.ceil(Math.log2(r.n) + 1)));
  const lb = (hi - lo) / nb, abaixo = r.min < lo, acima = r.max > hi, off = abaixo ? 1 : 0, bins = [];
  if (abaixo) bins.push({de: r.min, ate: lo, v: 0, ext: 'abaixo'});
  for (let i = 0; i < nb; i++) bins.push({de: lo + i * lb, ate: lo + (i + 1) * lb, v: 0});
  if (acima) bins.push({de: hi, ate: r.max, v: 0, ext: 'acima'});
  for (const v of vs) bins[v < lo ? 0 : v > hi ? bins.length - 1 : off + Math.min(nb - 1, Math.floor((v - lo) / lb))].v++;
  for (const b of bins) b.atip = !!b.ext || Math.abs(zf((b.de + b.ate) / 2)) >= 3.5;
  const H = 280, P = {t: 22, r: 16, b: 32, l: 46}, pw = W - P.l - P.r, ph = H - P.t - P.b, gap = 10;
  const bw = (pw - gap * (abaixo + acima)) / bins.length;
  const xb = i => P.l + i * bw + (abaixo && i >= 1 ? gap : 0) + (acima && i === bins.length - 1 ? gap : 0);
  const xv = v => xb(off) + (v - lo) / lb * bw;
  const tk = ticks(0, Math.max(1, ...bins.map(b => b.v))), y = escala(0, tk[tk.length - 1], P.t + ph, P.t);
  let s = svgAbre(W, H, 'Variação do valor da cota') + gradeY(tk, y, P.l, P.l + pw);
  bins.forEach((b, i) => {
    const cor = b.atip ? COR.critico : COR.serie;
    const tit = b.ext === 'abaixo' ? `abaixo de ${fmtVar(lo)} (mín. ${fmtVar(r.min)})` : b.ext === 'acima' ? `acima de ${fmtVar(hi)} (máx. ${fmtVar(r.max)})` : `${fmtVar(b.de)} a ${fmtVar(b.ate)}`;
    s += `<g${tip({t: tit, l: [[fmtNum(b.v), 'fundo/dias', cor], [fmtPct(100 * b.v / r.n), 'do total'], ...(b.atip ? [['⚠', 'faixa atípica (|z robusto| ≥ 3,5)']] : [])]})} tabindex="0">` +
      `<rect x="${f1(xb(i))}" y="${P.t}" width="${f1(bw)}" height="${ph}" class="hit"/>` +
      (b.v ? `<path d="${barraV(xb(i) + 1, y(b.v), Math.max(1, bw - 2), y(0) - y(b.v))}" fill="${cor}"/>` : '') + '</g>';
  });
  if (lo < 0 && hi > 0) s += `<line x1="${f1(xv(0))}" x2="${f1(xv(0))}" y1="${P.t}" y2="${P.t + ph}" class="ref"/>`;
  s += `<line x1="${f1(xv(r.mediana))}" x2="${f1(xv(r.mediana))}" y1="${P.t - 8}" y2="${P.t + ph}" class="ref acento"/>` + txtDentro(xv(r.mediana), P.t - 12, `mediana ${fmtVar(r.mediana)}`, 'middle', W);
  const tx = ticks(lo, hi, Math.max(2, Math.floor(pw / 110)), false).filter(v => v >= lo && v <= hi), casas = casasPasso(tx);
  for (const v of tx) s += txt(xv(v), P.t + ph + 16, fmtVar(v, casas), {anc: 'middle'});
  if (abaixo) s += txt(xb(0) + bw / 2, P.t + ph + 16, '<', {anc: 'middle', cls: 'axis forte'});
  if (acima) s += txt(xb(bins.length - 1) + bw / 2, P.t + ph + 16, '>', {anc: 'middle', cls: 'axis forte'});
  s += '</svg>';
  let extra = '';
  if (atip.length) {
    extra = `<p class="atipicos-titulo">⚠ ${fmtNum(atip.length)} variação(ões) atípica(s), |z robusto| ≥ 3,5${atip.length > 15 ? ' (15 maiores)' : ''}</p>` +
      tabelaHtml(['Fundo', 'Sistema', 'Mesa', 'Data ref.', 'Cota anterior', 'Cota nova', 'Variação', 'z robusto', 'Mudanças de valor'], atip.slice(0, 15).map(l => [l.fundo, l.sistema,
        mesaDe(l), c(fmtData(l.date_ref), l.date_ref), fmtCota(l.cota_anterior), fmtCota(l.cota_novo), c(fmtVar(l._var), l._var), c(fmtNum(l._z, 1), Math.abs(l._z)),
        c(l.n_cota == null ? '—' : fmtNum(l.n_cota), l.n_cota)]));
  }
  const nota = [`n = <b>${fmtNum(r.n)}</b>`, `Média: ${fmtVar(r.media)}`, `Mediana: <b>${fmtVar(r.mediana)}</b>`, `DP: ${fmtNum(r.dp, casasVar(r.dp))} p.p.`,
    `MAD: ${fmtNum(r.mad, casasVar(r.mad))} p.p.`, `P5 a P95: ${fmtVar(r.p05)} a ${fmtVar(r.p95)}`, `Mín./máx.: ${fmtVar(r.min)} / ${fmtVar(r.max)}`,
    isFinite(r.assim) && `Assimetria: ${fmtNum(r.assim, 2)}`, isFinite(r.curt) && `Curtose (excesso): ${fmtNum(r.curt, 2)}${r.curt > 1 ? ' (caudas mais pesadas que a normal)' : ''}`,
    semAnt && `${fmtNum(semAnt)} fundo/dias sem valor anterior ficaram fora`].filter(Boolean).join(' · ');
  const leg = legenda([['Fundo/dias por faixa de variação', COR.serie, 'barra'], ['Faixa atípica', COR.critico, 'barra'], ['Mediana', COR.acento, 'linha']]);
  return {html: leg + s + extra, nota, tabela: [['Faixa', 'Fundo/dias', '% do total', 'Atípica'], bins.map(b => [
    c(b.ext === 'abaixo' ? `abaixo de ${fmtVar(lo)}` : b.ext === 'acima' ? `acima de ${fmtVar(hi)}` : `${fmtVar(b.de)} a ${fmtVar(b.ate)}`, b.de),
    c(fmtNum(b.v), b.v), c(fmtPct(100 * b.v / r.n), b.v), b.atip ? '⚠ sim' : ''])]};
}


function grafEstatisticas(ctx) {
  const linhas = [], L = ctx.L;
  const add = (nome, xs, fmt, fmtDp) => {
    const r = Est.resumo(xs);
    if (!r) return;
    const cel = v => c(fmt(v), v);
    linhas.push([nome, c(fmtNum(r.n), r.n), cel(r.media), c((fmtDp || fmt)(r.dp), r.dp), cel(r.min), cel(r.p05), cel(r.q1), cel(r.mediana),
      cel(r.q3), cel(r.p95), cel(r.max), c(fmtNum(r.assim, 2), r.assim), c(fmtNum(r.curt, 2), r.curt)]);
  };
  add('Horário do último evento', ctx.mins, fmtHora, fmtDur);
  add('Horário do primeiro evento', L.filter(l => l._min1 != null).map(l => l._min1), fmtHora, fmtDur);
  add('Duração do 1º ao último evento (fundo/dias com 2+ eventos)', L.filter(l => l.n_eventos > 1 && l._dur != null).map(l => l._dur), fmtDur);
  add('Eventos por fundo/dia', L.filter(l => l.n_eventos != null).map(l => l.n_eventos), fmtInt);
  add('Defasagem data ref. → detecção (dias úteis)', L.filter(l => l._def != null).map(l => l._def), fmtInt);
  add('Variação do valor da cota (%)', L.filter(l => l._var != null).map(l => l._var), v => fmtVar(v), v => fmtNum(v, casasVar(v)) + ' p.p.');
  const diasInteiros = ctx.dias.filter(d => d.dia !== ctx.hoje);
  if (diasInteiros.length > 1) add('Alterações por dia de detecção (sem o dia em andamento)', diasInteiros.map(d => d.ord.length), fmtInt);
  add('Alterações por data ref. (só datas completas)', Array.from(contar(L, l => (l.date_ref || '').slice(0, 10))).filter(([d]) => d && ctx.completa(d)).map(([, v]) => v), fmtInt);
  if (!linhas.length) return vazio();
  return {html: tabelaHtml(['Métrica', 'n', 'Média', 'DP', 'Mín.', 'P5', 'Q1 (P25)', 'Mediana', 'Q3 (P75)', 'P95', 'Máx.', 'Assimetria', 'Curtose'], linhas),
    nota: 'DP: desvio-padrão amostral. Assimetria > 0: cauda à direita (valores altos ou tardios mais espalhados). Curtose: excesso sobre a normal (0 na normal; acima de 0, mais valores extremos).'};
}


const GRAFICOS = {hora: grafHora, acumulado: grafAcumulado, evolucao: grafEvolucao, boxplot: grafBoxplot, heat: grafHeat,
  mesa: grafMesa, top_fundos: grafTop, data: grafData, defasagem: grafDefasagem, eventos: grafEventos, campo: grafCampo,
  sistema: grafSistema, transicoes: grafTransicoes, cota: grafCota, estatisticas: grafEstatisticas};


// ════════════════════════════════════════════ KPIs, período e renderização dos gráficos
function tile(rot, valor, sub, delta = '') {
  return `<div class="kpi"><p class="kpi-lbl">${esc(rot)}</p><p class="kpi-val">${esc(valor)}</p>` + (sub ? `<p class="kpi-sub">${esc(sub)}</p>` : '') + delta + '</div>';
}
function deltaHtml(bom, icone, texto) { return `<p class="kpi-delta ${bom ? 'bom' : 'ruim'}"><span aria-hidden="true">${icone}</span> ${esc(texto)}</p>`; }
function renderKpis(ctx) {
  const r = ctx.est;
  if (!r) { $('g-kpis').innerHTML = ''; return; }
  const t = [], ult = ctx.dias[ctx.dias.length - 1], ant = ctx.dias.slice(0, -1), parcial = ult.dia === ctx.hoje;
  t.push(tile('Alterações', fmtNum(r.n), `fundo/dias · ${ctx.dias.length} ${ctx.dias.length === 1 ? 'dia' : 'dias'} de detecção`));
  t.push(tile('Fundos', fmtNum(new Set(ctx.L.map(l => l.fundo)).size), 'distintos com alteração'));
  let delta = '';
  if (ant.length && !parcial) {
    const d = Est.quantil(ult.ord, 0.5) - Est.mediana(ant.map(x => Est.quantil(x.ord, 0.5)));
    if (Math.abs(d) >= 1) delta = deltaHtml(d < 0, d < 0 ? '▼' : '▲', `${fmtDur(Math.abs(d))} ${d < 0 ? 'mais cedo' : 'mais tarde'} no último dia que a mediana dos anteriores`);
  }
  t.push(tile('Horário mediano', fmtHora(r.mediana), 'P50 do último evento de cada fundo/dia', delta));
  t.push(tile('90% até', fmtHora(r.p90), `P90 · P25–P75: ${fmtHora(r.q1)}–${fmtHora(r.q3)}`));
  const ultIso = ctx.L.reduce((a, l) => l.detectado_em > a ? l.detectado_em : a, '');
  t.push(tile('Último evento', fmtHora(minutosDoDia(ultIso)), `${diaSemana(ultIso)} ${fmtData(ultIso.slice(0, 10))}`));
  if (parcial && ant.length) {
    const agora = minutosAgora(), v = contarAte(ult.ord, agora), med = Est.mediana(ant.map(d => contarAte(d.ord, agora))), d = med ? 100 * (v / med - 1) : null;
    t.push(tile('Ritmo de hoje', fmtNum(v), `até ${fmtHora(agora)} · mediana dos dias anteriores: ${fmtNum(med)}`,
      d == null ? '' : deltaHtml(d >= 0, d >= 0 ? '▲' : '▼', `${fmtPct(Math.abs(d), 0)} ${d >= 0 ? 'acima' : 'abaixo'} do usual`)));
  }
  if (ctx.temEventos) {
    const ev = Est.resumo(ctx.L.filter(l => l.n_eventos != null).map(l => l.n_eventos));
    if (ev) t.push(tile('Eventos por fundo/dia', fmtNum(ev.media, 2), `mediana ${fmtInt(ev.mediana)} · máximo ${fmtNum(ev.max)}`));
  }
  const vs = ctx.L.filter(l => l._var != null).map(l => l._var);
  if (vs.length >= 3) {
    const zf = Est.zRobusto(vs), n = vs.filter(v => Math.abs(zf(v)) >= 3.5).length;
    t.push(tile('Variação atípica da cota', fmtNum(n), `de ${fmtNum(vs.length)} mudanças de valor (|z robusto| ≥ 3,5)`,
      n ? deltaHtml(false, '⚠', 'detalhes em “Variação do valor da cota”') : deltaHtml(true, '✓', 'nenhuma')));
  }
  $('g-kpis').innerHTML = t.join('');
}


let ULT = [];
const JAN = {ini: '', fim: '', min: '', max: '', preset: 0};
const GRAF = {escopo: {L: [], universo: []}, sujo: true, largura: 0};
function abaAtiva() { const b = document.querySelector('.main-btn.active'); return b ? +b.dataset.aba : 0; }
function atualizarSistemas(linhas) {
  const sel = $('jan-sis'), atual = sel.value, sis = [...new Set(linhas.map(l => l.sistema).filter(Boolean))].sort();
  sel.innerHTML = '<option value="">Todos</option>' + sis.map(s => `<option value="${esc(s)}">${esc(s)}</option>`).join('');
  sel.value = sis.includes(atual) ? atual : '';
}
function atualizarJanela(linhas) {
  let min = '', max = '';
  for (const l of linhas) if (l._dia) { if (!min || l._dia < min) min = l._dia; if (!max || l._dia > max) max = l._dia; }
  // datas presas no começo/fim do período anterior acompanham os dados novos
  const iniLivre = !JAN.ini || JAN.ini === JAN.min, fimLivre = !JAN.fim || JAN.fim === JAN.max;
  JAN.ini = !iniLivre && JAN.ini >= min && JAN.ini <= max ? JAN.ini : min;
  JAN.fim = !fimLivre && JAN.fim >= min && JAN.fim <= max ? JAN.fim : max;
  JAN.min = min; JAN.max = max;
  for (const id of ['jan-ini', 'jan-fim']) { $(id).min = min; $(id).max = max; }
  $('jan-ini').value = JAN.ini;
  $('jan-fim').value = JAN.fim;
  aplicarPreset();
}
function aplicarPreset() {
  if (JAN.preset == null || !JAN.max) return;
  let ini = JAN.min;
  if (JAN.preset > 0) { const d = dataDe(JAN.max); d.setDate(d.getDate() - (JAN.preset - 1)); ini = isoDe(d) < JAN.min ? JAN.min : isoDe(d); }
  $('jan-ini').value = ini;
  $('jan-fim').value = JAN.max;
}
function marcarPreset() { document.querySelectorAll('.presets button').forEach(b => b.classList.toggle('ativo', JAN.preset != null && +b.dataset.p === JAN.preset)); }
function janelaPreset(dias) { JAN.preset = dias; marcarPreset(); aplicarPreset(); janelaAlterada(); }
function janelaManual() { JAN.preset = null; marcarPreset(); janelaAlterada(); }
function janelaAlterada() {
  JAN.ini = $('jan-ini').value;
  JAN.fim = $('jan-fim').value;
  const sis = $('jan-sis').value, universo = sis ? ULT.filter(l => l.sistema === sis) : ULT;
  const L = universo.filter(l => l._dia && (!JAN.ini || l._dia >= JAN.ini) && (!JAN.fim || l._dia <= JAN.fim));
  const nd = new Set(L.map(l => l._dia)).size;
  $('jan-info').textContent = `${fmtNum(L.length)} alterações · ${nd} ${nd === 1 ? 'dia' : 'dias'} de detecção`;
  GRAF.escopo = {L, universo};
  GRAF.sujo = true;
  renderGraficos();
}
function renderGraficos() {
  if (abaAtiva() !== 2) { GRAF.sujo = true; return; }  // aba oculta não tem largura: desenha ao abrir
  GRAF.sujo = false;
  GRAF.largura = document.querySelector('#aba-2 .grid2').clientWidth;
  TIPS.clear(); CROSS.clear(); esconderTip();
  const ctx = contexto(GRAF.escopo.L, GRAF.escopo.universo);
  renderKpis(ctx);
  document.querySelectorAll('#aba-2 .chart-card').forEach(card => {
    const fn = GRAFICOS[card.dataset.g];
    if (card.hidden || !fn) return;
    const cs = getComputedStyle(card), W = Math.max(280, Math.floor(card.clientWidth - parseFloat(cs.paddingLeft) - parseFloat(cs.paddingRight)));
    let r;
    try { r = ctx.est ? fn(ctx, W) : vazio(); }
    catch (e) { console.error(card.dataset.g, e); r = vazio('Não foi possível desenhar este gráfico: ' + e.message); }
    card.querySelector('.g-corpo').innerHTML = r.html;
    card.querySelector('.g-tabela').innerHTML = r.tabela ? tabelaHtml(r.tabela[0], r.tabela[1]) : '';
    card.querySelector('.nota').innerHTML = r.nota || '';
    const bt = card.querySelector('.tbl-toggle');
    bt.hidden = !r.tabela;
    if (!r.tabela && card.classList.contains('ver-tabela')) alternarTabela(bt);
  });
}
function alternarTabela(bt) {
  const card = bt.closest('.chart-card'), on = card.classList.toggle('ver-tabela');
  bt.setAttribute('aria-pressed', String(on));
  bt.textContent = on ? 'Gráfico' : 'Tabela';
}
document.addEventListener('click', e => { const bt = e.target.closest('.tbl-toggle'); if (bt) alternarTabela(bt); });
ligarInteracao($('aba-2'));
let _redim = null;
new ResizeObserver(() => {
  const w = document.querySelector('#aba-2 .grid2').clientWidth;
  if (!w || Math.abs(w - GRAF.largura) < 4) return;
  clearTimeout(_redim);
  _redim = setTimeout(renderGraficos, 150);
}).observe(document.querySelector('#aba-2 .grid2'));


// ════════════════════════════════════════════ abas, Resumo e Detalhamento
function trocarAba(i) {
  document.querySelectorAll('.main-btn').forEach(b => b.classList.toggle('active', +b.dataset.aba === i));
  document.querySelectorAll('.pane').forEach(p => p.classList.toggle('active', p.id === 'aba-' + i));
  try { localStorage.setItem('painel-liberacao-aba', String(i)); } catch (e) { /* sem armazenamento local */ }
  if (i === 2 && GRAF.sujo) renderGraficos();
}


function tabela(id, cabs, linhas) {
  if (!linhas.length) { $(id).innerHTML = '<p class="vazio">Nenhum registro para os filtros informados.</p>'; return; }
  const head = cabs.map(t => `<th onclick="sortTable(this)" title="Clique para ordenar">${esc(t)}</th>`).join('');
  const corpo = linhas.map(l => `<tr class="${l.cls || ''}">${l.cells.map(x =>
    `<td${x.v !== undefined ? ` data-v="${esc(x.v)}"` : ''}>${esc(x.t)}</td>`).join('')}</tr>`).join('');
  $(id).innerHTML = `<section class="bloco"><input class="search-box" placeholder="Buscar..." oninput="filterTable(this)">` +
    `<div class="tbl-wrap"><table class="exp-table"><thead><tr>${head}</tr></thead><tbody>${corpo}</tbody></table></div></section>`;
}


function sortTable(th) {
  const tbody = th.closest('table').querySelector('tbody');
  const idx = Array.from(th.parentNode.children).indexOf(th);
  const asc = !th.classList.contains('asc');
  th.parentNode.querySelectorAll('th').forEach(t => t.classList.remove('asc', 'desc'));
  th.classList.add(asc ? 'asc' : 'desc');
  const chave = td => td.dataset.v !== undefined ? td.dataset.v : td.textContent.trim();
  Array.from(tbody.rows).sort((a, b) => {
    const av = chave(a.cells[idx]), bv = chave(b.cells[idx]);
    const an = Number(av), bn = Number(bv);
    const cmp = (av !== '' && bv !== '' && !isNaN(an) && !isNaN(bn)) ? an - bn : av.localeCompare(bv, 'pt');
    return asc ? cmp : -cmp;
  }).forEach(r => tbody.appendChild(r));
}


function filterTable(input) {
  const q = input.value.toLowerCase();
  input.closest('.bloco').querySelectorAll('tbody tr').forEach(row => {
    row.style.display = row.textContent.toLowerCase().includes(q) ? '' : 'none';
  });
}


function enriquecer(linhas) {  // campos derivados (prefixo _), calculados uma vez por consulta
  const du = new Map();
  for (const l of linhas) {
    l._min = l._dia = l._def = l._min1 = l._dur = l._var = l._busca = null;
    if (l.detectado_em) {
      l._min = minutosDoDia(l.detectado_em);
      l._dia = l.detectado_em.slice(0, 10);
      if (l.date_ref) {
        const k = l.date_ref.slice(0, 10) + l._dia;
        if (!du.has(k)) du.set(k, diasUteis(l.date_ref, l._dia));
        l._def = du.get(k);
      }
      if (l.primeira_deteccao) { l._min1 = minutosDoDia(l.primeira_deteccao); l._dur = (msDe(l.detectado_em) - msDe(l.primeira_deteccao)) / 60000; }
    }
    const a = numero(l.cota_anterior), n = numero(l.cota_novo);
    if (a != null && n != null && a !== 0) l._var = (n / a - 1) * 100;
  }
}


function render(j) {
  const r = j.resumo;
  $('sub').innerHTML = 'Detecção desde: &nbsp;<strong>' + fmtData(j.data_deteccao) + '</strong>' +
    (j.data_ref_min ? ' &nbsp;|&nbsp; Data Ref. a partir de: &nbsp;<strong>' + fmtData(j.data_ref_min) + '</strong>' : '');
  const cards = [
    ['Registros', r.total, '#000D3C'],
    ['Com alteração', r.com_alteracao, '#c0392b'],
    ['Sem alteração', r.sem_alteracao, '#1e7e34'],
    ['Fundos distintos', r.fundos, '#000D3C'],
    ['Status Cota alterado', r.status_cota, '#EC7000'],
    ['Status Banda alterado', r.status_banda, '#EC7000'],
    ['Cota alterada', r.cota, '#EC7000'],
  ];
  $('cards').innerHTML = cards.map(([t, v, cor]) =>
    `<div class="card" style="border-top:4px solid ${cor}"><p class="card-lbl">${esc(t)}</p>` +
    `<p class="card-val" style="color:${cor}">${fmtNum(v)}</p></div>`).join('');
  tabela('tbl-mesas', ['Mesa de Gestão', 'Registros', 'Com alteração', 'Sem alteração', '% Alteração'],
    r.mesas.map(m => ({cls: m.com_alteracao ? 'com-alteracao' : '', cells: [
      c(m.mesa), c(fmtNum(m.registros), m.registros), c(fmtNum(m.com_alteracao), m.com_alteracao),
      c(fmtNum(m.sem_alteracao), m.sem_alteracao),
      c(m.pct.toFixed(1).replace('.', ',') + '%', m.pct)]})));
  enriquecer(j.linhas);
  DET.linhas = j.linhas;
  DET.n = 200;
  renderDetalhe();
  ULT = j.linhas;
  atualizarSistemas(ULT);
  atualizarJanela(ULT);
  janelaAlterada();
}


const CAMPOS_DET = [
  ['detectado_em', 'Detectado em', fmtData], ['primeira_deteccao', '1ª detecção', fmtData], ['date_ref', 'Data Ref.', fmtData],
  ['sistema', 'Sistema'], ['fundo', 'Fundo'], ['mesa_gestao', 'Mesa Gestão'], ['status_anterior', 'Status Cota (ant.)'],
  ['status_novo', 'Status Cota (novo)'], ['status_banda_anterior', 'Status Banda (ant.)'],
  ['status_banda_novo', 'Status Banda (novo)'], ['cota_anterior', 'Cota (ant.)', fmtCota], ['cota_novo', 'Cota (novo)', fmtCota],
  ['_var', 'Var. cota', v => v == null ? '' : fmtVar(v)], ['n_eventos', 'Eventos'],
  ['alterou', 'Alterou', v => v ? 'Sim' : 'Não'],
];
const DET = {linhas: [], filtro: '', ord: null, asc: true, n: 200};
const txtCampo = (l, k) => l[k] == null ? '' : String(l[k]);
// a busca procura no texto como aparece na tela (datas dd/mm/aaaa, cota com vírgula); montado na 1ª busca
const textoBusca = l => l._busca ?? (l._busca = CAMPOS_DET.map(([k, , f]) => f ? f(l[k]) : txtCampo(l, k)).join(SEP).toLowerCase());


function ordenarDet(i) {
  const k = CAMPOS_DET[i][0];
  DET.asc = DET.ord === k ? !DET.asc : true;
  DET.ord = k;
  renderDetalhe();
}


function linhasDetalhe() {
  const q = DET.filtro.toLowerCase();
  let L = q ? DET.linhas.filter(l => textoBusca(l).includes(q)) : DET.linhas;
  if (DET.ord) {  // números (inclusive cota em texto) em ordem numérica; vazios sempre no fim
    const k = DET.ord, dir = DET.asc ? 1 : -1;
    const chave = l => { const v = l[k]; if (v == null || v === '') return null; const n = numero(v); return n != null ? n : String(v); };
    const cmp = (x, y) => typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y), 'pt');
    L = L.map(l => [chave(l), l]).sort(([x], [y]) => x === null ? (y === null ? 0 : 1) : y === null ? -1 : cmp(x, y) * dir).map(p => p[1]);
  }
  return L;
}


function renderDetalhe() {
  const L = linhasDetalhe();
  if (!L.length) { $('det-corpo').innerHTML = '<p class="vazio">Nenhum registro para os filtros informados.</p>'; return; }
  const head = CAMPOS_DET.map(([k, t], i) => `<th onclick="ordenarDet(${i})" title="Clique para ordenar" ` +
    `class="${DET.ord === k ? (DET.asc ? 'asc' : 'desc') : ''}">${esc(t)}</th>`).join('');
  const fim = Math.min(L.length, DET.n);
  const corpo = L.slice(0, fim).map(l => `<tr class="${l.alterou ? 'com-alteracao' : ''}">` +
    CAMPOS_DET.map(([k, , f]) => `<td>${esc(f ? f(l[k]) : txtCampo(l, k))}</td>`).join('') + '</tr>').join('');
  const resto = L.length - fim;
  $('det-corpo').innerHTML = `<div class="tbl-wrap"><table class="exp-table"><thead><tr>${head}</tr></thead><tbody>${corpo}</tbody></table></div>` +
    `<p class="nota-tabela">Mostrando ${fmtNum(fim)} de ${fmtNum(L.length)} linhas` +
    (resto > 0 ? ` &nbsp; <button class="btn sec" onclick="DET.n += 200; renderDetalhe()">Mostrar mais 200</button>` : '') + '</p>';
}


function exportarCsv() {  // todas as linhas filtradas/ordenadas do Detalhamento (; e BOM para o Excel)
  const L = linhasDetalhe();
  if (!L.length) return;
  const cel = s => /[";\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  const texto = [CAMPOS_DET.map(([, t]) => cel(t)).join(';'),
    ...L.map(l => CAMPOS_DET.map(([k, , f]) => cel(f ? f(l[k]) : txtCampo(l, k))).join(';'))].join('\r\n');
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob(['﻿' + texto], {type: 'text/csv;charset=utf-8'}));
  a.download = 'liberacao_fundos_' + hojeIso() + '.csv';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}


// ════════════════════════════════════════════ carga
function filtrosNaUrl() {
  const q = new URLSearchParams();
  for (const [k, v] of new FormData($('filtros'))) if (v) q.set(k, v);
  history.replaceState(null, '', q.toString() ? '?' + q : location.pathname);
}


async function carregar() {
  const meu = ++seq;
  $('status').textContent = 'Consultando...';
  $('status').className = 'status';
  document.body.classList.add('carregando');
  try {
    filtrosNaUrl();
    const r = await fetch('/api/dados?' + new URLSearchParams(new FormData($('filtros'))));
    const j = await r.json();
    if (meu !== seq) return;
    if (!r.ok) throw new Error(j.erro || 'falha na consulta');
    render(j);
    $('status').textContent = 'Atualizado às ' + new Date().toLocaleTimeString('pt-BR');
  } catch (e) {
    if (meu === seq) { $('status').textContent = 'Erro: ' + e.message; $('status').className = 'status erro'; }
  } finally {
    if (meu === seq) document.body.classList.remove('carregando');
  }
}


let _auto = null;
function autoAtualizar(ligado) { clearInterval(_auto); _auto = ligado ? setInterval(carregar, 5 * 60 * 1000) : null; }
function limpar() { $('filtros').reset(); autoAtualizar(false); carregar(); }


async function iniciar() {
  let aba = 0;
  try { aba = +localStorage.getItem('painel-liberacao-aba') || 0; } catch (e) { /* sem armazenamento local */ }
  trocarAba(aba);
  marcarPreset();
  try {
    const r = await fetch('/api/opcoes'), o = await r.json();
    if (!r.ok) throw new Error(o.erro || 'falha ao listar fundos e mesas');
    $('lista-fundos').innerHTML = o.fundos.map(f => `<option value="${esc(f)}">`).join('');
    $('mesa').innerHTML = '<option value="">Todas</option>' + o.mesas.map(m => `<option value="${esc(m)}">${esc(m)}</option>`).join('');
  } catch (e) {
    console.error(e);
  }
  for (const [k, v] of new URLSearchParams(location.search)) { const el = $('filtros').elements[k]; if (el) el.value = v; }
  $('filtros').addEventListener('change', e => { if (e.target.id !== 'auto') carregar(); });
  carregar();
}
iniciar();
"""


PAGINA = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<meta name="color-scheme" content="light">
<link rel="icon" href="data:,">
<title>Painel Liberação Fundos</title>
<style>""" + CSS + """</style>
</head>
<body>
__DEMO__
<header class="hdr"><div class="hdr-inner">
  <div><h1>Painel Liberação Fundos</h1><p class="sub" id="sub">Carregando...</p></div>
  <div class="brand"><span>Itaú Asset Management</span>__LOGO__</div>
</div></header>
<div class="nav-wrapper"><nav class="nav-main">
  <button class="main-btn active" data-aba="0" onclick="trocarAba(0)">Resumo</button>
  <button class="main-btn" data-aba="1" onclick="trocarAba(1)">Detalhamento</button>
  <button class="main-btn" data-aba="2" onclick="trocarAba(2)">Gráficos</button>
</nav></div>
<main class="content">
  <form id="filtros" class="filtros" onsubmit="event.preventDefault(); carregar()">
    <label>Data detecção
      <input type="date" name="data" title="Eventos detectados a partir desta data. Vazio = hoje"></label>
    <label>Data ref. a partir de
      <input type="date" name="data_ref_min"></label>
    <label>Fundo
      <input type="text" name="fundo" list="lista-fundos" placeholder="Todos" autocomplete="off"></label>
    <label>Mesa de gestão
      <select name="mesa" id="mesa"><option value="">Todas</option></select></label>
    <label>Alterou
      <select name="alterou">
        <option value="">Todos</option>
        <option value="1">Com alteração</option>
        <option value="0">Sem alteração</option>
      </select></label>
    <button type="submit" class="btn">Aplicar</button>
    <button type="button" class="btn sec" onclick="limpar()">Limpar</button>
    <label class="auto" title="Recarrega os dados a cada 5 minutos (a carga do SVC roda a cada 5 min)">
      <input type="checkbox" id="auto" onchange="autoAtualizar(this.checked)"> Atualizar a cada 5 min</label>
    <span class="status" id="status"></span>
  </form>
  <datalist id="lista-fundos"></datalist>
  <section class="pane active" id="aba-0">
    <h2 class="aba-title">Resumo</h2>
    <div class="cards" id="cards"></div>
    <div id="tbl-mesas"></div>
  </section>
  <section class="pane" id="aba-1">
    <h2 class="aba-title">Detalhamento</h2>
    <div class="det-barra">
      <input class="search-box" placeholder="Buscar em todas as linhas..." oninput="DET.filtro = this.value; DET.n = 200; renderDetalhe()">
      <button type="button" class="btn sec" onclick="exportarCsv()" title="Exporta todas as linhas filtradas (não só as 200 da tela)">Exportar CSV</button>
    </div>
    <div id="det-corpo"></div>
  </section>
  <section class="pane" id="aba-2">
    <h2 class="aba-title">Gráficos</h2>
    <div class="filtros">
      <label>Período de detecção, de
        <input type="date" id="jan-ini" onchange="janelaManual()"></label>
      <label>até
        <input type="date" id="jan-fim" onchange="janelaManual()"></label>
      <div class="presets" role="group" aria-label="Períodos prontos">
        <button type="button" data-p="1" onclick="janelaPreset(1)">Último dia</button>
        <button type="button" data-p="7" onclick="janelaPreset(7)">7 dias</button>
        <button type="button" data-p="30" onclick="janelaPreset(30)">30 dias</button>
        <button type="button" data-p="0" onclick="janelaPreset(0)">Tudo</button>
      </div>
      <label>Sistema
        <select id="jan-sis" onchange="janelaAlterada()"><option value="">Todos</option></select></label>
      <span class="status" id="jan-info"></span>
    </div>
    <div class="kpis" id="g-kpis"></div>
    <div class="grid2">__GRAFICOS__</div>
  </section>
</main>
<footer class="footer">Fonte: DBSX337 (svc_fato_cota_dia, svc_fato_evento) | Linha laranja = houve alteração no dia</footer>
<script>""" + JS + """</script>
</body>
</html>
"""



# chave de MOSTRAR_GRAFICOS -> (título, ocupa a linha inteira?, descrição do que o gráfico mostra)
GRAFICOS_CARTOES = {
    "hora": ("Distribuição intradiária das alterações", True,
             "Barras: fundo/dias por faixa do horário do último evento. Curva: densidade suavizada "
             "(KDE gaussiano, banda de Silverman) na mesma escala das barras. P50/P90: percentis do horário."),
    "acumulado": ("Alterações acumuladas ao longo do dia", False,
                  "Último dia de detecção em destaque; cada dia anterior em cinza e a mediana deles em azul."),
    "evolucao": ("Horário de liberação por dia", False,
                 "Mediana (P50) do horário do último evento por dia de detecção, com a faixa P10–P90."),
    "boxplot": ("Horário por mesa", True,
                "Caixa: P25 a P75; traço: mediana; hastes: até 1,5 × IQR; círculos: atípicos. "
                "Ordenado pela mediana (15 mesas com mais alterações)."),
    "heat": ("Mapa de calor: mesa × hora", False,
             "Fundo/dias com alteração por mesa e hora do último evento. As 15 mesas com mais "
             "alterações, da mais cedo para a mais tarde (mediana do horário)."),
    "mesa": ("Fundos alterados por mesa", False,
             "Fundos distintos com alteração; entre parênteses, % dos fundos da mesa na consulta."),
    "top_fundos": ("Top 10 fundos com mais eventos", False,
                   "Eventos detectados (todas as mudanças de campo) somados por fundo."),
    "data": ("Alterações por data de referência", True,
             "Fundo/dias com alteração por data ref., com média móvel de 5 datas, tendência linear "
             "(mínimos quadrados) e datas atípicas pelo z robusto. Em cinza, datas que o período de "
             "detecção cobre só em parte (ficam fora das estatísticas)."),
    "defasagem": ("Defasagem entre data ref. e detecção", False,
                  "Dias úteis (seg–sex, sem feriados) entre a data ref. e o último evento."),
    "eventos": ("Eventos por fundo/dia", False,
                "Quantas mudanças de campo foram detectadas em cada fundo/dia/sistema."),
    "campo": ("Alterações por campo", False, "Fundo/dias em que o campo mudou ao menos uma vez."),
    "sistema": ("Alterações por sistema", False, "Fundo/dias com alteração por sistema e horário mediano."),
    "transicoes": ("Transições de status", True,
                   "Do status antes do primeiro evento ao status depois do último, no período."),
    "cota": ("Variação do valor da cota", True,
             "Cota nova ÷ cota anterior − 1, por fundo/dia. Atípica: |z robusto| ≥ 3,5, com "
             "z = 0,6745 · (x − mediana) / MAD. Faixas pela regra de Freedman–Diaconis."),
    "estatisticas": ("Estatísticas descritivas", True,
                     "Percentis por interpolação linear (como PERCENTIL.INC do Excel); assimetria e "
                     "curtose amostrais (como DISTORÇÃO e CURT)."),
}



def _cartoes_graficos():
    # grade de 2 colunas: cartões de meia largura formam pares na ordem; um que ficaria sozinho na
    # linha (vizinho largo ou oculto em MOSTRAR_GRAFICOS) ocupa a linha inteira, sem buraco na grade
    linhas = []
    for chave, (_, largo, _) in GRAFICOS_CARTOES.items():
        if not MOSTRAR_GRAFICOS.get(chave, True):
            continue
        if not largo and linhas and len(linhas[-1]) == 1 and not GRAFICOS_CARTOES[linhas[-1][0]][1]:
            linhas[-1].append(chave)
        else:
            linhas.append([chave])
    inteiros = {ln[0] for ln in linhas if len(ln) == 1}
    return "".join(
        f'<section class="chart-card{" wide" if chave in inteiros else ""}" data-g="{chave}"'
        f'{"" if MOSTRAR_GRAFICOS.get(chave, True) else " hidden"}>'
        f'<div class="card-cab"><div><h3>{titulo}</h3><p class="desc">{desc}</p></div>'
        f'<button type="button" class="tbl-toggle" aria-pressed="false" '
        f'title="Alterna entre o gráfico e a tabela com os mesmos dados">Tabela</button></div>'
        f'<div class="g-corpo"></div><div class="g-tabela"></div><p class="nota"></p></section>'
        for chave, (titulo, _, desc) in GRAFICOS_CARTOES.items())



@lru_cache(maxsize=1)
def _pagina():
    demo = ('<div class="demo">DEMONSTRAÇÃO: dados sintéticos (--demo), sem consulta ao banco</div>'
            if DEMO else "")
    return (PAGINA.replace("__DEMO__", demo).replace("__LOGO__", _logo_tag())
            .replace("__GRAFICOS__", _cartoes_graficos()).encode("utf-8"))



class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlparse(self.path)
        try:
            if url.path == "/":
                return self._enviar(200, "text/html; charset=utf-8", _pagina())
            if url.path == "/api/opcoes":
                return self._json(opcoes())
            if url.path == "/api/dados":
                return self._json(dados(parse_qs(url.query)))
            self._enviar(404, "text/plain; charset=utf-8", b"nao encontrado")
        except ConnectionError:
            pass  # o navegador fechou a conexão antes da resposta
        except Exception as e:
            try:
                self._json({"erro": str(e)}, 500)
            except ConnectionError:
                pass


    def _json(self, obj, status=200):
        body = json.dumps(obj, default=_json_default, ensure_ascii=False).encode("utf-8")
        self._enviar(status, "application/json; charset=utf-8", body)


    def _enviar(self, status, tipo, body):
        if len(body) > 1024 and "gzip" in self.headers.get("Accept-Encoding", ""):
            body = gzip.compress(body, compresslevel=6)
            self.send_response(status)
            self.send_header("Content-Encoding", "gzip")
        else:
            self.send_response(status)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


    def log_message(self, fmt, *args):
        pass



def main():
    global DEMO
    ap = argparse.ArgumentParser(description="Painel Liberação Fundos (localhost)")
    ap.add_argument("--porta", type=int, default=8765)
    ap.add_argument("--sem-navegador", action="store_true")
    ap.add_argument("--demo", action="store_true",
                    help="dados sintéticos, sem consultar o banco (para ver o painel fora da rede)")
    args = ap.parse_args()
    DEMO = args.demo


    servidor = ThreadingHTTPServer(("127.0.0.1", args.porta), Handler)
    url = f"http://127.0.0.1:{args.porta}/"
    print(f"Painel rodando em {url}{'  [DEMO]' if DEMO else ''}  (Ctrl+C para encerrar)")
    if not args.sem_navegador:
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        servidor.server_close()



if __name__ == "__main__":
    main()
