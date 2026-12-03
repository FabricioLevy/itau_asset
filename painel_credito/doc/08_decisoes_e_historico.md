# 8. Decisões e histórico

## 8.1 O pedido

Em 02/12/2026, o pedido foi um painel de crédito com vários quadrados clicáveis (Monitoramento, Attribution, Carteira Diária, Peers e Setores...), no template do taxa média. No mesmo dia veio o pedido desta documentação, em capítulos numerados e com fluxogramas em Mermaid.

O pedido não dizia o que cada módulo mostra. Por isso, o desenvolvimento ficou assim:

- **Pronto:** o painel e a convenção para ligar módulos.
- **Ligados ao que já existe:** Attribution e Taxa Média, que abrem os relatórios dessas ferramentas.
- **Em construção:** os outros três quadrados ([capítulo 10](10_pendencias.md)).

Depois, ainda em 02/12/2026, vieram a reorganização das pastas e a consulta do Peers e Setores, que só roda na máquina do banco. O Peers e Setores ganhou página ([capítulo 11](11_peers_setores.md)); Monitoramento e Carteira Diária seguem em construção.

## 8.2 Levantamento

| O que foi olhado | O que tinha | O que o painel usou |
|---|---|---|
| `taxa_media/html_report.py` | o layout (paleta, cabeçalho, abas, cartões, tabelas, filtros, tooltip e ficha), os gráficos em SVG e o calendário `index.html`, com o seletor de fundo e o modo embutido | o layout, copiado no `template.py` ([seção 6.1](06_template.md#61-origem)) |
| `taxa_media/__main__.py` | as saídas: `taxa_media/output/taxa_media_<data>.html`, ao lado do Excel, e, com `--diario`, o calendário `taxa_media/output/index.html` | os caminhos do quadrado Taxa Média |
| `attribution/perf.py` e `attribution/html_report.py` | um relatório por fundo e período, `output/performance_attribution_<fundo>_mensal_<início>_a_<fim>.html`, com recortes por ativo, empresa (Equity) e setor GICS | o caminho do quadrado Attribution |
| `src/painel.py`, na raiz do `itau_asset` | o painel de execução de scripts: um servidor local (`127.0.0.1:8765`) com a lista de scripts num Excel | nada; serviu de comparação ([seção 8.4](#84-alternativas-descartadas)) |
| `svc/src/painel_liberacao_fundos.py` | uma página servida por um servidor local, que consulta o banco a cada acesso e só roda na máquina do banco | nada; serviu de comparação |
| `exposicao_html/input/logo.png` | o logo que o taxa média embute; o arquivo não existe na máquina sem banco | o mesmo caminho no `template.py`, até o logo passar para `painel_credito/input/` (item 10 da [seção 8.5](#85-cronologia)) |
| nomes de arquivo com peers, monitoramento, carteira e crédito | nenhum módulo de crédito; só um gráfico de peers de uma rotina do `quant/` | nada: os três quadrados ficaram em construção |

## 8.3 Decisões

- **Páginas estáticas, sem servidor.** O painel e os módulos gravam HTML que abre do disco. Não há processo para manter de pé, a página abre nas duas máquinas e pode ir por e-mail. É o modelo do taxa média.
- **Uma página por módulo.** Cada módulo grava o próprio `output/<chave>.html`, no seu ritmo. Um módulo com erro não afeta os outros, e o painel fica leve.
- **O painel não roda os módulos.** Ele só olha os arquivos. Cada módulo e cada ferramenta tem os próprios parâmetros e roda na máquina do banco; o painel roda em qualquer máquina.
- **Sem iframe.** O calendário do taxa média esconde o seletor de fundo quando roda dentro de outra página (`body.embutido`), e um relatório dentro do painel teria duas barras de rolagem. Os relatórios abrem numa aba nova.
- **Ficha em vez de link quebrado.** Um quadrado sem arquivo abre uma ficha que diz o que falta: o arquivo que o módulo deve gravar, ou onde o painel procurou e o comando que gera o relatório.
- **Lista de quadrados em Python.** A lista `MODULOS` fica no `painel.py`, com comentários e validação. Não há um arquivo a mais para manter (o painel de execução de scripts, `src/painel.py`, usa um Excel), nem dependência de pandas ou openpyxl.
- **Template copiado, só com a biblioteca padrão.** O `template.py` é uma cópia do `taxa_media/html_report.py`, porque as pastas irmãs do `itau_asset` não se importam: uma mudança no taxa média não quebra o painel. Sem pandas, o painel roda em qualquer Python 3.
- **Gráficos de fora, por enquanto.** Nenhum módulo usa gráfico ainda. As funções de SVG do taxa média são longas e ficam para quando um módulo precisar.
- **Data do arquivo.** A situação do quadrado usa a data de modificação do arquivo. O painel não abre os relatórios, então não depende do formato deles.
- **Links relativos.** O painel continua funcionando com o `itau_asset` copiado para outra pasta ou máquina ([seção 5.4](05_geracao.md#54-endereços-dos-arquivos)).
- **Só `<span>` dentro do quadrado.** O quadrado pode ser um `<button>`, que só aceita elementos de frase; o mesmo miolo serve ao link.
- **Attribution e Taxa Média ligados às saídas que já existem.** Os dois quadrados abrem os relatórios dessas ferramentas sem mudar o código delas.
- **Chave validada e `index` reservado.** A chave dá o nome do arquivo da página, e `index.html` é o próprio painel ([seção 4.4](04_quadrados.md#44-validação)).
- **Peers e Setores.** As decisões do módulo estão na [seção 11.11](11_peers_setores.md#1111-decisões).
- **Pastas `src/`, `input/` e `output/`.** O código fica em `src/`, os dados de entrada (por enquanto, só o logo) em `input/`, e as páginas em `output/`, como no `vettafi` e no `svc`. De dentro da pasta, o comando é `python src`.

## 8.4 Alternativas descartadas

| Alternativa | Por que não |
|---|---|
| Servidor local, como o painel de execução de scripts (`src/painel.py`) e o painel de liberação de fundos | exige um processo de pé e, para consultar o banco, a máquina do banco; o painel só precisa mostrar arquivos |
| Uma página só, com todos os módulos em abas | página pesada; um módulo com erro ou atrasado prende o painel inteiro; os módulos têm ritmos diferentes |
| Relatórios dentro do painel, em iframe | o calendário do taxa média esconde o seletor de fundo dentro de outra página; duas barras de rolagem |
| Lista de quadrados num Excel ou JSON | mais um arquivo para manter, longe da validação e dos comentários do código |
| Importar o `taxa_media/html_report.py` | as pastas irmãs não se importam; uma mudança no taxa média quebraria o painel |
| Rodar o taxa média e o attribution pelo painel | cada ferramenta tem os próprios parâmetros (fundo, período) e roda na máquina do banco; o painel roda em qualquer máquina |

## 8.5 Cronologia

Tudo em 02/12/2026:

1. **Pedido** do painel de crédito no template do taxa média.
2. **Levantamento** ([seção 8.2](#82-levantamento)).
3. **Código:**
   - `template.py`: cópia adaptada do layout do taxa média, com os quadrados, os ícones, o botão ‹ PAINEL e a ficha genérica;
   - `painel.py`: a lista `MODULOS`, os estados dos quadrados, as fichas e a aba SOBRE;
   - `__main__.py`: o comando, na época `python painel_credito` (hoje `python painel_credito/src`, item 10).
4. **Teste** numa cópia do `itau_asset` com relatórios falsos e uma página de módulo, no Edge, com prints em 1440 e 420 px ([capítulo 9](09_validacao.md)).
5. **Ajustes antes da entrega:**
   - margem entre a tabela e a caixa "Para gerar" da ficha (`.ficha-texto`);
   - o "‹" do botão ‹ PAINEL maior;
   - a lista `MODULOS` vazia não quebra mais o `__main__.py` (`max(..., default=0)`);
   - saiu um `import math` sem uso do `template.py`.
6. **Entrega:** `painel_credito/output/index.html` gerado no repositório, com os cinco quadrados.
7. **Pedido da documentação**, em capítulos numerados e com fluxogramas em Mermaid.
8. **Correção achada ao documentar a validação.** Um `relatorios` de tipo errado (ex.: o número `5`) dava `TypeError` em vez da mensagem da validação. O `como_lista()` passou a devolver o valor dentro de uma lista, e o `_validar()` recusa com a mensagem certa.
9. **Documentação:** os capítulos 0 a 10 e os oito fluxogramas em `doc/fluxogramas/`, com a sintaxe conferida por script ([capítulo 9](09_validacao.md)).
10. **Reorganização das pastas**, a pedido:
    - os três `.py` foram para `painel_credito/src/`, e os módulos novos também ficam lá;
    - a pasta `painel_credito/input/` passou a guardar o logo do cabeçalho (`input/logo.png`), no lugar do `exposicao_html/input/logo.png`, e os dados de entrada dos módulos;
    - o comando passou a ser `python painel_credito/src` (de dentro da pasta, `python src`);
    - os caminhos de `relatorios` continuam partindo de `painel_credito/`, e a lista `MODULOS` não mudou.
11. **Pedido do Peers e Setores**, com a consulta a usar, que só roda na máquina do banco.
12. **Código:**
    - `peers_setores.sql`: a consulta enviada, com `(nolock)` nas tabelas que estavam sem, a captação renomeada para `fluxo_*` e sem o bloco comentado do fim;
    - `peers_setores.py`: a escolha da data, a detecção das colunas de retorno, as abas RETORNO, CAPTAÇÃO e SOBRE e o `--demo`;
    - `template.py`: o CSS das linhas (a barra da casa, o itálico dos índices e a linha que filtra);
    - `painel.py`: a descrição e o `como_gerar` do quadrado;
    - `sql_connection.py`: a cópia do `taxa_media/sql_connection.py`, igual a ele, já estava em `src/`.
13. **Testes** com `--demo`, com um banco falso e no Edge ([seção 11.9](11_peers_setores.md#119-testes)).
14. **Ajustes achados ao documentar:**
    - os peers com grafias diferentes (ex.: PREV no cadastro e Prev no bloco dos índices) passaram a ser juntados, com aviso;
    - o texto da data passou a dizer que a última data "pode vir" incompleta: é uma suposição, a conferir no banco;
    - o esqueleto do [capítulo 7](07_modulo_novo.md) passou a parar sem gravar quando a consulta volta vazia, porque o `sql_connection` devolve tabela vazia no erro em vez de levantar exceção.
15. **Documentação:** o capítulo 11 e dois fluxogramas.

Nada foi commitado: a pasta `painel_credito/` ainda não está no git.

---
[← 7. Como criar um módulo](07_modulo_novo.md) · [Índice](00_indice.md) · [9. Validação →](09_validacao.md)
