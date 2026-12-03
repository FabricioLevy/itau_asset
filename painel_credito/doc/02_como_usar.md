# 2. Como usar

## 2.1 Requisitos

- Python 3 com a biblioteca padrão: o painel não usa pandas nem acesso ao banco. Se o `python` do PATH abrir a Microsoft Store, use o Python do Anaconda.
- Para os módulos que consultam o banco, como o Peers e Setores: o pandas, o pyodbc e o SQLAlchemy, que o `sql_connection.py` usa, e a máquina do banco. Com `--demo`, basta a biblioteca padrão.
- Um navegador (Edge ou Chrome) para abrir o HTML.

## 2.2 Gerar o painel

A partir de `itau_asset/`:

```
python painel_credito/src            (grava painel_credito/output/index.html)
python painel_credito/src --abrir    (grava e abre no navegador)
```

De dentro de `painel_credito/`, os mesmos comandos são `python src` e `python src --abrir`.

| Parâmetro | O que faz |
|---|---|
| `--abrir` | abre o painel no navegador padrão no fim |
| `-h`, `--help` | mostra a ajuda |

O terminal mostra uma linha por quadrado, com o que ele abre, e o caminho do painel. Numa máquina sem acesso ao banco, onde as saídas do taxa média e do attribution não existem e o Peers e Setores tem a página de demonstração (`--demo`), sai assim:

```
  Monitoramento    em construção
  Attribution      nenhum relatório em ../output/performance_attribution_*.html
  Carteira Diária  em construção
  Peers e Setores  página painel_credito/output/peers_setores.html
  Taxa Média       nenhum relatório em ../taxa_media/output/index.html, ../taxa_media/output/taxa_media_*.html
[OK] ...\itau_asset\painel_credito\output\index.html
```

Com as saídas e uma página de módulo (o teste do [capítulo 9](09_validacao.md)), sai assim:

```
  Monitoramento    em construção
  Attribution      3 relatórios, o último output/performance_attribution_DIVOFIA58154_mensal_2021-01_a_2026-10.html
  Carteira Diária  página painel_credito/output/carteira_diaria.html
  Peers e Setores  em construção
  Taxa Média       taxa_media/output/index.html
```

## 2.3 Abrir o painel

Abra `painel_credito/output/index.html` no navegador, com duplo clique no arquivo ou com `--abrir`. A página abre do disco, sem servidor e sem internet.

O endereço aceita `#aba=<aba>` para abrir direto numa aba: `index.html#aba=sobre` abre a aba SOBRE. As páginas dos módulos aceitam o mesmo.

## 2.4 Navegação

```mermaid
flowchart TD
    abrir(["Abre painel_credito/output/index.html"]) --> modulos["Aba MÓDULOS<br/>um quadrado por módulo"]
    abrir -->|"endereço com #aba=sobre"| sobre
    modulos -->|"botão SOBRE"| sobre["Aba SOBRE<br/>como funciona e<br/>a tabela dos módulos"]
    sobre -->|"botão MÓDULOS"| modulos
    modulos --> clique{"Clique ou Enter<br/>no quadrado"}
    clique -->|"pagina · seta →"| pag["Página do módulo<br/>output/#lt;chave#gt;.html<br/>na mesma aba"]
    clique -->|"relatorio · seta ↗"| rel["Relatório da outra ferramenta<br/>numa aba nova"]
    clique -->|"relatorios"| lista["Ficha com a lista<br/>dos relatórios,<br/>o mais recente primeiro"]
    clique -->|"sem"| sem["Ficha: onde o painel procurou<br/>e o comando que gera"]
    clique -->|"construcao"| cons["Ficha: módulo<br/>em construção"]
    lista -->|"clique num relatório"| rel
    lista --> fechar{"✕, Esc ou<br/>clique fora"}
    sem --> fechar
    cons --> fechar
    fechar --> foco["Fecha a ficha<br/>o foco volta ao quadrado"]
    foco --> modulos
    pag --> abas["Abas do módulo<br/>tabelas · filtros · cartões"]
    abas -->|"botão ‹ PAINEL"| modulos
```

## 2.5 A aba MÓDULOS

O cabeçalho mostra quantos módulos o painel tem, quantos têm conteúdo e quando o painel foi gerado. Exemplo: "5 módulos, 3 com conteúdo | Gerado em 02/12/2026 21:04". Embaixo vêm os quadrados, na ordem da lista `MODULOS`.

Cada quadrado tem:

- **o ícone do módulo**, que fica laranja com o mouse em cima;
- **a seta no canto:** → abre a página na mesma aba ou a lista de relatórios; ↗ abre o relatório numa aba nova; sem seta, o módulo ainda não tem conteúdo;
- **o nome e a descrição** do módulo;
- **a linha de situação**, com um ponto colorido:
  - verde: tem conteúdo, com a data do arquivo;
  - laranja: o painel procurou o relatório e não achou;
  - cinza: em construção.

