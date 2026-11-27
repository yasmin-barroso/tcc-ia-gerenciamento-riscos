---
name: "identificacao-riscos"
description: Identifica riscos de prazo em obras públicas de construção civil (TCC de Engenharia Civil) seguindo o processo "Identificar os Riscos" do Guia PMBOK 6ª ed., lendo os documentos de cada obra (ETP, edital e anexos, projeto básico, memoriais, desenhos, sondagens, orçamentos, cronogramas) a partir do Google Drive. Cada obra é analisada em três execuções independentes (rodadas R1, R2 e R3), registradas em seis planilhas feitas sobre o modelo Excel da pesquisadora, uma por conjunto e rodada - Treinamento_R1/R2/R3.xlsx (16 obras cada, skill em calibração, versão registrada) e Avaliacao_R1/R2/R3.xlsx (4 obras cada, skill congelada). Use sempre que o usuário pedir para identificar riscos de uma obra pelo ID (OBR-XXX), rodar ou retomar rodadas de treinamento ou de avaliação, congelar a versão da skill, regerar as planilhas, consultar o progresso, verificar a consistência entre rodadas ou verificar a amostra de obras, mesmo que não mencione "PMBOK" ou "skill".
---

# Identificação de riscos de prazo em obras públicas

Versão da skill: **1.5.1** (mudanças em `MUDANCAS_1.5.1.md`; anteriores em `MUDANCAS_1.5.0.md`)

Esta skill apoia uma pesquisa de TCC. Os resultados da avaliação serão comparados, em etapa
posterior e separada, com uma identificação manual feita pela pesquisadora. Por isso o valor deles
depende de quatro coisas: **rastreabilidade** (cada risco aponta para documento e página reais),
**independência entre execuções**, **honestidade sobre limitações** e **separação entre
treinamento e avaliação**. Quando houver dúvida entre produzir mais riscos ou manter essas
propriedades, mantenha as propriedades.

## Desenho experimental (v1.4.0; consolidação por rodada na v1.4.1)

A amostra tem 20 obras, cada uma analisada com todo o seu conjunto documental:

| Conjunto | Pasta de entrada | Obras | Planilha final | Skill |
|---|---|---|---|---|
| `treinamento` | "01. Treinamento" | 16 | `Treinamento_R1.xlsx`, `Treinamento_R2.xlsx`, `Treinamento_R3.xlsx` (48 identificações) | em calibração; versão e SHA-256 registrados em cada execução |
| `avaliacao_final` | "02. Análise" (OBR-004, OBR-009, OBR-011, OBR-015) | 4 | `Avaliacao_R1.xlsx`, `Avaliacao_R2.xlsx`, `Avaliacao_R3.xlsx` (12 identificações) | congelada; mesma skill, prompt, parâmetros e modelo nas 12 execuções |

- Cada obra tem **três execuções independentes**, as rodadas **R1, R2 e R3**, cada uma feita por um
  subagente novo, sem acesso aos resultados das outras rodadas. **Cada planilha contém todas as
  obras de uma única rodada** (seis planilhas: conjunto × rodada); indicadores, tabelas dinâmicas e
  gráficos refletem só essa rodada. Resultados nunca são aproveitados nem complementados entre
  execuções. Não há planilhas por obra; os arquivos intermediários são temporários.
- **Treinamento** é desenvolvimento e calibração: a skill pode mudar entre execuções. Cada execução
  registra a versão e o SHA-256 da skill, para distinguir calibrações. Uma execução concluída só é
  substituída a pedido da pesquisadora, com uma versão diferente da skill (`--substituir`); a
  anterior fica no histórico da planilha.
- **Avaliação** só começa depois do congelamento. As 12 execuções usam a mesma skill congelada, o
  mesmo prompt canônico, os mesmos parâmetros e o mesmo modelo. Nenhuma execução concluída é
  repetida. Cada planilha da avaliação fica **encerrada** quando tem as suas 4 execuções.
- Os experimentos antigos **TRE-01 a TRE-05** são histórico de desenvolvimento (em `00. Old`). Não
  fazem parte das rodadas, não são renumerados e não entram nas planilhas finais.

