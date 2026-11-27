# identificacao-riscos 1.5.1 — mudanças em relação à 1.5.0

Correções técnicas pedidas pela pesquisadora para preparar o congelamento da avaliação final.

- **O que não muda:**
  - a metodologia (`references/metodologia.md`) e os critérios de identificação;
  - o prompt canônico (`references/prompt_subagente.md`);
  - os parâmetros de extração (110/200 dpi, 40 imagens);
  - o filtro de matrizes, exceto a regra de página em branco da triagem por OCR;
  - as planilhas e o gerador de planilhas (`planilha_modelo.py`, idêntico ao da 1.5.0);
  - o isolamento das execuções, a independência das rodadas e o bloqueio da análise manual.
- **O que fica preservado:**
  - as 48 execuções de treinamento e as três planilhas de treinamento, sem alteração;
  - os registros de originais da 1.5.0, que continuam comparáveis com os da 1.5.1.

## 1. Colisão de arquivos com o mesmo nome-base

- **`extrair_documento.py`:**
  - `destinos_unicos()`: cada arquivo tem pasta de extração própria. Nome-base repetido na mesma
    pasta, com extensões diferentes, usa `<nome>__<extensão>`;
  - nomes que só diferem em maiúsculas são recusados;
  - destino já ocupado: código 3, nada é gravado;
  - ZIP: cada arquivo interno tem pasta própria, com o caminho interno preservado. Nomes internos
    repetidos fazem o ZIP inteiro ser recusado.
- **`preparar_obra.py`:**
  - confere se o relatório de cada pasta descreve o seu arquivo;
  - qualquer colisão interrompe a obra com código 3, nunca com sobrescrita silenciosa.
- **Mapa de originais e verificação de parâmetros:** passam a ser indexados pela pasta de extração,
  e não pelo nome-base, que era ambíguo entre subpastas.
  - `preparar_obra.py`: `mapa_documento_original`;
  - `verificar_parametros.py` e `renderizar_paginas.py`: `renderizar_paginas.py` aceita a pasta
    completa ou o nome curto, quando ele não é ambíguo.
- **Registro de renderizações:** a imagem de arquivo interno de ZIP passa a ser registrada na pasta
  do próprio arquivo. Na 1.5.0, ela ficava sem registro, e na avaliação isso bloquearia a
  consolidação por desvio de parâmetros.

## 2. Triagem por OCR: grade de tabela nunca é página em branco

- **`triagem_ocr.py`:**
  - nova medida `tinta_clara`, com o mesmo limiar da detecção de grade (< 200);
  - `em_branco` exige: sem grade, sem palavra lida, `tinta` < 0,002 e `tinta_clara` < 0,002;
  - página com grade segue para a regra da grade (`nao_verificavel`, ocultada por precaução).

## 3. Identificação inequívoca dos arquivos

- **`mapa_arquivos.json`** (`versao_mapa` 1.5.1):
  - nome canônico = caminho completo (arquivo interno de ZIP: `"<caminho do ZIP> > <caminho interno>"`);
  - campos `id_origem`, `id_doc_proprio`, `id_doc`, `sha256` individual, `titulo` e
    `destino_extracao`;
  - nome canônico repetido ou ausência de SHA-256: código 3.
- **`rodada.py`:**
  - os originais registrados na consolidação levam caminho completo e IDs;
  - a comparação entre rodadas usa o caminho completo, então homônimos em pastas diferentes não se
    confundem.
- **`references/esquema_dados.md`:**
  - `id_doc` de arquivo interno de ZIP = `id_doc` do mapa (ID próprio, se houver);
  - descrição do mapa.

## 4. Versões comprimidas fixadas (avaliação)

- **`config_amostra.json` → `rodadas_formais.arquivos_fixados`:** OBR-011 `DOC-00036_compressed.pdf`
  e OBR-015 `DOC-00070/Projeto Sondagem e outros_compressed.pdf`, com ID no Drive, tamanho, data de
  modificação, etag e o original que cada um substitui.
  - Os metadados foram conferidos no Drive sem abrir conteúdo. Os dois estão abaixo de 10 MB.
  - O `sha256` de cada um, calculado pela pesquisadora no próprio computador, foi registrado em 21/11/2026.
- **`preparar_obra.py`:** logo após o download e antes da extração e da identificação, confere caminho,
  tamanho e SHA-256 e grava o resultado em `preparacao.json`. Divergência ou SHA-256 ausente: código 3.
- **`rodada.py consolidar`:** na avaliação, exige tamanho e SHA-256 fixados. Somado à comparação dos
  originais entre R1, R2 e R3, garante o mesmo arquivo nas três rodadas.
- **`congelar_versao.py`:** recusa o congelamento enquanto faltar o SHA-256 de algum arquivo fixado.
- **Originais e duplicatas:**
  - os originais acima de 10 MB continuam no Drive e são registrados como substituídos;
  - duplicatas aparentes não são excluídas (`SKILL.md`, `references/arquivos_grandes.md`).
- **Divisão e remontagem:** os scripts continuam na skill, mas nenhuma obra de avaliação os usa.

## 5. Versão

- `SKILL.md` e `config_amostra.json`: 1.5.1.
- `preparar_obra.py`: `versao_preparacao` 1.5.1.
