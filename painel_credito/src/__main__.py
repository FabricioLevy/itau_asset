# ─────────────────────────────────────────────
# painel_credito/src/__main__.py
# Gera o painel de crédito, output/index.html: um quadrado por módulo (Monitoramento, Attribution, Carteira Diária,
# Peers e Setores, Taxa Média...), no layout do taxa média. Os quadrados e o que cada um abre ficam na lista MODULOS
# do painel.py; o layout, no template.py, que as páginas dos módulos também usam.
#
# Não consulta o banco (só olha os arquivos que os módulos gravaram): roda em qualquer máquina. Rodar de novo
# depois dos módulos, para os quadrados mostrarem o que mudou.
#
# Uso (a partir de painel_credito/; a partir de itau_asset/, python painel_credito/src):
#   python src
#   python src --abrir       (abre o painel no navegador no fim)
# ─────────────────────────────────────────────

import argparse
import os
import sys
import webbrowser
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import painel  # noqa: E402


def _descrever(m, estado, arquivos):
    """Uma linha por quadrado no terminal."""
    if estado == "pagina":
        return f"página {painel.caminho_curto(arquivos[0])}"
    if estado in ("relatorio", "relatorios"):
        qtd = f"{len(arquivos)} relatórios, o último " if len(arquivos) > 1 else ""
        return f"{qtd}{painel.caminho_curto(arquivos[0])}"
    if estado == "sem":
        return "nenhum relatório em " + ", ".join(painel.como_lista(m["relatorios"]))
    return "em construção"


def main(argv=None):
    ap = argparse.ArgumentParser(description="Gera o painel de crédito (output/index.html): um quadrado por módulo, "
                                             "no layout do taxa média. Não consulta o banco.")
    ap.add_argument("--abrir", action="store_true", help="abre o painel no navegador no fim")
    args = ap.parse_args(argv)
    try:
        caminho, itens = painel.gerar_painel()
    except ValueError as e:
        ap.exit(1, f"[ERRO] {e}\n")
    largura = max((len(m["titulo"]) for m, _, _ in itens), default=0)
    for m, estado, arquivos in itens:
        print(f"  {m['titulo']:<{largura}}  {_descrever(m, estado, arquivos)}")
    print(f"[OK] {caminho}")
    if args.abrir:
        webbrowser.open(Path(caminho).as_uri())


if __name__ == "__main__":
    main()