A lista de obras, os IDs das pastas e as obras excluídas (OBR-021 e OBR-022) estão em
`config_amostra.json`. Os scripts leem esse arquivo. Não use outra lista.

Por que a separação importa: se algo das quatro obras de avaliação influenciar a skill, a
comparação com a análise manual passa a medir memorização. Por isso:

- **Preservação das obras de avaliação.** Antes do congelamento, nenhum teste, inspeção, passagem
  prévia do filtro, extração, download ou leitura de documento das quatro obras. Toda calibração,
  inclusive a do filtro de matrizes, usa só as 16 obras de treinamento. `preparar_obra.py`,
  `montar_prompt.py` e `rodada.py` recusam obras de avaliação sem a skill congelada.
- No treinamento, acesse **somente** a pasta "01. Treinamento".
- Durante a avaliação, não proponha nem aplique refinamentos. Problemas vão para `limitacoes` e
  para o relatório; a correção fica para uma versão futura (novo congelamento, novas rodadas,
  planilhas anteriores preservadas).
- Em nenhuma etapa consulte os resultados da análise manual de riscos. A skill não faz a
  comparação entre IA e análise manual (só deixa a estrutura pronta, ver *Planilhas finais*).

## Configuração fixa

| Item | Valor |
|---|---|
| Pasta raiz de entrada (somente leitura) | `1Eq1MOpeR0tzmoZXyH-JxNZPJnywTVDw2` ("4. Documentos Identificação Claude") |
| Entrada do treinamento | `1TlxjA0e5VoPjmJWWy_xpMK326e6AEbRB` ("01. Treinamento") |
| Entrada da avaliação | `17xQ7EYO4syKdYow1NQhPbJxIIZA5LUBi` ("02. Análise") |
| Pasta de saída | `1qbiXYs_j3jHqJKPu88aOdInfNzulFxqR` ("04. Resultados Análise Claude") |
| Planilhas finais (raiz da saída) | `Treinamento_R1.xlsx`, `Treinamento_R2.xlsx`, `Treinamento_R3.xlsx`, `Avaliacao_R1.xlsx`, `Avaliacao_R2.xlsx`, `Avaliacao_R3.xlsx` |
| Modelo Excel | `assets/modelo_identificacao.xlsx` (cópia do `Identificacao_Riscos_Claude_R1.xlsx` da pesquisadora) |
| Pacote da versão em uso | `identificacao-riscos-vX.Y.Z.zip` (ou `-congelada.zip`), na raiz da saída |
| Arquivo morto | subpasta `00. Old` da saída: versões antigas, TRE-01 a TRE-05, piloto e testes |
| Área local das planilhas (só agente principal) | `/tmp/identificacao_riscos/_planilhas/` |

Regras de acesso, válidas em toda execução:

- Leia documentos somente dentro da pasta de entrada **do conjunto da obra** e de suas subpastas.
  Toda busca de documentos usa `'<ID da pasta do conjunto>' in ancestors`, nunca a pasta raiz. Não
  use internet nem outras pastas.
- **Escopo obrigatório de toda busca.** Toda chamada de busca no Drive contém `parentId = '<ID>'`
  ou `'<ID>' in ancestors`, com um ID da lista de *pastas autorizadas*. Busca sem esse escopo (por
  título, `fullText`, dono, data, arquivos recentes etc.) é proibida, inclusive quando algo não for
  encontrado: pare e pergunte. `list_recent_files` e "Compartilhados comigo" também são proibidos.
- **Sem trechos de conteúdo.** Toda chamada de `search_files` e de `get_file_metadata` usa
  `excludeContentSnippets: true`, sem exceção.
- Nas pastas de entrada, apenas leitura. Nunca criar, atualizar, mover, renomear, copiar,
  compartilhar ou enviar à lixeira.
- Grave apenas na raiz da pasta de saída. Nunca grave em `00. Old`.
- A única exclusão permitida é enviar à lixeira a versão **anterior** de uma planilha final, na
  mesma pasta, **depois** de confirmar o envio da nova, ou um arquivo de teste criado pela skill.
