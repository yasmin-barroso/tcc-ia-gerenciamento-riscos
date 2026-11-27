# Formato do resultado intermediário por obra

Desde a v1.4.0 toda execução é uma rodada (R1, R2 ou R3), de treinamento ou de avaliação: ver
*Resultado de uma rodada (v1.4.0)*. O formato abaixo descreve os campos comuns e os resultados dos
experimentos TRE-01 a TRE-05 (histórico, em `00. Old`):

| Conjunto | Subpasta de controle (histórico) | Nome do arquivo |
|---|---|---|
| treinamento | `_treinamento_identificacao_riscos` (em `00. Old`) | `TREINO__TRE-NN__OBR-XXX__resultado__AAAAMMDDTHHMMSSZ__<status>.json` |
| avaliacao_final (formato AVF, nunca usado) | `_controle_identificacao_riscos` (em `00. Old`) | `AVALIACAO__AVF-NN__OBR-XXX__resultado__AAAAMMDDTHHMMSSZ__<status>.json` |

`<status>` ∈ `concluida` · `concluida_com_limitacoes` · `falha`. Conjunto, experimento, obra e
status estão no nome para que a retomada funcione só com a listagem da pasta, sem baixar os
arquivos. O validador confere se o nome corresponde ao conteúdo.

```json
{
  "versao_skill": "1.4.0",
  "conjunto": "treinamento",
  "experimento": "TRE-01",
  "id_obra": "OBR-007",
  "status": "concluida_com_limitacoes",
  "data_execucao": "2026-11-18T10:15:00Z",
  "modelo": "identificador do modelo, se disponível no contexto; senão \"não informado\"",
  "isolamento": "subagente | sequencial_mesmo_contexto",
  "pasta_conjunto_drive_id": "1TlxjA0e5VoPjmJWWy_xpMK326e6AEbRB",
  "pasta_obra_drive_id": "ID da pasta OBR-007 no Drive",
  "parametros": {
    "extracao_dpi": 110,
    "extracao_max_imagens": 40,
    "ferramentas": {"pdftoppm": true, "libreoffice": true, "leitura_de_imagens": true},
    "observacoes": ""
  },
  "congelamento": null,
  "documentos_lidos": [
    {
      "id_doc": "DOC-90000",
      "arquivo": "DOC-90000.xls",
      "drive_id": "ID do arquivo",
      "tipo_documental": "Planilha orçamentária (Projeto Básico)",
      "status_leitura": "integral",
      "observacao": "",
      "paginas_ignoradas": []
    },
    {
      "id_doc": "DOC-90001",
      "arquivo": "DOC-90001.pdf",
      "drive_id": "ID do arquivo",
      "tipo_documental": "Edital com anexos",
      "status_leitura": "parcial",
      "observacao": "páginas ocultadas por filtrar_matrizes.py não foram lidas",
      "paginas_ignoradas": [{"intervalo": "40-43", "motivo": "possível matriz de riscos (filtrar_matrizes.py)"}]
    }
  ],
  "documentos_com_falha": [
    {"id_doc": "DOC-90002", "arquivo": "DOC-90002.zip", "drive_id": "...", "tipo_documental": "",
     "motivo": "ZIP corrompido"}
  ],
  "documentos_excluidos": [
    {"id_doc": "", "arquivo": "Matriz de riscos.pdf", "motivo": "matriz de riscos preenchida (regra metodológica)"}
  ],
  "limitacoes": [
    "DOC-90003: páginas 15-22 digitalizadas com baixa resolução; não foi possível ler as notas das pranchas"
  ],
  "riscos": [
    {
      "seq": 1,
      "documentos": "DOC-90003; DOC-90000",
      "paginas": "DOC-90003 p. 4; DOC-90000 aba Orçamento, linha 57",
      "evidencia": "...",
      "evento": "...",
      "causa": "...",
      "consequencia": "...",
      "categoria": "Técnico",
      "observacoes": ""
    }
  ]
}
```

Campos introduzidos na v1.1.0:
- `conjunto`: `treinamento` ou `avaliacao_final`. A obra precisa pertencer ao conjunto em
  `config_amostra.json`.
- `experimento`: `TRE-NN` (treinamento) ou `AVF-NN` (avaliação final, formato anterior à v1.3.0;
  desde a v1.3.0 as obras de avaliação só são processadas nas rodadas formais).
