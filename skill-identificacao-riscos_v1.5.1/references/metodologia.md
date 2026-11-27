# Metodologia de identificação (PMBOK 6ª ed. — Identificar os Riscos)

## Sumário
1. Escopo
2. Técnicas aplicadas
3. Ordem de leitura dos documentos
4. Leitura de PDFs, desenhos e planilhas
5. O que é um risco de prazo nesta pesquisa
   5.1 Teste de suficiência (revisado na v1.2.1)
   5.2 Limites de inferência (v1.2.0)
   5.3 Conferência cruzada (v1.2.0)
6. Categorias
7. Redação do registro
8. Erros a evitar

## 1. Escopo

O processo "Identificar os Riscos" (PMBOK 6ª ed., seção 11.2) produz um registro de riscos com
eventos identificados e suas causas. Esta pesquisa se limita a **riscos que podem comprometer o
prazo de execução** da obra, isto é, o período em que os serviços são executados, desde a
ordem de serviço ou o início contratual da execução até a conclusão do objeto.

Entram eventos que podem atrasar o início efetivo dos serviços depois da contratação, paralisar
ou desacelerar frentes de trabalho, exigir retrabalho, prolongar etapas ou impedir a conclusão no
prazo contratual. Ficam fora, salvo quando os documentos mostrarem um efeito direto sobre o prazo
de execução:
- eventos que afetam só a fase de licitação e contratação (impugnações, recursos, reabertura de
  sessão, prazos do certame);
- eventos que afetam só custo, qualidade, segurança ou desempenho futuro da obra, sem mecanismo
  documentado de atraso;
- eventos posteriores à conclusão (operação, manutenção, garantia).

Também ficam fora a análise qualitativa ou quantitativa (probabilidade, impacto, criticidade,
priorização) e o planejamento de respostas. Não mencione esses elementos nem nas observações.

Os critérios desta metodologia valem igualmente para as obras de treinamento e de avaliação final
(desde a v1.1.0). O conjunto muda apenas a organização e os controles da execução, nunca a forma de
identificar, evidenciar ou classificar os riscos.

## 2. Técnicas aplicadas

- **Análise documental**: leitura do conteúdo efetivo dos documentos em busca de lacunas,
  inconsistências, indefinições, condicionantes e dependências.
- **Análise de premissas e restrições**: identificar premissas assumidas (por exemplo, terreno
  liberado, licença emitida, fornecimento disponível, interferências inexistentes) e restrições
  (prazo contratual, período de execução, acesso, horário de trabalho, funcionamento simultâneo
  da edificação). Cada premissa frágil ou restrição apertada pode originar um risco.
- **Interpretação técnica das atividades previstas**: a partir do escopo, dos serviços da
  planilha, do cronograma e dos desenhos, identificar atividades com incerteza de execução
  (fundações, contenções, demolições, serviços em altura, interferências com redes, condições do
  subsolo, sazonalidade de chuvas, materiais de longo prazo de fornecimento).

## 3. Ordem de leitura dos documentos

Classifique cada documento pelo conteúdo, não pelo nome, e registre o tipo em
`tipo_documental`.

1. **Estudo Técnico Preliminar (ETP)**.
2. **Edital e anexos** (termo de referência, minuta do contrato, cronograma físico-financeiro,
   condições de execução). A matriz de alocação de riscos anexa ao edital é excluída (ver abaixo).

**Matrizes de riscos preenchidas nunca são lidas (v1.2.0; controle reforçado na v1.2.1)**, sejam arquivos próprios, sejam
anexos, seções, tabelas, abas ou páginas incorporadas a outro documento (edital compilado,
contrato, termo de referência, planilha). Elas antecipariam a identificação e contaminariam o
resultado. O controle é feito **antes** da leitura:
- arquivos cujo título indique matriz, mapa ou registro de riscos são excluídos já no inventário,
  sem download;
