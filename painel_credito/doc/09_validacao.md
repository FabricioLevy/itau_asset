# 9. Validação

## 9.1 O teste do painel

Em 02/12/2026, o painel foi testado na máquina sem acesso ao banco, de três formas:

- **No repositório.** O `python painel_credito/src` gravou `painel_credito/output/index.html`, com cerca de 31 KB sem o logo. As saídas do taxa média e do attribution não existem nessa máquina, então Attribution e Taxa Média saíram como "Nenhum relatório gerado", e os outros três como "Em construção".
- **Numa cópia do `itau_asset`**, numa pasta temporária, com três relatórios falsos do attribution em `output/`, um calendário falso do taxa média em `taxa_media/output/index.html` e uma página de demonstração da Carteira Diária, gravada com o template.
- **No Edge**, sem janela (pelo Playwright), clicando nos dois painéis, com a janela de 1440 px e de 420 px de largura e um print de cada tela.

O teste confirmou estes pontos:

| Ponto | Resultado |
|---|---|
| Os cinco estados | página (Carteira Diária), relatório (Taxa Média), lista de relatórios (Attribution, com os três arquivos, o mais recente primeiro) e em construção (Monitoramento, Peers e Setores), na cópia; sem relatório (Attribution e Taxa Média), no repositório |
| Quadrado com página | abre `carteira_diaria.html` na mesma aba; o ‹ PAINEL volta ao `index.html` |
| Quadrado com relatório | abre `taxa_media/output/index.html` numa aba nova |
| Ficha da lista | abre no clique do Attribution; fecha com Esc, e o foco volta ao quadrado |
| Ficha em construção | abre no clique do Monitoramento; fecha com um clique fora da janela |
| Ficha sem relatório | abre no clique do Taxa Média, no painel do repositório |
| Teclado | com o foco no quadrado Peers e Setores, o Enter abre a ficha |
| Aba SOBRE | abre pelo botão e pelo endereço `index.html#aba=sobre` |
| Página do módulo | o cartão Setores leva à aba ATIVOS; o seletor de setor filtra a tabela ("2 de 4 linhas"); o clique no título Financeiro ordena |
| Console do navegador | sem erros nem avisos, nas duas larguras |
| Prints | os quadrados, as fichas, a aba SOBRE e a página do módulo; depois dos ajustes da [seção 8.5](08_decisoes_e_historico.md#85-cronologia), uma segunda rodada de prints, também sem erros |

O teste do Peers e Setores está na [seção 11.9](11_peers_setores.md#119-testes).

O teste no navegador é de antes da reorganização das pastas (item 10 da [seção 8.5](08_decisoes_e_historico.md#85-cronologia)). Depois dela, o HTML só mudou nos textos que citam o comando e o caminho do `painel.py`, e os links dos quadrados saíram iguais.

## 9.2 Comando, validação, esqueleto e fluxogramas

Depois da reorganização das pastas, os testes abaixo foram repetidos com o comando novo. Ficaram de fora a chave repetida, a chave `Carteira Diária` e os casos de `relatorios` e título: esses testes são de antes, e o código deles não mudou.

| Teste | Resultado |
|---|---|
| `python painel_credito/src --help` | mostra a ajuda, com o `--abrir` |
| `python painel_credito/src`, a partir de `itau_asset/`, e `python src`, de dentro de `painel_credito/` | gravam o painel e mostram `[OK]` |
| chave `index`, chave repetida e chave `Carteira Diária` | recusadas com a mensagem da [seção 4.4](04_quadrados.md#44-validação) |
| `relatorios` igual a `5` ou com um caminho vazio, e título vazio | recusados com a mensagem, depois da correção do `como_lista()` ([seção 8.5](08_decisoes_e_historico.md#85-cronologia)) |
| chave inválida na lista `MODULOS`, rodando o comando | `[ERRO]` com a mensagem, código de saída 1 e `index.html` igual ao de antes |
| esqueleto do [capítulo 7](07_modulo_novo.md), com `--demo --data 02/12/2026` | grava `carteira_diaria.html`, com "DADOS DE DEMONSTRAÇÃO", e refaz o painel; o quadrado Carteira Diária passa a abrir a página |
| esqueleto do capítulo 7 sem `--demo`, com um banco falso que dá erro | `[ERRO]` do `sql_connection` e do esqueleto, código de saída 1, e a página anterior intocada |
| exemplos do [capítulo 6](06_template.md) | os resultados das seções 6.3 e 6.5 saíram do próprio `template.py`; o exemplo da seção 6.10 grava a página com o cartão "R$ 37,3 mi" |
| logo em `input/logo.png`, com outra imagem PNG no lugar, na cópia | sem o arquivo, as páginas saem sem logo; com ele, o painel e a página do módulo embutem a imagem |
| contagens de linhas da [seção 3.1](03_arquitetura.md#31-componentes) | 62, 232, 641, 569, 267 e 144 linhas, conferidas com `wc -l` depois do Peers e Setores |
| código dos capítulos (esqueleto da 7.3, exemplo da 6.10 e roteiro da [seção 9.4](#94-como-repetir-o-teste)), tirado dos próprios `.md` | roda como está escrito, e a saída do painel é igual à mostrada na seção 9.4 |

Os dez fluxogramas foram conferidos por um script, sem desenhar:

- cada linha usa só a sintaxe dos diagramas: `flowchart TD` ou `LR`, `subgraph`, nós com o rótulo entre aspas e setas `-->` e `-.->`, com ou sem rótulo;
- nenhum id é palavra reservada do Mermaid (como `end`);
- as únicas entidades são `#lt;` e `#gt;`, e não há `<` ou `>` soltos nos rótulos;
- todo nó usado tem rótulo, e cada `.mmd` é igual ao bloco do capítulo.

Numa cópia com três erros postos de propósito (rótulo sem aspas, id `end` e entidade desconhecida), o script apontou os três.

## 9.3 O que não foi verificado

- **Máquina do banco.** Nenhum teste rodou com as saídas reais do taxa média e do attribution, nem com uma consulta de módulo ao DBSX337. O esqueleto e o Peers e Setores só rodaram com `--demo` e com um banco falso ([seção 11.9](11_peers_setores.md#119-testes)).
- **Logo de verdade.** O `painel_credito/input/logo.png` ainda não existe. O teste usou outra imagem PNG no lugar e confirmou que ela entra no HTML, mas o cabeçalho com o logo de verdade não foi visto.
- **Desenho dos fluxogramas.** A sintaxe foi conferida ([seção 9.2](#92-comando-validação-esqueleto-e-fluxogramas)), mas os desenhos ainda não foram abertos num visualizador de Mermaid.
- **Outros navegadores.** Só o Edge. O Chrome usa o mesmo motor; o Firefox não foi testado.
- **Fechar com o ✕ e abrir com Espaço.** O teste fechou a ficha com Esc e com um clique fora, e abriu com Enter. O ✕ chama a mesma função de fechar, e o Espaço num botão é o comportamento padrão do navegador.
- **Relatório aberto pela ficha da lista.** O link da ficha é do mesmo tipo do quadrado com relatório, que foi testado.
- **Página do esqueleto no navegador.** A página do esqueleto foi gerada e conferida no HTML. No navegador, foi testada a página de demonstração anterior, que usa os mesmos componentes.
- **Impressão** e **`relatorios` em outro disco** (endereço `file:///`).

## 9.4 Como repetir o teste

1. **No repositório**, a partir de `itau_asset/`: `python painel_credito/src`. Confira as linhas do terminal ([seção 2.2](02_como_usar.md#22-gerar-o-painel)).
2. **Numa cópia com relatórios falsos.** A partir de `itau_asset/`, rode o script abaixo, que monta a cópia em `C:/temp/teste_painel/itau_asset` (troque a pasta se quiser):

   ```python
   import os, shutil, time

   base = "C:/temp/teste_painel/itau_asset"
   os.makedirs(f"{base}/painel_credito/src", exist_ok=True)
   os.makedirs(f"{base}/painel_credito/input", exist_ok=True)
   for arq in ("__main__.py", "painel.py", "template.py"):
       shutil.copy(f"painel_credito/src/{arq}", f"{base}/painel_credito/src/")
   os.makedirs(f"{base}/output", exist_ok=True)
   for i, fundo in enumerate(("FUNDO_A", "FUNDO_B", "FUNDO_C")):      # 3 relatórios do attribution
       caminho = f"{base}/output/performance_attribution_{fundo}_mensal_2021-01_a_2026-10.html"
       with open(caminho, "w") as f:
           f.write(f"<h1>Attribution {fundo} (teste)</h1>")
       hora = time.time() - (2 - i) * 3600                             # datas: A há 2 h, B há 1 h, C agora
       os.utime(caminho, (hora, hora))
   os.makedirs(f"{base}/taxa_media/output", exist_ok=True)            # o calendário do taxa média
   with open(f"{base}/taxa_media/output/index.html", "w") as f:
       f.write("<h1>Taxa média (teste)</h1>")
   ```

3. **A página do módulo.** Grave o esqueleto da [seção 7.3](07_modulo_novo.md#73-esqueleto) como `painel_credito/src/carteira_diaria.py` na cópia e rode, de dentro da cópia do `itau_asset`:

   ```
   python painel_credito/src/carteira_diaria.py --demo
   ```

   O esqueleto já refaz o painel no fim. Com `python painel_credito/src`, o terminal mostra:

   ```
     Monitoramento    em construção
     Attribution      3 relatórios, o último output/performance_attribution_FUNDO_C_mensal_2021-01_a_2026-10.html
     Carteira Diária  página painel_credito/output/carteira_diaria.html
     Peers e Setores  em construção
     Taxa Média       taxa_media/output/index.html
   ```

4. **No navegador.** Abra o `painel_credito/output/index.html` da cópia e repita os cliques da [seção 9.1](#91-o-teste-do-painel), com a janela larga e estreita e o console aberto (F12).
5. **Logo.** Ponha uma imagem PNG em `painel_credito/input/logo.png` da cópia e rode `python painel_credito/src` de novo: o cabeçalho do painel mostra a imagem.
6. **Validação.** A partir de `itau_asset/`, uma lista errada tem de ser recusada sem gravar nada:

   ```
   python -c "import sys; sys.path.insert(0, 'painel_credito/src'); import painel; painel.gerar_painel(pasta_saida='C:/temp/x', modulos=[{'chave': 'index', 'titulo': 'X'}])"
   ```

   O resultado esperado é `ValueError: MODULOS: chave 'index' inválida (minúsculas, números e _, e não 'index')`, sem criar a pasta `C:/temp/x`.
7. **Fluxogramas.** Abra os `.mmd` de [fluxogramas/](fluxogramas/) no [Mermaid Live Editor](https://mermaid.live), ou os capítulos no preview do Markdown Preview Enhanced no VS Code.

---
[← 8. Decisões e histórico](08_decisoes_e_historico.md) · [Índice](00_indice.md) · [10. Pendências →](10_pendencias.md)
