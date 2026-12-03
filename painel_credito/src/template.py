# ─────────────────────────────────────────────
# painel_credito/src/template.py
# Layout do taxa_media/html_report.py (cores Itaú, cabeçalho navy com a faixa laranja, abas em pílula, cartões,
# tabelas ordenáveis com filtro, tooltip e ficha em janela) para o painel e para as páginas dos módulos. Autocontido
# como o do taxa média: não importa nada das outras pastas (projetos irmãos aqui não se importam entre si), não usa
# pandas e a página sai num .html só, que abre do disco (file://), sem servidor nem internet.
#
# Página de um módulo: monte as abas com os componentes daqui (tabela, filtros, kpi, secao, tag, link...) e grave
#   gravar(os.path.join(SAIDA_DIR, "<chave>.html"),
#          pagina("CARTEIRA DIÁRIA", "Painel de Crédito &nbsp;|&nbsp; Data: <strong>02/12/2026</strong>", abas,
#                 voltar="index.html"))
# O botão ‹ PAINEL, à esquerda das abas, volta aos quadrados. Os gráficos em SVG do taxa média (_grafico_serie,
# _barras_h, _cascata, _dispersao...) não vieram: copie de lá o que o módulo precisar.
# ─────────────────────────────────────────────

import base64
import os
from datetime import date, datetime

# ── Paleta Itaú (igual a taxa_media/html_report.py) ───────────────────────────
ITAU_DARK = "#000D3C"
ITAU_ORANGE = "#EC7000"
ITAU_GRAY = "#e0e0e0"
ITAU_GRAY2 = "#aaaaaa"
ROW_PAR = "#eaf0fb"

# Tinta: texto, eixos e grade nunca usam a cor de uma série.
_TINTA = "#1a1a2e"
_TINTA_FRACA = "#7a8194"
_GRADE = "#e6e9f0"
_BASE = "#b9c0cf"

_DIR = os.path.dirname(os.path.abspath(__file__))
# Logo da página: painel_credito/input/logo.png (se não existir, a página fica sem logo).
_LOGO_PATH = os.path.join(_DIR, "..", "input", "logo.png")


# ── Formatação ───────────────────────────────────────────────────────────────
def esc(s):
    return (str(s).replace("&", "&amp;").replace('"', "&quot;").replace("'", "&#39;")
            .replace("<", "&lt;").replace(">", "&gt;"))


def vazio(v):
    """None, NaN, NaT, pd.NA ou texto em branco."""
    if v is None:
        return True
    if isinstance(v, str):
        return not v.strip()
    try:
        return bool(v != v)  # NaN e NaT são diferentes de si mesmos
    except TypeError:  # pd.NA: a comparação devolve NA, que não vira bool
        return True
    except ValueError:
        return False


def br(x, casas=2):
    """Número no formato brasileiro (1.234,56)."""
    return f"{x:,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def rs(v):
    """R$ compacto (R$ 548,3 mi), para cartões, rótulos e tooltips; nas tabelas, o valor cheio (formato int)."""
    if vazio(v):
        return "—"
    for limite, sufixo in ((1e9, "bi"), (1e6, "mi"), (1e3, "mil")):
        if abs(v) >= limite:
            return f"R$ {br(v / limite, 1)} {sufixo}"
    return f"R$ {br(v, 0)}"


def data_br(v):
    return "" if vazio(v) else v.strftime("%d/%m/%Y")


def data_hora(v):
    return "" if vazio(v) else v.strftime("%d/%m/%Y %H:%M")


def plural(n, palavra, plural_=None):
    return f"{br(n, 0)} {palavra if n == 1 else plural_ or palavra + 's'}"


def _iso(v):
    """Chave de ordenação da data: ISO, com a hora quando tem."""
    return v.isoformat() if isinstance(v, datetime) else v.strftime("%Y-%m-%d")


# ── Componentes ──────────────────────────────────────────────────────────────
def tag(texto, classe="t-info"):
    """Etiqueta: t-ok (verde), t-aviso (laranja), t-erro (vermelho), t-info (cinza) ou t-total (navy)."""
    return f'<span class="tag {classe}">{esc(texto)}</span>'


def link(texto, href, nova_aba=False):
    alvo = ' target="_blank" rel="noopener"' if nova_aba else ""
    return f'<a class="lk" href="{esc(href)}"{alvo}>{esc(texto)}</a>'


# formato de cada coluna das tabelas: valor (não vazio) -> texto da célula
_FMT = {
    "data": data_br,
    "datahora": data_hora,
    "int": lambda v: br(v, 0),
    "t2": lambda v: br(v, 2),
    "t4": lambda v: br(v, 4),
    "pu": lambda v: br(v, 6),
    "pct": lambda v: br(v, 2) + "%",
    "dif": lambda v: ("+" if v > 0 else "") + br(v, 2),
    "rs": rs,
}


