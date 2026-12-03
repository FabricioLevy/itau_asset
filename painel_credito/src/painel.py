# ─────────────────────────────────────────────
# painel_credito/src/painel.py
# Painel de crédito: a página de entrada, output/index.html, com um quadrado por módulo (lista MODULOS abaixo), no
# layout do taxa média (template.py). O clique num quadrado abre, nesta ordem:
#   1. a página do módulo no painel, output/<chave>.html, que o próprio módulo grava com o template.py;
#   2. sem ela, o relatório que outra ferramenta já gera (relatorios), numa aba nova; com vários arquivos (ex.: um
#      por fundo), a lista deles;
#   3. sem nada disso, a ficha do módulo: em construção, ou onde o relatório deveria estar e o comando que o gera.
# O painel não consulta o banco, só olha os arquivos: a data de cada quadrado é a do arquivo na hora em que o painel
# é gerado. Por isso ele é refeito depois dos módulos (python painel_credito/src).
#
# Módulo novo do painel: um script nesta pasta (ex.: carteira_diaria.py) que consulta o banco, monta as abas com o
# template.py, grava output/<chave>.html com template.pagina(..., voltar="index.html") e chama
# painel.gerar_painel() no fim. O quadrado da chave passa a abrir a página sozinho.
# ─────────────────────────────────────────────

import glob
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

from template import data_br, data_hora, esc, ficha, gravar, icone, link, pagina, plural, secao, tabela, tag

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # painel_credito/ (este arquivo fica em src/)
ENTRADA_DIR = os.path.join(RAIZ, "input")  # dados de entrada dos módulos e o logo da página (template.py)
SAIDA_DIR = os.path.join(RAIZ, "output")   # o painel (index.html) e as páginas dos módulos

# ── Quadrados do painel ──────────────────────────────────────────────────────
# Um por módulo, na ordem em que aparecem. Editar aqui e rodar de novo (python painel_credito/src).
#   chave       nome da página do módulo no painel, output/<chave>.html (minúsculas, números e _)
#   titulo      nome no quadrado
#   descricao   uma linha sobre o que o módulo mostra
#   icone       desenho do quadrado: pulso, cascata, carteira, dispersao, taxa, linha, pizza, alerta, calendario,
#               predio, escudo, documento ou grade (template.ICONES)
#   relatorios  (opcional) relatório que outra ferramenta já gera, para o módulo sem página no painel: caminho a
#               partir de painel_credito/, com * para vários arquivos, ou uma lista de caminhos (vale o 1º que
#               achar arquivo)
#   como_gerar  (opcional) comando que gera o conteúdo, mostrado na ficha do quadrado e na aba SOBRE
MODULOS = [
    {"chave": "monitoramento", "titulo": "Monitoramento", "icone": "pulso",
     "descricao": "Acompanhamento e alertas da carteira de crédito"},
    {"chave": "attribution", "titulo": "Attribution", "icone": "cascata",
     "descricao": "Atribuição de performance mensal por ativo, empresa e setor",
     "relatorios": "../output/performance_attribution_*.html",
     "como_gerar": "python attribution/perf.py <fundo>"},
    {"chave": "carteira_diaria", "titulo": "Carteira Diária", "icone": "carteira",
     "descricao": "Posição dos fundos de crédito na data"},
    {"chave": "peers_setores", "titulo": "Peers e Setores", "icone": "dispersao",
     "descricao": "Retorno, PL e captação dos fundos de cada peer",
     "como_gerar": "python painel_credito/src/peers_setores.py"},
    {"chave": "taxa_media", "titulo": "Taxa Média", "icone": "taxa",
     "descricao": "Taxa média de aquisição da renda fixa e das cotas de FIDC",
     "relatorios": ["../taxa_media/output/index.html", "../taxa_media/output/taxa_media_*.html"],
     "como_gerar": "python taxa_media --diario"},
]

# estado do quadrado -> (rótulo, classe da etiqueta) na aba SOBRE
SITUACOES = {
    "pagina": ("Página do painel", "t-ok"),
    "relatorio": ("Relatório", "t-ok"),
    "relatorios": ("Lista de relatórios", "t-ok"),
    "sem": ("Sem relatório", "t-aviso"),
    "construcao": ("Em construção", "t-info"),
}


def como_lista(v):
    """relatorios aceita um caminho ou uma lista deles (outro tipo volta numa lista, para o _validar recusar)."""
    if isinstance(v, (list, tuple)):
        return list(v)
    return [v] if v else []


def _validar(modulos):
    chaves = [m.get("chave") for m in modulos]
    for m in modulos:
        chave = m.get("chave")
        if not isinstance(chave, str) or not re.fullmatch(r"[a-z0-9_]+", chave) or chave == "index":
            raise ValueError(f"MODULOS: chave {chave!r} inválida (minúsculas, números e _, e não 'index')")
        if not m.get("titulo"):
            raise ValueError(f"MODULOS: o módulo {chave} está sem titulo")
        if not all(isinstance(p, str) and p for p in como_lista(m.get("relatorios"))):
            raise ValueError(f"MODULOS: relatorios do módulo {chave} deve ser um caminho ou uma lista de caminhos")
    repetidas = sorted({c for c in chaves if chaves.count(c) > 1})
    if repetidas:
        raise ValueError(f"MODULOS: chave repetida: {', '.join(repetidas)}")


