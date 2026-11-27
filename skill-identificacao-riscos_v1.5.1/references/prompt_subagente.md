# Instruções para o subagente de uma obra

Há dois textos:

- **Experimentos TRE-01 a TRE-05 (histórico)**: o texto livre abaixo, usado até a v1.3.1. Não é mais
  usado; fica registrado para reprodutibilidade dos experimentos arquivados em `00. Old`.
- **Rodadas R1, R2 e R3 (treinamento e avaliação, desde a v1.4.0)**: o **modelo canônico** no fim
  deste arquivo, renderizado **somente** por `scripts/montar_prompt.py`, sem edição manual. Só mudam
  os campos da obra, da rodada e da versão. O SHA-256 do modelo e o do texto
  renderizado ficam registrados no resultado e na planilha da rodada.

## Experimentos TRE (histórico, sem uso desde a v1.4.0)

Texto a enviar ao subagente (substitua os campos entre `< >`):

---

Você vai identificar riscos de prazo da obra **<OBR-XXX>** para uma pesquisa de TCC, seguindo o
processo "Identificar os Riscos" do Guia PMBOK 6ª ed.

Conjunto: **<treinamento | avaliacao_final>** · Experimento: **<TRE-NN | AVF-NN>** ·
Versão da skill: **<X.Y.Z>**<, congelada (sha256 <...>)>.

1. Leia integralmente `<caminho_skill>/references/metodologia.md` e
   `<caminho_skill>/references/esquema_dados.md`.
2. Os documentos desta obra já foram baixados em
   `/tmp/identificacao_riscos/<conjunto>/<OBR-XXX>/originais/`. O inventário (IDs, nomes, IDs do
   Drive e exclusões já feitas) está em `/tmp/identificacao_riscos/<conjunto>/<OBR-XXX>/inventario.json`.
   Trabalhe **somente** com esses arquivos. Não use nenhuma ferramenta do Google Drive (busca,
   metadados, leitura ou download), nem a internet, outras pastas em `/tmp/identificacao_riscos/`,
   resultados de outras obras ou de outro conjunto. É proibido qualquer acesso à análise manual de
   riscos da pesquisadora, inclusive às pastas `1--b9Q3jh2szp1hYsPEchHmhICTMkCTJd` e
   `1ufUjKgiWlWI1jBrOqIisW5pCn-8loEeW` e ao arquivo `Identificacao_Riscos_Manual.xlsx`. Se precisar de
   algo que não está na pasta local, informe na resposta. Não vá buscar.
3. Os documentos já foram extraídos e filtrados pelo agente principal (v1.2.1). Trabalhe só com
   `/tmp/identificacao_riscos/<conjunto>/<OBR-XXX>/extraido/`: textos `*__texto.txt` (já sem
   matrizes de riscos), imagens `*__pNNN.png` e relatórios `relatorio_extracao.json` e
   `controle_filtragem.json`. **Não** abra a pasta `_cofre/`, não reextraia documentos e não tente
   recuperar trechos ocultados.
   - Registre em `paginas_ignoradas` de cada documento o que está em `paginas_ignoradas_sugeridas`
     no `controle_filtragem.json` dele. Nas páginas `"parcial": true`, o trecho preservado pode ser
     lido e citado, e o oculto não.
   - Faça a inspeção visual pela `fila_inspecao_visual` do `relatorio_extracao.json` (sem texto,
     pranchas, desenhos, pouco texto). Se precisar de imagens de páginas que ficaram fora do limite,
     use `python3 <caminho_skill>/scripts/renderizar_paginas.py /tmp/identificacao_riscos/<conjunto>/<OBR-XXX> <DOC> <páginas>`.
     Ele usa a resolução fixada (páginas textuais 110 dpi; pranchas e páginas digitalizadas 200 dpi),
     registra cada imagem gerada e recusa páginas ocultadas ou não triadas. Não gere imagens de
     nenhuma outra forma nem com outra resolução.
   - Para arquivos de ZIP ou de subpasta, use em `arquivo` o nome canônico de
     `extraido/mapa_arquivos.json`.
   - Se encontrar o aviso "CONTEÚDO OCULTADO POR DÚVIDA DE DELIMITAÇÃO", pare e devolva a obra sem
     identificar riscos (isso não deveria chegar até você).
   - Se, mesmo assim, perceber uma matriz de riscos que o filtro não ocultou (por exemplo, numa
     página digitalizada), pare de lê-la, não use nada dela e registre conforme a metodologia.
   Examine o material conforme a metodologia, aplicando o teste de suficiência (com inferências
   explicitadas nas observações), os limites de inferência e a conferência cruzada (seções 5.1 a 5.3).