- a extração e a filtragem são feitas pelo agente principal, **antes** de o material chegar a
  quem identifica os riscos (`preparar_obra.py`). O filtro oculta a matriz inteira, do título ao
  início da seção seguinte, inclusive páginas de continuação, tabelas, abas e anexos, e preserva o
  que vem antes e depois. Menções em texto corrido não causam ocultação. Havendo dúvida sobre onde
  a matriz termina, a obra é interrompida antes da identificação;
- o material entregue contém só o texto já filtrado e as imagens das páginas sem ocultação. Os
  originais ficam num cofre que não é aberto durante a identificação. Imagens adicionais são
  geradas com `renderizar_paginas.py`, que recusa páginas com trecho oculto;
- trechos em dúvida liberados por decisão manual documentada da pesquisadora
  (`decisoes_filtro.json`, v1.2.2) voltam ao texto e são lidos normalmente. Trechos confirmados como
  matriz seguem ocultos;
- registre as páginas indicadas em `paginas_ignoradas_sugeridas` (no `controle_filtragem.json` de
  cada documento) em `paginas_ignoradas`. Páginas totalmente ocultas contam como não lidas. Nas
  marcadas `"parcial": true`, o trecho preservado pode ser lido e citado, e o trecho oculto não;
- se, ao inspecionar uma imagem ou ler um trecho, você perceber uma matriz de riscos que o script
  não detectou (por exemplo, página digitalizada), pare ali, não use nada do que viu, registre a
  página em `paginas_ignoradas` e a ocorrência em `limitacoes`;
- não há exceção para "conferir" ou "complementar" com o conteúdo de uma matriz.
3. **Projeto Básico** e seus componentes. Considere desenhos, memoriais descritivos, especificações,
   estudos geotécnicos/sondagens, planilhas orçamentárias e cronogramas como integrantes do
   Projeto Básico **quando essa associação estiver documentada** (índice, lista de anexos,
   referência cruzada, título do documento). Quando não houver essa documentação, registre o
   documento pelo tipo próprio, sem afirmar que integra o Projeto Básico.
4. Demais documentos da pasta da obra.

Um estudo pode estar dentro de outro documento (por exemplo, a sondagem como anexo do memorial ou
uma seção do ETP). Antes de concluir que algo não existe, procure no conteúdo de todos os
documentos lidos. Se, ainda assim, não for encontrado, a conclusão correta é "não localizado nos
documentos examinados", e isso só pode virar evidência de risco se os documentos lidos cobrirem
o conjunto disponível sem falhas de leitura relevantes. Caso haja arquivos ilegíveis, registre a
ressalva nas observações.

## 4. Leitura de PDFs, desenhos e planilhas

O script `extrair_documento.py` separa as páginas em: com texto, pouco texto, sem texto e com
imagem ou desenho, e gera PNGs das páginas que precisam de leitura visual.

- **Texto extraído não é leitura completa de uma prancha.** Para desenhos, abra o PNG e examine
  carimbo, notas gerais, legendas, cotas relevantes, fases de execução, interferências e
  observações. Se a resolução não permitir ler um detalhe, registre isso. Não deduza.
- **Páginas digitalizadas** (sem camada de texto) só contam como lidas se você abriu a imagem e
  conseguiu ler. Caso contrário, entram em `limitacoes` com o número das páginas.
- A fila de inspeção visual (`fila_inspecao_visual` no relatório de extração) já vem priorizada:
  páginas sem texto, pranchas, páginas com desenho ou imagem relevante e, por fim, páginas com pouco
  texto. Logotipos e cabeçalhos repetidos não entram nela (v1.2.1). Se o limite de imagens deixou
  páginas da fila sem PNG, gere-as com `renderizar_paginas.py` (nunca reextraindo o documento, o que
  desfaria a filtragem de matrizes), ou registre as páginas não examinadas.