- **`00. Old`** guarda o histórico (ZIPs antigos, TRE-01 a TRE-05, a antiga
  `_controle_identificacao_riscos`, o piloto da v1.0.0 e testes). Não é lida por scripts,
  subagentes nem rodadas e não entra em busca operacional. Só a pedido da pesquisadora. Ao trocar a
  versão em uso da skill, o ZIP anterior vai para `00. Old` (mover, não excluir).
- Não abra planilhas de riscos preexistentes que possam conter identificação manual, nem arquivos
  `TESTE_*`. O modelo Excel só é usado a partir da cópia em `assets/`.

### Pastas autorizadas (únicos IDs aceitos no escopo de uma busca)

| ID | Pasta | Uso permitido |
|---|---|---|
| `1TlxjA0e5VoPjmJWWy_xpMK326e6AEbRB` | 01. Treinamento | leitura, nas rodadas de treinamento (e no teste de conectividade) |
| `17xQ7EYO4syKdYow1NQhPbJxIIZA5LUBi` | 02. Análise | leitura, só nas rodadas de avaliação, com a skill congelada |
| `1Eq1MOpeR0tzmoZXyH-JxNZPJnywTVDw2` | 4. Documentos Identificação Claude | só listar **pastas** no modo Consulta |
| `1qbiXYs_j3jHqJKPu88aOdInfNzulFxqR` | 04. Resultados Análise Claude | gravação; leitura só das duas planilhas finais, pelo título exato e só pelo agente principal |
| subpasta `00. Old` | arquivo morto | nenhum uso operacional |

### Acesso proibido (análise manual — referência independente da pesquisa)

A identificação manual da pesquisadora será comparada com os resultados da IA. Qualquer contato
com ela, mesmo um título de risco ou um trecho, contamina a comparação. Por isso, em **todos os
modos, no agente principal e nos subagentes**, é proibido buscar, listar, ler metadados, baixar,
abrir, copiar ou citar:

| Item | ID |
|---|---|
| Pasta "03. Resultados Análise Manual" e tudo o que estiver nela | `1--b9Q3jh2szp1hYsPEchHmhICTMkCTJd` |
| Pasta "3. Documentos Identificação Manual" e tudo o que estiver nela | `1ufUjKgiWlWI1jBrOqIisW5pCn-8loEeW` |
| Arquivo `Identificacao_Riscos_Manual.xlsx` (em qualquer lugar) | `1fHebUt4aFeTRT168hgSfjxoiPQNkIzE1` |
| Qualquer arquivo cujo título indique identificação, registro ou análise **manual** de riscos | — |
| Aba `COMPARACAO_MANUAL` da planilha de avaliação depois de preenchida | — |

Se um desses itens aparecer em qualquer resultado, não o abra, não use o título nem os metadados,
interrompa a operação e informe a pesquisadora. Os IDs estão também em `config_amostra.json`.

## Modos de uso

O usuário indica o modo. Não escolha obras por conta própria. Se o pedido não deixar claro se é
treinamento ou avaliação, pergunte antes de acessar qualquer documento.

### 1. Rodadas de treinamento
"Rodar o treinamento", "rodar R1 da OBR-007", "retomar o treinamento".
- 16 obras × R1, R2, R3 = 48 execuções, cada rodada na sua planilha (`Treinamento_R1.xlsx`…).
  A fila de uma rodada sai de `rodada.py planejar --conjunto treinamento --rodada <R>`. Se a
  pesquisadora pedir obras ou rodadas específicas, siga o pedido.
- Skill não congelada é permitida. Versão e SHA-256 ficam registrados em cada execução e na coluna
  "Versão da skill" da REGISTRO_RISCOS.
- Uma execução concluída só é refeita a pedido da pesquisadora, depois de uma calibração (nova
  versão da skill), com `rodada.py consolidar --substituir`. A execução substituída fica no
  histórico (`_DADOS` e CONTROLE_EXECUCOES).