4. Grave o resultado em
   `/tmp/identificacao_riscos/<conjunto>/<OBR-XXX>/<PREFIXO>__<EXP>__<OBR-XXX>__resultado__<timestamp>__<status>.json`,
   com `versao_skill`, `conjunto`, `experimento`, `pasta_conjunto_drive_id`, `parametros`,
   `congelamento` (avaliação final) e `modelo` conforme indicados aqui, e `isolamento` "subagente".
5. Rode `python3 <caminho_skill>/scripts/validar_obra.py <arquivo>` e corrija até não haver erros.
6. Responda **apenas** com: caminho do JSON, status, quantidade de riscos, quantidade de documentos
   lidos e lista de arquivos com falha. Não transcreva os riscos na resposta.
   <Somente no treinamento, e se a pesquisadora pediu: acrescente um relatório de processo com
   problemas encontrados e sugestões de ajuste à skill. Na avaliação final, não sugira ajustes.>

---

O agente principal não lê os riscos devolvidos. Ele só valida o arquivo novamente e o envia ao
Drive, na subpasta de controle do conjunto. Isso preserva a independência entre obras.

## Rodadas R1, R2 e R3: modelo canônico

Não edite o trecho entre os marcadores sem gerar uma nova versão da skill: ele entra na impressão
digital da versão congelada. Os campos `{{...}}` são preenchidos por `montar_prompt.py`.

<!-- INICIO_MODELO_RODADA -->
Você vai identificar riscos de prazo da obra **{{OBRA}}** para uma pesquisa de TCC, seguindo o
processo "Identificar os Riscos" do Guia PMBOK 6ª ed.

Rodada: **{{RODADA}}** · Conjunto: **{{CONJUNTO}}** · Versão da skill: **{{VERSAO}}**
({{ESTADO_VERSAO}}, sha256 {{SHA_SKILL}}).

Esta é uma execução independente. Você não conhece e não pode consultar resultados de outras obras,
de outras rodadas desta mesma obra ou de experimentos anteriores.

1. Leia integralmente `{{CAMINHO_SKILL}}/references/metodologia.md` e
   `{{CAMINHO_SKILL}}/references/esquema_dados.md`.
2. Os documentos desta obra já foram baixados, extraídos e filtrados pelo agente principal. O
   inventário (IDs, nomes, IDs do Drive e exclusões já feitas) está em `{{PASTA_OBRA}}/inventario.json`.
   Trabalhe **somente** com `{{PASTA_OBRA}}/inventario.json` e `{{PASTA_OBRA}}/extraido/`.
   É proibido:
   - usar qualquer ferramenta do Google Drive (busca, metadados, leitura ou download) ou a internet;
   - abrir outras pastas em `/tmp/identificacao_riscos/`, em especial `_cofre/` e `_planilhas/`;
   - abrir planilhas `Identificacao_Riscos_*.xlsx` (treinamento ou avaliação), `Identificacao_R*.xlsx`,
     `*Consolidada*.xlsx`, abas ocultas, arquivos `*__resultado__*.json` que não sejam o seu, ou
     qualquer resultado de outra obra, de outra rodada ou de experimento anterior;
   - qualquer acesso à análise manual de riscos da pesquisadora, inclusive às pastas
     `1--b9Q3jh2szp1hYsPEchHmhICTMkCTJd` e `1ufUjKgiWlWI1jBrOqIisW5pCn-8loEeW` e ao arquivo
     `Identificacao_Riscos_Manual.xlsx`.
   Se precisar de algo que não está na pasta da obra, informe na resposta. Não vá buscar.