- **Páginas**: use o número da página no arquivo PDF (1 = primeira página do arquivo). Se a
  numeração impressa for diferente, cite as duas ("p. 14 do PDF; folha 12 impressa"). Em DOCX use
  "item X" ou "§ n" (sem paginação fixa); em planilhas use "aba X, linha Y". Em arquivos dentro de
  ZIP, cite "DOC-XXXXX > nome_interno.pdf, p. N". Nunca invente página.
- Documento convertido de DOC para PDF: indique nas observações que a página se refere à versão
  convertida.
- Documentos muito grandes: leia o arquivo de texto em partes, com prioridade para índice,
  sumário, cronograma, prazos, condições de execução, condicionantes e especificações de
  serviços críticos. Registre em `documentos_lidos.observacao` se alguma parte foi apenas
  percorrida e não lida em detalhe.

Situação de leitura (`status_leitura`) por documento:
`integral` · `integral_com_inspecao_visual` · `parcial` (descreva o que faltou) ·
`somente_texto` (gráficos não examinados) · `falha`.

## 5. O que é um risco de prazo nesta pesquisa

Um risco é um **evento futuro e incerto** que, se ocorrer, pode **atrasar** a obra ou alguma de
suas etapas. Cada registro precisa de:

- **Evidência documental**: o que o documento diz, de forma fiel e resumida (trecho literal curto
  entre aspas ou paráfrase fiel). É o fato observado, não a interpretação. **Cada afirmação traz
  a sua fonte** ("DOC-XXXXX, p. N: …"). Quando a evidência combina mais de um documento, cada
  documento usado aparece no texto, em `documentos` e em `paginas`, e nenhum documento é citado sem
  ter sido usado.
