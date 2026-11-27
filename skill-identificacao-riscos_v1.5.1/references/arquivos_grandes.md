# Arquivos acima do limite de download (v1.5.0; atualizado na v1.5.1)

> **v1.5.1:** nenhum arquivo da avaliação final usa mais a divisão e remontagem. A pesquisadora
> enviou ao Drive versões comprimidas dos dois PDFs acima de 10 MB, fixadas por metadados em
> `config_amostra.json` (`rodadas_formais.arquivos_fixados`); veja a seção *Versões comprimidas
> fixadas*, no fim. O procedimento abaixo fica disponível para um eventual arquivo novo acima do
> limite, mas não é usado nas obras de avaliação.

O conector do Google Drive não baixa arquivos com mais de 10 MB (10.485.760 bytes) e não informa
hash dos arquivos, só o tamanho. Esses arquivos são preparados pela pesquisadora no próprio computador,
por divisão binária sem perda, com manifesto de rastreabilidade. O original nunca é substituído,
alterado ou movido.

## Por que divisão binária

- O arquivo é cortado em pedaços de bytes consecutivos (9 MB cada). Nada é recomprimido,
  convertido ou reprocessado.
- Na skill, `remontar_arquivo.py` junta os pedaços e confere três coisas:
  1. o SHA-256 de cada parte;
  2. o tamanho do original no manifesto, que precisa ser igual ao tamanho do original no Drive;
  3. o SHA-256 do arquivo remontado, que precisa ser igual ao do original.
- O arquivo remontado é idêntico ao original byte a byte. Por isso conteúdo, legibilidade e
  numeração de páginas ficam preservados, e a rastreabilidade se faz pelo SHA-256 do original.
- Vale para qualquer formato: PDF, ZIP, DWG etc. Um ZIP remontado é tratado como um ZIP baixado
  normalmente (extração segura e SHA-256 de cada arquivo interno).

## Procedimento da pesquisadora

Requisito: Python 3.8 ou superior. Não há bibliotecas adicionais.

1. Baixe o original do Drive para o computador, pelo navegador. Não altere nem renomeie o arquivo.
2. Copie `dividir_arquivo.py` (pasta `scripts/` da skill) para a mesma pasta do arquivo.
3. No terminal, dentro dessa pasta (Windows: `py` em vez de `python3`):
   ```
   python3 dividir_arquivo.py DOC-00036.pdf
   ```
   O script cria `DOC-00036.pdf__partes/` com `DOC-00036.pdf.part001.bin`, `…part002.bin` e
   `DOC-00036.pdf__manifesto.json`, e mostra o SHA-256 do original.
4. No Drive, dentro da pasta de resultados, crie uma única vez a pasta
   `_arquivos_grandes/<conjunto>/<OBR-XXX>/` (conjunto `avaliacao` ou `treinamento`).
5. Envie para lá a pasta `DOC-00036.pdf__partes` inteira, com as partes e o manifesto.
   - Não envie para a pasta de entrada da obra.
   - Não apague o original.
6. Apague a cópia local, se quiser. O original no Drive continua sendo a referência.

## Preparação na skill (agente principal ou subagente de preparação)

1. **Inventário da obra.** O arquivo com `tamanho_drive` acima de 10.485.760 vai para
   `arquivos_grandes` no `inventario.json`, com título, `drive_id` e tamanho do Drive.
2. **Busca das partes.** Procure a pasta `<título>__partes` em
   `_arquivos_grandes/<conjunto>/<OBR-XXX>/`, por metadados e com `excludeContentSnippets: true`.
   - Se ela não existir, registre o arquivo em `falhas_download` com o motivo "acima de 10 MB; partes
     não preparadas".
3. **Download.** Baixe o manifesto e as partes (cada parte tem menos de 10 MB) para
   `OBR-XXX/originais/_partes/<título>/`.
