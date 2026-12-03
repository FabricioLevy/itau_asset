# 7. Como criar um módulo

Um módulo do painel é um script do `painel_credito/src/` que consulta o banco, monta as abas com o template e grava `output/<chave>.html`. O quadrado da chave passa a abrir a página sem mudar a lista `MODULOS`.

## 7.1 Convenção

| Item | Convenção |
|---|---|
| Script | `painel_credito/src/<chave>.py`, com a chave da lista `MODULOS` (`CHAVE = "carteira_diaria"`) |
| Página | `painel_credito/output/<chave>.html`, gravada com `gravar()` e `pagina(..., voltar="index.html")` |
| Entrada | arquivos de entrada do módulo (ex.: uma lista de fundos) em `painel_credito/input/`, pelo `painel.ENTRADA_DIR` |
| Banco | o `painel_credito/src/sql_connection.py`, cópia do `taxa_media/sql_connection.py` que serve a todos os módulos, como o attribution tem a sua; nenhum import de outra pasta |
| Leitura | toda tabela lida com `WITH (NOLOCK)`, para a consulta não travar o banco compartilhado |
| Teste | `--demo`, com dados sintéticos, para rodar sem banco; o subtítulo mostra "DADOS DE DEMONSTRAÇÃO" |
| Data | `--data dd/mm/aaaa`; sem ela, hoje ou a data mais recente com dados (o Peers e Setores escolhe a mais recente completa) |
| Sem linhas | erro na consulta ou data sem dados: `[ERRO]`, código de saída 1 e nada gravado |
| Rodapé | "Gerado em dd/mm/aaaa hh:mm" |
| Fim | `painel.gerar_painel()`, para o quadrado mostrar a página e a data novas |

## 7.2 Passo a passo

