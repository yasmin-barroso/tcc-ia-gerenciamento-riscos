# identificacao-riscos 1.5.0 — mudanças em relação à 1.4.1

Aprovada pela pesquisadora para preparar o congelamento da versão da avaliação final. É uma mudança
técnica e mínima.

- **O que não muda:** a metodologia (`references/metodologia.md`) e os critérios de identificação.
- **O que continua igual:**
  - a separação entre treinamento e avaliação;
  - o isolamento das execuções e a independência das três rodadas;
  - o bloqueio da identificação manual;
  - as seis planilhas;
  - a consolidação.
- **O que fica preservado:**
  - a 1.4.1, em `versoes/identificacao-riscos-1.4.1`;
  - as 48 execuções de treinamento e as três planilhas, sem nenhuma alteração.

## 1. Triagem por OCR e segunda varredura do filtro (matrizes digitalizadas)

- **`scripts/triagem_ocr.py` (novo)**
  - Verificação do ambiente (tesseract com português, pdftoppm, pypdf, Pillow, numpy), com
    autoteste de OCR.
  - OCR por página (TSV, com confiança). Tabelas e páginas com pouco texto ganham uma segunda
    passagem em modo esparso.
  - Detecção de grade de tabela, com remoção de ruído.
  - Classificação das páginas não textuais:
    - `legivel`: média de confiança de pelo menos 60 com 15 palavras ou mais, ou pelo menos 20 palavras
      lidas com confiança de 80 ou mais. O filtro decide pelo texto do OCR.
    - `nao_verificavel` (ocultada por precaução): grade de tabela ou indício de matriz no texto lido
      (probabilidade, mitigação, alocação, severidade, "matriz de", ou "risco" com níveis ou
      impacto) sem leitura confiável, ou página digitalizada quase sem texto lido.
    - Entregues, com limitação registrada:
      - `em_branco`;
      - `pouco_texto` (pouco texto lido com confiança, sem grade);
      - `imagem_complementar` (página com camada de texto nativa, sem grade);
      - `desenho_ilegivel` (prancha de grande formato sem grade);
      - `ilegivel_sem_indicio` (digitalizada com texto suficiente lido, sem grade e sem vocabulário de
        matriz).
  - Tempo-limite de 180 s por página e `OMP_THREAD_LIMIT=1`.
- **`scripts/extrair_documento.py`**
  - OCR de toda página da fila visual (sem texto, prancha, gráfica, pouco texto) e de toda imagem
    avulsa, independente do limite de imagens. O resultado vai para `<nome>__ocr.txt`.
  - `triagem_ocr` registrado por página em `relatorio_extracao.json`.