| O quadrado mostra | O clique |
|---|---|
| ponto verde, "Atualizado em 02/12/2026 21:04", seta → | abre a página do módulo na mesma aba |
| ponto verde, "Atualizado em 02/12/2026 21:02", seta ↗ | abre o relatório numa aba nova |
| ponto verde, "3 relatórios · último em 02/12/2026" | abre a ficha com a lista dos relatórios |
| ponto laranja, "Nenhum relatório gerado" | abre a ficha com o lugar onde o painel procurou e o comando que gera o relatório |
| ponto cinza, "Em construção" | abre a ficha do módulo em construção |

Como o painel decide o que cada quadrado abre: [seção 4.6](04_quadrados.md#46-como-o-estado-é-decidido).

## 2.6 A aba SOBRE

A aba tem duas partes:

- **Como funciona:** quatro linhas sobre os quadrados, o botão ‹ PAINEL, as datas e a lista `MODULOS`.
- **Módulos:** uma linha por quadrado. O clique no título de uma coluna ordena a tabela.

| Coluna | O que mostra |
|---|---|
| Módulo | o nome no quadrado |
| Situação | Página do painel, Relatório, Lista de relatórios, Sem relatório ou Em construção |
| Arquivo | o arquivo que o quadrado abre (o mais recente, quando são vários), com link; sem arquivo, onde o painel procura |
| Atualizado em | a data do arquivo mais recente |
| Arquivos | quantos arquivos o quadrado achou |
| Como gerar | o comando que gera o conteúdo, quando a lista `MODULOS` tem um |

## 2.7 As fichas

A ficha é a janela que abre sobre a página quando o quadrado não leva direto a um arquivo.

- **Lista de relatórios.** Mostra quantos relatórios há e em que pasta, e uma tabela com o nome e a data de cada um, do mais recente ao mais antigo (o clique no título da coluna ordena). O clique no nome abre o relatório numa aba nova.
- **Sem relatório.** Mostra os caminhos onde o painel procurou, a partir de `painel_credito/`.
- **Em construção.** Mostra o arquivo que o módulo precisa gravar (`painel_credito/output/<chave>.html`) para o quadrado passar a abrir a página.

Quando o módulo tem `como_gerar` na lista `MODULOS`, a ficha mostra também o comando, seguido de `python painel_credito/src`.

A ficha fecha com o ✕, com Esc ou com um clique fora da janela. O foco do teclado volta ao quadrado que a abriu.

## 2.8 As páginas dos módulos

As páginas dos módulos têm o mesmo cabeçalho e a mesma barra de abas do painel:

- **Botão ‹ PAINEL:** fica à esquerda das abas e volta ao painel.
- **Tabelas:** o clique no título de uma coluna ordena; a busca e os seletores acima da tabela filtram as linhas e mostram a contagem ("2 de 4 linhas").
- **Cartões:** um cartão com `data-ir` leva a outra aba, e um com `data-filtra` filtra a tabela.
- **Linhas que filtram:** no Peers e Setores, o clique na linha de um peer filtra a tabela de baixo, e outro clique tira o filtro ([seção 11.7](11_peers_setores.md#117-a-página)).
- **Tooltips:** passar o mouse mostra o tooltip, quando o elemento tem um.

Esses recursos vêm do template ([capítulo 6](06_template.md)). Cada módulo usa os que quiser.

## 2.9 Teclado

| Tecla | O que faz |
|---|---|
| Tab | passa pelos quadrados, botões e links; o quadrado com foco ganha o contorno laranja |
| Enter | abre o quadrado com foco |
| Espaço | abre o quadrado com foco quando ele abre uma ficha (quadrado-botão) |
| Esc | fecha a ficha |

## 2.10 Quando gerar de novo

Rode `python painel_credito/src` de novo:

- **Depois de rodar o taxa média, o attribution ou outra ferramenta.** É assim que a data e o estado do quadrado mudam. Os módulos do painel já refazem o painel no fim ([capítulo 7](07_modulo_novo.md)).
- **Depois de mudar a lista `MODULOS`** ([capítulo 4](04_quadrados.md)).

Com um erro na lista `MODULOS`, o comando mostra `[ERRO]` e a mensagem, sai com código 1 e não regrava o `index.html`. As mensagens estão na [seção 4.4](04_quadrados.md#44-validação).

---
[← 1. Visão geral](01_visao_geral.md) · [Índice](00_indice.md) · [3. Arquitetura →](03_arquitetura.md)
