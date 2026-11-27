# Operações no Google Drive

As ferramentas do conector do Google Drive (nomes podem variar: `search_files`,
`get_file_metadata`, `read_file_content`, `download_file_content`, `create_file`, `trash_file`).

## Regras obrigatórias de toda chamada ao Drive (v1.1.1)

1. **Escopo**: toda busca (`search_files`) contém `parentId = '<ID>'` ou `'<ID>' in ancestors`,
   com `<ID>` da lista de pastas autorizadas do `SKILL.md` (ou de uma subpasta de obra encontrada
   dentro delas). Não existe busca sem esse filtro. `list_recent_files`, buscas em
   "Compartilhados comigo" e buscas por `fullText` sem escopo são proibidas.
2. **Sem trechos**: toda chamada de `search_files` e de `get_file_metadata` usa
   `excludeContentSnippets: true` (nunca `snippetVerbosity`). Sem isso a ferramenta devolve um
   trecho do conteúdo de cada arquivo listado.
3. **Lista de bloqueio**: os IDs de `acesso_proibido` (`config_amostra.json` e `SKILL.md`) nunca são
   usados em nenhuma chamada. Se algum deles aparecer num resultado, interrompa e informe.
4. `download_file_content` só recebe IDs de arquivos que vieram de uma busca com escopo
   autorizado e que fazem parte do inventário da obra (ou da subpasta de controle do conjunto).
   `read_file_content` não é usado em documentos de obra (v1.2.0, ver *Download*).

Modelo de chamada:

```
search_files(query="'<ID_AUTORIZADO>' in ancestors and trashed = false and ...",
             excludeContentSnippets=true, pageSize=100)
get_file_metadata(fileId="<ID>", excludeContentSnippets=true)
```

## Escopo por conjunto

| Conjunto da obra | Pasta de entrada permitida (`<ID_CONJUNTO>`) | Planilha final (raiz da saída) |
|---|---|---|
| Treinamento | `1TlxjA0e5VoPjmJWWy_xpMK326e6AEbRB` ("01. Treinamento") | `Treinamento_R1.xlsx`, `Treinamento_R2.xlsx`, `Treinamento_R3.xlsx` |
| Avaliação (só com a skill congelada) | `17xQ7EYO4syKdYow1NQhPbJxIIZA5LUBi` ("02. Análise") | `Avaliacao_R1.xlsx`, `Avaliacao_R2.xlsx`, `Avaliacao_R3.xlsx` |

- Toda busca de documentos usa o `<ID_CONJUNTO>` da obra em processamento, nunca a pasta raiz
  `1Eq1MOpeR0tzmoZXyH-JxNZPJnywTVDw2`. Assim uma obra de outro conjunto não aparece nem por engano.
- A pasta raiz só é consultada no modo Consulta (verificação da amostra) e apenas para listar os
  **títulos e IDs de pastas**, com
  `parentId = '1Eq1MOpeR0tzmoZXyH-JxNZPJnywTVDw2' and mimeType = 'application/vnd.google-apps.folder' and trashed = false`
  e `excludeContentSnippets: true`, sem abrir arquivos.
- Nunca grave resultado de um conjunto na planilha do outro (`rodada.py` recusa).

## Busca e paginação

- **Inclua sempre `and trashed = false`** em todas as buscas: o conector também devolve itens da
  lixeira, e um resultado descartado não pode contar como obra concluída.

- Arquivos de uma obra (inclusive subpastas), com `excludeContentSnippets: true`:
  `'<ID_PASTA_OBRA>' in ancestors and mimeType != 'application/vnd.google-apps.folder' and trashed = false`
- Pasta da obra, com `excludeContentSnippets: true`: `title = 'OBR-007' and mimeType = 'application/vnd.google-apps.folder' and parentId = '<ID_CONJUNTO>' and trashed = false`
- Use `excludeContentSnippets: true` em todas as buscas e consultas de metadados (regra 2 acima),
  não apenas no inventário.
- A API costuma devolver poucas linhas por página mesmo com `pageSize` alto. **Repita a busca com
  `pageToken` até não haver `nextPageToken`.** Inventário sem paginação completa é inventário
  incompleto. Remova duplicatas por `id`.
- Confira o total de arquivos do inventário antes de baixar e registre-o.

## Download

- `download_file_content` salva o arquivo localmente (o resultado informa o caminho) ou devolve
  base64. Nesse caso, decodifique para arquivo com Python. Copie para
  `/tmp/identificacao_riscos/<conjunto>/OBR-XXX/originais/<titulo>`.
- Arquivos Google nativos (Docs/Sheets): use `exportMimeType` PDF ou XLSX.
- Se o download falhar (tamanho, tempo), registre o arquivo em `documentos_com_falha` com o
  motivo. Desde a v1.2.0, **não** use `read_file_content` como alternativa para documentos de
  obra: o texto chegaria direto ao contexto, sem passar por `filtrar_matrizes.py`, e poderia
  conter uma matriz de riscos incorporada.

## Escrita (somente pasta de saída)

