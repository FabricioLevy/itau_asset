# 4. Os quadrados (lista MODULOS)

Os quadrados ficam na lista `MODULOS`, no começo do [`painel.py`](../src/painel.py): um dicionário por módulo, na ordem em que aparecem no painel. Depois de editar a lista, rode `python painel_credito/src`.

## 4.1 Campos

| Campo | Obrigatório | O que é | Exemplo |
|---|---|---|---|
| `chave` | sim | identificador do módulo. Dá o nome da página `output/<chave>.html` e da ficha. Só minúsculas sem acento, números e `_`; `index` é reservado | `"carteira_diaria"` |
| `titulo` | sim | nome no quadrado, que aparece em maiúsculas | `"Carteira Diária"` |
| `descricao` | não | uma linha sobre o que o módulo mostra | `"Posição dos fundos de crédito na data"` |
| `icone` | não | desenho do quadrado ([seção 4.3](#43-ícones)). Sem ele, ou com um nome que não existe, sai a grade | `"carteira"` |
| `relatorios` | não | relatório que outra ferramenta já grava, para o módulo sem página no painel. É um caminho a partir de `painel_credito/`, com `*` para vários arquivos, ou uma lista de caminhos. Vale o primeiro caminho que achar arquivo | `"../output/performance_attribution_*.html"` |
| `como_gerar` | não | comando que gera o conteúdo, mostrado na ficha do quadrado e na aba SOBRE | `"python attribution/perf.py <fundo>"` |

## 4.2 A lista atual

Em 02/12/2026:

```python
MODULOS = [
    {"chave": "monitoramento", "titulo": "Monitoramento", "icone": "pulso",
     "descricao": "Acompanhamento e alertas da carteira de crédito"},
    {"chave": "attribution", "titulo": "Attribution", "icone": "cascata",
     "descricao": "Atribuição de performance mensal por ativo, empresa e setor",
     "relatorios": "../output/performance_attribution_*.html",
     "como_gerar": "python attribution/perf.py <fundo>"},
    {"chave": "carteira_diaria", "titulo": "Carteira Diária", "icone": "carteira",
     "descricao": "Posição dos fundos de crédito na data"},
    {"chave": "peers_setores", "titulo": "Peers e Setores", "icone": "dispersao",
     "descricao": "Retorno, PL e captação dos fundos de cada peer",
     "como_gerar": "python painel_credito/src/peers_setores.py"},
    {"chave": "taxa_media", "titulo": "Taxa Média", "icone": "taxa",
     "descricao": "Taxa média de aquisição da renda fixa e das cotas de FIDC",
     "relatorios": ["../taxa_media/output/index.html", "../taxa_media/output/taxa_media_*.html"],
     "como_gerar": "python taxa_media --diario"},
]
```

As descrições de Monitoramento e Carteira Diária são provisórias: o conteúdo desses módulos ainda não foi definido. O Peers e Setores tem página ([capítulo 11](11_peers_setores.md)), e o `como_gerar` dele aparece na aba SOBRE.

## 4.3 Ícones

Os ícones ficam em `ICONES`, no [`template.py`](../src/template.py): traço de 24 × 24 na cor do texto, desenhado à mão em SVG.

| Nome | Desenho | Uso sugerido |
|---|---|---|
| `pulso` | linha de batimento | monitoramento, alertas |
| `cascata` | barras em cascata | attribution |
| `carteira` | maleta | carteira, posição |
| `dispersao` | pontos num gráfico de dispersão | peers, comparações |
| `taxa` | sinal de porcentagem | taxas |
| `linha` | gráfico de linha | séries, histórico |
| `pizza` | gráfico de pizza com uma fatia destacada | composição, setores |
| `alerta` | triângulo com exclamação | limites, desenquadramentos |
| `calendario` | calendário | vencimentos, eventos |
| `predio` | prédio | emissores |
| `escudo` | escudo com visto | rating, risco |
| `documento` | folha com linhas | relatórios |
| `grade` | quatro quadrados | o padrão, para nome vazio ou desconhecido |

Para um ícone novo, acrescente ao `ICONES` o miolo do SVG (os `<path>`, `<rect>`, `<circle>`...) num quadro de 24 × 24, só com traço.

## 4.4 Validação

Antes de gravar, o `_validar()` confere a lista. Com erro, `python painel_credito/src` mostra `[ERRO]` e a mensagem, sai com código 1 e não regrava o `index.html`.

| Regra | Mensagem |
|---|---|
| chave é texto só com minúsculas sem acento, números e `_`, e não é `index` | `MODULOS: chave 'Carteira Diária' inválida (minúsculas, números e _, e não 'index')` |
| todo módulo tem título | `MODULOS: o módulo carteira_diaria está sem titulo` |
| `relatorios`, quando existe, é um caminho ou uma lista de caminhos não vazios | `MODULOS: relatorios do módulo attribution deve ser um caminho ou uma lista de caminhos` |
| a chave não se repete | `MODULOS: chave repetida: attribution` |

O `index` é reservado porque `output/index.html` é o próprio painel.

## 4.5 Estados do quadrado

| Estado | Quando | Linha de situação | Ponto | Seta | Clique | Situação na aba SOBRE |
|---|---|---|---|---|---|---|
| `pagina` | existe `painel_credito/output/<chave>.html` | Atualizado em dd/mm/aaaa hh:mm | verde | → | abre a página na mesma aba | Página do painel |
| `relatorio` | `relatorios` acha um arquivo | Atualizado em dd/mm/aaaa hh:mm | verde | ↗ | abre o relatório numa aba nova | Relatório |
| `relatorios` | `relatorios` acha dois ou mais | N relatórios · último em dd/mm/aaaa | verde | → | abre a ficha com a lista | Lista de relatórios |
| `sem` | tem `relatorios`, mas nenhum arquivo | Nenhum relatório gerado | laranja | — | abre a ficha com os caminhos e o comando | Sem relatório |
| `construcao` | sem página e sem `relatorios` | Em construção | cinza | — | abre a ficha do módulo em construção | Em construção |

O quadrado em construção sai com a borda e o ícone em cinza. O cabeçalho do painel conta como "com conteúdo" os estados `pagina`, `relatorio` e `relatorios`.

## 4.6 Como o estado é decidido

A função `situacao(m)` decide o estado do quadrado nesta ordem:

1. **A página do painel vem primeiro.** Se existe `painel_credito/output/<chave>.html`, o estado é `pagina`, mesmo com `relatorios` na lista.
2. **Sem a página, os caminhos de `relatorios`, na ordem.** Cada caminho parte de `painel_credito/` (ex.: `../taxa_media/output/index.html`) e aceita os curingas do `glob` do Python (`*` e `?`). Pastas que casam com o caminho ficam fora.
3. **Vale o primeiro caminho que achar arquivo.** Os seguintes nem são olhados. Os arquivos achados vão do mais recente ao mais antigo, pela data de modificação.
4. **Sem arquivo.** Com `relatorios` e nenhum arquivo, o estado é `sem`; sem `relatorios`, é `construcao`.

```mermaid
flowchart TD
    ini(["Módulo da lista MODULOS"]) --> pag{"Existe<br/>painel_credito/output/#lt;chave#gt;.html?"}
    pag -->|"sim"| ePag["pagina<br/>● Atualizado em … · seta →<br/>abre a página na mesma aba"]
    pag -->|"não"| temRel{"Tem relatorios?"}
    temRel -->|"não"| eCons["construcao<br/>● Em construção, em cinza<br/>abre a ficha"]
    temRel -->|"sim"| prox["Próximo caminho de relatorios<br/>a partir de painel_credito/"]
    prox --> busca["glob do caminho<br/>só arquivos, sem pastas"]
    busca --> quantos{"Quantos arquivos?"}
    quantos -->|"nenhum"| resta{"Sobrou caminho<br/>na lista?"}
    resta -->|"sim"| prox
    resta -->|"não"| eSem["sem<br/>● Nenhum relatório gerado, em laranja<br/>abre a ficha: onde procurou e como gerar"]
    quantos -->|"1"| eRel["relatorio<br/>● Atualizado em … · seta ↗<br/>abre numa aba nova"]
    quantos -->|"2 ou mais"| eRels["relatorios<br/>● N relatórios · último em …<br/>abre a ficha com a lista,<br/>do mais recente ao mais antigo"]
```

## 4.7 Exemplos

**Quadrado novo, em construção.** Só a chave, o título, a descrição e o ícone:

```python
{"chave": "vencimentos", "titulo": "Vencimentos", "icone": "calendario",
 "descricao": "Agenda de vencimentos e eventos dos papéis"},
```

**Ligar um relatório que outra ferramenta já grava.** Um arquivo só abre direto, numa aba nova:

```python
{"chave": "outra_ferramenta", "titulo": "Outra Ferramenta", "icone": "documento",
 "descricao": "Relatório que outra pasta do itau_asset já grava",
 "relatorios": "../outra_ferramenta/output/relatorio.html",
 "como_gerar": "python outra_ferramenta"},
```

**Um relatório por fundo.** O `*` acha todos, e o quadrado abre a lista. É o caso do Attribution: `"../output/performance_attribution_*.html"`.

**Ordem de preferência.** Com uma lista, vale o primeiro caminho que achar arquivo. O Taxa Média abre o calendário (`index.html`) e, sem ele, os relatórios de cada rodada:

```python
"relatorios": ["../taxa_media/output/index.html", "../taxa_media/output/taxa_media_*.html"],
```

**Mudar a ordem ou tirar um quadrado.** Mude a ordem dos itens na lista. Para tirar um quadrado, apague a linha ou comente-a com `#`.

**Quando o módulo ganhar página.** A lista não precisa mudar: a página `output/<chave>.html` vem antes dos `relatorios` ([seção 4.6](#46-como-o-estado-é-decidido)). Os exemplos `vencimentos` e `outra_ferramenta` acima são só ilustração; não estão na lista.

---
[← 3. Arquitetura](03_arquitetura.md) · [Índice](00_indice.md) · [5. Geração do painel →](05_geracao.md)
