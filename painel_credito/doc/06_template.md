# 6. O template (template.py)

O [`template.py`](../src/template.py) monta as páginas do painel e dos módulos no layout do taxa média. Ele usa só a biblioteca padrão do Python, e a página sai num HTML só, que abre do disco.

## 6.1 Origem

O `template.py` é uma cópia adaptada do `taxa_media/html_report.py`, feita em 02/12/2026. As funções perderam o `_` do começo (`_esc` → `esc`, `_tabela` → `tabela`), porque aqui elas são para os módulos usarem. O `_dt` virou `data_br`.

**Veio do taxa média:**

- a paleta, o cabeçalho com a faixa laranja e a marca, e as abas em pílula;
- os cartões (`kpi`), com `data-ir` e `data-filtra`, e os cartões de filtro (`.card-filtro`);
- as tabelas ordenáveis, com a primeira coluna fixa, a linha de total e a rolagem própria (`alta`);
- a barra de filtros com a contagem de linhas;
- o tooltip `data-tip`, as etiquetas (`tag`), a janela da ficha e o rodapé;
- o CSS de celular e de impressão, e o endereço `#aba=`.

**Ficou de fora** (copie do taxa média quando um módulo precisar):

- os gráficos em SVG (`_grafico_serie`, `_barras_h`, `_cascata`, `_dispersao`, `_sparkline`, `_barra_composicao`) e o que eles usam (eixos, legenda, marcadores);
- os formatos de taxa (`eq`, `selic`, `pre`, `ipca`, `conv`, `conv4`) e os do domínio do taxa média (`ativo`, `fundo`, `grupo`, `op`, `fonte`, `simnao`, `aviso`, `status`);
- o seletor de fundo e o `#fundo=` do endereço;
- o calendário (`gerar_indice`) e o modo embutido;
- a ficha do ativo, que o taxa média monta em JavaScript a partir de um JSON com o cadastro.

**Novo no painel:**

- `pagina()` e `gravar()`, para qualquer módulo montar a página. No taxa média, a página é montada dentro do `gerar_html`.
- o botão ‹ PAINEL (parâmetro `voltar` da `pagina()`);
- a ficha genérica: o `ficha()` guarda o conteúdo num `<template>`, e o clique num elemento com `data-ficha` abre; a ficha pode ser estreita;
- os formatos `html`, `datahora` e `rs`;
- `link()` e as classes `.lk`, `code` e `.ficha-texto`;
- os quadrados (`.tiles`, `.tile`...) e os ícones (`ICONES`, `icone()`);
- os destaques de linha (`data-destaque` com `casa` ou `ref`) e a linha que filtra outra tabela (`data-filtra` numa linha), feitos para o Peers e Setores ([capítulo 11](11_peers_setores.md)).

## 6.2 Paleta

| Constante | Cor | Uso |
|---|---|---|
| `ITAU_DARK` | `#000D3C` | cabeçalho, títulos das tabelas, botão ‹ PAINEL, borda de cima dos cartões e dos quadrados |
| `ITAU_ORANGE` | `#EC7000` | faixa do cabeçalho, abas, foco do teclado, ícone do quadrado com o mouse em cima, borda da ficha |
| `ITAU_GRAY` | `#e0e0e0` | linhas e bordas das tabelas, borda da barra de abas |
| `ITAU_GRAY2` | `#aaaaaa` | subtítulo do cabeçalho, marca e rodapé |
| `ROW_PAR` | `#eaf0fb` | linhas pares das tabelas |
| `_TINTA` | `#1a1a2e` | texto |
| `_TINTA_FRACA` | `#7a8194` | rótulo dos cartões, linha de situação do quadrado |
| `_GRADE` | `#e6e9f0` | linha acima da situação do quadrado |
| `_BASE` | `#b9c0cf` | seta do quadrado, ponto cinza, borda do quadrado em construção |

O ponto verde do quadrado é `#1e9e5a`. As etiquetas têm cores próprias: `t-ok` verde, `t-aviso` laranja, `t-erro` vermelho, `t-info` cinza e `t-total` navy.

## 6.3 Formatação