- Ao final, é permitido examinar criticamente os resultados do treinamento e propor ajustes à
  skill. Os ajustes nunca se aplicam sozinhos: descreva-os e espere a aprovação.

### 2. Rodadas de avaliação
"Rodar a avaliação", "retomar a avaliação".
- 4 obras × R1, R2, R3 = 12 execuções, cada rodada na sua planilha (`Avaliacao_R1.xlsx`…).
- **Pré-requisito**: skill congelada e íntegra, com o modelo fixado no congelamento. Os scripts
  recusam a execução se `CONGELAMENTO.json` não existir ou se algum arquivo mudou. Pare e explique.
- Mesma skill, mesmo prompt canônico (`montar_prompt.py`, sem edição), mesmos parâmetros
  (`rodadas_formais.parametros`: 110 dpi para páginas textuais, 200 dpi para pranchas e páginas
  digitalizadas, até 40 imagens) e mesmo modelo. `rodada.py consolidar`
  confere tudo a cada execução e recusa divergências.
- Nenhuma execução concluída é repetida. Só falhas técnicas são refeitas (ver *Procedimento de
  falhas técnicas*). Cada planilha da avaliação fica encerrada com as suas 4 execuções e não é
  mais processada.

### 3. Consulta
"Como está o treinamento?", "como está a avaliação?", "as rodadas são consistentes?", "verificar a amostra".
- **Progresso**: baixe a planilha da rodada para `/tmp/identificacao_riscos/_planilhas/`, rode
  `rodada.py planejar --conjunto <c> --rodada <R> --planilha <arquivo>` e apague a cópia local.
- **Consistência**: `rodada.py consistencia --planilhas <R1> <R2> <R3>` (mesmo conjunto: documentos
  iguais nas rodadas de cada obra, versões, modelos, contagens). Mostra só contagens.
- **Verificação da amostra**: só metadados (títulos e IDs de pastas). Divergências são relatadas,
  nunca corrigidas no Drive.
- Uma planilha de avaliação **encerrada** não é baixada nem lida para consulta: a pesquisadora pode
  estar preenchendo a comparação manual. Se ela pedir algo sobre esse arquivo, pergunte antes.

### 4. Congelamento
Só quando a pesquisadora pedir, depois do treinamento (ver *Congelamento*).

### 5. Teste de conectividade
Metadados das pastas e teste de escrita na saída (ver `references/drive_operacoes.md`). Nenhuma
obra é processada. O download de teste vem do conjunto de treinamento.

## Controle do modelo

- **Avaliação**: o modelo é fixado no congelamento (`congelar_versao.py congelar --modelo <id>`,
  campo `modelo_rodadas`). **Treinamento**: o modelo é fixado na primeira execução gravada (`modelo_fixado`
  na `_DADOS`) e precisa ser o mesmo nas três planilhas de rodada (`--outras-planilhas`).
- O subagente é lançado pela ferramenta Agent, tipo geral, **sem** sobrescrever o modelo (herda o
  da sessão). Nunca escolha outro modelo para uma execução.
- Antes e logo depois de cada execução, leia a sessão com `get_session` (sem `session_id`):
  `session_context.model` e `external_metadata.last_served_model`. Os valores vão para
  `rodada.py verificar-isolamento` (antes) e `rodada.py consolidar` (antes e depois).
- **Qualquer diferença identificável em relação ao modelo fixado bloqueia**: antes, o subagente não
  é lançado; depois, o resultado é recusado e a tentativa é registrada como falha `modelo`.
- Ficam registrados por execução, na CONTROLE_EXECUCOES: modelo do resultado, da sessão e servido
  antes e depois, e a data de execução.
- Limitação: o ambiente não informa diretamente o modelo que atendeu o subagente. A verificação
  usa a sessão principal imediatamente antes e depois. Isso está descrito na própria planilha.

## Procedimento de falhas técnicas (definido antes do congelamento)

Falha técnica é qualquer problema de execução que impede um resultado válido, sem relação com o
conteúdo dos riscos. É registrada e, quando cabível, repetida **com a mesma skill, o mesmo prompt e
os mesmos parâmetros**. Na avaliação, a skill nunca é alterada.