- `pasta_conjunto_drive_id`: ID da pasta de entrada do conjunto ("01. Treinamento" ou "02. Análise").
- `parametros`: valores efetivamente usados na extração e ferramentas disponíveis. Na avaliação
  final devem ser os mesmos para as quatro obras.
- `congelamento`: `null` no treinamento. Na avaliação final, é obrigatório:
  `{"versao": "X.Y.Z", "sha256_global": "<do CONGELAMENTO.json>", "congelada_em": "...", "aprovacao": "..."}`.
  O `versao` precisa ser igual a `versao_skill`.

Campo introduzido na v1.2.0:
- `documentos_lidos[].paginas_ignoradas`: lista de `{"intervalo": "N" | "N-M", "motivo": "..."}` com
  as páginas (ou `"aba X"`/`"§ n"`) ocultadas por `filtrar_matrizes.py` ou interrompidas por conter
  matriz de riscos. Essas páginas contam como **não lidas**. Lista vazia quando nada foi ocultado.

Na v1.2.1, uma entrada de `paginas_ignoradas` pode ter `"parcial": true` (página com só um trecho
oculto pelo filtro). Ela pode ser citada (o validador apenas avisa), desde que a citação venha do
trecho preservado. Páginas sem `"parcial"` não podem ser citadas.

Regras de fundamentação verificadas pelo validador em resultados com `versao_skill` ≥ 1.2.0
(resultados de versões anteriores, como o TRE-01, continuam validados pelas regras da sua versão):
- todo `DOC-XXXXX` citado em `evidencia` ou `paginas` precisa estar em `documentos`;
- com mais de um documento, cada documento de `documentos` precisa ter localização em `paginas`;
- nenhuma página citada em `paginas` pode estar em `paginas_ignoradas` do mesmo documento;
- se `causa` ou `evento` tratam de ausência, omissão, divergência ou incompatibilidade,
  `observacoes` precisa registrar a conferência cruzada ("Conferido em DOC-…, DOC-…").

Regras (inalteradas da v1.0.0):
- `seq` é a ordem local (1, 2, 3…). O ID definitivo (`TR-NNN` no treinamento, `<R>-OBR-XXX-NN`
  nas rodadas formais) é atribuído só na consolidação.
- `documentos` deve citar IDs que constem em `documentos_lidos` (o validador verifica).
- Arquivo dentro de ZIP: nome interno em `arquivo` (`"DOC-90002.zip > PRANCHA_01.pdf"`). Em `id_doc`,
  use o `id_doc` de `extraido/mapa_arquivos.json` (v1.5.1: o ID próprio do arquivo interno, se o nome
  tiver um; senão, o do ZIP).
- v1.5.0: `arquivo` usa sempre o nome canônico de `extraido/mapa_arquivos.json`. Isso vale para o
  título do arquivo, inclusive dos que vêm de subpasta do Drive, e para o arquivo interno de ZIP no
  formato acima. Cada nome canônico tem SHA-256 próprio, registrado na consolidação. Documento lido
  fora do mapa gera aviso de controle.
- v1.5.1: o nome canônico é o **caminho completo** relativo à pasta da obra (`"DOC-00009/ETP.pdf"`;
  arquivo da raiz: só o título; ZIP em subpasta: `"DOC-00070/x.zip > pasta/y.pdf"`). Cada entrada do
  `mapa_arquivos.json` tem `arquivo`, `caminho`, `titulo`, `id_origem`, `id_doc_proprio`, `id_doc`,
  `sha256`, `bytes`, `origem` (`raiz`, `subpasta` ou `zip`) e `destino_extracao`. Arquivos internos
  de ZIP têm também `zip` e `caminho_no_zip`. Nome canônico repetido interrompe a preparação
  (código 3). Na consolidação, os originais são comparados entre rodadas pelo caminho completo.
- v1.5.0: `parametros` = `{"extracao_dpi": 110, "extracao_dpi_grafico": 200, "extracao_max_imagens": 40}`.
  Os parâmetros efetivos (resolução de cada imagem entregue, registro e SHA-256) são verificados na
  consolidação (`verificar_parametros.py`) e ficam em `verificacao_parametros` na `_DADOS`.
  Treinamento: desvio vira aviso de controle. Avaliação: desvio bloqueia a consolidação.
- `documentos_com_falha` não vazio implica status `concluida_com_limitacoes` (ou `falha`).
- Quantidade de riscos = `len(riscos)`. Não há campo separado, para evitar divergência.
- Sem campos de probabilidade, impacto, criticidade ou resposta.