def _celula(v, fmt):
    """<td> com data-v (número cru ou data ISO) para a ordenação; vazio fica com data-v vazio e vai para o fim.
    Formatos de texto: texto, longo (alinhado à esquerda, quebrando linha) e html (já escapado por quem chama)."""
    if vazio(v):
        return '<td data-v=""></td>'
    if fmt == "html":
        return f"<td>{v}</td>"
    if fmt in ("texto", "longo") or isinstance(v, str):
        classe = ' class="txt"' if fmt == "longo" else ""
        return f"<td{classe}>{esc(v)}</td>"
    if isinstance(v, (datetime, date)):
        return f'<td data-v="{_iso(v)}">{_FMT.get(fmt, data_br)(v)}</td>'
    return f'<td class="num" data-v="{float(v):.12g}">{_FMT[fmt](v)}</td>'


def tabela(linhas, colunas, tid=None, attrs=(), rodape=(), alta=False, extra=""):
    """Tabela ordenável (clique no título da coluna). linhas: DataFrame ou lista de dicts; colunas: [(coluna, título,
    formato, dica)], formato = texto, longo, html ou uma chave de _FMT, e dica = tooltip do título; attrs: [(nome,
    coluna)] que viram data-<nome> de cada linha (filtros); rodape: linhas de total ({coluna: valor}) no tfoot, fora
    da ordenação; alta: rolagem própria com o título fixo; extra: atributos a mais do <table>."""
    if hasattr(linhas, "to_dict"):
        linhas = linhas.to_dict("records")
    cab = "".join(f'<th onclick="sortTable(this)" title="{esc(dica)} (clique para ordenar)">{esc(titulo)}</th>'
                  for _, titulo, _, dica in colunas)
    corpo = []
    for r in linhas:
        dados = "".join(f' data-{nome}="{"" if vazio(r.get(c)) else esc(r.get(c))}"' for nome, c in attrs)
        corpo.append(f"<tr{dados}>" + "".join(_celula(r.get(c), fmt) for c, _, fmt, _ in colunas) + "</tr>")
    pe = "".join("<tr>" + "".join(_celula(t.get(c), fmt) for c, _, fmt, _ in colunas) + "</tr>" for t in rodape)
    ident = f' id="{esc(tid)}"' if tid else ""
    return (f'<div class="tbl-wrap{" alta" if alta else ""}"><table class="exp-table"{ident}{extra}>'
            f'<thead><tr>{cab}</tr></thead><tbody>{"".join(corpo)}</tbody>'
            f'{f"<tfoot>{pe}</tfoot>" if pe else ""}</table></div>')


def filtros(tid, selects=(), dica="Filtrar"):
    """Barra acima da tabela tid: busca por texto (sem acento, sem caixa), um select por atributo da linha (selects:
    [(campo, rótulo, opções)], com o campo em attrs da tabela) e a contagem de linhas."""
    partes = [f'<input class="filtro-busca" data-alvo="{esc(tid)}" type="search" placeholder="{esc(dica)}">']
    for campo, rotulo, opcoes in selects:
        ops = "".join(f'<option value="{esc(o)}">{esc(o)}</option>' for o in opcoes)
        partes.append(f'<label class="filtro-rot">{esc(rotulo)} <select class="filtro-sel" data-alvo="{esc(tid)}" '
                      f'data-campo="{esc(campo)}"><option value="">Todos</option>{ops}</select></label>')
    partes.append(f'<span class="filtro-cont" data-alvo="{esc(tid)}"></span>')
    return f'<div class="toolbar">{"".join(partes)}</div>'


def kpi(rotulo, valor, sub="", cor=ITAU_DARK, extra=""):
    """Cartão de número (rótulo, valor e uma linha de contexto); extra = atributos do cartão, ex.: ' data-ir="aba"'
    (clique abre a aba) ou ' data-filtra="tid" data-campo="c" data-valor="v"' (clique filtra a tabela)."""
    return (f'<div class="kpi" style="border-top-color:{cor}"{extra}><div class="kpi-rot">{esc(rotulo)}</div>'
            f'<div class="kpi-val">{esc(valor)}</div>'
            f'{f"<div class=kpi-sub>{esc(sub)}</div>" if sub else ""}</div>')


def secao(titulo, conteudo, explica=""):
    """Bloco branco com título e, opcionalmente, uma linha de como ler (explica, em HTML)."""
    return (f'<div class="pnl-chart-box"><div class="pnl-chart-title">{esc(titulo)}</div>'
            f'{f"<p class=explica>{explica}</p>" if explica else ""}{conteudo}</div>')


def ficha(ident, conteudo, estreita=False):
    """Conteúdo de uma ficha (janela sobre a página), guardado num <template>: o elemento com data-ficha="<ident>"
    abre a ficha no clique. O título do conteúdo deve ter id="ficha-titulo" (rótulo da janela)."""
    largura = ' data-largura="estreita"' if estreita else ""
    return f'<template id="{esc(ident)}"{largura}>{conteudo}</template>'