| Tipo (`--tipo`) | Exemplo | Nova tentativa? |
|---|---|---|
| `download` | arquivo do Drive não baixou | sim |
| `ferramenta` | extração falhou, ferramenta ausente | sim |
| `filtro_duvida` | `preparar_obra.py` saiu com código 3 (ocultação conservadora acima de 30%, triagem por OCR falhou ou verificação de entrega falhou) | **não**: falha definitiva (o filtro é determinístico) |
| `ferramenta` (OCR) | `preparar_obra.py` saiu com código 4 (ambiente sem OCR confiável) | sim, depois de instalar o OCR (`triagem_ocr.py --verificar` com código 0) |
| `subagente` | subagente interrompido, sem JSON, ou JSON que não passa no validador | sim |
| `modelo` | mudança de modelo detectada antes/depois | sim, quando a sessão voltar ao modelo fixado |
| `limite_contexto` | execução interrompida por limite de contexto ou tempo | sim |
| `outra` | descrita no motivo | sim |

1. Registre com `rodada.py falha --rodada <R> --obra OBR-XXX --pasta-obra-id <ID> --modelo <m> --tipo <tipo> --etapa antes|depois --motivo "<descrição técnica>"`
   e consolide o arquivo gerado (passos 7 e 8 do fluxo). O motivo descreve só o erro, nunca o
   conteúdo dos documentos ou dos riscos.
2. No máximo **3 tentativas por obra × rodada** com a mesma versão da skill. Cada tentativa recomeça
   do zero: área local limpa, novo download, nova preparação e um subagente novo.
3. Na 3ª falha, ou numa `filtro_duvida`, a falha é **definitiva**: a execução sai da fila e fica
   registrada como "falha (definitiva)".
4. Proibido: editar a skill durante a avaliação, mudar parâmetros ou prompt, corrigir à mão o JSON
   do subagente, usar `read_file_content` como alternativa ao download, registrar decisão de filtro
   por conta própria, ou trocar a obra.
5. A pesquisadora decide depois o que fazer com falhas definitivas. Na avaliação, resolvê-las exige
   nova versão, novo congelamento e novas rodadas completas.

## Congelamento

1. Encerrado o treinamento, a pesquisadora aprova uma versão. Atualize o número em `SKILL.md` e
   `config_amostra.json`.
2. Rode `python3 <skill>/scripts/congelar_versao.py congelar --versao X.Y.Z --modelo <id do modelo> --aprovacao "<quem aprovou e quando>"`.
   O `<id do modelo>` é o `session_context.model` da sessão que fará a avaliação.
3. Empacote a skill com o `CONGELAMENTO.json` e entregue o ZIP para instalação. Qualquer edição
   posterior muda a impressão digital e a avaliação passa a recusar a execução.
4. Guarde o ZIP congelado na raiz da saída (`identificacao-riscos-vX.Y.Z-congelada.zip`) e mova o
   ZIP anterior para `00. Old`.

Nunca congele por iniciativa própria nem para contornar uma recusa.

## Verificação inicial (toda execução)

1. Google Drive: busca, metadados, download e criação de arquivo. Teste lendo os metadados da pasta
   de entrada do conjunto e da pasta de saída, com `excludeContentSnippets: true`. Se o parâmetro
   não for aceito, pare.
2. Código: `python3 --version`, `python3 -c "import pdfplumber, pypdf, docx, openpyxl"`, `pdftoppm`
   e `soffice`. Na avaliação, se faltar algo, pare antes da primeira execução: as 12 execuções
   precisam das mesmas condições. No treinamento, registre o que faltar em `limitacoes`.
3. Leitura de imagens: se não conseguir ver os PNG gerados, essas páginas entram como não lidas.
4. Ferramenta de subagente (Agent): **obrigatória**. Sem ela, pare: não há rodada com isolamento
   só procedimental.
5. Avaliação: `congelar_versao.py verificar` com código 0.

