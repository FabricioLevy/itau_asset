# 11. Peers e Setores

O módulo Peers e Setores compara, numa data, os fundos de cada peer (grupo de pares) entre si e com os índices de referência do peer. Ele mostra retorno, PL e captação. É o primeiro módulo com página no painel e segue a convenção do [capítulo 7](07_modulo_novo.md).

O módulo foi escrito em 02/12/2026, a partir da consulta enviada nesse dia, numa máquina sem acesso ao DBSX337:

- a consulta ainda não rodou no banco;
- a página foi testada com `--demo` e com um banco falso ([seção 11.9](#119-testes));
- antes de usar os números, faça a primeira rodada da [seção 11.10](#1110-primeira-rodada-na-máquina-do-banco).

O nome do módulo fala em setores, mas a consulta só traz peers. O recorte por setor ainda não foi definido ([capítulo 10](10_pendencias.md)).

## 11.1 Arquivos

| Arquivo | O que é | Linhas |
|---|---|---|
| [`src/peers_setores.sql`](../src/peers_setores.sql) | a consulta: os fundos e os índices de cada peer, com as colunas do `FUNDOS_DADOS_RETORNO` e a captação do `FUNDOS_DADOS_FLUXOS` ([seção 11.3](#113-a-consulta)) | 267 |
| [`src/peers_setores.py`](../src/peers_setores.py) | o módulo: roda a consulta, escolhe a data, monta as abas com o template, grava a página e refaz o painel | 569 |
| [`src/sql_connection.py`](../src/sql_connection.py) | cópia do `taxa_media/sql_connection.py`: a conexão com o DBSX337, que serve a todos os módulos | 144 |
| `output/peers_setores.html` | a página que o quadrado Peers e Setores abre | — |

O `.sql` está em UTF-8 com BOM, para o SSMS ler os acentos dos comentários e dos peers ("Infra - Inflação").

## 11.2 Como rodar

A partir de `itau_asset/`:

```
python painel_credito/src/peers_setores.py                    (máquina do banco; a data mais recente completa)
python painel_credito/src/peers_setores.py --data 30/11/2026  (uma data)
python painel_credito/src/peers_setores.py --demo             (dados sintéticos, em qualquer máquina)
```

| Parâmetro | O que faz |
|---|---|
| `--data dd/mm/aaaa` | a data da página. Sem ele, vale a data mais recente com os fundos completos ([seção 11.5](#115-a-data-da-página)) |
| `--demo` | usa dados sintéticos, sem banco ([seção 11.8](#118-dados-de-demonstração)) |
| `-h`, `--help` | mostra a ajuda |

Antes dos dois `[OK]`, o terminal mostra as datas olhadas, as colunas usadas como retorno e como captação, e um resumo. Com `--demo`, em 02/12/2026:

```
  Datas olhadas (fundos com retorno):
    01/12/2026     17
    30/11/2026     72  <- a página
    27/11/2026     72
  Retornos (em fração, mostrados em %): ret_wtd = Semana, ret_mtd = Mês, ret_ytd = Ano, ret_3m = 3 meses, ret_6m = 6 meses, ret_12m = 12 meses
  Captação (em R$, mostrada em R$ mi): fluxo_wtd = Semana, fluxo_mtd = Mês, fluxo_ytd = Ano, fluxo_3m = 3 meses, fluxo_6m = 6 meses, fluxo_12m = 12 meses
  30/11/2026: 72 fundos em 12 peers, 7 da casa
[OK] ...\itau_asset\painel_credito\output\peers_setores.html
[OK] ...\itau_asset\painel_credito\output\index.html
```

Com `--data`, a lista das datas olhadas não aparece.

| Mensagem | Quando | O que fazer |
|---|---|---|
| `[ERRO] A consulta não trouxe linhas em 30/11/2026. A página anterior foi mantida.` | a consulta voltou vazia: data sem dados, erro de conexão ou erro no SQL. No erro, o `sql_connection` mostra antes `[ERRO] Erro ao executar query: ...` | ler a mensagem do `sql_connection` ou trocar a data. A página e o painel ficam como estavam |
| `[AVISO] Peers escritos de jeitos diferentes, juntados na página: ...` | o mesmo peer veio com grafias que só diferem em maiúsculas, acentos ou espaços (ex.: PREV no cadastro e Prev no bloco dos índices) | nada: a página junta os dois com o nome do cadastro. Para o aviso sumir, acerte a grafia no bloco da consulta ou no cadastro |
| `[AVISO] Nenhuma coluna de retorno: ...` | nenhuma coluna do `FUNDOS_DADOS_RETORNO` passou pela detecção | pôr as colunas em `RETORNOS` ([seção 11.6](#116-colunas-contas-e-destaques)) |
| `[AVISO] RETORNOS: a consulta não trouxe ...` | uma coluna da lista `RETORNOS` não veio na consulta | corrigir o nome na lista |
| `[AVISO] ret_mtd: mediana de 123,4%. Ou os retornos já vêm em % ...` | a mediana dos fundos numa coluna de retorno passa de 100% | `RETORNO_EM_FRACAO = False`, se os retornos vierem em %, ou tirar a coluna com `RETORNOS` |
| `[AVISO] 1 linha repetida (o mesmo fundo de novo no mesmo peer): ...` | o mesmo fundo veio duas vezes no mesmo peer, na data da página; em geral, um join que multiplica linhas | conferir o fundo na consulta. Os cartões e o quadro dos peers contam o fundo uma vez; a tabela mostra as duas linhas |
| `[AVISO] 3 fundos sem PL na data (...)` | fundo sem cota na data na CVM, no RT2 e no `FUNDOS_COTAS_PL`, ou fora do campo `fundos_peers_ce` do cadastro | conferir o cadastro do fundo. O PL fica em branco e fora das somas |
| `argument --data: invalid data value: '31/02/2026'` | data inválida ou fora do formato dd/mm/aaaa | corrigir a data. O banco não é consultado |

Código de saída:

- 0: página gravada;
- 1: consulta vazia;
- 2: parâmetro errado.

## 11.3 A consulta

A consulta é a enviada em 02/12/2026, gravada em `peers_setores.sql`. A estrutura é esta:

```
select a.*, b.acum_wtd as fluxo_wtd, ..., b.acum_12m as fluxo_12m from (
    bloco 1: os fundos, com o peer do cadastro
    union all
    blocos 2 a 12: os índices de referência de cada peer
) as a
left join FUNDOS_DADOS_FLUXOS (nolock) as b      (codigo_IAM_1, codigo_IAM_2 e date iguais)
where a.date ...                                 (posto pelo peers_setores.py)
```

Todo bloco lê o `FUNDOS_DADOS_RETORNO` com `codigo_IAM_2 = 'PM'` e `tipo_iam = 'peers_mercado'`. Todos trazem as mesmas colunas: `VL_PATRIM_LIQ`, `FUNDO_NOME`, `prazo`, `PEER`, `PEER_MACRO`, `VL_QUOTA`, `gestor` e `a.*`. O `a.*` são todas as colunas do `FUNDOS_DADOS_RETORNO`, entre elas os retornos.

```mermaid
flowchart TD
    ret[("FUNDOS_DADOS_RETORNO<br/>codigo_IAM_2 = 'PM' · tipo_iam = 'peers_mercado'<br/>a.* traz os retornos")]
    cad[("FUNDOS_CADASTRO_FUNDOS<br/>PEER_CE · PEER_CE_MACRO · fundos_peers_ce")]
    cotas[("Cota e PL na data<br/>CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV<br/>RT2_AI6_IMM9820_EIF_001 · FUNDOS_COTAS_PL")]
    niv[("Número-índice<br/>FUNDOS_DADOS_INDICES<br/>tbhh3025 (IDA-DI)")]
    anb[("ANBIMA_FUNDOS_INDUSTRIA_CADASTRO<br/>nome · prazo de resgate · gestor")]
    ret --> b1["Bloco 1 · os fundos<br/>peer do cadastro; sem cadastro, Dual · Abertos<br/>o CDI e o IDA-DI caem no Dual"]
    ret --> b2["Blocos 2 a 12 · os índices de referência<br/>peer e macro escritos em cada bloco"]
    cad -.-> b1
    cotas -.-> b1
    niv -.-> b1
    niv -.-> b2
    anb -.-> b1
    b1 --> uni["union all dos 12 blocos<br/>VL_PATRIM_LIQ · FUNDO_NOME · prazo · PEER<br/>PEER_MACRO · VL_QUOTA · gestor · a.*"]
    b2 --> uni
    uni --> sel["select a.* e a captação<br/>fluxo_wtd ... fluxo_12m"]
    flu[("FUNDOS_DADOS_FLUXOS<br/>acum_wtd ... acum_12m")] -.->|"left join por<br/>codigo_IAM_1, codigo_IAM_2 e date"| sel
    sel --> filtro["where a.date = ... ou #gt;= ...<br/>posto pelo peers_setores.py"]
    filtro --> py(["peers_setores.py"])
```

### Bloco 1: os fundos

- **Peer.** O `PEER` e o `PEER_MACRO` vêm do `FUNDOS_CADASTRO_FUNDOS`, campos `PEER_CE` e `PEER_CE_MACRO`. Sem cadastro, o fundo cai em Dual e Abertos.
- **Cota e PL na data.** Só os fundos com o campo `fundos_peers_ce` no `FUNDOS_CADASTRO_FUNDOS` têm cota e PL. Há três fontes:
  - o informe diário da CVM (`CVM_FUNDOS_INDUSTRIA_COTA_PL_MOV`), menos três subclasses que a consulta exclui pelo `ID_SUBCLASSE`;
  - os listados, no `RT2_AI6_IMM9820_EIF_001`. A cota é o último preço. O PL é o último PL da CVM dividido pela cota da CVM e multiplicado pelo preço; sem PL na CVM, é o `marketcapitalisation` vezes o preço;
  - os fundos internos, no `FUNDOS_COTAS_PL`.
- **Índices.** A cota do CDI é o `CDIAcumulado` do `FUNDOS_DADOS_INDICES`. A do IDA-DI é o número-índice do `tbhh3025_anbima_indices_mais_ida_resultados_componentes`.
- **Nome, prazo de resgate e gestor** vêm do `ANBIMA_FUNDOS_INDUSTRIA_CADASTRO`. Nos listados, o nome é o ticker, achado pelo `IssrCNPJ` do RT2 (o primeiro ticker de cada CNPJ, em ordem alfabética). O prazo "Data de encerramento da Classe" (com ou sem "+1") fica vazio.
- **Fora do bloco:** IFIX, IMA-B, IMA-B 5 e IDA-IPCA Infraestrutura. O CDI e o IDA-DI ficam no bloco e, sem cadastro, caem no peer Dual, de que são a referência.

### Blocos 2 a 12: os índices de referência

Cada bloco traz só as linhas dos índices (`codigo_IAM_1 in (...)`), com o peer e a macro escritos no próprio bloco:

| Bloco | Peer | Macro | Índices |
|---|---|---|---|
| 1 | do cadastro; sem cadastro, Dual | do cadastro; sem cadastro, Abertos | CDI e IDA-DI, no peer Dual |
| 2 | Precision | Abertos | CDI, IDA-DI |
| 3 | Infra - Inflação | Abertos | IMA-B, IDA-IPCA Infraestrutura |
| 4 | Infra - Macro | Abertos | CDI |
| 5 | Infra - CDI | Abertos | CDI |
| 6 | Infra - CDI | Listados | CDI |
| 7 | Infra - Inflação | Listados | IMA-B, IDA-IPCA Infraestrutura |
| 8 | RURA | Listados | CDI |
| 9 | ICRI | Listados | IMA-B, IMA-B 5 |
| 10 | ITRI | Listados | IFIX |
| 11 | Prev | Abertos | CDI |
| 12 | ICDI | Listados | CDI |

Um peer é o par macro e peer. Infra - CDI e Infra - Inflação existem nos Abertos e nos Listados, e a página trata cada par como um peer ("Abertos · Infra - CDI").

Os nomes dos blocos 2 a 12 precisam ser os do `PEER_CE` dos fundos. Se só a grafia mudar (maiúsculas, acentos ou espaços), a página junta os dois e avisa no terminal. Com um nome diferente, os índices ficam num peer à parte, sem fundos.

### As três mudanças na consulta enviada

1. **`(nolock)` nas tabelas que estavam sem:** o `ANBIMA_FUNDOS_INDUSTRIA_CADASTRO` (em todos os blocos), o `RT2_AI6_IMM9820_EIF_001` (no `ROW_NUMBER` do bloco 1) e o `FUNDOS_DADOS_FLUXOS`.
2. **A captação sai como `fluxo_wtd` ... `fluxo_12m`.** Na consulta enviada, as colunas eram `acum_wtd` ... `acum_12m`. O nome novo separa a captação das colunas do `FUNDOS_DADOS_RETORNO`, que vêm pelo `a.*`.
3. **Saiu o bloco comentado do fim.** Era uma variante do bloco 1, com CNPJs fixos e `a.date = '2026-06-30'`.

### O filtro da data

O `peers_setores.py` acrescenta uma linha no fim da consulta:

- com `--data`: `where a.date = '20261130'`;
- sem `--data`: `where a.date >= '<a mais antiga das 10 datas mais recentes>'` ([seção 11.5](#115-a-data-da-página)).

Ele tira do fim os espaços e um `;`, se houver. O `a` do filtro é a união dos 12 blocos. O SQL Server costuma levar esse filtro para dentro de cada bloco, mas o tempo da consulta no banco não foi medido.

### Observações sobre a consulta

Ficaram como na consulta enviada:

- **Blocos 3 e 7 (Infra - Inflação).** A subconsulta de cotas desses blocos só tem o CDI. O IMA-B e o IDA-IPCA Infraestrutura saem sem número-índice, e a coluna Cota fica em branco nesses dois peers. Para mostrar o número-índice, acrescente o nível desses índices à subconsulta de cotas, como o bloco 9 faz com o IMA-B e o IMA-B 5.
- **Gestor dos fundos internos.** O `union all` que daria o gestor "ITAU UNIBANCO ASSET MANAGEMENT LTDA." aos fundos do `FUNDOS_COTAS_PL` está comentado no bloco 1. Um fundo interno sem cadastro ANBIMA sai sem gestor e com o código no lugar do nome. Por isso, ele pode não ganhar o destaque da casa ([seção 11.6](#116-colunas-contas-e-destaques)).
- **Prazo de resgate.** Só o bloco 1 trata o "Data de encerramento da Classe". Os outros blocos só trazem índices, que não têm cadastro ANBIMA, e o prazo sai vazio.

### Como mudar a consulta

- **Onde editar.** Edite o `peers_setores.sql` no SSMS. Sem o filtro da data, a consulta traz o histórico inteiro. Para testar no SSMS, ponha `where a.date = '20261130'` no fim e tire antes de salvar, porque o script põe o dele.
- **O fim da consulta.** Ela termina no `left join` do `FUNDOS_DADOS_FLUXOS`: nada de `where` ou `order by` depois dele.
- **Parâmetros.** Não use `?` nem dois-pontos colados a uma palavra (como `:data`), nem nos comentários. O `pd.read_sql` pode tratar os dois como parâmetros.
- **Codificação.** Salve em UTF-8. O SSMS mantém a codificação do arquivo; em ANSI, os acentos de "Inflação" quebram a leitura no Python.
- **Peer novo.** Copie um bloco de índices (ex.: o 5) e troque o peer, a macro e os índices.
- **Índice novo.** Ponha o código no bloco e em `INDICES`, no começo do `peers_setores.py`. Sem isso, a linha do índice sai como um fundo.

## 11.4 Do banco à página

```mermaid
flowchart TD
    cmd(["python painel_credito/src/peers_setores.py<br/>[--data dd/mm/aaaa] [--demo]"]) --> demo{"--demo?"}
    demo -->|"sim"| sint["dados_demo()<br/>3 dias úteis, 12 peers e 72 fundos inventados"]
    demo -->|"não"| temData{"--data?"}
    temData -->|"sim"| umaData["filtro: = a data pedida"]
    temData -->|"não"| pre["Pré-consulta: as 10 datas mais recentes<br/>do FUNDOS_DADOS_RETORNO"]
    pre --> dezDatas["filtro: #gt;= a mais antiga das 10"]
    umaData --> sql["montar_sql(filtro)<br/>peers_setores.sql + where a.date ..."]
    dezDatas --> sql
    db[("DBSX337")] -.->|"WITH (NOLOCK)"| pre
    db -.-> sql
    sql --> linhas{"Trouxe linhas?"}
    sint --> linhas
    linhas -->|"não"| erro(["[ERRO] código 1<br/>a página anterior fica"])
    linhas -->|"sim"| cols["colunas_retorno() e colunas_fluxo()<br/>quais colunas são retorno e captação"]
    cols --> prep["preparar() e unificar_peers()<br/>índice, casa ou mercado · % · R$ mi"]
    prep --> escolha["escolher_data()<br/>a mais recente com 90% dos fundos<br/>da data mais cheia"]
    escolha --> agr["agrupar()<br/>peers por macro e nome<br/>índices primeiro, fundos por PL"]
    agr --> rel["relatar()<br/>terminal: datas, colunas e avisos"]
    rel --> abas["Abas RETORNO · CAPTAÇÃO · SOBRE<br/>template.pagina()"]
    abas --> grava["template.gravar()"]
    grava -.-> arq[("painel_credito/output/<br/>peers_setores.html")]
    grava --> gp["painel.gerar_painel()"]
    gp -.-> idx[("painel_credito/output/<br/>index.html")]
```

| Função | O que faz |
|---|---|
| `carregar(data_ref, demo)` | as linhas e as colunas da consulta. Com `--data`, só essa data. Sem `--data`, faz uma pré-consulta das 10 datas mais recentes e traz todas elas. Com `--demo`, chama o `dados_demo()` |
| `montar_sql(filtro)` | o `peers_setores.sql` com o filtro da data no fim |
| `dados_demo(data_ref)` | as linhas inventadas ([seção 11.8](#118-dados-de-demonstração)) |
| `colunas_retorno(colunas, linhas)` | as colunas de retorno e os títulos delas ([seção 11.6](#116-colunas-contas-e-destaques)) |
| `colunas_fluxo(colunas)` | as colunas `fluxo_*` e os títulos delas |
| `preparar(...)` | uma linha da página por linha da consulta: nome, código, peer, tipo (Índice, Casa ou Mercado), PL em R$ milhões, retornos em % e captação em R$ milhões |
| `unificar_peers(linhas)` | junta os peers que só diferem na grafia e devolve as trocas, para o aviso |
| `escolher_data(linhas)` | a data da página e a contagem de fundos com retorno por data ([seção 11.5](#115-a-data-da-página)) |
| `agrupar(linhas)` | os peers em ordem (Abertos antes de Listados, depois o nome do peer) e as linhas de cada um: os índices primeiro, depois os fundos, do maior PL para o menor |
| `relatar(...)` | o terminal: as datas olhadas, as colunas usadas, o resumo e os avisos |
| `linhas_peer(...)` | uma linha por peer, para o quadro dos peers |
| `seletores(linhas, chaves)` | os seletores Peer, Macro e Tipo da barra de filtros, só com os valores que a tabela tem |
| `aba_retorno(...)`, `aba_captacao(...)`, `aba_sobre(...)` | as três abas ([seção 11.7](#117-a-página)) |
| `main(argv)` | lê os parâmetros, junta os passos, grava a página, refaz o painel e devolve o código de saída |

## 11.5 A data da página

Sem `--data`, o script escolhe a data assim:

1. **Pré-consulta.** Uma consulta pequena acha as 10 datas mais recentes do `FUNDOS_DADOS_RETORNO` (`codigo_IAM_2 = 'PM'` e `tipo_iam = 'peers_mercado'`).
2. **Consulta principal.** A consulta traz todas as linhas a partir da mais antiga dessas datas.
3. **Contagem.** Para cada data, o script conta os fundos com algum retorno, sem os índices.
4. **Escolha.** A página fica com a data mais recente que tenha pelo menos 90% dos fundos da data mais cheia.

O motivo é que a última data pode vir só com os índices e parte dos fundos, quando o informe diário da CVM chega depois. Isso é uma suposição, que falta conferir na primeira rodada no banco ([seção 11.10](#1110-primeira-rodada-na-máquina-do-banco)). No exemplo da [seção 11.2](#112-como-rodar), 01/12 tem 17 fundos e 30/11 tem 72, então a página fica com 30/11.

As datas olhadas aparecem no terminal e na aba SOBRE. Os números `DATAS_OLHADAS` (10) e `MINIMO_COMPLETA` (0,9) ficam no começo do script.

Com `--data`, não há pré-consulta nem escolha: a página fica com a data pedida, mesmo incompleta.

## 11.6 Colunas, contas e destaques

As constantes do começo do `peers_setores.py`:

| Constante | Padrão | O que faz | Quando mudar |
|---|---|---|---|
| `RETORNOS` | `[]` | as colunas de retorno, na ordem, como `[("coluna", "título")]`. Vazia, vale a detecção automática | quando a detecção pegar uma coluna que não é retorno, ou para mudar a ordem e os títulos |
| `RETORNO_EM_FRACAO` | `True` | lê os retornos como fração (0,0123 = 1,23%) e multiplica por 100 | `False`, se os retornos vierem em % |
| `CAPTACAO_UNIDADE` | `1` | quantos reais vale 1 na captação | `1e3`, se o `FUNDOS_DADOS_FLUXOS` estiver em R$ mil; `1e6`, em R$ milhões |
| `CASA` | `("ITAU",)` | os textos que marcam um fundo da casa, procurados no gestor e no nome, sem acento e sem diferença de maiúsculas | se faltar a barra laranja num fundo da casa, ou sobrar num de fora |
| `INDICES` | os 6 índices da consulta | o `codigo_IAM_1` de cada índice e o nome dele na página. A linha com esse código vira índice | quando a consulta ganhar um índice |
| `DATAS_OLHADAS`, `MINIMO_COMPLETA` | 10 e 0,9 | a escolha da data ([seção 11.5](#115-a-data-da-página)) | se a data escolhida não for a esperada |

### Quais colunas são retorno

Com `RETORNOS` vazia, uma coluna da consulta é de retorno quando:

- não é uma das colunas fixas da consulta (`VL_PATRIM_LIQ`, `FUNDO_NOME`, `prazo`, `PEER`, `PEER_MACRO`, `VL_QUOTA`, `gestor`) nem uma chave (`codigo_IAM_1`, `codigo_IAM_2`, `tipo_iam`, `date`);
- não começa com `fluxo_` (é captação);
- não se chama `id`, nem começa com `id_` ou termina em `_id`;
- é numérica: tem algum número, e os outros valores são números ou vazios. Datas e textos ficam de fora.

A comparação dos nomes não liga para maiúsculas. O título da coluna sai do fim do nome, depois do último `_`:

| Fim do nome | Título | Exemplo |
|---|---|---|
| `d1`, `1d`, `dia` | Dia | `ret_d1` |
| `wtd`, `semana` | Semana | `ret_wtd` |
| `mtd`, `mes` | Mês | `ret_mtd` |
| `ytd`, `ano` | Ano | `ret_ytd` |
| um número e `m` | 1 mês, 3 meses... | `ret_12m` sai como 12 meses |
| outro | o nome da coluna | `ret_inicio` |

Quando duas colunas dão o mesmo título (ex.: `ret_mtd` e `excesso_mtd`), as duas ficam com o nome da coluna. O terminal mostra as colunas usadas e os títulos. A captação segue a mesma regra de títulos, com as colunas `fluxo_*`.

### As contas

| Na página | A conta |
|---|---|
| PL (R$ mi) | `VL_PATRIM_LIQ` dividido por 1 milhão |
| Retornos | a coluna vezes 100, com `RETORNO_EM_FRACAO`; sem, como veio |
| Captação | a coluna vezes `CAPTACAO_UNIDADE`, dividida por 1 milhão |
| Cota | `VL_QUOTA`, com 6 casas: a cota, o preço nos listados ou o número-índice nos índices |
| Fundos, no quadro dos peers | os fundos do peer na data, sem os índices; cada código conta uma vez |
| PL, no quadro dos peers | a soma do PL dos fundos |
| Retornos, no quadro dos peers | a mediana dos fundos, sem os índices |
| Captação, no quadro dos peers e nos cartões | a soma dos fundos |

A mediana não se mexe com um fundo de retorno fora do padrão (ex.: um fundo novo ou com evento), e a média se mexeria. A soma da captação e do PL dá o tamanho do peer.

### Destaques

| Tipo | Quando | Na tabela |
|---|---|---|
| Índice | o `codigo_IAM_1` está em `INDICES` | itálico e cinza; o nome vem de `INDICES` |
| Casa | o gestor ou o nome tem um texto de `CASA` | negrito, com a barra laranja à esquerda |
| Mercado | os outros fundos | normal |

O tipo vai na linha como `data-tipo` e `data-destaque` ([seção 6.8](06_template.md#68-javascript)). O seletor Tipo e o cartão Fundos da casa filtram por ele.

## 11.7 A página

O cabeçalho mostra "PEERS E SETORES" e a linha "Painel de Crédito | Data: 30/11/2026 | 72 fundos em 12 peers". Com `--demo`, a linha termina em "DADOS DE DEMONSTRAÇÃO". O botão ‹ PAINEL volta ao painel.

**Aba RETORNO.**

- **Cartões.**
  - Peers: o total, com a divisão (ex.: "6 Abertos · 6 Listados").
  - Fundos: cada fundo conta uma vez.
  - PL dos fundos: o total e a parte da casa.
  - Fundos da casa: em laranja. O clique mostra só eles na tabela; outro clique tira o filtro.
- **Peers.** Uma linha por peer, com os fundos, o PL, os índices de referência e a mediana de cada retorno. O clique numa linha filtra a tabela de baixo pelo peer, e a linha fica laranja-clara. Outro clique tira o filtro.
- **Fundos e índices.** Cada fundo no seu peer, com os índices do peer em cima, em itálico. Acima da tabela ficam a busca e os seletores Peer, Macro e Tipo. A busca procura sem acentos no texto da linha (fundo, CNPJ, gestor...). A tabela tem rolagem própria e a primeira coluna fixa.

| Coluna | O que mostra |
|---|---|
| Fundo | o nome no cadastro ANBIMA (o ticker, nos listados); sem nome, o código; nos índices, o nome do índice |
| CNPJ / código | o `codigo_IAM_1`: CNPJ, ticker, código interno ou código do índice |
| Peer, Macro | o peer e a macro (Abertos ou Listados) |
| Gestor | o gestor no cadastro ANBIMA |
| Resgate (D+) | o prazo de resgate, em dias |
| PL (R$ mi) | o PL na data |
| retornos | uma coluna por janela, em % |
| Cota | a cota, o preço ou o número-índice |

**Aba CAPTAÇÃO.**

- **Cartões:** um por janela (ex.: "Captação · Mês"), com a soma dos fundos e a parte da casa.
- **Peers:** só os peers que têm fundos, com a soma da captação de cada janela. O clique filtra a tabela de baixo, como na aba RETORNO.
- **Fundos:** a captação de cada fundo, em R$ milhões, sem os índices.

**Aba SOBRE.**

- **Como ler:** de onde vêm a consulta, a data, o PL e a cota, os retornos, a captação e os destaques. Com `--demo`, também o aviso dos dados inventados.
- **Datas olhadas:** só sem `--data`. Mostra as datas, quantos fundos têm retorno em cada uma e qual é a da página.
- **Colunas:** cada coluna da página, a coluna da consulta de onde ela vem e a conta feita.

O endereço aceita `#aba=captacao` e `#aba=sobre` ([seção 2.3](02_como_usar.md#23-abrir-o-painel)). O rodapé diz a fonte e a hora: "Consulta painel_credito/src/peers_setores.sql no DBSX337" ou "Dados de demonstração (--demo)".

## 11.8 Dados de demonstração

O `--demo` monta linhas no formato da consulta, sem banco:

- **Datas.** Três dias úteis antes de hoje. A mais recente tem só os índices e um quarto dos fundos, para a escolha da data ter o que fazer.
- **Peers e índices.** Os 12 peers e os índices de cada um seguem a consulta ([seção 11.3](#113-a-consulta)).
- **Fundos.** De 4 a 8 fundos por peer, 72 no total. O primeiro fundo de alguns peers é da casa ("ITAÚ DEMO ...", 7 no total); os outros são "FUNDO DEMO ...", com as gestoras "GESTORA DEMO A" a "H".
- **Códigos.** CNPJs inventados nos abertos e tickers inventados (`DM..11`) nos listados.
- **Colunas.** Os retornos vêm em `ret_wtd` ... `ret_12m`, em fração, e a captação em `fluxo_wtd` ... `fluxo_12m`. As colunas `id` e `data_carga` estão lá para a detecção dos retornos deixar de fora.

O sorteio usa sempre a mesma semente, então os números se repetem a cada rodada; só as datas mudam com o dia. Os nomes das colunas de retorno são inventados: as do `FUNDOS_DADOS_RETORNO` não eram conhecidas. A página mostra "DADOS DE DEMONSTRAÇÃO" no cabeçalho, a fonte no rodapé e um aviso na aba SOBRE.

A página do repositório, `painel_credito/output/peers_setores.html`, é a de demonstração até a primeira rodada na máquina do banco, que a substitui.

## 11.9 Testes

Em 02/12/2026, na máquina sem acesso ao banco:

| Teste | Resultado |
|---|---|
| `--demo` | grava a página e refaz o painel. Olha 01/12 (17 fundos), 30/11 (72) e 27/11 (72) e escolhe 30/11. Detecta os seis `ret_*` e deixa de fora `id` e `data_carga`. Resume em "72 fundos em 12 peers, 7 da casa" |
| `--demo --data 01/12/2026` | a página com os 17 fundos da data, sem a lista das datas olhadas |
| `--demo --data 15/11/2026` | `[ERRO]` e código 1: a data não tem linhas |
| `--data 31/02/2026` | a mensagem do argparse e código 2 |
| banco falso, sem `--data` | duas consultas. A pré-consulta tem `WITH (NOLOCK)` e `TOP 10`; a principal é o `.sql` com `where a.date >= '20261127'` no fim. A página não diz "DEMONSTRAÇÃO", e o rodapé cita a consulta |
| banco falso, com `--data 30/11/2026` | uma consulta só, com `where a.date = '20261130'` |
| retornos já em % | o aviso da mediana em 5 das 6 colunas. A da semana fica abaixo de 100% e não avisa |
| fundo repetido no mesmo peer | o aviso de linha repetida |
| peer com outra grafia (PREV e "INFRA - INFLACAO" no cadastro) | o aviso dos peers juntados, e a página com 12 peers, não 14 |
| retornos com o nome `acum_*`, datas como `date` e PL como `Decimal` | a detecção e a página funcionam |
| erro na consulta | o `[ERRO]` do `sql_connection`, o `[ERRO]` do módulo, código 1, e a página anterior intocada |
| `CAPTACAO_UNIDADE = 1e3` | o terminal diz "em R$ mil", e a aba SOBRE, "vezes 1000 (para reais)" |
| o `.sql` | gerado por script a partir da consulta enviada, com as três mudanças da [seção 11.3](#113-a-consulta). Conferido por script: toda tabela tem `nolock`, não há `?` nem `:palavra`, e o arquivo tem o BOM |
| pyflakes e pycodestyle (linhas de até 120) | sem avisos |

O banco falso é um `sql_connection.py` de teste, numa cópia do `itau_asset`. Ele devolve os dados do `--demo` como o `pd.read_sql` devolveria e guarda o SQL recebido.

No Edge, pelo Playwright, com a página de demonstração do código final:

- o quadrado do painel abre a página, e o ‹ PAINEL volta;
- o clique num peer filtra a tabela (6 de 89 linhas), marca a linha e o seletor; outro clique tira o filtro;
- o cartão Fundos da casa filtra 7 linhas e ganha o contorno; o Enter no cartão tira o filtro;
- o Tipo Índice mostra as 17 linhas dos índices, em itálico;
- a busca "itau unibanco", sem acento, acha os 7 fundos da casa;
- o clique em "12 meses" ordena;
- na aba CAPTAÇÃO, o filtro de um peer mostra 8 de 72 linhas, sem índices;
- o endereço `#aba=captacao` abre a aba;
- com 420 px de largura, a página não rola para o lado, e a tabela larga rola dentro da caixa, com a primeira coluna fixa;
- o console não mostra erros.

Não foi verificado:

- a consulta no DBSX337, o tempo dela e os números com a fonte;
- as colunas do `FUNDOS_DADOS_RETORNO`, a unidade dos retornos e a da captação;
- a regra da casa com os nomes de verdade;
- o Firefox e a impressão.

## 11.10 Primeira rodada na máquina do banco

1. A partir de `itau_asset/`, rode `python painel_credito/src/peers_setores.py` e anote quanto tempo a consulta leva.
2. **Datas olhadas.** A data marcada com `<- a página` deve ser a esperada. Se a última data já vier completa e não for escolhida, ou o contrário, ajuste `MINIMO_COMPLETA` ([seção 11.5](#115-a-data-da-página)).
3. **Retornos.** A linha "Retornos (...)" deve listar só colunas de retorno, com títulos que façam sentido. Se não, preencha `RETORNOS`.
4. **Unidade dos retornos.** Compare um número com a fonte (ex.: o CDI no mês). Se vier o aviso da mediana acima de 100%, ponha `RETORNO_EM_FRACAO = False`.
5. **Captação.** Compare a captação de um fundo com a fonte e ajuste `CAPTACAO_UNIDADE`.
6. **Fundos da casa.** Confira quais fundos ganharam a barra laranja. Fundos internos sem cadastro ANBIMA saem sem gestor ([seção 11.3](#observações-sobre-a-consulta)). Para eles, ponha em `CASA` um texto do nome ou do código, ou descomente o `union all` do gestor no bloco 1.
7. **Avisos.** Leia os avisos de linhas repetidas, fundos sem PL e peers juntados, e acerte a consulta ou o cadastro.
8. **Página.** Abra a página e confira um peer inteiro com a consulta no SSMS (fundos, PL e retornos).

## 11.11 Decisões

- **A consulta num `.sql` à parte.** Ela é editada e testada no SSMS sem mexer no Python. O script só acrescenta o filtro da data.
- **O filtro da data no fim**, e não dentro dos 12 blocos. É um lugar só para mudar, e a consulta continua igual à enviada.
- **A data mais recente completa**, e não a de hoje nem a última da tabela, que pode vir incompleta ([seção 11.5](#115-a-data-da-página)).
- **As colunas de retorno detectadas.** O módulo foi escrito sem acesso ao banco, e as colunas que o `a.*` traz não eram conhecidas. O terminal mostra o que foi usado, e a lista `RETORNOS` fixa as colunas.
- **A captação renomeada para `fluxo_*`**, para não se confundir com as colunas do `a.*`.
- **O peer é o par macro e peer.** Infra - CDI e Infra - Inflação existem nos Abertos e nos Listados.
- **Os peers juntados pela grafia.** Os blocos 2 a 12 escrevem o peer à mão (o comentário do bloco 11 diz "PREV", e o texto, "Prev"). Uma diferença de maiúsculas, acentos ou espaços separaria os índices dos fundos, e a página já resolve com um aviso.
- **A mediana no quadro dos peers** e a soma da captação e do PL ([seção 11.6](#116-colunas-contas-e-destaques)).
- **Os índices na mesma tabela dos fundos**, em itálico e no começo do peer, para comparar na mesma coluna.
- **A casa pelo gestor ou pelo nome.** A consulta não marca os fundos da casa. O módulo procura "ITAU" no gestor e no nome, o que pega a Itaú Asset e os fundos com Itaú no nome; a lista `CASA` muda isso.
- **A linha do peer filtra a tabela.** É o mesmo mecanismo dos cartões (`data-filtra`). O template só ganhou o CSS das linhas: o cursor, o fundo laranja-claro e os destaques ([seção 6.7](06_template.md#67-classes-css)).
- **Erro sem página nova.** Com a consulta vazia, o script não grava. O quadrado continua com a página anterior e a data dela.

---
[← 10. Pendências](10_pendencias.md) · [Índice](00_indice.md)