- **`scripts/filtrar_matrizes.py` (filtro 1.5.0)**
  - Passa a filtrar também o texto do OCR. Página ocultada em qualquer das fontes perde a imagem.
  - Página `nao_verificavel` é ocultada inteira. Se ela já tem uma matriz confirmada, a ocultação
    conta como matriz, não como precaução.
  - Falha ou falta de triagem numa página não textual interrompe a obra (código 3).
  - **Segunda varredura**, só sobre o que ficou visível. Ela oculta apenas estrutura:
    - (S1) estrutura tabular de matriz ou escala de riscos no bloco: linhas tabulares com
      vocabulário forte, níveis e "risco" ou "probabilidade";
    - (S2) título de análise de riscos (vocabulário ampliado, como "riscos e medidas", "análise de
      riscos" ou "escala de impacto") seguido de conteúdo tabular;
    - (S3) resíduo tabular de matriz no mesmo bloco ou na tabela vizinha de um trecho ocultado.

    Título de análise de riscos seguido só de texto corrido e menções em texto corrido **continuam
    visíveis** (referências técnicas legítimas).
  - **Opção A:**
    - região em dúvida, região da varredura e página não verificável são ocultadas por precaução,
      com o aviso "CONTEÚDO OCULTADO POR PRECAUÇÃO", e registradas como limitação
      (`paginas_ignoradas_sugeridas`, `ocultacoes_conservadoras`);
    - a obra só é interrompida se as páginas conservadoras passarem de 30% das páginas do documento
      (`limite_ocultacao_conservadora`). Documento sem paginação usa a fração de linhas;
    - página coberta por matriz confirmada não conta para o limite.
  - Região aberta só pela estrutura (sem título) termina na página seguinte em texto corrido sem
    vocabulário de matriz. No texto do OCR, a continuação exige vocabulário forte ou níveis.
  - No texto do OCR, título reconhecido com tolerância (por exemplo, "APÊNDICE | - MATRIZ…").
  - Regiões sem linha ocultada deixam de ser registradas.
  - Decisões manuais: aplicadas antes da varredura, e os trechos liberados não são reavaliados.
    Também valem para regiões da varredura.
  - Controle por documento em `controle_filtragem__<prefixo>.json`, mais o
    `controle_filtragem.json` da pasta, por compatibilidade.
- **Segunda varredura no DOCX**: as regras de estrutura e de resíduo valem só para páginas, tabelas e
  abas. O corpo de um DOCX não é tratado como um único bloco.
- **`decisoes_filtro.json`**: descrição atualizada para a opção A, e três decisões novas da
  pesquisadora, com os SHA-256 calculados pelo filtro 1.5.0:
  - DM-004 (DOC-00017, OBR-005, região que começa na p. 77, 108 linhas): ocultar;
  - DM-005 (DOC-00017, região que começa na p. 80, 17 linhas): ocultar;
  - DM-006 (DOC-00081, OBR-017, p. 20, 9 linhas): liberar (critérios e práticas de sustentabilidade).
  - DM-001 a DM-003 continuam válidas e aplicadas.

## 2. Arquivos acima de 10 MB

- **`scripts/dividir_arquivo.py` (novo)**: roda no computador da pesquisadora, só com a biblioteca
  padrão do Python. Faz divisão binária sem perda em partes de 9 MB e gera um manifesto com o
  SHA-256 do original e de cada parte. O original não é tocado.
- **`scripts/remontar_arquivo.py` (novo)**: confere manifesto, ordem, SHA-256 das partes, tamanho
  igual ao do Drive, título e SHA-256 do arquivo remontado, que fica idêntico ao original. Qualquer
  divergência dá código 3.
- **`references/arquivos_grandes.md` (novo)**: o procedimento, mais os dois arquivos da avaliação
  que exigem preparação (DOC-00036.pdf da OBR-011 e DOC-00070.zip da OBR-015).
- **`preparar_obra.py`**: recusa `originais/_partes`.

## 3. Resolução fixa e registro dos parâmetros efetivos

- **`config_amostra.json`**:
  - `parametros` = `extracao_dpi` 110 (textual), `extracao_dpi_grafico` 200 (prancha ou página
    digitalizada), `extracao_max_imagens` 40;
  - `parametros_por_versao` (resultados até a 1.4.1 continuam validados com os dois parâmetros
    antigos);
  - `triagem_ocr`;
  - `versao_skill` 1.5.0.
- **`extrair_documento.py`**:
  - classe de cada página (`classe_pagina`: textual ou gráfica) e resolução de cada imagem;
  - registro (página, dpi, SHA-256).
- **`renderizar_paginas.py`**:
  - não aceita mais `--dpi`; a resolução vem da classe da página;
  - recusa páginas ocultadas, não verificáveis ou sem triagem;
  - registra cada imagem no registro de renderizações do cofre.
- **`scripts/verificar_parametros.py` (novo)**:
  - confere os parâmetros da preparação;
  - confere o registro e o SHA-256 de cada imagem em `extraido/`;
  - calcula a resolução efetiva de cada imagem (pixels × tamanho da página no PDF original),
    com 2% de tolerância;
  - confere a ausência de texto de OCR em `extraido/`.
- **`rodada.py consolidar`**:
  - roda `verificar_parametros` e grava `verificacao_parametros` na `_DADOS`;
  - treinamento: o desvio vira aviso de controle;
  - **avaliação: o desvio bloqueia a consolidação**.
- **`rodada.py`**: arquivos de treinamento anteriores, sem `extracao_dpi_grafico`, continuam válidos
  se os parâmetros que registram coincidem. Na avaliação, a igualdade tem de ser exata.
- **`validar_obra.py`**: parâmetros exigidos conforme a versão do resultado.
- **Prompt canônico (`references/prompt_subagente.md`)**: só mudanças operacionais.
  - `extracao_dpi_grafico` no campo `parametros`;
  - instrução de não gerar imagens por outro meio nem com outra resolução;
  - uso do nome canônico de `mapa_arquivos.json`;
  - a parte metodológica do prompt não muda;
  - `montar_prompt.py` preenche `{{DPI_GRAFICO}}`.

## 4. Hashes individuais de arquivos de ZIP e de subpastas

- **`extrair_documento.py`**: SHA-256 de cada arquivo (inclusive de cada arquivo interno de ZIP) e
  nome canônico `"<zip> > <caminho interno>"`.
- **`preparar_obra.py`**: processa subpastas de `originais/` e grava `extraido/mapa_arquivos.json`
  (nome canônico, id_doc, SHA-256, bytes, origem: raiz, subpasta ou zip).
- **`rodada.py`**:
  - `_originais` inclui os arquivos de subpastas e os arquivos internos de ZIP, cada um com SHA-256
    próprio, na RASTREABILIDADE;
  - documento lido fora do mapa gera aviso de controle.
- **`references/esquema_dados.md`**: regra do nome canônico e dos parâmetros.

## 5. Preparação e ambiente

- **`preparar_obra.py`**:
  - verifica o OCR primeiro (código 4 se ausente ou não confiável);
  - move os textos de OCR para o cofre, porque nunca vão para o identificador;
  - grava o manifesto de `extraido/` e o registro de renderizações no cofre;
  - faz a **verificação de entrega**: nenhuma imagem de página ocultada, não verificável ou sem
    triagem, e nenhum texto de OCR em `extraido/`. Qualquer falha dá código 3.
- O ambiente precisa de `tesseract-ocr` e `tesseract-ocr-por` (apt). Um script de configuração do
  ambiente instala os dois. Sem eles, a preparação para com código 4.

## 6. Documentação

- `SKILL.md`: versão, parâmetros, opção A, códigos 3 e 4, arquivos grandes.
- `references/esquema_dados.md` e `references/arquivos_grandes.md`.

## 7. Impressão digital

O SHA-256 global inclui este arquivo, por isso não é registrado aqui. Ele é calculado por
`comum.impressao_digital()`, registrado em cada execução e fixado no congelamento.
O modelo de prompt canônico muda em relação à 1.4.1, por causa de `extracao_dpi_grafico` e das duas
instruções operacionais.