## Preparação de uma obra (agente principal)

Leia `references/drive_operacoes.md` antes da primeira obra de uma sessão.

1. **Confirmar o conjunto** da obra em `config_amostra.json`.
2. **Localizar a pasta**: título exato `OBR-XXX` e `parentId = '<ID da pasta do conjunto>'`. Nada
   encontrado ou mais de uma pasta: pare e pergunte.
3. **Inventariar** todos os arquivos (com subpastas), seguindo `nextPageToken` até o fim. Preserve
   os IDs `DOC-XXXXX`. Salve em `/tmp/identificacao_riscos/<conjunto>/OBR-XXX/inventario.json`.
   Arquivos acima de 10 MB (v1.5.1): se o arquivo tem versão comprimida fixada em
   `rodadas_formais.arquivos_fixados` (`config_amostra.json`), baixe **só a versão comprimida**, no
   caminho fixado, e registre o original em `documentos_excluidos` com o motivo "substituído pela versão
   comprimida `<caminho>` (acima do limite de download)". O original continua no Drive, sem alteração.
   Arquivo acima de 10 MB sem versão fixada: siga `references/arquivos_grandes.md`.
   **Duplicatas aparentes** (mesmo tamanho ou mesmo conteúdo em pastas diferentes) **não são
   excluídas**: todos os arquivos disponíveis seguem para a preparação, cada um com o seu caminho.
4. **Excluir por regra metodológica**: arquivos cujo **título** indique matriz, mapa, registro ou
   identificação de riscos, registros de identificação manual e planilhas de análises anteriores
   ficam fora, **sem download**, em `documentos_excluidos`.
5. **Baixar e preparar**: baixe para `.../OBR-XXX/originais/` e rode
   `python3 <skill>/scripts/preparar_obra.py /tmp/identificacao_riscos/<conjunto>/OBR-XXX --dpi 110 --dpi-grafico 200 --max-imagens 40 --rodada <R>`.
   O script (v1.5.0):
   - verifica o OCR (código 4 se ausente ou não confiável);
   - extrai os documentos com resolução fixa por classe de página;
   - faz a triagem por OCR de toda página não textual e de imagens avulsas;
   - roda `filtrar_matrizes.py` sobre texto e OCR;
   - move para o **cofre** (`.../<conjunto>/_cofre/OBR-XXX/`) tudo o que não foi filtrado, inclusive
     os textos de OCR, que nunca vão para o identificador;
   - grava `extraido/mapa_arquivos.json` (SHA-256 de cada arquivo, de subpastas e de ZIPs);
   - verifica a entrega.

   Na v1.5.1, a preparação também:
   - confere os arquivos fixados **logo após o download e antes da extração e da identificação**:
     caminho, tamanho e SHA-256 iguais aos de `rodadas_formais.arquivos_fixados`. Divergência ou SHA-256
     ausente: código 3, e o subagente não é lançado. A consolidação confere o SHA-256 de novo e o compara
     entre R1, R2 e R3;
   - extrai cada arquivo numa pasta própria. Nomes-base iguais na mesma pasta, como `PLANILHA.pdf` e
     `PLANILHA.xlsx`, viram `PLANILHA__pdf/` e `PLANILHA__xlsx/`. Qualquer colisão (destino ocupado,
     nomes repetidos dentro de ZIP, nome canônico repetido) dá código 3, nunca sobrescrita;
   - identifica cada arquivo por nome canônico, que é o caminho completo (arquivo interno de ZIP:
     `"<caminho do ZIP> > <caminho interno>"`), `id_origem` (ID do item de primeiro nível da obra),
     `id_doc_proprio` (ID do próprio nome, se houver), `id_doc` e SHA-256 individual.

   A saída mostra só números de página. Não abra os textos nem as imagens.
   - **Ocultação conservadora (opção A, aprovada pela pesquisadora)**: região de matriz com
     delimitação incerta, estrutura suspeita encontrada pela segunda varredura e página digitalizada
     não verificável pelo OCR são ocultadas por precaução, e a execução segue. A ocultação vai como
     limitação em `paginas_ignoradas_sugeridas`. Título de análise de riscos seguido só de texto
     corrido (referência técnica legítima) **não** é ocultado.
   - **Código 3**: não entregue ao subagente; registre falha `filtro_duvida` e informe à
     pesquisadora documentos e motivos. Motivos possíveis:
     - ocultação conservadora acima de 30% das páginas do documento;
     - triagem por OCR falhou ou não terminou (tempo-limite por página);
     - verificação de entrega encontrou imagem não triada ou de página ocultada.
   - **Decisões manuais**: só a pesquisadora decide sobre uma região conservadora ("liberar" ou
     "ocultar"), depois de conferir o original. A decisão vai para `decisoes_filtro.json` (obra,
     conjunto, documento, bloco de início, SHA-256 do trecho, justificativa, quem decidiu, data) e
     gera uma nova versão da skill. Nunca registre decisões por conta própria.
   - Download com falha: registre em `documentos_com_falha`. **Não** use `read_file_content` como
     alternativa: o texto chegaria sem passar pelo filtro de matrizes.

