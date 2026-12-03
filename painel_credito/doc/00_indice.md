# Painel de Crédito — documentação

Documentação do `painel_credito/`: a página com um quadrado por módulo de crédito (Monitoramento, Attribution, Carteira Diária, Peers e Setores, Taxa Média...), no layout do relatório do taxa média. Os capítulos cobrem:

- o uso e a arquitetura;
- o código e como criar um módulo novo;
- as decisões do desenvolvimento, a validação e o que falta;
- os módulos com página, a partir do capítulo 11.

Situação em 02/12/2026:

- o painel e o template estão prontos;
- Peers e Setores tem página, feita a partir da consulta enviada; a consulta ainda não rodou no banco, e a página do repositório é a de demonstração;
- Monitoramento e Carteira Diária estão em construção;
- Attribution e Taxa Média abrem os relatórios que essas ferramentas já gravam.

## Capítulos

| Capítulo | Conteúdo |
|---|---|
| [1. Visão geral](01_visao_geral.md) | o que o painel é e o que não faz, o fluxo dos dados, pastas, módulos iniciais e glossário |
| [2. Como usar](02_como_usar.md) | gerar e abrir o painel, a navegação, as abas, os quadrados, as fichas e o teclado |
| [3. Arquitetura](03_arquitetura.md) | componentes, princípios, relação com as outras ferramentas e onde cada parte roda |
| [4. Os quadrados](04_quadrados.md) | a lista `MODULOS`, os ícones, a validação e como o estado de cada quadrado é decidido |
| [5. Geração do painel](05_geracao.md) | o `python painel_credito/src` passo a passo, as funções do `painel.py` e do `__main__.py` e o HTML gerado |
| [6. O template](06_template.md) | o `template.py`: formatação, componentes, formatos de coluna, CSS e JavaScript |
| [7. Como criar um módulo](07_modulo_novo.md) | passo a passo e esqueleto de um módulo com página no painel |
| [8. Decisões e histórico](08_decisoes_e_historico.md) | por que o painel é assim, as alternativas descartadas e a cronologia do desenvolvimento |
| [9. Validação](09_validacao.md) | o que foi testado, como repetir o teste e o que falta testar |
| [10. Pendências](10_pendencias.md) | o que falta decidir e construir |
| [11. Peers e Setores](11_peers_setores.md) | o módulo Peers e Setores: a consulta, a escolha da data, as colunas, a página, os testes e a primeira rodada no banco |

## Fluxogramas

Os fluxogramas estão em Mermaid. Cada um aparece no capítulo que explica o assunto e também como arquivo `.mmd` em [fluxogramas/](fluxogramas/), para abrir em editores de Mermaid.

| Fluxograma | Seção | Arquivo |
|---|---|---|
| Dos dados ao navegador | [1.3](01_visao_geral.md#13-dos-dados-ao-navegador) | [01_visao_geral.mmd](fluxogramas/01_visao_geral.mmd) |
| Navegação no painel | [2.4](02_como_usar.md#24-navegação) | [02_navegacao.mmd](fluxogramas/02_navegacao.mmd) |
| Componentes e arquivos | [3.2](03_arquitetura.md#32-componentes-e-arquivos) | [03_componentes.mmd](fluxogramas/03_componentes.mmd) |
| Onde cada parte roda | [3.5](03_arquitetura.md#35-onde-cada-parte-roda) | [03_maquinas.mmd](fluxogramas/03_maquinas.mmd) |
| Estado do quadrado | [4.6](04_quadrados.md#46-como-o-estado-é-decidido) | [04_estado_do_quadrado.mmd](fluxogramas/04_estado_do_quadrado.mmd) |
| Geração do painel | [5.1](05_geracao.md#51-passo-a-passo) | [05_geracao.mmd](fluxogramas/05_geracao.mmd) |
| Eventos da página (JavaScript) | [6.8](06_template.md#68-javascript) | [06_javascript.mmd](fluxogramas/06_javascript.mmd) |
| Ciclo de um módulo novo | [7.4](07_modulo_novo.md#74-fluxo) | [07_modulo_novo.mmd](fluxogramas/07_modulo_novo.mmd) |
| A consulta do Peers e Setores | [11.3](11_peers_setores.md#113-a-consulta) | [11_peers_consulta.mmd](fluxogramas/11_peers_consulta.mmd) |
| Do banco à página (Peers e Setores) | [11.4](11_peers_setores.md#114-do-banco-à-página) | [11_peers_modulo.mmd](fluxogramas/11_peers_modulo.mmd) |

Onde os desenhos aparecem:

- **GitHub e GitLab:** mostram os desenhos direto.
- **VS Code:** o preview do Markdown Preview Enhanced mostra os desenhos. O preview padrão precisa da extensão Markdown Preview Mermaid Support.
- **Arquivos `.mmd`:** abrem no [Mermaid Live Editor](https://mermaid.live) ou numa extensão de Mermaid.

A sintaxe dos diagramas foi conferida por um script; os desenhos ainda não foram abertos num visualizador ([seção 9.3](09_validacao.md#93-o-que-não-foi-verificado)).

Formas e setas dos fluxogramas:

| Forma | Significado |
|---|---|
| retângulo | passo ou componente |
| losango | decisão |
| cilindro | arquivo ou banco |
| cápsula | começo, fim, comando ou ação de quem usa |
| seta cheia | comando, chamada ou passo seguinte |
| seta tracejada | leitura ou gravação de arquivo ou do banco |

## Convenções do texto

- Caminhos a partir de `itau_asset/` (ex.: `painel_credito/output/index.html`), a não ser quando o texto diz outra coisa. Os caminhos de `relatorios`, na lista `MODULOS`, partem de `painel_credito/`.
- `<chave>` é a chave do módulo na lista `MODULOS` (ex.: `carteira_diaria`).
- Datas em dd/mm/aaaa.
- Quando um módulo ganhar página, atualize as seções [1.5](01_visao_geral.md#15-módulos-iniciais), [4.2](04_quadrados.md#42-a-lista-atual) e o [capítulo 10](10_pendencias.md), e escreva um capítulo para ele, como o [11](11_peers_setores.md).

---
[1. Visão geral →](01_visao_geral.md)