## Resultados legados (v1.0.0)

Resultados sem `conjunto`, como `TESTE_OBR-022__resultado__20261117T200349Z__concluida_com_limitacoes.json`
(piloto da v1.0.0, hoje em `00. Old`), continuam válidos como registro histórico. O
validador os marca como LEGADO. Eles nunca entram na avaliação final e só entram numa consolidação
de treinamento com `--incluir-legado`, a pedido da pesquisadora. Não os renomeie nem mova.

# Resultado de uma rodada (v1.4.0)

Nome temporário, gravado pelo subagente na pasta local da obra:
`RODADA__<R>__OBR-XXX__resultado__AAAAMMDDTHHMMSSZ__<status>.json` (`<R>` = `R1`, `R2` ou `R3`).
Não é enviado ao Drive: `rodada.py consolidar` o incorpora inteiro à aba `_DADOS` da planilha da
sua rodada. Os campos de risco e as regras de fundamentação não mudam. Campos de controle:

```json
{
  "versao_skill": "1.4.0",
  "rodada": "R1",
  "conjunto": "treinamento",
  "id_obra": "OBR-007",
  "modelo": "identificador informado no prompt",
  "isolamento": "subagente",
  "pasta_conjunto_drive_id": "1TlxjA0e5VoPjmJWWy_xpMK326e6AEbRB",
  "pasta_obra_drive_id": "ID da pasta OBR-007",
  "parametros": {"extracao_dpi": 110, "extracao_max_imagens": 40},
  "impressao_skill": {"versao": "1.4.0", "sha256_global": "<SHA-256 da skill que executou>"},
  "congelamento": null,
  "prompt": {"sha256_modelo": "<64 hex>", "sha256_renderizado": "<64 hex>"}
}
```

- Sem `experimento`. `conjunto` precisa ser o da obra em `config_amostra.json`.
- `parametros` iguais a `rodadas_formais.parametros`; `prompt` com os hashes de `montar_prompt.py`.
- `impressao_skill`: obrigatório. Na consolidação precisa ser igual à skill instalada; é o que
  distingue calibrações no treinamento.
- `congelamento`: `null` no treinamento com skill em calibração; obrigatório na avaliação, igual ao
  `CONGELAMENTO.json`, e então o `modelo` precisa ser o `modelo_rodadas` do congelamento.
- Falha técnica (`rodada.py falha`): `status` `falha` e `falha_tecnica` `{tipo, etapa, motivo}`.
  Antes do subagente: `isolamento` `nao_iniciada` e `prompt` vazio.

## Aba `_DADOS` das planilhas finais (uma por conjunto e rodada, v1.4.1)

Aba muito oculta (*veryHidden*). `A1` = `identificacao-planilha-rodada/1`, `B1` = SHA-256 do JSON, e de
`A2` em diante o JSON em blocos de até 30.000 caracteres. Se o hash não conferir, os scripts
recusam a planilha.

```json
{"formato": "identificacao-planilha-rodada/1", "conjunto": "avaliacao_final", "rodada": "R1",
 "arquivo": "Avaliacao_R1.xlsx", "obras": ["OBR-004", "OBR-009", "OBR-011", "OBR-015"],
 "parametros": {"extracao_dpi": 110, "extracao_max_imagens": 40}, "modelo_fixado": "…",
 "congelamento": {"versao": "…", "sha256_global": "…", "congelada_em": "…", "aprovacao": "…", "modelo_rodadas": "…"},
 "prompt_sha256_modelo": "…  (só avaliação)", "criada_em": "…", "atualizada_em": "…", "encerrada": false,
 "execucoes": {"OBR-004|R1": {"arquivo_resultado": "RODADA__R1__OBR-004__resultado__…json",
                              "sha256_resultado": "…", "resultado": {"…": "resultado completo"},
                              "filtragem": {"…": "controle_filtragem.json (sem texto)"},
                              "originais": [{"arquivo": "DOC-00001.pdf", "sha256": "…", "bytes": 123}],
                              "prompt_campos": {"OBRA": "OBR-004", "…": "…"},
                              "controle_modelo": {"fixado": "…", "sessao": "…", "servido_antes": "…", "servido_depois": "…"},
                              "tentativa": 1, "falha_definitiva": false, "substituiu": [], "consolidado_em": "…"}},
 "tentativas_com_falha": [{"obra": "…", "rodada": "R2", "sha256_skill": "…", "falha_tecnica": {"…": "…"}, "…": "…"}],
 "substituidas": [{"obra": "…", "rodada": "R1", "versao_skill": "…", "execucao": {"…": "…"}}]}
```

