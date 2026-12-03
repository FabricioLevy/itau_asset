# 3. Arquitetura

## 3.1 Componentes

| Arquivo | Papel | Usa | Linhas |
|---|---|---|---|
| [`src/__main__.py`](../src/__main__.py) | o comando `python painel_credito/src`: lê os argumentos, gera o painel, imprime uma linha por quadrado e, com `--abrir`, abre o navegador | `painel.py` | 62 |
| [`src/painel.py`](../src/painel.py) | a lista `MODULOS` e a geração do `output/index.html`: estado de cada quadrado, quadrados, fichas e aba SOBRE | `template.py` | 232 |
| [`src/template.py`](../src/template.py) | o layout do taxa média: página, abas, tabelas, cartões, ficha, ícones, CSS e JavaScript | só a biblioteca padrão | 641 |
| [`src/peers_setores.py`](../src/peers_setores.py) | o módulo Peers e Setores: consulta, escolha da data, abas e página ([capítulo 11](11_peers_setores.md)) | `template.py`, `painel.py`, `sql_connection.py` e `peers_setores.sql` | 569 |
| [`src/peers_setores.sql`](../src/peers_setores.sql) | a consulta do Peers e Setores | — | 267 |
| [`src/sql_connection.py`](../src/sql_connection.py) | cópia do `taxa_media/sql_connection.py`: a conexão com o DBSX337, para os módulos | pandas, pyodbc e SQLAlchemy | 144 |
| `input/logo.png` | o logo do cabeçalho, que o template embute em base64; sem ele, a página sai sem logo | — | — |
| `output/index.html` | o painel, gravado pelo `python painel_credito/src` | — | — |
| `output/<chave>.html` | a página de cada módulo do painel, gravada pelo próprio módulo | — | — |

As contagens de linhas são de 02/12/2026.

## 3.2 Componentes e arquivos

```mermaid
flowchart LR
    cli(["python painel_credito/src<br/>[--abrir]"]) --> main["src/__main__.py<br/>main(argv)"]
    main --> gp["src/painel.py<br/>gerar_painel()"]
    gp --> cfg["MODULOS<br/>a lista dos quadrados"]
    gp --> tpl["src/template.py<br/>pagina · tabela · secao<br/>tag · link · ficha · icone"]
    arqs[("Arquivos que os quadrados abrem<br/>painel_credito/output/#lt;chave#gt;.html<br/>output/performance_attribution_*.html<br/>taxa_media/output/...")] -.->|"existe? data?"| gp
    gp -.->|"grava"| idx[("painel_credito/output/<br/>index.html")]
    logo[("painel_credito/input/logo.png<br/>se existir")] -.-> tpl
    novo["Módulo do painel<br/>painel_credito/src/#lt;chave#gt;.py"] --> tpl
    novo -.->|"grava a página"| arqs
    novo -->|"no fim"| gp
    main -->|"--abrir"| nav(["Navegador"])
    idx -.-> nav
```

## 3.3 Princípios

- **Autocontido.** Como no resto do `itau_asset`, as pastas irmãs não se importam. O `template.py` é uma cópia adaptada do `taxa_media/html_report.py`, e não um import dele. O painel só conversa com o taxa média e com o attribution pelos arquivos que eles gravam.
- **Só a biblioteca padrão.** O painel e o template não usam pandas, numpy nem conexão com banco. A função `tabela()` aceita lista de dicionários ou DataFrame, então um módulo com pandas usa o template do mesmo jeito.
- **Sem banco no painel.** O painel roda em qualquer máquina. Quem consulta o banco são os módulos.
- **Um HTML por página.** O CSS, o JavaScript e o logo (em base64) ficam dentro do arquivo. A página abre do disco (`file://`), sem servidor e sem internet, e pode ir por e-mail.
- **Links relativos.** Os quadrados apontam para os arquivos com caminhos relativos ao `painel_credito/output/`. O painel continua funcionando com o `itau_asset` copiado inteiro para outra pasta ou máquina.
- **Uma página por módulo.** Cada módulo grava o próprio HTML, no seu ritmo (diário, mensal). Um módulo com erro não derruba os outros nem o painel: o quadrado continua com a página anterior, e a data mostra que ela não foi atualizada.