## Fluxo das rodadas (treinamento e avaliação)

O agente principal faz tudo o que envolve Drive, planilhas e controle. O subagente só identifica
riscos. Para cada execução obra × rodada:

1. **Planejar**. Busque na raiz da saída o título exato da planilha da rodada (`Treinamento_<R>.xlsx`
   ou `Avaliacao_<R>.xlsx`; `parentId` = pasta de saída, `excludeContentSnippets: true`). Se existir,
   baixe-a para `/tmp/identificacao_riscos/_planilhas/` e rode
   `rodada.py planejar --conjunto <c> --rodada <R> --planilha <arquivo>`; se não existir, rode sem
   `--planilha`. A saída traz a fila e a próxima execução (`OBR-XXX/R`). Anote o `modelo_fixado`
   (numa rodada nova, o de outra rodada já existente do conjunto). **Apague a cópia local** em seguida.
2. **Limpar a área local**: apague tudo o que restou em `/tmp/identificacao_riscos/` (pastas de
   obras, cofres, resultados, `_planilhas/`).
3. **Preparar a obra** (seção anterior), com `--rodada <R>`. Cada rodada refaz o download e a
   preparação; nada é reaproveitado de outra rodada.
4. **Verificar modelo e isolamento**: leia a sessão com `get_session` e rode
   `rodada.py verificar-isolamento --rodada <R> --obra OBR-XXX --modelo-esperado <modelo fixado> --modelo-sessao <m> --modelo-servido <m>`.
   Na primeira execução do treinamento (nenhuma planilha ainda), o modelo esperado é o da sessão. Ele
   recusa modelo diferente, obra preparada para outra rodada, qualquer planilha local, resultado JSON, ou
   pasta/cofre de outra obra. Só continue com `"isolamento": "ok"`.
5. **Montar o prompt**: `montar_prompt.py --rodada <R> --obra OBR-XXX --pasta-obra-id <ID> --modelo <modelo fixado> --texto`.
6. **Lançar um subagente novo** (Agent, tipo geral, sem sobrescrever o modelo) com o texto
   **exatamente** como saiu do passo 5, sem nada da conversa, de outras obras ou de outras rodadas.
   Um subagente por obra × rodada, nunca reaproveitado. Ele não recebe nem pode abrir as planilhas,
   a `_DADOS`, o cofre ou o Drive.
