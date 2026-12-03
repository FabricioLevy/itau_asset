# 5. Geração do painel

Este capítulo segue o `python painel_credito/src` por dentro: [`__main__.py`](../src/__main__.py) e [`painel.py`](../src/painel.py).

## 5.1 Passo a passo

```mermaid
flowchart TD
    cmd(["python painel_credito/src"]) --> main["main(argv)<br/>argparse: --abrir"]
    main --> gp["gerar_painel(pasta_saida, modulos)<br/>sem modulos: a lista MODULOS"]
    gp --> val{"_validar(modulos)<br/>chave, titulo e<br/>relatorios certos?"}
    val -->|"não"| erro(["[ERRO] mensagem<br/>código de saída 1<br/>o index.html não muda"])
    val -->|"sim"| cada["Para cada módulo:<br/>situacao(m) → estado e arquivos"]
    cada --> quad["_quadrado()<br/>link ou botão: ícone, título,<br/>descrição e situação"]
    cada --> fic["_ficha()<br/>#lt;template#gt; da ficha, só nos estados<br/>relatorios, sem e construcao"]
    cada --> sob["_aba_sobre()<br/>como funciona e<br/>a tabela dos módulos"]
    quad --> pg["template.pagina()<br/>cabeçalho · abas MÓDULOS e SOBRE<br/>rodapé · fichas · CSS e JavaScript"]
    fic --> pg
    sob --> pg
    pg --> grava["template.gravar()"]
    grava -.-> idx[("painel_credito/output/<br/>index.html")]
    grava --> cons["Terminal: uma linha por quadrado<br/>e [OK] com o caminho"]
    cons --> abrir{"--abrir?"}
    abrir -->|"sim"| nav(["webbrowser.open<br/>abre o index.html"])
    abrir -->|"não"| fim(["Fim"])
```