## 3.4 Relação com as outras ferramentas

| Ferramenta | O que o painel usa | Como |
|---|---|---|
| taxa média (`taxa_media/`) | `taxa_media/output/index.html`, o calendário gravado com `--diario`; sem ele, os relatórios `taxa_media/output/taxa_media_*.html` | só lê a data e monta o link |
| attribution (`attribution/perf.py`) | `output/performance_attribution_<fundo>_mensal_<início>_a_<fim>.html`, um por fundo e período | só lê a data e monta o link |
| taxa média (código) | o layout do `taxa_media/html_report.py` | copiado e adaptado no `template.py` ([capítulo 6](06_template.md)) |

O logo do cabeçalho fica dentro do painel, em `painel_credito/input/logo.png`. Pode ser uma cópia do `exposicao_html/input/logo.png`, que o taxa média usa.

O painel não abre o calendário do taxa média dentro de si (iframe). Ele abre numa aba nova, porque o calendário esconde o próprio seletor de fundo quando roda dentro de outra página ([capítulo 8](08_decisoes_e_historico.md)).

## 3.5 Onde cada parte roda

| Máquina | O que roda | O que o painel mostra |
|---|---|---|
| com acesso ao DBSX337 (máquina do banco) | o taxa média, o attribution, os módulos do painel e, por último, o painel | cada quadrado com o que existir |
| sem acesso ao banco | o painel e os módulos com `--demo` | Taxa Média e Attribution como "Nenhum relatório gerado", porque as saídas ficam na máquina do banco; os outros como "Em construção" ou com a página de demonstração |

```mermaid
flowchart LR
    subgraph BANCO["Máquina com acesso ao DBSX337"]
        db[("DBSX337")]
        tm["python taxa_media --diario"]
        at["python attribution/perf.py #lt;fundo#gt;"]
        mods["módulos do painel<br/>painel_credito/src/#lt;chave#gt;.py"]
        pn["python painel_credito/src<br/>por último"]
        db -.-> tm
        db -.-> at
        db -.-> mods
        tm --> pn
        at --> pn
        mods --> pn
    end
    subgraph SEMBANCO["Máquina sem acesso ao banco"]
        demo["módulos com --demo"]
        pn2["python painel_credito/src"]
        st["Taxa Média e Attribution:<br/>nenhum relatório gerado<br/>as saídas ficam na máquina do banco"]
        demo --> pn2
        pn2 --> st
    end
    pn -.-> idx[("painel_credito/output/index.html")]
    idx -.-> nav(["Navegador<br/>file://"])
```

## 3.6 Ordem de execução

1. Rodar as ferramentas (taxa média, attribution) e os módulos do painel, na máquina do banco.
2. Rodar `python painel_credito/src`. Os módulos do painel já chamam `painel.gerar_painel()` no fim; o comando só é preciso depois das outras ferramentas ou de mudar a lista `MODULOS`.
3. Abrir `painel_credito/output/index.html`.

## 3.7 Levar o painel para outra pasta ou máquina

Copie o `itau_asset` inteiro, ou pelo menos `painel_credito/output/`, `taxa_media/output/` e `output/`, mantendo a estrutura. Os links são relativos e continuam valendo.

Um caminho de `relatorios` em outro disco (ex.: `D:/relatorios/*.html`) não tem caminho relativo. O link vira um endereço absoluto (`file:///D:/...`), que só vale na máquina que tem esse disco ([seção 5.4](05_geracao.md#54-endereços-dos-arquivos)).

---
[← 2. Como usar](02_como_usar.md) · [Índice](00_indice.md) · [4. Os quadrados →](04_quadrados.md)