1. **Definir o conteúdo.** As abas, as tabelas e os cartões do módulo, e as tabelas do DBSX337 de onde vêm os dados.
2. **Conferir a entrada na lista `MODULOS`.** Monitoramento e Carteira Diária já estão lá. Para um módulo novo, acrescente a entrada ([capítulo 4](04_quadrados.md)). Ponha em `como_gerar` o comando do script, que aparece na ficha enquanto a página não existe e na aba SOBRE.
3. **Conexão com o banco.** O `painel_credito/src/sql_connection.py` já existe (cópia do `taxa_media/sql_connection.py`) e serve a todos os módulos: basta o `import sql_connection` dentro do `carregar()`.
4. **Escrever o script** `painel_credito/src/<chave>.py` a partir do esqueleto ([seção 7.3](#73-esqueleto)): a consulta em `carregar()`, as abas em `montar_abas()` e o título em `main()`.
5. **Testar com `--demo`**, em qualquer máquina. Confira que:
   - o quadrado abre a página, e o ‹ PAINEL volta;
   - as abas, a ordenação, os filtros e os cartões funcionam;
   - a página fica boa com a janela larga e estreita (celular);
   - o console do navegador (F12) não mostra erros.
6. **Rodar na máquina do banco**, sem `--demo`, e conferir os números com a fonte.

## 7.3 Esqueleto

O esqueleto abaixo é a Carteira Diária com três ativos de demonstração. Ele foi testado com `--demo` em 02/12/2026 ([capítulo 9](09_validacao.md)). A consulta (`SELECT ...`) só marca o lugar dela: troque pelos campos e tabelas do módulo. Um módulo completo, com a consulta num `.sql`, a escolha da data, avisos no terminal e linhas que filtram, é o Peers e Setores ([capítulo 11](11_peers_setores.md)).

```python
# ─────────────────────────────────────────────
# painel_credito/src/carteira_diaria.py
# Carteira Diária do painel de crédito: posição dos fundos de crédito na data. Grava output/carteira_diaria.html
# com o template.py e refaz o painel no fim.
#
# Uso (a partir de itau_asset/):
#   python painel_credito/src/carteira_diaria.py                    (na máquina do banco)
#   python painel_credito/src/carteira_diaria.py --data 02/12/2026
#   python painel_credito/src/carteira_diaria.py --demo             (dados sintéticos, sem banco)
# ─────────────────────────────────────────────

import argparse
import os
import sys
from datetime import datetime

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import painel  # noqa: E402
from template import data_br, filtros, gravar, kpi, pagina, rs, secao, tabela  # noqa: E402

CHAVE = "carteira_diaria"  # a mesma chave da lista MODULOS do painel.py


def carregar(data_ref, demo=False):
    """Uma linha por ativo na data: ativo, emissor, setor e financeiro."""
    if demo:
        return [{"ativo": "CRI-A", "emissor": "Emissor A", "setor": "Imobiliário", "financeiro": 12_345_678.9},
                {"ativo": "DEB-B", "emissor": "Emissor B", "setor": "Energia", "financeiro": 25_000_000.0},
                {"ativo": "DEB-C", "emissor": "Emissor C", "setor": "Infraestrutura", "financeiro": 4_321_000.0}]
    import sql_connection  # cópia do taxa_media/sql_connection.py nesta pasta (máquina do banco)
    df = sql_connection.query(f"""
        SELECT ...                          -- as colunas do módulo
        FROM dbo.... WITH (NOLOCK)          -- toda leitura com NOLOCK
        WHERE ... = '{data_ref:%Y-%m-%d}'
    """)
    sql_connection.disconnect()
    return df.to_dict("records")


def montar_abas(linhas):
    total = sum(r["financeiro"] for r in linhas)
    setores = sorted({r["setor"] for r in linhas})
    colunas = [("ativo", "Ativo", "texto", "Código do ativo"),
               ("emissor", "Emissor", "texto", "Emissor do ativo"),
               ("setor", "Setor", "texto", "Setor do emissor"),
               ("financeiro", "Financeiro (R$)", "int", "Quantidade × PU")]
    cartoes = ('<div class="kpis">' + kpi("Financeiro", rs(total), f"{len(linhas)} ativos")
               + kpi("Setores", str(len(setores)), "clique para ver os ativos", extra=' data-ir="ativos"') + "</div>")
    maiores = sorted(linhas, key=lambda r: r["financeiro"], reverse=True)[:5]
    tid = "tbl-ativos"
    ativos = (filtros(tid, [("setor", "Setor", setores)], dica="Filtrar (ativo, emissor...)")
              + tabela(linhas, colunas, tid, attrs=[("setor", "setor")],
                       rodape=[{"ativo": "TOTAL", "financeiro": total}]))
    return [("resumo", "RESUMO", cartoes + secao("Maiores posições", tabela(maiores, colunas))),
            ("ativos", "ATIVOS", ativos)]


def main(argv=None):
    ap = argparse.ArgumentParser(description="Carteira Diária do painel de crédito")
    ap.add_argument("--data", type=lambda s: datetime.strptime(s, "%d/%m/%Y").date(),
                    help="data de referência, dd/mm/aaaa (padrão: hoje)")
    ap.add_argument("--demo", action="store_true", help="dados sintéticos, sem banco")
    args = ap.parse_args(argv)
    data_ref = args.data or datetime.now().date()
    linhas = carregar(data_ref, args.demo)
    if not linhas:  # erro na consulta (o sql_connection devolve tabela vazia) ou data sem dados: não grava
        print(f"[ERRO] Sem linhas em {data_br(data_ref)}. A página anterior foi mantida.")
        return 1
    sub = f"Painel de Crédito &nbsp;|&nbsp; Data: <strong>{data_br(data_ref)}</strong>"
    if args.demo:
        sub += " &nbsp;|&nbsp; <strong>DADOS DE DEMONSTRAÇÃO</strong>"
    html = pagina("CARTEIRA DIÁRIA", sub, montar_abas(linhas), voltar="index.html",
                  rodape=f"Gerado em {datetime.now():%d/%m/%Y %H:%M}")
    print(f"[OK] {gravar(os.path.join(painel.SAIDA_DIR, CHAVE + '.html'), html)}")
    print(f"[OK] {painel.gerar_painel()[0]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

| Parte | O que faz |
|---|---|
| `carregar(data_ref, demo)` | uma linha por ativo na data: com `--demo`, os três ativos de demonstração; sem, a consulta no banco |
| `montar_abas(linhas)` | aba RESUMO, com os cartões Financeiro e Setores (o clique em Setores abre a aba ATIVOS) e as cinco maiores posições; aba ATIVOS, com a busca, o seletor de setor e a tabela com a linha de total |
| `main()` | lê `--data` e `--demo`, monta a página com o botão ‹ PAINEL, grava `output/carteira_diaria.html` e refaz o painel. Sem linhas, mostra `[ERRO]`, sai com código 1 e não grava nada |

Com `--demo`, o terminal mostra os dois caminhos gravados:

```
[OK] ...\itau_asset\painel_credito\output\carteira_diaria.html
[OK] ...\itau_asset\painel_credito\output\index.html
```

## 7.4 Fluxo

```mermaid
flowchart TD
    inicio(["Definir o conteúdo do módulo<br/>abas, tabelas, cartões e a origem dos dados"]) --> lista["Entrada na lista MODULOS<br/>chave, titulo, descricao, icone, como_gerar"]
    lista --> script["Script painel_credito/src/#lt;chave#gt;.py<br/>a partir do esqueleto"]
    script --> dados{"De onde vêm<br/>os dados?"}
    dados -->|"máquina do banco"| consulta["carregar(data_ref)<br/>sql_connection.query"]
    db[("DBSX337")] -.->|"WITH (NOLOCK)"| consulta
    dados -->|"--demo"| demo["carregar(data_ref, demo=True)<br/>dados sintéticos do script"]
    consulta -->|"sem linhas: erro ou<br/>data sem dados"| erro(["[ERRO] no terminal, código 1<br/>a página anterior fica"])
    consulta --> abas["montar_abas(linhas)<br/>componentes do template.py"]
    demo --> abas
    abas --> pg["template.pagina(TÍTULO, subtítulo, abas,<br/>voltar='index.html')"]
    pg --> grava["template.gravar()"]
    grava -.-> arq[("painel_credito/output/<br/>#lt;chave#gt;.html")]
    grava --> gp["painel.gerar_painel()"]
    arq -.->|"existe? data?"| gp
    gp --> quadrado["O quadrado abre a página<br/>● Atualizado em … · seta →"]
    quadrado --> confere(["Conferir no navegador<br/>janela larga e estreita,<br/>console sem erros"])
```

## 7.5 Boas práticas

- **Erro na consulta.** O `sql_connection` mostra o erro (`[ERRO] Erro ao executar query: ...`) e devolve uma tabela vazia, sem levantar exceção. Por isso, o script confere se veio alguma linha e, sem linhas, para antes de gravar: a página anterior fica, e o quadrado mostra a data antiga. Não grave uma página vazia por causa de um erro.
- **Data sem dados.** Para o `sql_connection`, uma data sem dados (feriado, carga atrasada) e um erro dão a mesma tabela vazia, e o script para do mesmo jeito. Se só uma parte vier vazia (ex.: uma das tabelas), mostre um aviso no lugar dela (`<p class="aviso">Sem posição em 02/12/2026.</p>`).
- **Textos em HTML.** Nas células `html` e nos parâmetros que vão como HTML, passe os dados por `esc()` ([seção 6.9](06_template.md#69-segurança-dos-textos)).
- **Números e datas sem formatar.** Passe número como número e data como `date` ou `datetime`. O template formata e ordena pelo valor cru; o texto "1.234,56" ordenaria como texto.
- **Um id por tabela.** Cada tabela com filtro na página precisa de um `tid` diferente.
- **Tabelas longas.** Use `alta=True`: a tabela ganha rolagem própria e o título fica fixo.
- **Gráficos.** Copie do `taxa_media/html_report.py` a função do gráfico, as auxiliares que ela chama (eixos, marcadores, legenda) e o CSS dela. O tooltip `data-tip` já está no template.
- **Tudo dentro do HTML.** Nada de CSS, JavaScript ou fonte de fora (CDN): a página tem de abrir sem internet.
- **O painel no fim.** Mantenha o `painel.gerar_painel()` no fim do `main()`.

## 7.6 Ligar um relatório sem escrever módulo

Quando outra ferramenta já grava o conteúdo em HTML, não é preciso escrever um script. Basta pôr `relatorios` e `como_gerar` na entrada da lista `MODULOS`, como o Attribution e o Taxa Média fazem ([seção 4.7](04_quadrados.md#47-exemplos)). O quadrado abre o relatório numa aba nova ou, com vários arquivos, a lista deles.

---
[← 6. O template](06_template.md) · [Índice](00_indice.md) · [8. Decisões e histórico →](08_decisoes_e_historico.md)
