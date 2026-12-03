# 1. Visão geral

## 1.1 O que é o painel

O painel de crédito é uma página de entrada, `painel_credito/output/index.html`, com um quadrado por módulo de crédito. Cada quadrado mostra o nome do módulo, uma linha sobre o que ele mostra e a data do arquivo que abre. O clique abre o módulo.

O layout é o do relatório do taxa média (`taxa_media/html_report.py`):

- cabeçalho azul-marinho com a faixa laranja e a marca Itaú Asset Management;
- abas em pílula;
- cartões e tabelas ordenáveis.

As páginas dos módulos usam o mesmo layout, pelo `painel_credito/src/template.py`.

Cada quadrado é de um destes tipos:

- **Página do painel.** Um script do `painel_credito/src/` grava `output/<chave>.html` com o template. O quadrado abre a página na mesma aba, e o botão ‹ PAINEL volta.
- **Relatório de outra ferramenta.** O quadrado abre, numa aba nova, o que a ferramenta já grava (ex.: o calendário do taxa média). Com vários arquivos (ex.: um por fundo), abre a lista deles.
- **Em construção.** O quadrado abre uma ficha que diz o que falta.

## 1.2 O que o painel não faz

- **Não consulta o banco.** Só olha os arquivos que os módulos e as outras ferramentas já gravaram, por isso roda em qualquer máquina.
- **Não calcula nada nem roda os módulos.** Cada módulo, ou ferramenta, roda por conta própria, e o painel é refeito depois.
- **Não se atualiza sozinho.** A data de cada quadrado é a do arquivo na hora em que o painel foi gerado (`python painel_credito/src`).
- **Não precisa de servidor nem de internet.** As páginas abrem do disco (`file://`), com o CSS, o JavaScript e o logo dentro do próprio HTML.

## 1.3 Dos dados ao navegador

Os módulos e as ferramentas leem o banco e gravam seus arquivos. O painel olha esses arquivos e grava o `index.html`, que o navegador abre do disco.

```mermaid
flowchart LR
    db[("DBSX337")]
    subgraph FERR["Ferramentas que já existem"]
        tm["taxa média<br/>python taxa_media --diario"]
        at["attribution<br/>python attribution/perf.py #lt;fundo#gt;"]
    end
    subgraph MODS["Módulos do painel"]
        mod["painel_credito/src/#lt;chave#gt;.py<br/>Peers e Setores<br/>Monitoramento · Carteira Diária (a construir)"]
    end
    db -.-> tm
    db -.-> at
    db -.-> mod
    tm -.-> tmOut[("taxa_media/output/<br/>index.html")]
    at -.-> atOut[("output/<br/>performance_attribution_*.html")]
    mod -.-> modOut[("painel_credito/output/<br/>#lt;chave#gt;.html")]
    cmd(["python painel_credito/src"]) --> pn["painel.py<br/>um quadrado por módulo<br/>da lista MODULOS"]
    tmOut -.->|"existe? data?"| pn
    atOut -.-> pn
    modOut -.-> pn
    pn -.-> idx[("painel_credito/output/<br/>index.html")]
    idx -.-> nav(["Navegador<br/>abre do disco, sem servidor"])
```

Seta tracejada é leitura ou gravação de arquivo ou do banco; seta cheia é comando ou passo seguinte. A navegação a partir do `index.html` está na [seção 2.4](02_como_usar.md#24-navegação).

## 1.4 Pastas e arquivos

```
painel_credito/
├── src/                 o código
│   ├── __main__.py      comando: python painel_credito/src
│   ├── painel.py        lista MODULOS (os quadrados) e a geração do index.html
│   ├── template.py      layout do taxa média: página, abas, tabelas, cartões, ficha e ícones
│   ├── sql_connection.py conexão com o DBSX337 (cópia do taxa_media), para os módulos
│   ├── peers_setores.py módulo Peers e Setores (capítulo 11)
│   └── peers_setores.sql a consulta do Peers e Setores
├── input/               dados de entrada
│   └── logo.png         logo do cabeçalho (sem ele, a página sai sem logo)
├── output/
│   ├── index.html       o painel (gerado pelo python painel_credito/src)
│   └── <chave>.html     página de cada módulo (ex.: peers_setores.html), gravada pelo próprio módulo
└── doc/
    ├── 00_indice.md     índice desta documentação
    ├── 01_visao_geral.md ... 11_peers_setores.md
    └── fluxogramas/     os diagramas dos capítulos em .mmd (Mermaid)
```

A divisão em `src/`, `input/` e `output/` é a mesma do `svc` e do `vettafi`. Fora da pasta, o painel só lê os relatórios que os quadrados Taxa Média e Attribution abrem, em `taxa_media/output/` e `output/`.

## 1.5 Módulos iniciais

| Chave | Quadrado | Ícone | O que abre hoje |
|---|---|---|---|
| `monitoramento` | Monitoramento | pulso | ficha "em construção" |
| `attribution` | Attribution | cascata | os relatórios do `attribution/perf.py`, `output/performance_attribution_*.html` (um por fundo e período): um arquivo abre direto; vários, a lista |
| `carteira_diaria` | Carteira Diária | carteira | ficha "em construção" |
| `peers_setores` | Peers e Setores | dispersao | a página do módulo, `painel_credito/output/peers_setores.html`, gravada pelo `peers_setores.py` ([capítulo 11](11_peers_setores.md)) |
| `taxa_media` | Taxa Média | taxa | o calendário do taxa média, `taxa_media/output/index.html` (gravado com `--diario`); sem ele, os relatórios `taxa_media/output/taxa_media_*.html` |

O conteúdo de Monitoramento e Carteira Diária ainda não foi definido ([capítulo 10](10_pendencias.md)).

## 1.6 Glossário

| Termo | O que é |
|---|---|
| Módulo | uma área do painel (ex.: Carteira Diária), com uma entrada na lista `MODULOS` |
| Quadrado | o cartão do módulo na aba MÓDULOS do painel |
| Chave | o identificador do módulo na lista `MODULOS` (ex.: `carteira_diaria`). Dá o nome da página `output/<chave>.html` e da ficha do quadrado |
| Página do módulo | `painel_credito/output/<chave>.html`, gravada pelo módulo com o template |
| Relatório externo | arquivo que outra ferramenta grava (taxa média, attribution) e que o quadrado abre numa aba nova |
| Ficha | a janela que abre sobre a página: lista de relatórios, módulo em construção ou relatório não encontrado |
| Estado | o que o quadrado abre: `pagina`, `relatorio`, `relatorios`, `sem` ou `construcao` ([seção 4.5](04_quadrados.md#45-estados-do-quadrado)) |
| Template | o `template.py`: o layout e os componentes (tabela, cartão, seção, ficha) das páginas |
| Máquina do banco | a máquina com acesso ao DBSX337, onde rodam o taxa média, o attribution e os módulos |
| Peer | grupo de fundos comparáveis (ex.: Infra - CDI), com os índices de referência dele. No Peers e Setores, o peer é o par macro e peer ([capítulo 11](11_peers_setores.md)) |
| Macro | o grupo acima do peer: Abertos (fundos abertos) ou Listados (fundos negociados em bolsa) |

---
[← Índice](00_indice.md) · [2. Como usar →](02_como_usar.md)
