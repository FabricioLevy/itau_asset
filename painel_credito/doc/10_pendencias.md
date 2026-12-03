# 10. Pendências

Situação em 02/12/2026.

## 10.1 Conteúdo dos módulos

Os dois módulos abaixo têm quadrado, mas o conteúdo ainda não foi definido. Os exemplos entre parênteses são só pontos de partida para a conversa.

| Módulo | O que falta decidir |
|---|---|
| Monitoramento | quais alertas (ex.: limites, ratings, eventos dos emissores), de quais fundos e com que frequência |
| Carteira Diária | quais fundos, quais colunas (ex.: emissor, setor, indexador, taxa, prazo) e de quais tabelas do DBSX337 |

Para cada um, o caminho é o do [capítulo 7](07_modulo_novo.md). Quando um módulo ganhar página, atualize as seções [1.5](01_visao_geral.md#15-módulos-iniciais) e [4.2](04_quadrados.md#42-a-lista-atual) e este capítulo, e escreva um capítulo para ele, como o [11](11_peers_setores.md).

## 10.2 Peers e Setores

- **Primeira rodada no banco.** Rodar sem `--demo` e seguir o roteiro da [seção 11.10](11_peers_setores.md#1110-primeira-rodada-na-máquina-do-banco): a data escolhida, as colunas de retorno e a unidade delas, a unidade da captação, os fundos da casa e o tempo da consulta.
- **Setores.** A consulta só traz peers. Falta decidir de onde vem o recorte por setor (ex.: o setor dos emissores na carteira dos fundos) e se ele fica neste módulo.
- **Número-índice nos peers Infra - Inflação.** Os blocos 3 e 7 da consulta não trazem o nível do IMA-B e do IDA-IPCA Infraestrutura, e a coluna Cota fica em branco nesses índices ([seção 11.3](11_peers_setores.md#observações-sobre-a-consulta)).

## 10.3 Attribution para crédito

O quadrado Attribution abre os relatórios do `attribution/perf.py`, que divide a performance por ativo, por empresa (Equity) e por setor GICS, recortes de renda variável. Falta decidir se os fundos de crédito usam esses relatórios ou se precisam de uma atribuição própria (ex.: carrego, spread e juros, por indexador ou por emissor). No segundo caso, ela vira um módulo do painel com página própria, e o `relatorios` do Attribution sai da lista `MODULOS`.

## 10.4 Primeira rodada na máquina do banco

- Rodar o taxa média com `--diario`, o attribution e depois `python painel_credito/src`.
- Conferir que os quadrados Taxa Média e Attribution abrem os relatórios, pelos links relativos.
- Pôr o logo em `painel_credito/input/logo.png` (pode ser uma cópia do `exposicao_html/input/logo.png`, que o taxa média usa), rodar o painel e conferir o cabeçalho.
- Rodar o Peers e Setores sem `--demo` ([seção 11.10](11_peers_setores.md#1110-primeira-rodada-na-máquina-do-banco)). O `sql_connection.py` já está em `painel_credito/src/`.

## 10.5 Testes que faltam

O que não foi testado está na [seção 9.3](09_validacao.md#93-o-que-não-foi-verificado) e na [seção 11.9](11_peers_setores.md#119-testes): outros navegadores além do Edge, a impressão e as consultas ao banco, do esqueleto e do Peers e Setores.

## 10.6 Gráficos

O template não tem gráficos. Quando um módulo precisar, copie a função do `taxa_media/html_report.py` ([seção 7.5](07_modulo_novo.md#75-boas-práticas)).

## 10.7 Ideias não implementadas

| Ideia | O que faria |
|---|---|
| Aviso de arquivo velho | o quadrado em laranja quando o arquivo passar de um prazo (ex.: o diário de mais de um dia útil, o mensal do mês retrasado) |
| Grupos de quadrados | seções na aba MÓDULOS (ex.: Carteira, Risco, Performance), quando a lista crescer |
| Um comando para tudo | um parâmetro do `python painel_credito/src` que roda os módulos e depois refaz o painel |
| Agendamento | os módulos e o painel todo dia, no Agendador de Tarefas da máquina do banco |
| Gráfico dos peers | no Peers e Setores, cada fundo num gráfico de dispersão (ex.: retorno no ano × PL), a partir do `_dispersao` do taxa média |
| Git | commitar a pasta `painel_credito/`, que ainda não está no git |

---
[← 9. Validação](09_validacao.md) · [Índice](00_indice.md) · [11. Peers e Setores →](11_peers_setores.md)