# Ícones dos quadrados: traço de 24×24 na cor do texto (currentColor).
ICONES = {
    "pulso": '<path d="M3 12h4l3-8 4 16 3-8h4"/>',
    "cascata": ('<path d="M3 21h18"/><rect x="4" y="11" width="3.5" height="10" rx=".6"/>'
                '<rect x="10.25" y="6" width="3.5" height="5" rx=".6"/>'
                '<rect x="16.5" y="6" width="3.5" height="15" rx=".6"/>'),
    "carteira": ('<rect x="3" y="7" width="18" height="13" rx="2"/>'
                 '<path d="M9 7V5a2 2 0 0 1 2-2h2a2 2 0 0 1 2 2v2"/><path d="M3 13h18"/>'),
    "dispersao": ('<path d="M4 4v16h16"/><circle cx="9" cy="14" r="1.6"/><circle cx="12.5" cy="9.5" r="1.6"/>'
                  '<circle cx="16.5" cy="12.5" r="1.6"/><circle cx="17.5" cy="6.5" r="1.6"/>'),
    "taxa": '<path d="M19 5 5 19"/><circle cx="7" cy="7" r="2.5"/><circle cx="17" cy="17" r="2.5"/>',
    "linha": '<path d="M4 4v16h16"/><path d="m7 15 4-5 3 3 5-6"/>',
    "pizza": '<path d="M12 3a9 9 0 1 0 9 9h-9z"/><path d="M15 3.5A9 9 0 0 1 20.5 9H15z"/>',
    "alerta": '<path d="M12 3 2 20h20L12 3z"/><path d="M12 10v4"/><path d="M12 17h.01"/>',
    "calendario": '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "predio": ('<rect x="5" y="3" width="14" height="18" rx="1"/>'
               '<path d="M9 7h2M13 7h2M9 11h2M13 11h2M9 15h2M13 15h2M11 21v-3h2v3"/>'),
    "escudo": '<path d="M12 3 4 6v6c0 4.5 3.4 8 8 9 4.6-1 8-4.5 8-9V6l-8-3z"/><path d="m9 12 2 2 4-4"/>',
    "documento": '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4M9 12h6M9 16h6"/>',
    "grade": ('<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/>'
              '<rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>'),
}


def icone(nome):
    """SVG do ícone (nome de ICONES; outro nome ou vazio vira a grade)."""
    return ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" '
            f'stroke-linejoin="round" aria-hidden="true">{ICONES.get(nome) or ICONES["grade"]}</svg>')


def _logo_tag():
    if not os.path.exists(_LOGO_PATH):
        return ""
    with open(_LOGO_PATH, "rb") as f:
        b64 = base64.b64encode(f.read()).decode()
    return f'<img src="data:image/png;base64,{b64}" class="logo-img" alt="Itaú">'


# ── Página ───────────────────────────────────────────────────────────────────
def pagina(titulo, subtitulo, abas, rodape="", voltar=None, titulo_aba=None, extra=""):
    """HTML completo: cabeçalho (titulo e a linha subtitulo, em HTML), a barra de abas e o rodapé (HTML).
    abas: [(chave, rótulo, html)], a 1ª aberta (o endereço aceita #aba=<chave>); voltar: endereço do painel (ex.:
    "index.html"), que vira o botão ‹ PAINEL à esquerda das abas; titulo_aba: o título da aba do navegador (padrão:
    titulo); extra: HTML a mais no fim do <body> (as fichas, um JSON de dados, o <script> do módulo)."""
    nav = ""
    if voltar:
        nav += (f'<a class="nav-voltar" href="{esc(voltar)}" title="Voltar ao painel com todos os módulos">'
                '<span aria-hidden="true">‹</span>PAINEL</a>')
    nav += "".join(f'<button class="perf-tab-btn{" active" if i == 0 else ""}" data-aba="{esc(aba)}">'
                   f'{esc(rotulo)}</button>' for i, (aba, rotulo, _) in enumerate(abas))
    paineis = "".join(f'<div class="perf-pane{" active" if i == 0 else ""}" data-aba="{esc(aba)}">{html}</div>'
                      for i, (aba, _, html) in enumerate(abas))
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{esc(titulo_aba or titulo)}</title>
  <style>{_css()}</style>
</head>
<body>

<div class="hdr">
  <div class="hdr-inner">
    <div>
      <h1>{esc(titulo)}</h1>
      <p class="sub">{subtitulo}</p>
    </div>
    <div class="brand"><span>Itaú Asset Management</span>{_logo_tag()}</div>
  </div>
</div>

<div class="nav-wrapper">
  <nav class="perf-nav">{nav}</nav>
</div>

<div class="content">{paineis}</div>

<div class="footer">{rodape}</div>

<div id="ficha" class="ficha-fundo">
  <div class="ficha" role="dialog" aria-modal="true" aria-labelledby="ficha-titulo">
    <button class="ficha-fechar" title="Fechar (Esc)" aria-label="Fechar">✕</button>
    <div class="ficha-corpo"></div>
  </div>