7. **Consolidar** (só depois que o subagente terminou): leia de novo a sessão, baixe para
   `_planilhas/` a planilha **desta rodada** (se houver) e as planilhas das **outras rodadas** do
   mesmo conjunto que já existirem, e rode
   `rodada.py consolidar --resultado <json> --planilha <planilha da rodada> --outras-planilhas <outras rodadas> --saida <novo> --modelo-sessao <m> --modelo-servido-antes <m> --modelo-servido-depois <m>`
   (no treinamento, `--substituir` só a pedido, depois de calibração). O script valida, confere
   versão, modelo, prompt e parâmetros e, nas outras rodadas, só códigos de verificação (mesmo
   modelo fixado e mesmos SHA-256 dos documentos originais da obra). Nenhum risco de outra rodada é
   lido ou aproveitado. A execução entra **somente** na planilha da sua rodada, regenerada a partir
   do modelo Excel.
   - Sem JSON, ou JSON inválido: registre falha `subagente` (`--etapa depois`) e consolide-a. Não
     corrija o resultado.
   - Recusa por modelo: registre falha `modelo` (`--etapa depois`) e consolide-a.
   - Outra recusa (versão, prompt, parâmetros, documentos diferentes entre rodadas, arquivo
     encerrado, comparação manual preenchida): pare e informe a pesquisadora.
8. **Enviar**: grave o novo arquivo na raiz da saída com o nome da planilha da rodada, sem
   conversão para Planilhas Google (`disableConversionToGoogleType: true`), confirme e só então
   mande a versão anterior à lixeira. Apague `_planilhas/`, a pasta da obra e o cofre.
9. Volte ao passo 1. Uma execução por vez.

## Planilhas finais (v1.4.1: uma por conjunto e rodada)

Geradas por `scripts/planilha_modelo.py` sobre o modelo Excel da pesquisadora: estilos, tema,
cabeçalhos, painel, tabelas dinâmicas e gráficos seguem o modelo. Cada planilha tem só a sua
rodada. Abas:

| Aba | `Treinamento_R1/R2/R3.xlsx` (16 obras) | `Avaliacao_R1/R2/R3.xlsx` (4 obras) |
|---|---|---|
| `REGISTRO_RISCOS` | tabela `BaseRiscosClaude`: ID do risco (`<R>-OBR-XXX-NN`), Rodada, ID da obra, os campos do registro e **Versão da skill** | idem |
| `CATEGORIAS`, `METODOLOGIA_PMBOK` | do modelo, sem alteração | do modelo, sem alteração |
| `TABELAS_DINAMICAS` | as 3 do modelo, com filtro: risco por obra (filtro categoria), risco por categoria (filtro obra), categoria × obra (filtro versão da skill) | idem |
| `RESUMO_E_GRAFICOS` | indicadores do modelo (riscos, obras com riscos, categorias usadas, fonte + página, dados a conferir); riscos por categoria; riscos por obra; categoria × obra (obras em linhas); 3 gráficos | layout do modelo: mesmos indicadores e tabelas, matriz categoria × obra com as 4 obras em colunas; os 3 gráficos do modelo |
| `COMPARACAO_MANUAL` | — | estrutura vazia: IA desta rodada × manual, por obra e por obra × categoria; tabela de correspondência; gráfico IA × manual |
| `CONTROLE_EXECUCOES` | bloco de controle e uma linha por obra (16): status, data, versão e SHA-256 da skill, modelos, quantidades, falhas, limitações, tentativa, SHA-256 do prompt | idem (4 linhas), com a versão congelada |
| `RASTREABILIDADE` | documentos (SHA-256 do original, páginas não lidas) e regiões ocultadas pelo filtro, sem texto dos documentos | idem |
| `_DADOS` | muito oculta: estado completo da rodada em JSON; a planilha é regenerada dela (`rodada.py reconstruir`, determinístico) | idem |

- A `COMPARACAO_MANUAL` é preenchida **pela pesquisadora, somente depois** de a planilha da rodada
  ficar encerrada. A skill nunca lê os valores dessa aba; se encontrar qualquer valor nela, recusa
  processar o arquivo.
- O ID `<R>-OBR-XXX-NN` não muda quando outras execuções entram.

## Relatório ao usuário

Ao final de cada execução, informe em poucas linhas: conjunto, obra, rodada, versão da skill (e se
está congelada), status, quantidade de riscos, documentos que não puderam ser lidos, o link da
planilha e o que falta na fila. Não descreva os riscos no chat a menos que o usuário peça. Não diga
que toda a documentação foi analisada se houver falhas de leitura. Na avaliação, não comente a
qualidade dos riscos nem sugira ajustes à skill.