- Só se gravam na raiz da saída as seis planilhas finais (conjunto × rodada) e o ZIP da versão em uso. Resultados JSON,
  registros de filtragem e lotes não são enviados: ficam na aba `_DADOS` das planilhas.
- XLSX: `create_file` com `contentMimeType:
  application/vnd.openxmlformats-officedocument.spreadsheetml.sheet`,
  `disableConversionToGoogleType: true`, `parentId` = pasta de saída e conteúdo por referência de
  arquivo (`sha256:<hash>:<caminho absoluto>`). Arquivos em `/tmp` não são aceitos: copie antes
  para o scratchpad.
- O conector **não sobrescreve conteúdo**: a planilha é enviada como arquivo novo e, após
  confirmação, a versão anterior de mesmo título **na raiz da saída** vai para a lixeira
  (`trash_file`). Nunca use `trash_file` em outro lugar.
- O histórico (ZIPs antigos, TRE-01 a TRE-05 na antiga `_treinamento_identificacao_riscos`,
  piloto `TESTE_*`, antiga `_controle_identificacao_riscos`) está em `00. Old`. Não grave, mova,
  renomeie nem apague nada ali. A única operação permitida é receber, por movimentação
  (`update_file` com `parentId`), o ZIP da versão substituída da skill.
- Depois de cada envio, confirme com uma busca por `parentId` (com `excludeContentSnippets: true`)
  que o arquivo aparece.

## Estrutura da pasta de saída (v1.4.1)

```
04. Resultados Análise Claude/
├── 00. Old/                                 arquivo morto (sem uso operacional)
├── identificacao-riscos-vX.Y.Z.zip          pacote da versão em uso
├── Treinamento_R1.xlsx / _R2 / _R3          16 obras cada, uma rodada por planilha (quando existirem)
└── Avaliacao_R1.xlsx / _R2 / _R3            4 obras cada, só depois do congelamento
```

Buscas operacionais usam sempre `parentId` da raiz da saída, nunca `in ancestors` da saída, para
não alcançar `00. Old`.

## Planilhas finais

Só o **agente principal** faz estas operações, e nunca enquanto um subagente estiver trabalhando.

- Localizar: `title = '<nome da planilha>' and parentId = '1qbiXYs_j3jHqJKPu88aOdInfNzulFxqR' and trashed = false`,
  com `excludeContentSnippets: true`. Mais de um arquivo com o mesmo título: pare e informe (um
  envio anterior pode não ter terminado a troca de versões).
- Baixar com `download_file_content` e copiar **somente** para `/tmp/identificacao_riscos/_planilhas/`.
  Não use `read_file_content` nessas planilhas: a aba `_DADOS` contém os resultados completos.
- As planilhas das outras rodadas só são baixadas no passo de consolidação, depois que o subagente
  terminou, e só para a conferência de códigos de verificação.
- Antes de preparar uma obra e de lançar o subagente, apague `_planilhas/` (o
  `rodada.py verificar-isolamento` recusa se houver qualquer arquivo ali).
- Enviar a nova versão: copie de `_planilhas/` para o scratchpad, envie, confirme e só então mande
  a versão anterior à lixeira. Apague a cópia do scratchpad e `_planilhas/`.
- A planilha não pode ser convertida para Planilhas Google: a conversão descarta a aba muito oculta
  `_DADOS`, as tabelas dinâmicas e a retomada.
- Uma planilha de avaliação **encerrada** não é mais baixada: a pesquisadora preenche nela a
  `COMPARACAO_MANUAL`, que a skill nunca lê.

## Teste de conectividade (modo Teste)

1. Metadados das duas pastas (`excludeContentSnippets: true`) e listagem das subpastas de entrada (com paginação).
2. Download de **um** arquivo pequeno do conjunto de **treinamento** e execução de `extrair_documento.py` sobre ele,
   apenas para verificar o diagnóstico de formato. Não interprete o conteúdo nem registre riscos.
3. Criação de `TESTE_CONECTIVIDADE__<timestamp>.json` na raiz da saída com as ferramentas
   disponíveis e o resultado de cada verificação; confirmar e enviá-lo à lixeira.

## Verificação da amostra (modo Consulta, só metadados)

1. Liste as pastas `OBR-*` com `parentId = '<ID_CONJUNTO>' and mimeType = 'application/vnd.google-apps.folder' and trashed = false`
   e `excludeContentSnippets: true`, para cada conjunto.
2. Compare com as listas de `config_amostra.json`: obras faltantes, sobrando ou presentes nos dois
   conjuntos.
3. Opcionalmente, liste os arquivos (só metadados, `excludeContentSnippets: true`, escopo em cada
   pasta de conjunto) e procure o mesmo título `DOC-XXXXX` ou o mesmo
   par tamanho + tipo MIME em conjuntos diferentes. O conector não informa checksum, então
   coincidência de tamanho é só indício.
4. Relate as divergências. Não mova, renomeie nem apague nada para resolvê-las.

## Retomada

Use `rodada.py planejar --conjunto <c> --rodada <R> --planilha <arquivo>` (ver *Fluxo das rodadas*
no `SKILL.md`). A fila sai da `_DADOS` da planilha da rodada; não há listagem de pasta de controle.