def situacao(m, pasta_saida=SAIDA_DIR):
    """(estado, arquivos) do quadrado: pagina (output/<chave>.html), relatorio (um arquivo de outra ferramenta),
    relatorios (vários, o mais recente primeiro), sem (relatorios sem arquivo) ou construcao."""
    propria = os.path.join(pasta_saida, m["chave"] + ".html")
    if os.path.isfile(propria):
        return "pagina", [propria]
    for padrao in como_lista(m.get("relatorios")):
        achados = [os.path.normpath(a) for a in glob.glob(os.path.join(RAIZ, padrao)) if os.path.isfile(a)]
        if achados:
            achados.sort(key=os.path.getmtime, reverse=True)
            return ("relatorio" if len(achados) == 1 else "relatorios"), achados
    return ("sem" if m.get("relatorios") else "construcao"), []


def _quando(arquivo):
    return datetime.fromtimestamp(os.path.getmtime(arquivo))


def _href(arquivo, pasta_saida):
    """Endereço do arquivo visto do index.html: relativo, para o painel seguir funcionando com o itau_asset copiado
    para outra máquina; em outro disco, file:///."""
    try:
        relativo = os.path.relpath(arquivo, pasta_saida)
    except ValueError:  # outro disco no Windows
        return Path(arquivo).resolve().as_uri()
    return quote(relativo.replace(os.sep, "/"))


def caminho_curto(arquivo):
    """Caminho a partir do itau_asset (ex.: taxa_media/output/index.html), para mostrar."""
    try:
        return os.path.relpath(arquivo, os.path.dirname(RAIZ)).replace(os.sep, "/")
    except ValueError:
        return arquivo


def _quadrado(m, estado, arquivos, pasta_saida):
    """O quadrado do módulo: link para a página do painel (mesma aba) ou para o relatório (aba nova), ou botão que
    abre a ficha (lista de relatórios, em construção, sem relatório). Só elementos de frase (span) dentro, porque o
    quadrado pode ser um <button>."""
    classe, ponto, seta = "tile", "ok", "→"
    if estado in ("pagina", "relatorio"):
        status = f"Atualizado em {data_hora(_quando(arquivos[0]))}"
        if estado == "relatorio":
            seta = "↗"
    elif estado == "relatorios":
        status = f"{plural(len(arquivos), 'relatório')} · último em {data_br(_quando(arquivos[0]))}"
    elif estado == "sem":
        status, ponto, seta = "Nenhum relatório gerado", "falta", ""
    else:
        classe, status, ponto, seta = "tile em-construcao", "Em construção", "", ""
    corpo = (f'<span class="tile-topo"><span class="tile-icone">{icone(m.get("icone"))}</span>'
             f'<span class="tile-seta" aria-hidden="true">{seta}</span></span>'
             f'<span class="tile-titulo">{esc(m["titulo"])}</span>'
             f'<span class="tile-desc">{esc(m.get("descricao", ""))}</span>'
             f'<span class="tile-status"><i class="ponto {ponto}"></i>{esc(status)}</span>')
    if estado == "pagina":
        return f'<a class="{classe}" href="{esc(_href(arquivos[0], pasta_saida))}">{corpo}</a>'
    if estado == "relatorio":
        return (f'<a class="{classe}" href="{esc(_href(arquivos[0], pasta_saida))}" target="_blank" rel="noopener" '
                f'title="Abre o relatório numa aba nova">{corpo}</a>')
    return f'<button type="button" class="{classe}" data-ficha="ficha-{m["chave"]}">{corpo}</button>'


def _ficha(m, estado, arquivos, pasta_saida):
    """Ficha do quadrado que não abre um arquivo só: a lista dos relatórios ou o que falta para o módulo."""
    partes = [f'<h2 id="ficha-titulo">{esc(m["titulo"])}</h2>',
              f'<p class="ficha-sub">{esc(m.get("descricao", ""))}</p>']
    if estado == "relatorios":
        linhas = [{"arquivo": link(os.path.basename(a), _href(a, pasta_saida), nova_aba=True),
                   "atualizado": _quando(a)} for a in arquivos]
        colunas = [("arquivo", "Relatório", "html", "Abre numa aba nova"),
                   ("atualizado", "Atualizado em", "datahora", "Data do arquivo")]
        partes.append(f'<p class="explica">{plural(len(arquivos), "relatório")} em '
                      f'<code>{esc(caminho_curto(os.path.dirname(arquivos[0])))}</code>, o mais recente primeiro; '
                      f'cada um abre numa aba nova.</p>{tabela(linhas, colunas)}')
    elif estado == "sem":
        onde = ", ".join(f"<code>{esc(p)}</code>" for p in como_lista(m["relatorios"]))
        partes.append(f'<p class="ficha-texto">Nenhum relatório encontrado em {onde} (a partir do painel_credito).</p>')
    else:
        partes.append(f'<p class="ficha-texto">Módulo em construção. Quando ele gravar '
                      f'<code>painel_credito/output/{esc(m["chave"])}.html</code>, este quadrado passa a abrir a '
                      f'página.</p>')
    if m.get("como_gerar"):
        partes.append(f'<p class="ficha-texto">Para gerar: <code>{esc(m["como_gerar"])}</code>; depois, '
                      f'<code>python painel_credito/src</code> atualiza o painel.</p>')
    return ficha(f"ficha-{m['chave']}", "".join(partes), estreita=True)