</div>
{extra}
<script>{_js()}</script>
</body>
</html>"""


def gravar(caminho, html):
    """Grava a página (cria a pasta) e devolve o caminho."""
    os.makedirs(os.path.dirname(os.path.abspath(caminho)), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as arq:
        arq.write(html)
    return caminho


# ── CSS / JS ─────────────────────────────────────────────────────────────────
def _css():
    return f"""
    *, *::before, *::after {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f0f3fa; color: {_TINTA}; }}
    body.modal-aberto {{ overflow: hidden; }}
    [hidden] {{ display: none !important; }}

    .hdr {{ background: {ITAU_DARK}; padding: 24px 40px 0; }}
    .hdr::after {{ content: ''; display: block; height: 4px; background: {ITAU_ORANGE}; margin-top: 20px; }}
    .hdr-inner {{ display: flex; align-items: center; justify-content: space-between; gap: 24px; }}
    .hdr h1 {{ color: #fff; font-size: 1.7rem; font-weight: 700; letter-spacing: .06em; }}
    .hdr .sub {{ color: {ITAU_GRAY2}; font-size: .88rem; margin-top: 5px; line-height: 1.6; }}
    .hdr .sub strong {{ color: #fff; }}
    .brand {{ display: flex; align-items: center; gap: 12px; }}
    .brand span {{ color: {ITAU_GRAY2}; font-size: 2.1rem; font-weight: 700; letter-spacing: .04em; white-space: nowrap; }}
    .logo-img {{ height: 52px; width: auto; object-fit: contain; }}

    .nav-wrapper {{ position: sticky; top: 0; z-index: 100; box-shadow: 0 3px 10px rgba(0,0,0,.09); }}
    .perf-nav {{ background: #fff; display: flex; gap: 6px; flex-wrap: wrap; align-items: center;
                 padding: 12px 40px; border-bottom: 2px solid {ITAU_GRAY}; }}
    .perf-tab-btn {{ padding: 8px 22px; border: 2px solid {ITAU_ORANGE}; border-radius: 20px;
                     background: #fff; color: {ITAU_ORANGE}; font-weight: 700; font-size: .84rem; font-family: inherit;
                     cursor: pointer; transition: all .17s; white-space: nowrap; letter-spacing: .04em; }}
    .perf-tab-btn:hover {{ background: {ITAU_ORANGE}18; }}
    .perf-tab-btn.active {{ background: {ITAU_ORANGE}; color: #fff; box-shadow: 0 2px 10px {ITAU_ORANGE}55; }}
    .nav-voltar {{ color: {ITAU_DARK}; font-weight: 700; font-size: .8rem; text-decoration: none; letter-spacing: .04em;
                   border: 2px solid {ITAU_DARK}; border-radius: 20px; padding: 6px 16px; white-space: nowrap;
                   margin-right: 10px; }}
    .nav-voltar span {{ font-size: 1.3em; line-height: 0; margin-right: 3px; }}
    .nav-voltar:hover {{ background: {ITAU_DARK}; color: #fff; }}
    .perf-pane {{ display: none; animation: fadeIn .2s; }}
    .perf-pane.active {{ display: block; }}
    @keyframes fadeIn {{ from {{ opacity:0; transform:translateY(4px); }} to {{ opacity:1; transform:none; }} }}

    .content {{ padding: 28px 40px 50px; }}
    .aba-title {{ font-size: 1rem; font-weight: 700; color: {ITAU_ORANGE}; margin: 26px 0 14px;
                  text-transform: uppercase; letter-spacing: .08em; scroll-margin-top: 90px; }}
    .explica {{ font-size: .8rem; color: #5a6275; margin: 0 0 12px; line-height: 1.55; }}

    .tbl-wrap {{ overflow-x: auto; border-radius: 10px; box-shadow: 0 2px 16px rgba(0,0,0,.10); }}
    .tbl-wrap.alta {{ max-height: 70vh; overflow: auto; }}
    .exp-table {{ border-collapse: collapse; width: 100%; font-size: .83rem; background: #fff; min-width: 500px; }}
    .exp-table thead tr {{ background: {ITAU_DARK}; }}
    .exp-table th {{ color: #fff; background: {ITAU_DARK}; font-weight: 600; padding: 11px 14px; white-space: nowrap;
                     text-align: center; cursor: pointer; user-select: none; z-index: 2;
                     border-right: 1px solid #ffffff1a; position: sticky; top: 0; }}
    .exp-table th:hover {{ background: #112070; }}
    .exp-table th.asc::after  {{ content: ' ▲'; font-size: .6em; opacity: .8; }}
    .exp-table th.desc::after {{ content: ' ▼'; font-size: .6em; opacity: .8; }}
    .exp-table td {{ padding: 8px 14px; text-align: center; border-bottom: 1px solid {ITAU_GRAY};
                     border-right: 1px solid {ITAU_GRAY}; white-space: nowrap; }}
    .exp-table td.num {{ font-variant-numeric: tabular-nums; }}
    .exp-table td:first-child {{ text-align: left; font-weight: 600; }}
    .exp-table td.txt {{ text-align: left; white-space: normal; min-width: 260px; }}
    /* 1ª coluna fixa na rolagem horizontal das tabelas largas */
    .exp-table tbody tr {{ background: #fff; }}
    .exp-table td:first-child {{ position: sticky; left: 0; z-index: 1; background: inherit; }}
    .exp-table th:first-child {{ left: 0; z-index: 3; }}
    .exp-table td:last-child, .exp-table th:last-child {{ border-right: none; }}
    .exp-table tbody tr:nth-child(even) {{ background: {ROW_PAR}; }}
    .exp-table tbody tr:hover {{ background: #d6e4ff !important; transition: background .12s; }}
    .exp-table tfoot td, .exp-table tfoot td:first-child {{ background: #D9E1F2; font-weight: 700;
                                                             border-top: 2px solid {ITAU_DARK}; }}
    /* linhas, pelo attrs da tabela: data-destaque="casa" ganha a barra laranja e "ref" (índice de referência) sai
       em itálico; a linha com data-filtra filtra outra tabela no clique e fica laranja-clara com o filtro ligado */
    .exp-table tbody tr[data-destaque="casa"] td {{ font-weight: 600; }}
    .exp-table tbody tr[data-destaque="casa"] td:first-child {{ box-shadow: inset 4px 0 0 {ITAU_ORANGE}; }}
    .exp-table tbody tr[data-destaque="ref"] td {{ color: #5a6275; font-style: italic; }}
    .exp-table tbody tr[data-filtra] {{ cursor: pointer; }}
    .exp-table tbody tr.ativo {{ background: #fff0e0; }}

    .pnl-chart-box {{ background: #fff; border-radius: 10px; padding: 16px 20px;
                      box-shadow: 0 2px 12px rgba(0,0,0,.08); overflow: hidden; margin-bottom: 20px; }}
    .pnl-chart-title {{ font-size: .82rem; font-weight: 700; color: {ITAU_DARK};
                        text-transform: uppercase; letter-spacing: .05em; margin-bottom: 10px; }}
    .grid2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(440px, 1fr)); gap: 20px; }}
    .grid2 .pnl-chart-box {{ margin-bottom: 0; }}

    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px; margin-bottom: 20px; }}
    .kpi {{ background: #fff; border-radius: 10px; padding: 14px 18px; box-shadow: 0 2px 12px rgba(0,0,0,.08);
            border-top: 4px solid {ITAU_DARK}; }}
    .kpi-rot {{ font-size: .72rem; font-weight: 700; color: {_TINTA_FRACA}; text-transform: uppercase; letter-spacing: .06em; }}
    .kpi-val {{ font-size: 1.6rem; font-weight: 700; color: {ITAU_DARK}; margin-top: 6px; }}
    .kpi-sub {{ font-size: .78rem; color: {_TINTA_FRACA}; margin-top: 4px; line-height: 1.4; }}
    .kpi[data-ir], .kpi[data-filtra] {{ cursor: pointer; transition: box-shadow .15s, transform .15s; }}
    .kpi[data-ir]:hover, .kpi[data-filtra]:hover {{ box-shadow: 0 4px 18px rgba(0,0,0,.16); transform: translateY(-1px); }}
    .kpi.ativo, .card-filtro.ativo {{ outline: 2px solid {ITAU_ORANGE}; }}

    .tag {{ display: inline-flex; align-items: center; gap: 6px; padding: 2px 9px; border-radius: 10px;
            font-size: .74rem; font-weight: 600; white-space: nowrap; }}
    .t-total {{ background: {ITAU_DARK}; color: #fff; }}
    .t-ok {{ background: #e3f3e8; color: #1e5e34; }}
    .t-aviso {{ background: #fff0e0; color: #8a4200; }}
    .t-erro {{ background: #fdeceb; color: #a42a1e; }}
    .t-info {{ background: #eef1f6; color: #4a5468; }}

    .toolbar {{ display: flex; flex-wrap: wrap; align-items: center; gap: 10px 16px; margin-bottom: 10px; }}
    .filtro-busca {{ padding: 7px 12px; border: 1.5px solid {ITAU_GRAY}; border-radius: 8px; font: inherit;
                     font-size: .84rem; min-width: 260px; outline: none; background: #fff; }}
    .filtro-busca:focus, .filtro-sel:focus {{ border-color: {ITAU_ORANGE}; }}
    .filtro-rot {{ font-size: .8rem; font-weight: 600; color: {ITAU_DARK}; display: inline-flex; align-items: center; gap: 6px; }}
    .filtro-sel {{ padding: 6px 10px; border: 1.5px solid {ITAU_GRAY}; border-radius: 8px; font: inherit;
                   font-size: .82rem; cursor: pointer; background: #fff; outline: none; }}
    .filtro-cont {{ margin-left: auto; color: {_TINTA_FRACA}; font-size: .8rem; }}

    .cards {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 12px; margin-bottom: 18px; }}
    .card-filtro {{ display: flex; gap: 14px; align-items: flex-start; background: #fff; border-radius: 10px;
                    padding: 12px 16px; box-shadow: 0 2px 10px rgba(0,0,0,.07); border-left: 4px solid {ITAU_ORANGE};
                    cursor: pointer; }}
    .card-filtro:hover {{ box-shadow: 0 4px 16px rgba(0,0,0,.14); }}
    .card-n {{ font-size: 1.5rem; font-weight: 700; color: {ITAU_DARK}; min-width: 30px; }}
    .card-filtro b {{ color: {ITAU_DARK}; font-size: .88rem; }}
    .card-filtro p {{ color: #5a6275; font-size: .78rem; margin-top: 3px; line-height: 1.4; }}

    #svg-chart-tip {{ position: fixed; background: #1a1a2e; color: #fff; padding: 7px 14px;
                      border-radius: 8px; font-size: .78rem; pointer-events: none; display: none;
                      z-index: 9999; box-shadow: 0 3px 14px rgba(0,0,0,.38); white-space: nowrap;
                      line-height: 1.5; border-left: 3px solid {ITAU_ORANGE}; }}
    #svg-chart-tip .tt-head {{ font-weight: 700; margin-bottom: 3px; }}

    .lk {{ color: {ITAU_DARK}; text-decoration: underline dotted {ITAU_GRAY2}; text-underline-offset: 3px;
           font-weight: 600; }}
    .lk:hover {{ color: {ITAU_ORANGE}; }}
    code {{ font-family: Consolas, 'Cascadia Mono', monospace; font-size: .82em; background: #eef1f6;
            color: {ITAU_DARK}; padding: 1px 6px; border-radius: 4px; }}

    .ficha-fundo {{ position: fixed; inset: 0; background: rgba(0,13,60,.45); display: none; z-index: 200;
                    justify-content: center; align-items: flex-start; padding: 40px 20px; overflow-y: auto; }}
    .ficha-fundo.aberta {{ display: flex; }}
    .ficha {{ background: #f0f3fa; border-radius: 12px; width: min(1200px, 100%); padding: 24px 28px 30px;
              position: relative; box-shadow: 0 12px 40px rgba(0,0,0,.35); border-top: 4px solid {ITAU_ORANGE}; }}
    .ficha.estreita {{ width: min(780px, 100%); }}
    .ficha h2 {{ color: {ITAU_DARK}; font-size: 1.35rem; padding-right: 40px; }}
    .ficha-sub {{ color: #5a6275; font-size: .86rem; margin: 4px 0 16px; }}
    .ficha-fechar {{ position: absolute; top: 12px; right: 14px; border: none; background: none; font-size: 1.3rem;
                     line-height: 1; cursor: pointer; color: {ITAU_DARK}; padding: 6px 10px; border-radius: 6px; }}
    .ficha-fechar:hover {{ background: #e3e8f3; }}
    .ficha .kpis {{ grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); }}
    .ficha .kpi-val {{ font-size: 1.2rem; }}
    .ficha .aba-title {{ margin-top: 18px; }}
    .ficha-texto {{ background: #fff; border-left: 4px solid {ITAU_ORANGE}; border-radius: 6px; padding: 12px 16px;
                    font-size: .86rem; color: #3a4052; line-height: 1.6; margin-top: 14px; }}
    .ficha-texto + .ficha-texto {{ border-left-color: {_BASE}; }}

    .lista {{ padding-left: 20px; }}
    .lista li {{ font-size: .85rem; color: #3a4052; line-height: 1.6; margin: 3px 0; }}

    .footer {{ background: #fff; border-top: 3px solid {ITAU_DARK}; padding: 16px 40px;
               font-size: .78rem; color: {ITAU_GRAY2}; font-style: italic; text-align: center; line-height: 1.6; }}
    .aviso {{ color: #888; font-style: italic; padding: 20px 0; }}

    /* painel: um quadrado por módulo */
    .tiles {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 20px; }}
    .tile {{ aspect-ratio: 1 / 1; display: flex; flex-direction: column; gap: 8px; min-width: 0;
             background: #fff; border: none; border-top: 4px solid {ITAU_DARK}; border-radius: 12px;
             padding: 22px 22px 16px; box-shadow: 0 2px 12px rgba(0,0,0,.08); color: {_TINTA};
             font: inherit; text-align: left; text-decoration: none; cursor: pointer;
             transition: transform .15s, box-shadow .15s, border-color .15s; }}
    .tile:hover, .tile:focus-visible {{ transform: translateY(-3px); box-shadow: 0 8px 24px rgba(0,13,60,.16);
                                        border-top-color: {ITAU_ORANGE}; }}
    .tile:focus-visible {{ outline: 2px solid {ITAU_ORANGE}; outline-offset: 3px; }}
    .tile-topo {{ display: flex; justify-content: space-between; align-items: flex-start; }}
    .tile-icone {{ width: 54px; height: 54px; border-radius: 14px; background: #eef1f8; color: {ITAU_DARK};
                   display: flex; align-items: center; justify-content: center; flex: none;
                   transition: background .15s, color .15s; }}
    .tile-icone svg {{ width: 28px; height: 28px; }}
    .tile:hover .tile-icone, .tile:focus-visible .tile-icone {{ background: {ITAU_ORANGE}; color: #fff; }}
    .tile-seta {{ font-size: 1.25rem; line-height: 1; color: {_BASE}; transition: color .15s, transform .15s; }}
    .tile:hover .tile-seta {{ color: {ITAU_ORANGE}; transform: translateX(3px); }}
    .tile-titulo {{ margin-top: auto; font-size: 1.02rem; font-weight: 700; color: {ITAU_DARK};
                    text-transform: uppercase; letter-spacing: .05em; line-height: 1.3; }}
    .tile-desc {{ font-size: .8rem; color: #5a6275; line-height: 1.45; }}
    .tile-status {{ display: flex; align-items: center; gap: 7px; font-size: .74rem; color: {_TINTA_FRACA};
                    padding-top: 10px; margin-top: 4px; border-top: 1px solid {_GRADE}; }}
    .ponto {{ width: 8px; height: 8px; border-radius: 50%; flex: none; background: {_BASE}; }}
    .ponto.ok {{ background: #1e9e5a; }}
    .ponto.falta {{ background: {ITAU_ORANGE}; }}
    .tile.em-construcao {{ border-top-color: {_BASE}; }}
    .tile.em-construcao .tile-icone {{ background: #f1f3f8; color: {_TINTA_FRACA}; }}
    .tile.em-construcao .tile-titulo {{ color: #3a4052; }}

    @media (max-width: 760px) {{
      .hdr, .perf-nav, .content, .footer {{ padding-left: 16px; padding-right: 16px; }}
      .brand span {{ display: none; }}
      .grid2 {{ grid-template-columns: 1fr; }}
      .filtro-busca {{ min-width: 0; width: 100%; }}
      .tiles {{ grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 12px; }}
      .tile {{ aspect-ratio: auto; min-height: 170px; padding: 16px 16px 12px; }}
    }}
    @media print {{
      .nav-wrapper, .toolbar, .ficha-fundo {{ display: none !important; }}
      .perf-pane {{ display: block !important; break-before: page; }}
      .tbl-wrap.alta {{ max-height: none; overflow: visible; }}
      body {{ background: #fff; }}
    }}
    """


def _js():
    return r"""
    const tip = document.createElement('div');
    tip.id = 'svg-chart-tip';
    document.body.appendChild(tip);

    function posicionarTip(e) {
      let x = e.clientX + 16, y = e.clientY - 44;
      if (x + tip.offsetWidth > window.innerWidth - 8) x = e.clientX - tip.offsetWidth - 16;
      if (y + tip.offsetHeight > window.innerHeight - 8) y = window.innerHeight - tip.offsetHeight - 8;
      if (y < 8) y = e.clientY + 16;
      tip.style.left = x + 'px'; tip.style.top = y + 'px';
    }

    // Tooltip de qualquer elemento com data-tip: uma linha por \n, a 1ª em negrito. Montado com textContent: os
    // textos vêm do banco.
    document.addEventListener('mouseover', function(e){
      const el = e.target.closest && e.target.closest('[data-tip]');
      if (!el) return;
      tip.replaceChildren();
      el.dataset.tip.split('\n').forEach(function(texto, i){
        const d = document.createElement('div');
        if (i === 0) d.className = 'tt-head';
        d.textContent = texto;
        tip.appendChild(d);
      });
      tip.style.display = 'block';
      posicionarTip(e);
    });
    document.addEventListener('mouseout', function(e){
      if (e.target.closest && e.target.closest('[data-tip]')) tip.style.display = 'none';
    });
    document.addEventListener('mousemove', function(e){
      if (tip.style.display === 'block') posicionarTip(e);
    });

    // Abas; o endereço aceita #aba=<chave>, para um link abrir direto numa aba.
    function mostrarAba(aba) {
      if (!document.querySelector('.perf-tab-btn[data-aba="' + CSS.escape(aba) + '"]')) return;
      document.querySelectorAll('.perf-tab-btn').forEach(function(b){ b.classList.toggle('active', b.dataset.aba === aba); });
      document.querySelectorAll('.perf-pane').forEach(function(p){ p.classList.toggle('active', p.dataset.aba === aba); });
    }
    function abaAtual() {
      const b = document.querySelector('.perf-tab-btn.active');
      return b ? b.dataset.aba : '';
    }
    document.querySelectorAll('.perf-tab-btn').forEach(function(btn){
      btn.addEventListener('click', function(){ mostrarAba(btn.dataset.aba); });
    });
    function aplicarEndereco() {
      const aba = new URLSearchParams(location.hash.slice(1)).get('aba');
      if (aba) mostrarAba(aba);
    }
    window.addEventListener('hashchange', aplicarEndereco);
    aplicarEndereco();

    // Ordenação: data-v da célula (número cru ou data ISO) ou o texto; vazios sempre no fim.
    function sortTable(th) {
      const table = th.closest('table'), tbody = table.querySelector('tbody');
      const idx = Array.from(th.parentNode.children).indexOf(th);
      const goAsc = !th.classList.contains('asc');
      th.parentNode.querySelectorAll('th').forEach(function(t){ t.classList.remove('asc', 'desc'); });
      th.classList.add(goAsc ? 'asc' : 'desc');
      const chave = function(tr){
        const td = tr.children[idx];
        return !td ? '' : td.dataset.v !== undefined ? td.dataset.v : td.textContent.trim();
      };
      const rows = Array.from(tbody.querySelectorAll('tr'));
      rows.sort(function(a, b){
        const av = chave(a), bv = chave(b);
        if (av === '' || bv === '') return (av === '') - (bv === '');
        const an = Number(av), bn = Number(bv);
        const cmp = (!isNaN(an) && !isNaN(bn)) ? an - bn : av.localeCompare(bv, 'pt');
        return goAsc ? cmp : -cmp;
      });
      rows.forEach(function(r){ tbody.appendChild(r); });
    }

    // Filtros das tabelas: busca (sem acento, sem caixa) e selects por atributo data-* da linha.
    function normalizar(s) { return (s || '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase(); }
    const textoCache = new WeakMap();
    function textoLinha(tr) {
      if (!textoCache.has(tr)) textoCache.set(tr, normalizar(tr.textContent));
      return textoCache.get(tr);
    }
    function aplicarFiltros(tid) {
      const t = document.getElementById(tid);
      if (!t) return;
      const busca = document.querySelector('.filtro-busca[data-alvo="' + tid + '"]');
      const termo = busca ? normalizar(busca.value.trim()) : '';
      const sels = Array.from(document.querySelectorAll('.filtro-sel[data-alvo="' + tid + '"]')).filter(function(s){ return s.value; });
      let n = 0, total = 0;
      t.querySelectorAll('tbody tr').forEach(function(tr){
        total++;
        const ok = sels.every(function(s){ return tr.dataset[s.dataset.campo] === s.value; })
          && (!termo || textoLinha(tr).includes(termo));
        tr.hidden = !ok;
        if (ok) n++;
      });
      const cont = document.querySelector('.filtro-cont[data-alvo="' + tid + '"]');
      if (cont) cont.textContent = n === total ? total + (total === 1 ? ' linha' : ' linhas') : n + ' de ' + total + ' linhas';
      document.querySelectorAll('[data-filtra="' + tid + '"][data-campo]').forEach(function(c){
        const s = document.querySelector('.filtro-sel[data-alvo="' + tid + '"][data-campo="' + c.dataset.campo + '"]');
        c.classList.toggle('ativo', !!s && s.value === c.dataset.valor);
      });
    }
    document.addEventListener('input', function(e){
      if (e.target.matches('.filtro-busca')) aplicarFiltros(e.target.dataset.alvo);
    });
    document.addEventListener('change', function(e){
      if (e.target.matches('.filtro-sel')) aplicarFiltros(e.target.dataset.alvo);
    });
    document.querySelectorAll('.filtro-cont').forEach(function(c){ aplicarFiltros(c.dataset.alvo); });

    // Ficha: janela sobre a página com o conteúdo do <template id="..."> que o data-ficha do elemento clicado
    // aponta; ao fechar, o foco volta para quem abriu.
    let focoAntes = null;
    function abrirFicha(id) {
      const tpl = document.getElementById(id), m = document.getElementById('ficha');
      if (!tpl || !m) return;
      focoAntes = document.activeElement;
      m.querySelector('.ficha-corpo').replaceChildren(tpl.content.cloneNode(true));
      m.querySelector('.ficha').classList.toggle('estreita', tpl.dataset.largura === 'estreita');
      m.classList.add('aberta');
      document.body.classList.add('modal-aberto');
      m.querySelector('.ficha-fechar').focus();
    }
    function fecharFicha() {
      const m = document.getElementById('ficha');
      if (!m || !m.classList.contains('aberta')) return;
      m.classList.remove('aberta');
      document.body.classList.remove('modal-aberto');
      if (focoAntes && focoAntes.focus) focoAntes.focus();
      focoAntes = null;
    }

    document.addEventListener('click', function(e){
      const t = e.target;
      tip.style.display = 'none';
      if (!t.closest) return;
      const ficha = t.closest('[data-ficha]');
      if (ficha) { abrirFicha(ficha.dataset.ficha); return; }
      const ir = t.closest('[data-ir]');
      if (ir) { mostrarAba(ir.dataset.ir); window.scrollTo(0, 0); return; }
      const filtro = t.closest('[data-filtra][data-campo]');
      if (filtro) {
        const s = document.querySelector('.filtro-sel[data-alvo="' + filtro.dataset.filtra + '"][data-campo="' + filtro.dataset.campo + '"]');
        if (s) { s.value = s.value === filtro.dataset.valor ? '' : filtro.dataset.valor; aplicarFiltros(filtro.dataset.filtra); }
        return;
      }
      if (t.closest('.ficha-fechar') || t.id === 'ficha') fecharFicha();
    });
    document.addEventListener('keydown', function(e){
      if (e.key === 'Escape') fecharFicha();
      if ((e.key === 'Enter' || e.key === ' ') && e.target.matches && e.target.matches('[role="button"]')) {
        e.preventDefault();
        e.target.click();
      }
    });
    """