As abas visíveis são sempre geradas a partir deste JSON e do modelo Excel
(`scripts/planilha_modelo.py`). O ID do risco é `<R>-OBR-XXX-NN`, com `NN` na ordem de `seq`.
`substituidas` só existe no treinamento (calibrações).

# Registro de filtragem (v1.2.1)

`<PREFIXO>__<EXP>__OBR-XXX__filtragem__AAAAMMDDTHHMMSSZ.json`, na subpasta de controle do conjunto
(treinamento). Nas rodadas, o mesmo conteúdo vai para a `_DADOS` e as regiões aparecem na aba
`RASTREABILIDADE`.
É a cópia de `extraido/controle_filtragem.json` produzida por `filtrar_matrizes.py`. Para cada
documento e região ocultada, traz início e fim (página e linha), motivo, linhas e caracteres
ocultados e o SHA-256 do trecho, além das páginas total ou parcialmente ocultas, das imagens
apagadas e das ambiguidades. **Não contém texto dos documentos.** Serve para a pesquisadora
conferir a filtragem abrindo os originais nas páginas indicadas. Não é lido pelo identificador.

```json
{"versao_filtro": "1.2.1", "status": "ok", "documentos": [{"arquivo_texto": "DOC-90001/DOC-90001__texto.txt",
  "regioes_ocultadas": [{"id": 1, "motivo": "título de matriz", "inicio": {"bloco": "PÁGINA 40", "linha": 512},
    "fim": {"bloco": "fim do documento", "linha": 640}, "linhas_ocultadas": 110, "caracteres_ocultados": 9312,
    "sha256_trecho": "…"}],
  "paginas_totalmente_ocultas": [41, 42], "paginas_parcialmente_ocultas": [40], "ambiguidades": []}]}
```

# Decisões manuais do filtro (v1.2.2)

`decisoes_filtro.json`, na raiz da skill. Faz parte da impressão digital da versão, então registrar
uma decisão gera uma nova versão. Cada decisão resolve uma única região em dúvida:

```json
{"decisoes": [{"id": "DM-NNN", "obra": "OBR-XXX", "conjunto": "treinamento",
  "documento": "DOC-XXXXX", "bloco_inicio": "PÁGINA 12", "linha_inicio": 303, "linhas": 22,
  "sha256_trecho": "<64 hex do registro de filtragem>", "decisao": "liberar | ocultar",
  "conteudo_conferido": "…", "justificativa": "…", "decidido_por": "…", "data": "AAAA-MM-DD",
  "origem": "<registro de filtragem de onde veio o hash>"}]}
```

Regras:
- A decisão só é aplicada se obra, conjunto, documento, `bloco_inicio` e `sha256_trecho` coincidirem
  exatamente com a região. Basta um texto diferente para ela não valer, e a dúvida volta a
  interromper a obra.
- Só regiões em dúvida são afetadas. Matrizes identificadas sem dúvida nunca são liberadas.
- No registro de filtragem, `decisoes_aplicadas`/`decisoes_nao_aplicadas` (geral) e
  `decisoes_manuais_aplicadas`/`decisoes_manuais_ignoradas` (por documento) mostram o que foi usado.

# Registro de congelamento

O congelamento (versão, SHA-256, data, aprovação e modelo) fica no bloco da aba
`CONTROLE_EXECUCOES` e na `_DADOS` da planilha de avaliação. `rodada.py consolidar` e
`rodada.py consistencia` conferem que as 12 execuções usaram o mesmo.

# Inventário local da obra

`/tmp/identificacao_riscos/<conjunto>/OBR-XXX/inventario.json`:

```json
{"conjunto": "treinamento", "id_obra": "OBR-007", "pasta_obra_drive_id": "...",
 "total_arquivos": 12, "subpastas": 1,
 "documentos": [{"id_doc": "DOC-90000", "arquivo": "DOC-90000.xls", "drive_id": "...",
                 "mime": "...", "tamanho_drive": 131072, "subpasta": "raiz"}],
 "exclusoes_por_nome": [{"arquivo": "...", "motivo": "..."}]}
```