_COMO_FUNCIONA = [
    "Cada quadrado abre um módulo: a página dele no painel ou, com ↗, o relatório que outra ferramenta já gera, "
    "numa aba nova. Com vários relatórios (ex.: um por fundo), o quadrado abre a lista deles.",
    "Nas páginas dos módulos, o botão ‹ PAINEL, à esquerda das abas, volta para cá.",
    "As datas são as dos arquivos na hora em que o painel foi gerado: depois de rodar um módulo, "
    "python painel_credito/src atualiza o painel.",
    "Os quadrados (nome, descrição, ícone e o que cada um abre) ficam na lista MODULOS do "
    "painel_credito/src/painel.py.",
]


def _aba_sobre(itens, pasta_saida):
    linhas = []
    for m, estado, arquivos in itens:
        if arquivos:
            arquivo = link(caminho_curto(arquivos[0]), _href(arquivos[0], pasta_saida), nova_aba=estado != "pagina")
        elif estado == "sem":
            arquivo = ", ".join(f"<code>{esc(p)}</code>" for p in como_lista(m["relatorios"]))
        else:
            arquivo = f"<code>painel_credito/output/{esc(m['chave'])}.html</code>"
        linhas.append({"modulo": m["titulo"], "situacao": tag(*SITUACOES[estado]), "arquivo": arquivo,
                       "atualizado": _quando(arquivos[0]) if arquivos else None, "n": len(arquivos) or None,
                       "como_gerar": f"<code>{esc(m['como_gerar'])}</code>" if m.get("como_gerar") else ""})
    colunas = [("modulo", "Módulo", "texto", "Nome no quadrado"),
               ("situacao", "Situação", "html", "O que o quadrado abre"),
               ("arquivo", "Arquivo", "html", "O arquivo que o quadrado abre (o mais recente) ou onde ele procura"),
               ("atualizado", "Atualizado em", "datahora", "Data do arquivo mais recente"),
               ("n", "Arquivos", "int", "Quantos arquivos o quadrado achou"),
               ("como_gerar", "Como gerar", "html", "Comando que gera o conteúdo, a partir do itau_asset")]
    como = "".join(f"<li>{esc(x)}</li>" for x in _COMO_FUNCIONA)
    return (secao("Como funciona", f'<ul class="lista">{como}</ul>')
            + f'<h2 class="aba-title">Módulos</h2>{tabela(linhas, colunas)}')


def gerar_painel(pasta_saida=SAIDA_DIR, modulos=None):
    """Grava pasta_saida/index.html e devolve (caminho, [(módulo, estado, arquivos)])."""
    modulos = MODULOS if modulos is None else modulos
    _validar(modulos)
    itens = [(m, *situacao(m, pasta_saida)) for m in modulos]
    agora = datetime.now()
    n_ok = sum(estado not in ("sem", "construcao") for _, estado, _ in itens)
    sub = (f"<strong>{plural(len(itens), 'módulo')}</strong>, {n_ok} com conteúdo &nbsp;|&nbsp; "
           f"Gerado em <strong>{data_hora(agora)}</strong>")
    quadrados = "".join(_quadrado(m, estado, arquivos, pasta_saida) for m, estado, arquivos in itens)
    inicio = ('<p class="explica">Clique num quadrado para abrir o módulo; ↗ abre o relatório numa aba nova.</p>'
              f'<div class="tiles">{quadrados}</div>')
    fichas = "".join(_ficha(m, estado, arquivos, pasta_saida) for m, estado, arquivos in itens
                     if estado in ("relatorios", "sem", "construcao"))
    abas = [("modulos", "MÓDULOS", inicio), ("sobre", "SOBRE", _aba_sobre(itens, pasta_saida))]
    rodape = ("Painel de Crédito &nbsp;|&nbsp; Os quadrados ficam na lista MODULOS do painel_credito/src/painel.py "
              f"&nbsp;|&nbsp; Gerado em {data_hora(agora)}")
    html = pagina("PAINEL DE CRÉDITO", sub, abas, rodape=rodape, titulo_aba="Painel de Crédito", extra=fichas)
    return gravar(os.path.join(pasta_saida, "index.html"), html), itens