4. **Remontagem.** Rode:
   ```
   python3 -I <skill>/scripts/remontar_arquivo.py OBR-XXX/originais/_partes/<título> OBR-XXX/originais \
       --tamanho-drive <tamanho_drive do original> --nome-drive "<título do original>"
   ```
   - Código 0: o arquivo remontado é gravado em `originais/` com o nome do original. Guarde o JSON
     impresso no `inventario.json`, em `remontados`.
   - Código 3: o arquivo não é usado. Registre em `falhas_download` o motivo impresso (parte
     corrompida, tamanho divergente etc.).
5. **Limpeza.** Mova `originais/_partes/` para fora de `originais/`, por exemplo para
   `_cofre/OBR-XXX/partes/`, antes de rodar `preparar_obra.py`. Ele recusa a obra se
   `originais/_partes` existir.
6. **Registro.** A obra segue normalmente, e o SHA-256 do original entra em RASTREABILIDADE.
   Em avaliação, a remontagem é uma etapa de preparação documental: não abre nem examina conteúdo.

## Versões comprimidas fixadas (v1.5.1)

Metadados conferidos no Drive em 21/11/2026, sem abrir conteúdo:

| Obra | Usar (versão comprimida) | Bytes | ID no Drive | Substitui (original preservado) | Bytes do original |
|---|---|---|---|---|---|
| OBR-011 | `DOC-00036_compressed.pdf` | 3.597.585 | `1K-oDPq_BT_9zpdDbjLmZwmKzK97OJcoL` | `DOC-00036.pdf` | 11.567.853 |
| OBR-015 | `DOC-00070/Projeto Sondagem e outros_compressed.pdf` | 7.670.154 | `1uiIQE4q7lyUSTkoCISGtjUZBICKSCc-P` | `DOC-00070/Projeto Sondagem e outros.pdf` | 15.076.333 |

SHA-256 fixados, calculados pela pesquisadora no próprio computador e registrados em 21/11/2026:

- OBR-011 `DOC-00036_compressed.pdf`: `7163d388ffec0abb6ecc35095bd1a3e0e5a50f5c40f9caa17ed5ff323769b6dd`
- OBR-015 `Projeto Sondagem e outros_compressed.pdf`: `3aeca5ff85b000703963daf0d286120b275d1e32a8622cba8abda2b1377b6e62`

Na avaliação, o SHA-256 é recalculado sobre o arquivo baixado, antes da extração e da identificação.
Valor diferente do fixado interrompe a obra.

- Baixe só a versão comprimida e grave-a em `originais/` no caminho da tabela (subpasta incluída).
- O original não é baixado, alterado, movido nem excluído. Registre-o em `documentos_excluidos` com o
  motivo "substituído pela versão comprimida `<caminho>` (acima do limite de download)".
- `preparar_obra.py` confere caminho, tamanho e, quando fixado, SHA-256. Divergência: código 3.
- `rodada.py consolidar` exige, na avaliação, tamanho e SHA-256 iguais aos fixados, e compara os
  SHA-256 de todos os originais entre R1, R2 e R3. Assim as três rodadas usam exatamente o mesmo arquivo.
- **SHA-256:** o Drive não informa hash, e baixar documentos da avaliação antes do congelamento é
  proibido. Por isso o SHA-256 de cada versão comprimida é calculado pela pesquisadora no próprio
  computador e registrado em `config_amostra.json` antes do congelamento. Por exemplo:
  Windows `certutil -hashfile "DOC-00036_compressed.pdf" SHA256`; macOS/Linux
  `shasum -a 256 "DOC-00036_compressed.pdf"`. `congelar_versao.py` recusa o congelamento enquanto
  algum arquivo fixado estiver sem SHA-256.
- Limitação: a versão comprimida não é idêntica ao original, e suas imagens podem ter resolução menor.
  Sem abrir o conteúdo, não dá para confirmar que a paginação é a mesma. Os riscos citam a página da
  versão comprimida.

## Limitação registrada

A skill não consegue obter do Drive o hash do original. O vínculo é feito por três elementos: o
SHA-256 calculado no computador da pesquisadora (manifesto), o tamanho idêntico ao do Drive e o
título idêntico ao do Drive. Uma divergência de tamanho ou de título bloqueia a remontagem.