1. **Preparação.** O `__main__.py` põe a saída do terminal em UTF-8, coloca a pasta `src/` no `sys.path`, importa o `painel.py` e lê os argumentos.
2. **Lista e pasta.** O `gerar_painel()` usa a lista `MODULOS`, ou a passada em `modulos`, e grava em `painel_credito/output/`, ou na `pasta_saida`.
3. **Validação.** O `_validar()` confere a lista ([seção 4.4](04_quadrados.md#44-validação)). Com erro, ele levanta `ValueError`, e o `__main__` mostra `[ERRO] ...` e sai com código 1 sem gravar nada.
4. **Estado.** Para cada módulo, o `situacao()` devolve o estado e os arquivos ([seção 4.6](04_quadrados.md#46-como-o-estado-é-decidido)).
5. **Quadrado.** O `_quadrado()` monta o quadrado de cada módulo: link nos estados `pagina` e `relatorio`, botão nos outros.
6. **Fichas.** O `_ficha()` monta o conteúdo da ficha de cada quadrado-botão num `<template id="ficha-<chave>">`.
7. **Aba SOBRE.** O `_aba_sobre()` monta o "Como funciona" e a tabela dos módulos.
8. **Página.** O `template.pagina()` junta tudo:
   - o cabeçalho "PAINEL DE CRÉDITO" e a linha "N módulos, X com conteúdo | Gerado em ...";
   - as abas MÓDULOS e SOBRE;
   - o rodapé, as fichas, o CSS e o JavaScript.
9. **Gravação.** O `template.gravar()` grava `output/index.html` em UTF-8 e cria a pasta, se preciso.
10. **Terminal.** O `__main__` imprime uma linha por quadrado e o caminho do painel. Com `--abrir`, abre o arquivo no navegador padrão.

## 5.2 Funções e constantes do painel.py

| Função | O que faz | Devolve |
|---|---|---|
| `gerar_painel(pasta_saida=SAIDA_DIR, modulos=None)` | valida a lista, decide o estado de cada quadrado e grava `pasta_saida/index.html` | `(caminho, itens)`, com `itens` = `[(módulo, estado, arquivos)]` |
| `situacao(m, pasta_saida=SAIDA_DIR)` | o estado do quadrado e os arquivos que ele abre ([seção 4.6](04_quadrados.md#46-como-o-estado-é-decidido)) | `(estado, arquivos)`, com os arquivos do mais recente ao mais antigo |
| `como_lista(v)` | `relatorios` como lista: texto vira `[texto]`, lista ou tupla vira lista, vazio vira `[]`. Outro tipo volta dentro de uma lista, para o `_validar` recusar | lista |
| `caminho_curto(arquivo)` | o caminho a partir do `itau_asset`, para mostrar no terminal e na aba SOBRE | texto |
| `_validar(modulos)` | as regras da [seção 4.4](04_quadrados.md#44-validação) | nada, ou `ValueError` |
| `_quando(arquivo)` | a data de modificação do arquivo | `datetime` |
| `_href(arquivo, pasta_saida)` | o endereço do arquivo visto do `index.html` ([seção 5.4](#54-endereços-dos-arquivos)) | texto |
| `_quadrado(m, estado, arquivos, pasta_saida)` | o HTML do quadrado ([seção 5.5](#55-o-html-gerado)) | texto |
| `_ficha(m, estado, arquivos, pasta_saida)` | o HTML da ficha, dentro de um `<template>` | texto |
| `_aba_sobre(itens, pasta_saida)` | o HTML da aba SOBRE | texto |

| Constante | O que é |
|---|---|
| `RAIZ` | a pasta `painel_credito/` (o `painel.py` fica em `src/`), de onde partem os caminhos de `relatorios` |
| `ENTRADA_DIR` | `painel_credito/input/`: os dados de entrada dos módulos e o logo do cabeçalho |
| `SAIDA_DIR` | `painel_credito/output/`, onde ficam o `index.html` e as páginas dos módulos |
| `MODULOS` | a lista dos quadrados ([capítulo 4](04_quadrados.md)) |
| `SITUACOES` | estado → rótulo e cor da etiqueta na aba SOBRE |
| `_COMO_FUNCIONA` | as quatro linhas do "Como funciona" da aba SOBRE |

## 5.3 Funções do `__main__.py`

| Função | O que faz |
|---|---|
| `main(argv=None)` | lê `--abrir`, chama `painel.gerar_painel()`, trata o `ValueError` da validação (`[ERRO]`, código 1), imprime uma linha por quadrado com o título alinhado e `[OK]` com o caminho; com `--abrir`, chama `webbrowser.open` com o endereço `file:///` do painel |
| `_descrever(m, estado, arquivos)` | a linha do terminal: "página ...", "N relatórios, o último ...", o caminho do relatório, "nenhum relatório em ..." ou "em construção" |

## 5.4 Endereços dos arquivos

O `_href()` monta o endereço que vai no link do quadrado, visto do `index.html`:

- **Caminho relativo.** O caminho parte da pasta `output/`, com `/` como separador, e passa pelo `urllib.parse.quote`: espaço vira `%20`, e acento vira o código UTF-8. Assim o link continua valendo com o `itau_asset` copiado para outra pasta ou máquina.
- **Outro disco.** No Windows, um arquivo em outro disco não tem caminho relativo (o `os.path.relpath` falha). O endereço vira absoluto, `file:///D:/...`, e só vale nessa máquina.

| Arquivo | Endereço no `index.html` |
|---|---|
| `painel_credito/output/carteira_diaria.html` | `carteira_diaria.html` |
| `taxa_media/output/index.html` | `../../taxa_media/output/index.html` |
| `output/performance_attribution_ITAUTEV68965_mensal_2012-01_a_2026-11.html` | `../../output/performance_attribution_ITAUTEV68965_mensal_2012-01_a_2026-11.html` |

O `caminho_curto()` só serve para mostrar o caminho, no terminal e na aba SOBRE (ex.: `taxa_media/output/index.html`).

## 5.5 O HTML gerado

O `index.html` tem cerca de 31 KB sem o logo e esta estrutura:

- **Título da aba do navegador:** "Painel de Crédito".
- **Cabeçalho:** "PAINEL DE CRÉDITO", com a linha "N módulos, X com conteúdo | Gerado em dd/mm/aaaa hh:mm", e a marca Itaú Asset Management com o logo de `input/logo.png`, se existir.
- **Barra de abas:** MÓDULOS e SOBRE.
- **Aba MÓDULOS:** a linha "Clique num quadrado para abrir o módulo; ↗ abre o relatório numa aba nova." e os quadrados em `<div class="tiles">`.
- **Aba SOBRE:** o "Como funciona" e a tabela dos módulos.
- **Rodapé:** "Painel de Crédito | Os quadrados ficam na lista MODULOS do painel_credito/src/painel.py | Gerado em ...".
- **Janela da ficha** (`<div id="ficha">`), vazia, e um `<template id="ficha-<chave>">` por quadrado-botão.
- **CSS e JavaScript** do template.

Um quadrado com página e um em construção:

```html
<a class="tile" href="carteira_diaria.html">
  <span class="tile-topo"><span class="tile-icone"><svg>…</svg></span>
    <span class="tile-seta" aria-hidden="true">→</span></span>
  <span class="tile-titulo">Carteira Diária</span>
  <span class="tile-desc">Posição dos fundos de crédito na data</span>
  <span class="tile-status"><i class="ponto ok"></i>Atualizado em 02/12/2026 21:04</span>
</a>

<button type="button" class="tile em-construcao" data-ficha="ficha-monitoramento">
  … o mesmo miolo, sem seta, com <i class="ponto "></i>Em construção
</button>
```

Mais detalhes do HTML:

- **Só `<span>` dentro do quadrado.** O `<button>` só aceita elementos de frase, e o mesmo miolo serve para o link.
- **Link para relatório.** Leva `target="_blank" rel="noopener"` e o tooltip "Abre o relatório numa aba nova".
- **Ficha.** A janela é a mesma de todas as fichas. O conteúdo de cada uma fica no `<template>` dela, que o navegador não mostra até o clique ([seção 6.8](06_template.md#68-javascript)). Toda ficha do painel abre estreita (`data-largura="estreita"`, 780 px).

## 5.6 Usar o painel de dentro de outro script

```python
import painel                                                   # com painel_credito/src/ no sys.path

caminho, itens = painel.gerar_painel()                          # o mesmo que python painel_credito/src
painel.gerar_painel(pasta_saida="C:/teste/output")              # grava em outra pasta
painel.gerar_painel(modulos=[{"chave": "x", "titulo": "X"}])    # outra lista de quadrados
estado, arquivos = painel.situacao(painel.MODULOS[0])           # o estado de um quadrado
```

Os caminhos de `relatorios` partem sempre de `painel_credito/`, mesmo com outra `pasta_saida`. A página do módulo (`<chave>.html`) é procurada na `pasta_saida`.

---
[← 4. Os quadrados](04_quadrados.md) · [Índice](00_indice.md) · [6. O template →](06_template.md)