| Função | Exemplo | Resultado |
|---|---|---|
| `esc(s)` | `esc("<b>Fundo & Cia</b>")` | `&lt;b&gt;Fundo &amp; Cia&lt;/b&gt;` |
| `vazio(v)` | `vazio(float("nan"))`, `vazio("  ")`, `vazio(0)` | `True`, `True`, `False` |
| `br(x, casas=2)` | `br(1234567.891)`, `br(0.123456, 4)` | `1.234.567,89`, `0,1235` |
| `rs(v)` | `rs(548_300_000)`, `rs(1_234_000_000)`, `rs(15_000)`, `rs(950)`, `rs(None)` | `R$ 548,3 mi`, `R$ 1,2 bi`, `R$ 15,0 mil`, `R$ 950`, `—` |
| `data_br(v)` | `data_br(date(2026, 12, 2))` | `02/12/2026` |
| `data_hora(v)` | `data_hora(datetime(2026, 12, 2, 21, 4))` | `02/12/2026 21:04` |
| `plural(n, palavra, plural_=None)` | `plural(1, "relatório")`, `plural(1500, "linha")`, `plural(2, "papel", "papéis")` | `1 relatório`, `1.500 linhas`, `2 papéis` |

O `esc()` troca `& " ' < >`. O `vazio()` aceita `None`, `NaN`, `NaT`, `pd.NA` e texto em branco. O `rs()` é para cartões e textos; nas tabelas, o valor cheio sai com o formato `int`.

## 6.4 Componentes