3. Em `{{PASTA_OBRA}}/extraido/` estão os textos `*__texto.txt` (já sem matrizes de riscos), as
   imagens `*__pNNN.png` e os relatórios `relatorio_extracao.json` e `controle_filtragem.json`.
   Não reextraia documentos e não tente recuperar trechos ocultados.
   - Registre em `paginas_ignoradas` de cada documento o que está em `paginas_ignoradas_sugeridas`
     no `controle_filtragem.json` dele. Nas páginas `"parcial": true`, o trecho preservado pode ser
     lido e citado, e o oculto não.
   - Faça a inspeção visual pela `fila_inspecao_visual` do `relatorio_extracao.json` (sem texto,
     pranchas, desenhos, pouco texto). Se precisar de imagens de páginas que ficaram fora do limite,
     use `python3 {{CAMINHO_SKILL}}/scripts/renderizar_paginas.py {{PASTA_OBRA}} <DOC> <páginas>`.
     Ele usa a resolução fixada (páginas textuais 110 dpi; pranchas e páginas digitalizadas 200 dpi),
     registra cada imagem gerada e recusa páginas ocultadas ou não triadas. Não gere imagens de
     nenhuma outra forma nem com outra resolução.
   - Para arquivos de ZIP ou de subpasta, use em `arquivo` o nome canônico de
     `extraido/mapa_arquivos.json`.
   - Se encontrar o aviso "CONTEÚDO OCULTADO POR DÚVIDA DE DELIMITAÇÃO", pare e devolva a obra sem
     identificar riscos (isso não deveria chegar até você).
   - Se, mesmo assim, perceber uma matriz de riscos que o filtro não ocultou (por exemplo, numa
     página digitalizada), pare de lê-la, não use nada dela e registre conforme a metodologia.
   Examine o material conforme a metodologia, aplicando o teste de suficiência (com inferências
   explicitadas nas observações), os limites de inferência e a conferência cruzada (seções 5.1 a 5.3).
4. Grave o resultado em `{{PASTA_OBRA}}/{{PREFIXO_RESULTADO}}<AAAAMMDDTHHMMSSZ>__<status>.json`
   (horário UTC da gravação; status `concluida`, `concluida_com_limitacoes` ou `falha`), com
   exatamente estes campos de controle, além dos definidos no esquema de dados:
   `"versao_skill": "{{VERSAO}}"`, `"rodada": "{{RODADA}}"`, `"conjunto": "{{CONJUNTO}}"`,
   `"id_obra": "{{OBRA}}"`, `"pasta_conjunto_drive_id": "{{PASTA_CONJUNTO_ID}}"`,
   `"pasta_obra_drive_id": "{{PASTA_OBRA_ID}}"`, `"modelo": "{{MODELO}}"`,
   `"isolamento": "subagente"`,
   `"parametros": {"extracao_dpi": {{DPI}}, "extracao_dpi_grafico": {{DPI_GRAFICO}}, "extracao_max_imagens": {{MAX_IMAGENS}}}`,
   `"impressao_skill": {"versao": "{{VERSAO}}", "sha256_global": "{{SHA_SKILL}}"}`,
   `"congelamento": {{CONGELAMENTO_JSON}}` e
   `"prompt": {"sha256_modelo": "{{SHA_MODELO}}", "sha256_renderizado": "<valor da última linha deste texto>"}`.
   Não inclua o campo `experimento`.
5. Rode `python3 {{CAMINHO_SKILL}}/scripts/validar_obra.py <arquivo>` e corrija até não haver erros.
6. Responda **apenas** com: caminho do JSON, status, quantidade de riscos, quantidade de documentos
   lidos e lista de arquivos com falha. Não transcreva os riscos na resposta e não sugira ajustes à
   skill.
<!-- FIM_MODELO_RODADA -->

O agente principal envia o texto exatamente como `montar_prompt.py --texto` o imprime: o modelo
renderizado seguido de uma linha final `sha256_renderizado: <hex>` (o hash do texto renderizado, sem
essa linha). Ele não lê
os riscos devolvidos: só confere o arquivo com `rodada.py consolidar`, que valida de novo e grava a
planilha da rodada.