- **Evento de risco**: o que pode acontecer. Redija como possibilidade futura ("Paralisação dos
  serviços de fundação por…", "Atraso na liberação de…", "Necessidade de readequação do projeto
  de…").
- **Causa ou condição**: a condição presente, demonstrada pela evidência, que torna o evento
  possível.
- **Consequência potencial**: efeito sobre o prazo (atraso de etapa, paralisação, retrabalho,
  aditivo de prazo, deslocamento do caminho crítico). Não quantifique em dias se o documento não
  der base.

Distinções importantes:
- Um **problema já ocorrido** ou uma **característica fixa** não é risco. Transforme-o no evento
  incerto que ele pode desencadear, ou não registre.
- Uma **lacuna documental** (por exemplo, ausência de sondagem) não é o risco em si. O risco é o
  que ela pode causar (por exemplo, a solução de fundação precisar de alteração durante a execução).
- Riscos genéricos, que valeriam para qualquer obra sem apoio nos documentos (como "chuvas podem
  atrasar a obra" sem nada no documento sobre período, sazonalidade ou serviços expostos), não
  devem ser registrados.
- Um mesmo evento com várias evidências deve virar **um** registro com vários documentos e páginas,
  não vários registros repetidos. Eventos diferentes com a mesma causa ficam em registros separados.
- Não há número mínimo ou máximo de riscos. A quantidade é a que os documentos sustentam.
  Os critérios abaixo restringem a fundamentação, não o tipo de risco: um risco de natureza
  inesperada, que não se parece com nenhum exemplo desta metodologia, deve ser registrado se
  passar no teste de suficiência.

### 5.1 Teste de suficiência (revisado na v1.2.1)

Identificar riscos é antecipar o que **pode** acontecer. Não se exige prova de que o evento vai
ocorrer, nem que os documentos o mencionem. Exige-se uma base concreta e um raciocínio técnico
explícito. Antes de registrar, confira a cadeia:

1. **Evidência (fato)**: uma condição concreta escrita ou desenhada em documento lido, com fonte e
   página. Só fatos documentais entram na evidência.
2. **Causa ou condição**: a condição documentada que torna o evento possível. Pode combinar a
   evidência com conhecimento técnico de engenharia (por exemplo, "escavação abaixo do nível
   d'água indicado na prancha"), desde que a parte documental esteja na evidência.
3. **Evento (possibilidade futura)**: um acontecimento incerto que a condição torna **tecnicamente
   plausível**, ligado a uma atividade, etapa ou providência que os documentos mostram existir nesta
   obra. Não é preciso demonstrar que ele é provável. Basta que a relação entre condição e evento
   seja coerente com a prática de engenharia.
4. **Consequência no prazo (mecanismo)**: qual etapa ou atividade de execução seria atrasada,
   paralisada ou prolongada, e por qual mecanismo (dependência, sequência, liberação, retrabalho,
   espera). "Pode atrasar a obra", sem mecanismo, não basta.

**Inferências são permitidas e devem ser explicitadas.** Quando um elo da cadeia (geralmente o
evento ou o mecanismo de atraso) vem de raciocínio técnico e não de texto do documento:
- escreva-o como possibilidade ("pode exigir", "caso…", "se…"), nunca como fato consumado;
- registre nas **observações** o que é inferência e em que se apoia, no formato
  "Inferência técnica: <o que foi inferido> com base em <condição documentada>";
- não coloque a inferência na evidência, que contém apenas o que os documentos dizem.

Não registre quando:
- não há condição documental concreta (risco genérico que valeria para qualquer obra);
- a cadeia depende de inventar características que os documentos não descrevem (ver 5.2);
- o mecanismo de atraso não pode ser descrito;
- um elo depende de informação que não foi possível ler (falha, página ilegível ou ocultada).
  Nesse caso, anote em `limitacoes`.

### 5.2 Limites de inferência (v1.2.0)

- **Ausência de documento ou informação.** A ausência, sozinha, não é evidência. Ela só sustenta
  um risco quando (a) a conferência cruzada (5.3) confirmou que a informação não está em nenhum
  documento lido e (b) existe um motivo documental para esperar essa informação: outro documento
  a menciona, exige ou pressupõe, ou uma atividade prevista depende dela de forma tecnicamente
  necessária. Escreva "não localizado no conjunto documental examinado", e não "não existe" ou
  "não foi elaborado". O estudo pode existir fora da pasta.
- **Condições contratuais.** Cláusulas padronizadas (sanções, prazos de pagamento, reajuste,
  regras de subcontratação, garantias, rito de medição) não são riscos por si. Uma cláusula só
  sustenta um risco quando, combinada a uma condição específica desta obra mostrada nos
  documentos, cria um mecanismo concreto de atraso na execução.
- **Planejamento.** Prazo curto, cronograma simplificado ou ausência de detalhamento do
  cronograma não são riscos por si. É preciso evidência documental de incompatibilidade, como
  sequência de atividades, quantidades, restrições de período ou dependências registradas nos
  documentos que não cabem no prazo previsto. Não calcule produtividade nem durações com dados que
  os documentos não fornecem.
- **Características técnicas.** Não atribua à obra características (tipo de solo, interferências,
  estado de estruturas existentes, restrições de acesso) que os documentos não descrevem.

### 5.3 Conferência cruzada (v1.2.0)

Antes de afirmar que falta algo (omissão) ou que dois documentos não batem (incompatibilidade):

1. Procure a informação em **todos** os documentos lidos, e não só no mais provável. Inclua
   anexos, planilhas, pranchas inspecionadas e cópias, com termos equivalentes (por exemplo,
   "sondagem", "SPT", "investigação geotécnica", "laudo").
2. Numa incompatibilidade, localize os dois lados com página e confirme que não se trata de
   revisão posterior, errata, versão substituída ou unidade diferente.
3. Registre a conferência nas **observações** do risco, no formato
   "Conferido em DOC-XXXXX, DOC-YYYYY…; não localizado" ou "Conferido em DOC-XXXXX p. N e
   DOC-YYYYY p. M". O validador exige esse registro quando a causa ou o evento tratam de ausência,
   omissão, divergência ou incompatibilidade.
4. Se houver documentos com falha de leitura ou páginas ocultadas que poderiam conter a
   informação, não conclua pela omissão: registre a limitação.

## 6. Categorias

Use exatamente uma destas quatro, pela **origem predominante** do evento:

- **Técnico** — origem no objeto técnico: requisitos, projeto, especificações, tecnologia,
  interfaces técnicas, condições físicas do local (subsolo, estrutura existente), qualidade e
  desempenho de soluções.
- **Gerenciamento** — origem na gestão do empreendimento: planejamento e cronograma, estimativas,
  recursos, organização, comunicação, coordenação entre equipes e frentes, controle, mobilização,
  fiscalização, processos internos da administração contratante.
- **Comercial** — origem nas relações contratuais e de mercado: termos e condições contratuais,
  contratação e licitação, desempenho de fornecedores e subcontratados, suprimentos, pagamentos e
  medições, relação com o contratado, disponibilidade de materiais no mercado.
- **Externo** — origem fora do controle do projeto: legislação e órgãos reguladores,
  licenciamentos e aprovações de terceiros, concessionárias, condições climáticas e ambientais,
  vizinhança e comunidade, condições do entorno, eventos de força maior.

Em caso de dúvida entre duas categorias, pergunte "onde nasce o evento?" e não "quem sofre o
efeito?". Justifique nas observações apenas quando a escolha não for óbvia.

## 7. Redação do registro

- Português técnico, objetivo e natural, em frases completas e curtas.
- Evite repetir a evidência dentro do evento, da causa e da consequência. Cada campo diz algo
  diferente.
- Evite encadear orações com ponto e vírgula. Prefira frases separadas.
- Use os termos dos documentos (nomes de serviços, ambientes, órgãos) para manter a rastreabilidade.
- **Observações**: só quando necessárias, por exemplo, ressalva de leitura parcial, divergência entre
  documentos, numeração de página impressa diferente, justificativa de categoria. Caso contrário,
  deixe vazio.

Exemplo de **forma** (conteúdo fictício, não reutilize como modelo de conteúdo):

| Campo | Exemplo |
|---|---|
| Documento(s) | DOC-90004; DOC-90005 |
| Página(s) | DOC-90004 p. 3; DOC-90005 p. 12 |
| Evidência | DOC-90004, p. 3: o memorial prevê fundação em estacas no bloco principal. DOC-90005, p. 12: o relatório de sondagem apresenta dois furos, ambos na área externa ao bloco principal. |
| Evento | Alteração da solução de fundação durante a execução. |
| Causa ou condição | Investigação geotécnica sem cobertura da área de implantação do bloco principal. |
| Consequência potencial | Paralisação das fundações até a revisão do projeto, com atraso das etapas seguintes. |
| Categoria | Técnico |
| Observações | Conferido em DOC-90004, DOC-90005 e DOC-90001 (planta de locação); nenhum outro furo localizado. |

## 8. Erros a evitar

- Inventar documento, página, trecho, quantitativo ou característica técnica.
- Usar conhecimento de outras obras, da internet ou de análises anteriores desta pesquisa
  (inclusive resultados de treinamento ao analisar uma obra, e resultados da avaliação final ou
  da análise manual da pesquisadora em qualquer momento).
- Concluir que um estudo não existe sem examinar o conteúdo de todos os documentos.
- Registrar risco sem condição documental concreta ou sem mecanismo de atraso (5.1).
- Apresentar inferência técnica como fato, ou omitir nas observações que um elo é inferência (5.1).
- Transformar cláusula padrão, prazo curto ou ausência isolada em risco sem mecanismo
  documentado (5.2).
- Citar documento na evidência sem listá-lo em `documentos` e `paginas`, ou o contrário.
- Ler ou usar matriz de riscos preenchida, inteira ou incorporada a outro documento.
- Registrar riscos só da fase de licitação ou sem efeito no prazo de execução.
- Tratar extração textual como leitura de desenho.
- Avaliar probabilidade, impacto ou propor resposta.
- Criar categorias novas ou usar subcategorias no campo Categoria.