| Função | O que monta | Escapa | Vai como HTML |
|---|---|---|---|
| `tag(texto, classe="t-info")` | etiqueta colorida ([seção 6.2](#62-paleta)) | `texto` | — |
| `link(texto, href, nova_aba=False)` | link `.lk`; com `nova_aba`, abre numa aba nova | `texto`, `href` | — |
| `tabela(linhas, colunas, tid=None, attrs=(), rodape=(), alta=False, extra="")` | tabela ordenável | títulos, dicas, células (menos as `html`), `attrs` | células `html`, `extra` |
| `filtros(tid, selects=(), dica="Filtrar")` | busca, um seletor por atributo e a contagem de linhas da tabela `tid` | tudo | — |
| `kpi(rotulo, valor, sub="", cor=ITAU_DARK, extra="")` | cartão de número; `cor` é a borda de cima | `rotulo`, `valor`, `sub` | `cor`, `extra` |
| `secao(titulo, conteudo, explica="")` | bloco branco com título e uma linha de como ler | `titulo` | `conteudo`, `explica` |
| `ficha(ident, conteudo, estreita=False)` | conteúdo de uma ficha num `<template id="ident">` | `ident` | `conteudo` |
| `icone(nome)` | o SVG do ícone; nome vazio ou desconhecido vira a grade | — | — |
| `pagina(titulo, subtitulo, abas, rodape="", voltar=None, titulo_aba=None, extra="")` | a página inteira ([seção 6.6](#66-estrutura-da-página)) | `titulo`, `titulo_aba`, `voltar`, chave e rótulo das abas | `subtitulo`, conteúdo das abas, `rodape`, `extra` |
| `gravar(caminho, html)` | grava em UTF-8, cria a pasta e devolve o caminho | — | — |

Os parâmetros da `tabela()`:

- `linhas`: lista de dicionários ou DataFrame.
- `colunas`: `[(coluna, título, formato, dica)]`. O formato está na [seção 6.5](#65-formatos-das-colunas); a dica é o tooltip do título.
- `tid`: o id da tabela, que a `filtros()` e os cartões usam. Use um id diferente para cada tabela da página.
- `attrs`: `[(nome, coluna)]`. Cada linha ganha `data-<nome>` com o valor da coluna, que os seletores da `filtros()` comparam. Dois nomes mudam a linha: `destaque`, com o valor `casa` (barra laranja e negrito) ou `ref` (itálico e cinza), e `filtra`, que torna a linha clicável ([seção 6.8](#68-javascript)).
- `rodape`: linhas de total (`{coluna: valor}`), fixas no fim e fora da ordenação.
- `alta=True`: rolagem própria, com 70% da altura da tela e o título fixo, para tabelas longas.
- `extra`: atributos a mais do `<table>`.

Na `pagina()`, `abas` é `[(chave, rótulo, html)]`, e a primeira aba abre primeiro. O `voltar` é o endereço do painel (`"index.html"`), que vira o botão ‹ PAINEL. O `extra` entra no fim do `<body>`: as fichas, um JSON de dados ou o `<script>` do módulo.

Na `ficha()`, o título do conteúdo deve ter `id="ficha-titulo"`, que dá o nome da janela. Com `estreita=True`, a janela tem 780 px em vez de 1200 px.

Uma tabela com filtro e um cartão que filtra:

```python
tid = "tbl-ativos"
barra = filtros(tid, [("setor", "Setor", ["Energia", "Imobiliário"])], dica="Filtrar (ativo, emissor...)")
corpo = tabela(linhas, colunas, tid, attrs=[("setor", "setor")], rodape=[{"ativo": "TOTAL", "financeiro": total}])
cartao = kpi("Energia", "2 ativos", "clique para filtrar",
             extra=f' data-filtra="{tid}" data-campo="setor" data-valor="Energia" role="button" tabindex="0"')
```

## 6.5 Formatos das colunas

| Formato | Valor | Célula | Ordena por |
|---|---|---|---|
| `texto` | texto | escapado e centralizado | texto |
| `longo` | texto corrido | escapado, à esquerda, quebrando linha | texto |
| `html` | HTML pronto | como veio: quem chama escapa os dados com `esc()` | texto |
| `data` | `date` ou `datetime` | `02/12/2026` | data |
| `datahora` | `datetime` | `02/12/2026 21:04` | data e hora |
| `int` | número | `1.234.568` | número |
| `t2` | número | `1.234,50` | número |
| `t4` | número | `0,1235` | número |
| `pu` | número | `1.012,345679` | número |
| `pct` | número já em % | `12,35%` (de 12.3456: o valor não é multiplicado por 100) | número |
| `dif` | número | `+0,50`, `-0,50` | número |
| `rs` | número | `R$ 548,3 mi` | número |

Mais regras das células:

- **Primeira coluna.** Fica à esquerda, em negrito, e fixa na rolagem horizontal.
- **Ordenação.** As células de número e de data guardam o valor cru em `data-v` (`1234567.891`, `2026-12-02`), e a ordenação usa esse valor; as de texto ordenam pelo texto.
- **Vazio.** `None`, `NaN` e texto em branco saem em branco e vão para o fim na ordenação, nos dois sentidos.
- **Texto em coluna de número.** Sai como texto, sem formato.

## 6.6 Estrutura da página

```
<head>        título da aba do navegador (titulo_aba ou titulo) e o CSS
.hdr          título (h1), subtítulo (.sub) e a marca, com o logo de input/logo.png se existir
.nav-wrapper  barra presa no topo: botão ‹ PAINEL (com voltar) e os botões das abas
.content      um .perf-pane por aba; o primeiro aberto
.footer       rodapé
#ficha        a janela da ficha, vazia até o clique
extra         fichas (<template>), JSON de dados, <script> do módulo
<script>      o JavaScript do template
```

- **Até 760 px de largura (celular).** As margens diminuem, o nome da marca some, os quadrados ficam com no mínimo 160 px, e o `.grid2` vira uma coluna.
- **Na impressão.** A barra de abas, os filtros e a ficha somem; todas as abas saem, cada uma numa página.

## 6.7 Classes CSS

| Classe | Para quê |
|---|---|
| `.kpis` | grade de cartões (`kpi()`) |
| `.grid2` | duas colunas de blocos (`secao()`), com no mínimo 440 px cada |
| `.pnl-chart-box`, `.pnl-chart-title` | o bloco branco e o título da `secao()` |
| `.aba-title` | título laranja dentro de uma aba |
| `.explica` | linha pequena de como ler |
| `.aviso` | aviso em cinza e itálico (ex.: "sem dados na data") |
| `.lista` | lista com marcadores |
| `.tbl-wrap`, `.alta`, `.exp-table`, `td.num`, `td.txt` | tabela (`tabela()`) |
| `.toolbar`, `.filtro-busca`, `.filtro-sel`, `.filtro-rot`, `.filtro-cont` | barra de filtros (`filtros()`) |
| `.cards`, `.card-filtro`, `.card-n` | cartões de filtro com número e texto, como os avisos do taxa média |
| `.tag` com `.t-ok`, `.t-aviso`, `.t-erro`, `.t-info`, `.t-total` | etiqueta (`tag()`) |
| `.lk` | link (`link()`) |
| `code` | comando ou caminho |
| `.ficha`, `.ficha-sub`, `.ficha-texto`, `.estreita` | janela da ficha, subtítulo e caixa de texto com a borda laranja |
| `.tiles`, `.tile`, `.tile-*`, `.ponto`, `.em-construcao` | os quadrados do painel |
| `.ativo` | contorno laranja do cartão, ou fundo laranja-claro da linha, cujo filtro está ligado (posto pelo JavaScript) |
| `tr[data-destaque]`, `tr[data-filtra]` | não são classes, mas atributos da linha (`attrs` da `tabela()`): `casa` ganha a barra laranja e o negrito, `ref` o itálico cinza, e a linha com `data-filtra` o cursor de clique |

## 6.8 JavaScript

```mermaid
flowchart TD
    carga(["A página abre"]) --> url["aplicarEndereco()<br/>#aba=#lt;chave#gt; abre a aba"]
    carga --> cont["aplicarFiltros() de cada tabela<br/>com filtro: a contagem de linhas"]
    clique(["Clique em qualquer lugar"]) --> esconde["Esconde o tooltip"]
    esconde --> f1{"Dentro de um<br/>data-ficha?"}
    f1 -->|"sim"| abre["abrirFicha(id)<br/>copia o #lt;template#gt;, abre a janela<br/>e põe o foco no ✕"]
    f1 -->|"não"| f2{"Dentro de um<br/>data-ir?"}
    f2 -->|"sim"| ir["mostrarAba(aba)<br/>e volta ao topo"]
    f2 -->|"não"| f3{"Dentro de um data-filtra<br/>com data-campo?"}
    f3 -->|"sim"| filtra["Liga ou desliga o valor<br/>no seletor da tabela<br/>e aplicarFiltros(tid)"]
    f3 -->|"não"| f4{"No ✕ ou no<br/>fundo da ficha?"}
    f4 -->|"sim"| fecha["fecharFicha()<br/>o foco volta a quem abriu"]
    f4 -->|"não"| nada(["Nada a fazer"])
    tecla(["Tecla"]) -->|"Esc"| fecha
    tecla -->|"Enter ou Espaço<br/>num role=button"| clique
    aba(["Clique num botão de aba"]) --> mostra["mostrarAba(aba)"]
    th(["Clique no título<br/>de uma coluna"]) --> sort["sortTable(th)<br/>pelo data-v ou pelo texto<br/>vazios no fim · ▲ ▼"]
    busca(["Busca ou seletor<br/>acima da tabela"]) --> af["aplicarFiltros(tid)<br/>esconde as linhas de fora<br/>e mostra n de N linhas"]
    mouse(["Mouse sobre um data-tip"]) --> tt["Tooltip<br/>uma linha por quebra,<br/>a primeira em negrito"]
```

O clique segue a ordem do diagrama: o primeiro teste que casa resolve, e os outros não rodam. Um quadrado-botão do painel tem `data-ficha` e abre a ficha.

| Atributo | Onde | O que faz | Quem põe |
|---|---|---|---|
| `data-aba="<chave>"` | botão e painel de cada aba | liga o botão ao painel; `#aba=<chave>` no endereço abre a aba | `pagina()` |
| `data-ir="<aba>"` | qualquer elemento (ex.: cartão) | o clique abre a aba e volta ao topo | o módulo, no `extra` do `kpi()` |
| `data-ficha="<id>"` | qualquer elemento (ex.: quadrado) | o clique abre a ficha com o conteúdo do `<template id="<id>">` | o módulo; no painel, o `_quadrado()` |
| `data-filtra="<tid>"`, `data-campo`, `data-valor` | cartão ou linha de tabela | o clique põe o valor no seletor da coluna, ou tira, se já estava, e filtra a tabela; o cartão fica com o contorno laranja, e a linha com o fundo laranja-claro, enquanto o filtro vale | o módulo, no `extra` do `kpi()`, num `.card-filtro` ou no `attrs` da `tabela()` |
| `data-tip="linha 1\nlinha 2"` | qualquer elemento | tooltip ao passar o mouse: uma linha por `\n`, a primeira em negrito | o módulo |
| `data-alvo="<tid>"` | busca, seletor e contagem | liga o controle à tabela | `filtros()` |
| `data-campo="<campo>"` | seletor | o atributo da linha (`data-<campo>`) que o seletor compara | `filtros()` |
| `data-<nome>` | linha da tabela | o valor que os seletores comparam | `tabela(attrs=...)` |
| `data-destaque` | linha da tabela | `casa`: barra laranja e negrito; `ref`: itálico e cinza | `tabela(attrs=...)` |
| `data-v` | célula | chave da ordenação: número cru ou data ISO | `tabela()` |
| `data-largura="estreita"` | `<template>` da ficha | janela de 780 px em vez de 1200 px | `ficha(estreita=True)` |
| `role="button"` | elemento que não é botão | Enter e Espaço clicam nele; junte `tabindex="0"` para ele receber o foco | o módulo |

| Função | O que faz |
|---|---|
| `mostrarAba(aba)` | abre a aba (o botão e o painel); ignora uma chave que não existe |
| `abaAtual()` | a chave da aba aberta, para o script do módulo usar |
| `aplicarEndereco()` | lê o `#aba=` do endereço; roda quando a página abre e quando o endereço muda |
| `sortTable(th)` | ordena pela coluna: o primeiro clique em ordem crescente (▲), o segundo em decrescente (▼) |
| `normalizar(s)` | tira acentos e maiúsculas, para a busca |
| `aplicarFiltros(tid)` | aplica a busca e os seletores à tabela `tid`, atualiza a contagem ("2 de 4 linhas") e o contorno dos cartões |
| `abrirFicha(id)` | abre a ficha com o conteúdo do `<template id>` e guarda quem tinha o foco |
| `fecharFicha()` | fecha a ficha e devolve o foco a quem a abriu |

A busca compara sem acentos e sem diferença de maiúsculas, no texto da linha inteira. Os seletores comparam o valor exato do `data-<campo>` da linha.

## 6.9 Segurança dos textos

Os textos vêm do banco e de nomes de arquivo, e podem ter `<`, `&` ou aspas:

- **Escapar.** Os componentes escapam os textos com `esc()` ([seção 6.4](#64-componentes)). Os parâmetros que vão como HTML (`subtitulo`, `rodape`, `conteudo`, `explica`, `extra` e as células `html`) não são escapados: quem chama passa os dados por `esc()` antes de montar o HTML.
- **Tooltip.** O JavaScript monta o tooltip com `textContent`, sem interpretar HTML.
- **Ficha.** O conteúdo fica num `<template>`, que o navegador não mostra nem executa até o clique.
- **JSON na página.** Um JSON de dados no `extra`, num `<script type="application/json">`, precisa trocar `</` por `<\/`, como o taxa média faz (`json.dumps(dados).replace("</", "<\\/")`). Sem isso, um `</script>` nos dados fecha o bloco.

## 6.10 Exemplo mínimo

```python
# painel_credito/src/exemplo.py
import os

import painel
from template import gravar, kpi, pagina, rs, secao, tabela

linhas = [{"ativo": "DEB-B", "setor": "Energia", "financeiro": 25_000_000.0},
          {"ativo": "CRI-A", "setor": "Imobiliário", "financeiro": 12_345_678.9}]
colunas = [("ativo", "Ativo", "texto", "Código do ativo"),
           ("setor", "Setor", "texto", "Setor do emissor"),
           ("financeiro", "Financeiro (R$)", "int", "Quantidade × PU")]
total = sum(r["financeiro"] for r in linhas)
resumo = ('<div class="kpis">' + kpi("Financeiro", rs(total), f"{len(linhas)} ativos") + "</div>"
          + secao("Posições", tabela(linhas, colunas, rodape=[{"ativo": "TOTAL", "financeiro": total}])))
html = pagina("EXEMPLO", "Painel de Crédito", [("resumo", "RESUMO", resumo)], voltar="index.html")
print(gravar(os.path.join(painel.SAIDA_DIR, "exemplo.html"), html))
```

O exemplo grava `painel_credito/output/exemplo.html`, com um cartão "R$ 37,3 mi" e a tabela com a linha de total. O painel só mostra a página quando `exemplo` estiver na lista `MODULOS`. Um módulo completo, com banco e `--demo`, está no [capítulo 7](07_modulo_novo.md).

---
[← 5. Geração do painel](05_geracao.md) · [Índice](00_indice.md) · [7. Como criar um módulo →](07_modulo_novo.md)
