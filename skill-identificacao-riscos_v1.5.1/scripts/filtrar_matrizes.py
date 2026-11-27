#!/usr/bin/env python3
"""
Oculta matrizes de riscos preenchidas ANTES de qualquer leitura (v1.2.1).

Uso (executado pelo AGENTE PRINCIPAL, logo após extrair_documento.py, antes de entregar a pasta
ao subagente identificador):
    python filtrar_matrizes.py <pasta_extraida_da_obra>

Códigos de saída:
    0  filtragem concluída sem dúvidas de delimitação;
    3  DÚVIDA de delimitação (ver "ambiguidades" no relatório): o trecho duvidoso foi ocultado por
       precaução, mas a obra NÃO deve ser entregue ao subagente. Interrompa e informe a pesquisadora.

Como funciona (sem exibir conteúdo):
  * Início de matriz:
      - TÍTULO: linha curta com forma de título ("ANEXO XIV – MATRIZ DE RISCOS", "CLÁUSULA SEXTA – DA
        MATRIZ DE RISCOS", "4. MATRIZ DE ALOCAÇÃO DE RISCOS", "MAPA DE RISCOS"...). Menções em texto
        corrido ("conforme a matriz de riscos anexa...") e linhas de sumário não disparam.
      - ESTRUTURA: página, tabela ou aba com vocabulário típico de matriz (probabilidade, impacto,
        alocação, mitigação, contratante/contratada, níveis rara/possível/provável...), mesmo sem título.
  * Fim de matriz: o próximo título de outra seção (anexo, apêndice, cláusula, capítulo, seção
    numerada seguida de texto corrido, título de DOCX) ou o fim do documento/aba. Páginas de
    continuação são ocultadas SEM depender da palavra "risco".
  * Dúvida: se uma página de continuação não tem vocabulário de matriz, é texto corrido e não começa
    com um título, não é possível saber onde a matriz terminou: o trecho é ocultado e a execução
    sai com código 3. Estrutura parcial (vocabulário médio, sem título) também gera dúvida.
  * Granularidade: oculta-se por LINHA. O que vem antes do título e depois do fim da matriz é
    preservado. Imagens (PNG) de páginas com qualquer trecho oculto são apagadas.

Decisões manuais (v1.2.2): uma região EM DÚVIDA pode ser resolvida por decisão da pesquisadora,
registrada em decisoes_filtro.json (raiz da skill), com obra, conjunto, documento, bloco de início e
SHA-256 exato do trecho. "liberar" devolve o trecho ao texto; "ocultar" o mantém oculto como matriz.
A decisão só vale se TODOS esses campos coincidirem; não se aplica a matrizes identificadas (sem
dúvida) nem a outras obras. Dúvidas sem decisão continuam interrompendo (código 3).

Controle (sem conteúdo): controle_filtragem.json na pasta raiz e em cada pasta de documento, com
documento, início e fim (página e linha), linhas e caracteres ocultados, motivo, SHA-256 do trecho
ocultado, imagens apagadas, páginas total/parcialmente ocultadas e a sugestão de paginas_ignoradas.
O texto ocultado não é guardado em lugar nenhum.
"""
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

AVISO = "[CONTEÚDO OCULTADO: matriz de riscos — não ler nem usar]"
# v1.5.0 (opção A): região suspeita ou de delimitação incerta é ocultada por precaução e a execução
# segue; a ocultação é registrada como limitação. O aviso de interrupção só existe em material que
# nunca chega ao identificador (o preparar_obra.py interrompe antes).
AVISO_PRECAUCAO = "[CONTEÚDO OCULTADO POR PRECAUÇÃO: possível matriz ou análise de riscos preexistente — não ler nem usar]"
AVISO_DUVIDA = "[CONTEÚDO OCULTADO POR DÚVIDA DE DELIMITAÇÃO — execução deve ser interrompida]"
VERSAO_FILTRO = "1.5.0"


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


RE_MARCADOR = re.compile(r"^\[(PÁGINA \d+|ABA [^\]]+|TABELA \d+|LINHA \d+|PARÁGRAFO \d+[^\]]*)\]\s?")
RE_SUMARIO = re.compile(r"(\.{3,}|…{2,}|_{3,}|\s{3,})\s*\d+\s*$")
RE_TEMA = re.compile(r"(matriz\s+de\s+(alocacao\s+(de\s+)?)?riscos?|matriz\s+de\s+alocacao|mapa\s+de\s+riscos?|"
                     r"registro\s+de\s+riscos?|quadro\s+de\s+riscos?|tabela\s+de\s+riscos?|"
                     r"identificacao\s+(de|dos)\s+riscos?|matriz\s+de\s+responsabilidades?\s+(por|de)\s+riscos?)")
RE_PREFIXO = re.compile(r"^(anexo\s+([ivxlcdm\d]+[a-z]?|[a-z]|unico)\b|apendice\s+([ivxlcdm\d]+|[a-z]|unico)\b|clausula\s+[a-z\d]+(\s+[a-z]+)?|"
                        r"capitulo\s+[ivxlcdm\d]+|secao\s+[ivxlcdm\d]+|item\s+\d+(\.\d+)*|quadro\s*\d*|tabela\s*\d*|"
                        r"\d+(\.\d+)*)\s*[-–—:.)]?\s*")
RE_INICIO_SECAO = re.compile(r"^(anexo\s+([ivxlcdm\d]+|[a-z]|unico)\b|apendice\s+([ivxlcdm\d]+|[a-z]|unico)\b|clausula\s+\w+|capitulo\s+\w+|"
                             r"titulo\s+[ivxlcdm\d]+|secao\s+\w+|parte\s+[ivxlcdm\d]+)\b")
RE_NUMERADA = re.compile(r"^\d+(\.\d+)*\s*[-–—.)]\s*\S")  # exige pontuação após o número ("5.", "4.1 –")
NIVEIS = ["rara", "improvavel", "possivel", "provavel", "quase certo", "alta", "media", "baixa", "alto", "medio",
          "baixo", "compartilhad"]
VOCAB = ["probabilidade", "impacto", "alocacao", "mitigac", "responsav", "severidade", "tratamento",
         "contratante", "contratada", "rara", "improvavel", "possivel", "provavel", "quase certo",
         "descricao do risco", "evento de risco", "categoria do risco", "nivel de risco", "consequencia",
         "medida preventiva", "medidas preventivas", "acao preventiva", "acoes preventivas", "plano de acao",
         "compartilhad", "materializa", "riscos"]
VOCAB_FORTE = ["probabilidade", "impacto", "alocacao", "mitigac", "materializa"]


RE_ESTRUTURAL = re.compile(r"^\[(PÁGINA \d+|ABA [^\]]+|TABELA \d+)\]\s*$")

# v1.5.0 — segunda varredura (só estrutura; menção em texto corrido não dispara)
RE_TEMA_AMPLO = re.compile(r"(riscos?\s+e\s+(medidas|acoes|respostas|controles)|analise\s+(de|dos)\s+riscos?|"
                           r"avaliacao\s+(de|dos)\s+riscos?|mapeamento\s+(de|dos)\s+riscos?|riscos?\s+identificados|"
                           r"gestao\s+(de|dos)\s+riscos?|gerenciamento\s+(de|dos)\s+riscos?|"
                           r"escala\s+(de|da|do)\s+(probabilidade|impacto|severidade|risco)|"
                           r"matriz\s+(de|da)\s+(probabilidade|impacto|criticidade|severidade)|"
                           r"classificacao\s+(de|dos)\s+riscos?|plano\s+de\s+(gestao|gerenciamento|resposta|tratamento)\s+(de|a|aos|dos)\s+riscos?|"
                           r"^riscos?$)")


def estrutural(ln: str) -> bool:
    return RE_ESTRUTURAL.match(ln.strip()) is not None


def maiusculas(t: str) -> float:
    letras = [c for c in t if c.isalpha()]
    return sum(c.isupper() for c in letras) / len(letras) if letras else 0.0


def texto_util(ln: str) -> str:
    return RE_MARCADOR.sub("", ln).strip()


MODO_OCR = False  # v1.5.0: texto vindo do OCR (nunca entregue ao identificador): título reconhecido com tolerância


def eh_titulo_matriz(ln: str, anterior: str) -> bool:
    t = texto_util(ln)
    n = norm(t)
    if not n or len(n) > 100 or RE_SUMARIO.search(t):
        return False
    if MODO_OCR and maiusculas(t) >= 0.6 and RE_TEMA.search(n):
        # OCR troca "I" por "|" e quebra prefixos ("APÊNDICE | - MATRIZ..."): basta o tema numa linha curta em maiúsculas
        return True
    # Sumário sem pontilhado: número de página no fim desta linha e da anterior
    if re.search(r"\s\d{1,3}\s*$", t) and re.search(r"\s\d{1,3}\s*$", texto_util(anterior)):
        return False
    resto = RE_PREFIXO.sub("", n, count=1)
    resto = re.sub(r"^(d[aoe]s?\s+)", "", resto)
    m = RE_TEMA.match(resto)
    if not m:
        return False
    cauda = resto[m.end():].strip()
    if len(cauda) > 50 or re.search(r"[,;]|\bque\b|\bdever|\bser[aá]?\b|\bconforme\b|\bsera\b", cauda):
        return False
    if t.rstrip().endswith((",", ";")) or (cauda and t.rstrip().endswith(".") and maiusculas(t) < 0.6):
        return False
    forte = maiusculas(t) >= 0.6 or RE_PREFIXO.match(n) is not None or "| heading" in norm(ln) or "| titulo" in norm(ln)
    # Em minúsculas, só vale como título se começar um parágrafo (linha anterior encerrada ou marcador).
    inicio_paragrafo = (not anterior.strip()) or RE_MARCADOR.match(anterior.strip()) is not None or \
        anterior.strip().endswith((".", ":", "!", "?"))
    return forte or (len(t) <= 60 and inicio_paragrafo)


def pontuacao(texto: str) -> tuple:
    n = norm(texto)
    distintos = {v for v in VOCAB if v in n}
    fortes = {v for v in VOCAB_FORTE if v in n}
    alocacao = ("contratante" in n and "contratada" in n)
    return len(distintos), len(fortes), alocacao


def pontuacao_tabular(linhas) -> int:
    """Vocabulário de matriz contado só em linhas curtas ou tabulares (texto corrido não conta)."""
    alvo = [texto_util(x) for x in linhas if texto_util(x) and not estrutural(x)]
    tab = [x for x in alvo if "|" in x or len(x.split()) <= 12 or maiusculas(x) >= 0.6]
    return pontuacao("\n".join(tab))[0]


def eh_estrutura_matriz(texto: str) -> str | None:
    """'sim' para estrutura clara de matriz; 'duvida' para estrutura parcial; None caso contrário."""
    d, f, aloc = pontuacao(texto)
    if f >= 2 and d >= 4 and (aloc or "riscos" in norm(texto) or f >= 3):
        return "sim"
    if f >= 2 and d >= 3:
        return "duvida"
    return None


def prosa(linhas) -> float:
    uteis = [texto_util(x) for x in linhas if texto_util(x)]
    if not uteis:
        return 0.0
    longas = [x for x in uteis if len(x.split()) >= 10 and maiusculas(x) < 0.5]
    return len(longas) / len(uteis)


def _numero(n: str):
    m = re.match(r"^(\d+(?:\.\d+)*)", n)
    return tuple(int(x) for x in m.group(1).split(".")) if m else None


def eh_terminador(linhas, k: int, reg: dict | None = None, topo_pagina: bool = False) -> bool:
    """Título de uma nova seção que encerra a matriz (v1.2.1, regras dependentes da origem da matriz)."""
    ln = linhas[k]
    t = texto_util(ln)
    n = norm(t)
    if not n or len(n) > 110 or RE_TEMA.search(n):
        return False
    if "| heading" in norm(ln) or "| titulo" in norm(ln):
        return True
    d, f, aloc = pontuacao(t)
    palavras = set(re.findall(r"[a-z]+", n))
    if aloc or f or any(v in palavras or (" " in v and v in n) for v in NIVEIS):
        return False
    if RE_INICIO_SECAO.match(n) and (maiusculas(t) >= 0.5 or len(n.split()) >= 2):
        return True
    prox = [x for x in linhas[k + 1:k + 6] if texto_util(x) and not estrutural(x)]
    prox_txt = [texto_util(x) for x in prox]
    seguido_de_prosa = any(len(x.split()) >= 10 and maiusculas(x) < 0.5 for x in prox_txt[:3])
    sem_vocab_adiante = pontuacao_tabular(prox) == 0
    num = _numero(n) if RE_NUMERADA.match(n) else None
    if num and maiusculas(t) >= 0.6 and len(n.split()) >= 2:
        nt = (reg or {}).get("numero_titulo")
        if nt:  # mesma profundidade (ou mais rasa) e número maior que o do título da matriz
            prof = min(len(num), len(nt))
            return len(num) <= len(nt) and num[:prof] > nt[:prof]
        return seguido_de_prosa and sem_vocab_adiante
    origem = (reg or {}).get("origem", "titulo")
    if (origem == "estrutura" and topo_pagina and maiusculas(t) >= 0.7 and 1 <= len(n.split()) <= 10
            and "|" not in t and len(t) <= 80 and not n[:1].isdigit() and seguido_de_prosa and sem_vocab_adiante):
        return True
    return False


def blocos(linhas):
    """Divide em blocos (página, aba, tabela, parágrafo de DOCX) preservando índices de linha."""
    out, atual, rot = [], [], "início"
    for i, ln in enumerate(linhas):
        m = RE_MARCADOR.match(ln.strip())
        if m and m.group(1).startswith(("PÁGINA", "ABA", "TABELA")):
            if atual:
                out.append((rot, atual))
            atual, rot = [i], m.group(1)
        else:
            atual.append(i)
    if atual:
        out.append((rot, atual))
    return out


def carregar_decisoes(caminho: Path | None) -> list:
    """Decisões manuais documentadas (v1.2.2). Arquivo ausente = nenhuma decisão."""
    if caminho is None or not caminho.exists():
        return []
    d = json.loads(caminho.read_text(encoding="utf-8"))
    return [x for x in d.get("decisoes", []) if x.get("decisao") in ("liberar", "ocultar")]


def linha_tabular(ln: str) -> bool:
    t = texto_util(ln)
    return bool(t) and not estrutural(ln) and ("|" in t or len(t.split()) <= 8 or maiusculas(t) >= 0.6)


def _vocab_tab(textos) -> dict:
    n = norm("\n".join(textos))
    palavras = set(re.findall(r"[a-z]+", n))
    return {"linhas_vocab": sum(1 for x in textos if any(v in norm(x) for v in VOCAB)),
            "fortes": len({v for v in VOCAB_FORTE if v in n}),
            "niveis": len({v for v in NIVEIS if v in palavras or (" " in v and v in n)}),
            "risco": ("risco" in n or "probabilidade" in n)}


def varredura(linhas, ocultar, intocaveis, regioes, rot_de):
    """Segunda varredura (v1.5.0) sobre o que ficou visível. Só oculta ESTRUTURA (linhas tabulares com
    vocabulário de matriz/escala de riscos) ou título de análise de riscos SEGUIDO de conteúdo tabular;
    título seguido só de texto corrido (referência técnica legítima) continua visível. Tudo o que esta
    varredura oculta é ocultação conservadora (região 'duvida')."""
    novas = []

    def nova(motivo, idxs, rot):
        r = {"id": len(regioes) + 1, "motivo": motivo, "inicio": {"bloco": rot, "linha": idxs[0] + 1},
             "fim": {"bloco": rot_de[idxs[-1]], "linha": idxs[-1] + 1}, "duvida": True, "origem": "varredura",
             "numero_titulo": None}
        regioes.append(r)
        novas.append(r)
        for i in idxs:
            if ocultar[i] is None:
                ocultar[i] = r
        return r

    lista_blocos = blocos(linhas)
    for b_i, (rot, idx) in enumerate(lista_blocos):
        vis = [k for k in idx if ocultar[k] is None and k not in intocaveis and not estrutural(linhas[k]) and texto_util(linhas[k])]
        if not vis:
            continue
        tab = [k for k in vis if linha_tabular(linhas[k])]
        v = _vocab_tab([texto_util(linhas[k]) for k in tab])
        estruturado = rot.startswith(("PÁGINA", "TABELA", "ABA"))  # corpo de DOCX ("início") não é um bloco tabular
        # S1 — estrutura tabular de matriz/escala no bloco
        if estruturado and v["risco"] and v["fortes"] >= 1 and v["niveis"] >= 2 and v["linhas_vocab"] >= 3:
            ini = next(k for k in tab if any(x in norm(texto_util(linhas[k])) for x in VOCAB))
            nova("varredura: estrutura tabular de matriz ou escala de riscos", [k for k in vis if k >= ini], rot)
            continue
        # S3 — resíduo de matriz: bloco parcialmente ocultado (ou vizinho de bloco ocultado) com linhas
        # tabulares de vocabulário de matriz ainda visíveis
        ocultos_aqui = any(ocultar[k] is not None for k in idx if not estrutural(linhas[k]))
        vizinhos = [lista_blocos[j][1] for j in (b_i - 1, b_i + 1) if 0 <= j < len(lista_blocos)]
        viz_oculto = any(any(ocultar[k] is not None and not estrutural(linhas[k]) for k in vz) for vz in vizinhos)
        if estruturado and (ocultos_aqui or (viz_oculto and rot.startswith("TABELA"))) and tab and \
                (v["fortes"] >= 1 or v["niveis"] >= 2) and v["linhas_vocab"] >= 1 and (v["risco"] or "impacto" in norm(" ".join(texto_util(linhas[k]) for k in tab))):
            nova("varredura: resíduo tabular de matriz junto a trecho ocultado", tab[0:1] and [k for k in vis if k >= tab[0]], rot)
            continue
        # S2 — título de análise de riscos seguido de conteúdo tabular
        for k in vis:
            t = texto_util(linhas[k])
            n = norm(t)
            if len(t) > 90 or RE_SUMARIO.search(t):
                continue
            resto = RE_PREFIXO.sub("", n, count=1).strip()
            if not RE_TEMA_AMPLO.search(resto):
                continue
            titulo = maiusculas(t) >= 0.6 or RE_PREFIXO.match(n) is not None or linha_tabular(linhas[k]) or "| heading" in norm(linhas[k])
            if not titulo:
                continue
            # conteúdo seguinte: até um terminador ou o fim do bloco seguinte
            fim_busca = lista_blocos[b_i + 1][1][-1] if b_i + 1 < len(lista_blocos) else idx[-1]
            seguintes, j = [], k + 1
            while j <= fim_busca:
                if ocultar[j] is None and not estrutural(linhas[j]) and texto_util(linhas[j]):
                    if eh_terminador(linhas, j, {"origem": "titulo"}, topo_pagina=False):
                        break
                    seguintes.append(j)
                j += 1
            tab2 = [x for x in seguintes if linha_tabular(linhas[x])]
            v2 = _vocab_tab([texto_util(linhas[x]) for x in tab2])
            # análise preexistente = conteúdo seguinte estruturado (tabela ou lista curta) com vocabulário de
            # risco; seguido de texto corrido = referência técnica legítima (continua visível)
            estrutura_lista = len(seguintes) >= 5 and len(tab2) >= 0.6 * len(seguintes) and v2["linhas_vocab"] >= 1
            if (v2["linhas_vocab"] >= 3 and (v2["niveis"] >= 1 or v2["fortes"] >= 1)) or estrutura_lista:
                nova("varredura: título de análise de riscos seguido de conteúdo tabular",
                     [k] + [x for x in seguintes if x not in intocaveis], rot)
                break
    return novas


def aplicar_decisoes(linhas, ocultar, regioes, ambig, decisoes, contexto, aplicadas, liberadas, ignoradas, so_ids=None):
    """Decisões manuais (v1.2.2; v1.5.0 também para regiões conservadoras da varredura)."""
    if not (decisoes and contexto):
        return set()
    alvo = [r for r in regioes if so_ids is None or r["id"] in so_ids]
    prev = {r["id"]: hashlib.sha256() for r in alvo}
    for i, ln in enumerate(linhas):
        if ocultar[i] is not None and ocultar[i]["id"] in prev and not estrutural(ln):
            prev[ocultar[i]["id"]].update(ln.encode("utf-8"))
    liberadas_idx = set()
    for r in alvo:
        h = prev[r["id"]].hexdigest()
        cand = [x for x in decisoes if x.get("obra") == contexto.get("obra")
                and x.get("conjunto") == contexto.get("conjunto")
                and x.get("documento") == contexto.get("documento")
                and x.get("bloco_inicio") == r["inicio"]["bloco"] and x.get("sha256_trecho") == h]
        if not cand:
            continue
        dec = cand[0]
        tem_titulo = any(ocultar[i] is r and eh_titulo_matriz(linhas[i], linhas[i - 1] if i else "")
                         for i in range(len(linhas)))
        if dec["decisao"] == "liberar" and tem_titulo:
            ignoradas.append({"decisao_id": dec.get("id"), "regiao": r["id"],
                              "motivo": "região contém título de matriz: liberação recusada"})
            continue
        if not r["duvida"]:
            ignoradas.append({"decisao_id": dec.get("id"), "regiao": r["id"],
                              "motivo": "região não estava em dúvida (matriz identificada): decisão não aplicada"})
            continue
        ambig[:] = [a for a in ambig if a.get("regiao") != r["id"]]
        aplicadas.append({"decisao_id": dec.get("id"), "decisao": dec["decisao"], "regiao": r["id"],
                          "inicio": r["inicio"], "fim": r["fim"], "sha256_trecho": h,
                          "justificativa": dec.get("justificativa"), "decidido_por": dec.get("decidido_por"),
                          "data": dec.get("data")})
        if dec["decisao"] == "liberar":
            for i in range(len(linhas)):
                if ocultar[i] is r:
                    ocultar[i] = None
                    liberadas_idx.add(i)
            liberadas.append(r["id"])
        else:  # "ocultar": confirmada como matriz/análise preexistente
            r["duvida"] = False
            r["motivo"] += " — confirmada por decisão manual"
    return liberadas_idx


def filtrar_texto(arq: Path, decisoes=None, contexto=None, paginas_nao_verificaveis=()):
    global MODO_OCR
    MODO_OCR = arq.name.endswith("__ocr.txt")
    linhas = arq.read_text(encoding="utf-8").splitlines(keepends=True)
    if any(AVISO in x or AVISO_DUVIDA in x or AVISO_PRECAUCAO in x for x in linhas):
        return None  # já filtrado: o controle anterior permanece válido
    ocultar = [None] * len(linhas)  # None | ("motivo", id_regiao, duvida)
    regioes, ambig = [], []
    dentro, reg = False, None

    def abrir(motivo, i, rot, duvida=False):
        nonlocal dentro, reg
        dentro = True
        origem = "titulo" if motivo.startswith("título") or motivo.startswith("aba") else "estrutura"
        reg = {"id": len(regioes) + 1, "motivo": motivo, "inicio": {"bloco": rot, "linha": i + 1},
               "fim": None, "duvida": duvida, "origem": origem,
               "numero_titulo": _numero(RE_PREFIXO.match(norm(texto_util(linhas[i]))).group(0).strip(" -–—:.)"))
               if origem == "titulo" and RE_PREFIXO.match(norm(texto_util(linhas[i]))) else None}
        regioes.append(reg)

    def fechar(i, rot):
        nonlocal dentro, reg
        if reg is not None:
            reg["fim"] = {"bloco": rot, "linha": i}
        dentro, reg = False, None

    pendente_inicio = None
    for rot, idx in blocos(linhas):
        conteudo = [linhas[i] for i in idx]
        corpo = "".join(conteudo)
        eh_aba = rot.startswith("ABA ")
        eh_tabela = rot.startswith("TABELA ")
        if eh_aba and dentro:
            fechar(idx[0], rot)  # cada aba é independente
        # Aba ou tabela inteira com título/estrutura de matriz
        if (eh_aba or eh_tabela) and not dentro:
            nome_tema = eh_aba and RE_TEMA.search(norm(rot[4:])) is not None
            est = eh_estrutura_matriz(corpo)
            if nome_tema or est:
                abrir("aba com nome de matriz" if nome_tema else
                      ("estrutura de matriz" if est == "sim" else "estrutura parcial de matriz (dúvida)"),
                      idx[0], rot, duvida=(est == "duvida" and not nome_tema))
                for i in idx:
                    ocultar[i] = reg
                if reg["duvida"]:
                    ambig.append({"bloco": rot, "motivo": "estrutura parcial de matriz sem título", "regiao": reg["id"]})
                fechar(idx[-1] + 1, rot)
                continue
        # Página de continuação: decidir se a matriz prossegue
        if dentro and rot.startswith("PÁGINA"):
            primeiras = [k for k in idx if texto_util(linhas[k]) and not RE_MARCADOR.match(linhas[k].strip())][:6]
            term = next((k for k in primeiras if eh_terminador(linhas, k, reg, topo_pagina=True)), None)
            d = pontuacao_tabular(conteudo)
            if MODO_OCR:
                # OCR: linhas curtas por quebra de página; continuação exige vocabulário FORTE ou níveis
                n_pg = norm("".join(conteudo))
                pal = set(re.findall(r"[a-z]+", n_pg))
                d = 0 if not ({v for v in VOCAB_FORTE if v in n_pg} or {v for v in NIVEIS if v in pal}) else d
            if term is None and d == 0 and (prosa(conteudo) >= 0.5 or MODO_OCR) \
                    and (reg.get("origem") == "estrutura" or MODO_OCR) and not reg.get("duvida"):
                # v1.5.0: região aberta só pela ESTRUTURA (sem título): uma página seguinte sem nenhum
                # vocabulário de matriz e em texto corrido não é continuação da matriz — termina aqui.
                fechar(idx[0], rot)
            elif term is None and d == 0 and prosa(conteudo) >= 0.5:
                reg["duvida"] = True
                ambig.append({"bloco": rot, "motivo": "continuação sem vocabulário de matriz e sem título "
                                                      "de nova seção: fim da matriz indeterminado", "regiao": reg["id"]})
        # Página sem título com estrutura de matriz (início sem título)
        if not dentro and rot.startswith("PÁGINA"):
            tem_titulo = any(eh_titulo_matriz(linhas[k], linhas[k - 1] if k else "") for k in idx)
            if not tem_titulo:
                est = eh_estrutura_matriz(corpo)
                if est:
                    # começa na primeira linha tabular com vocabulário de matriz (o que vem antes é preservado)
                    inicio = next((k for k in idx if not estrutural(linhas[k]) and texto_util(linhas[k])
                                   and pontuacao_tabular([linhas[k]]) > 0), idx[0])
                    abrir("estrutura de matriz sem título" if est == "sim" else
                          "estrutura parcial de matriz (dúvida)", inicio, rot, duvida=(est == "duvida"))
                    pendente_inicio = inicio
                    if est == "duvida":
                        ambig.append({"bloco": rot, "motivo": "estrutura parcial de matriz sem título", "regiao": reg["id"]})
        # Varredura linha a linha
        topo = set([k for k in idx if texto_util(linhas[k]) and not estrutural(linhas[k])][:3])
        for k in idx:
            if pendente_inicio is not None and k < pendente_inicio:
                continue
            if estrutural(linhas[k]):
                continue
            if dentro and eh_terminador(linhas, k, reg, topo_pagina=k in topo):
                fechar(k, rot)
            titulo_aqui = eh_titulo_matriz(linhas[k], linhas[k - 1] if k else "")
            if dentro and titulo_aqui and not (reg["origem"] == "titulo" and reg["inicio"]["linha"] == k + 1):
                # v1.2.2: um título de matriz sempre inicia região própria (uma região em dúvida não pode
                # "engolir" a matriz seguinte, que ficaria exposta se a dúvida fosse liberada).
                fechar(k, rot)
            if not dentro and titulo_aqui:
                abrir("título de matriz", k, rot)
            if (not dentro and rot.startswith("PÁGINA") and pontuacao(texto_util(linhas[k]))[1] >= 1
                    and pontuacao_tabular([linhas[k]]) > 0):
                # v1.2.2: estrutura de matriz também depois de uma seção que terminou no meio da página
                resto = "".join(linhas[j] for j in idx if j >= k)
                est = eh_estrutura_matriz(resto)
                if est:
                    abrir("estrutura de matriz sem título" if est == "sim" else
                          "estrutura parcial de matriz (dúvida)", k, rot, duvida=(est == "duvida"))
                    if est == "duvida":
                        ambig.append({"bloco": rot, "motivo": "estrutura parcial de matriz sem título", "regiao": reg["id"]})
            if dentro:
                ocultar[k] = reg
        pendente_inicio = None
    if dentro:
        fechar(len(linhas), "fim do documento")

    rot_de = {}
    for rot, idx in blocos(linhas):
        for i in idx:
            rot_de[i] = rot
    # v1.5.0 — páginas de OCR não verificáveis (OCR não confiável em página com grade de tabela):
    # ocultadas por inteiro, por precaução.
    for pag in sorted(paginas_nao_verificaveis):
        todas = [i for rot, idx in blocos(linhas) if rot == f"PÁGINA {pag}" for i in idx if not estrutural(linhas[i])]
        conf = next((ocultar[i] for i in todas if ocultar[i] is not None and not ocultar[i]["duvida"]), None)
        if conf is not None:  # a página já tem matriz confirmada: oculta-se inteira como matriz
            for i in todas:
                if ocultar[i] is None:
                    ocultar[i] = conf
            continue
        idxs = [i for i in todas if ocultar[i] is None]
        r = {"id": len(regioes) + 1, "motivo": "página digitalizada não verificável pelo OCR (grade de tabela, OCR não confiável)",
             "inicio": {"bloco": f"PÁGINA {pag}", "linha": (idxs[0] + 1) if idxs else None},
             "fim": {"bloco": f"PÁGINA {pag}", "linha": (idxs[-1] + 1) if idxs else None},
             "duvida": True, "origem": "ocr", "numero_titulo": None, "pagina_inteira": pag}
        regioes.append(r)
        for i in idxs:
            ocultar[i] = r
    aplicadas, liberadas, ignoradas = [], [], []
    intocaveis = aplicar_decisoes(linhas, ocultar, regioes, ambig, decisoes, contexto, aplicadas, liberadas, ignoradas)
    novas = varredura(linhas, ocultar, intocaveis, regioes, rot_de)
    if novas:
        aplicar_decisoes(linhas, ocultar, regioes, ambig, decisoes, contexto, aplicadas, liberadas, ignoradas,
                         so_ids={r["id"] for r in novas})
    regioes[:] = [r for r in regioes if r["id"] not in liberadas]
    for r in regioes:
        if r["duvida"] and not any(a.get("regiao") == r["id"] for a in ambig) and r.get("origem") in ("varredura", "ocr"):
            ambig.append({"bloco": r["inicio"]["bloco"], "motivo": r["motivo"], "regiao": r["id"]})

    # Reescrita do arquivo, com hash e contagem por região (sem guardar o conteúdo)
    saida, pag_atual = [], None
    hashes = {r["id"]: hashlib.sha256() for r in regioes}
    contagem = {r["id"]: [0, 0] for r in regioes}
    paginas_tocadas = {}
    ultimo = None
    for i, ln in enumerate(linhas):
        m = RE_MARCADOR.match(ln.strip())
        if m and m.group(1).startswith("PÁGINA"):
            pag_atual = int(m.group(1).split()[1])
        r = ocultar[i]
        if r is None or estrutural(ln):
            saida.append(ln)
            ultimo = None  # novo bloco ou trecho visível: o próximo trecho oculto recebe aviso próprio
            continue
        hashes[r["id"]].update(ln.encode("utf-8"))
        contagem[r["id"]][0] += 1
        contagem[r["id"]][1] += len(ln)
        if pag_atual is not None:
            paginas_tocadas.setdefault(pag_atual, set()).add(r["id"])
        if ultimo != r["id"]:
            pref = m.group(0) if m else ""
            saida.append(f"{pref}{AVISO_PRECAUCAO if r['duvida'] else AVISO}\n")
            ultimo = r["id"]
    arq.write_text("".join(saida), encoding="utf-8")

    # Páginas total ou parcialmente ocultas
    total_por_pag = {}
    pag_atual = None
    for i, ln in enumerate(linhas):
        m = RE_MARCADOR.match(ln.strip())
        if m and m.group(1).startswith("PÁGINA"):
            pag_atual = int(m.group(1).split()[1])
            continue
        if pag_atual is not None and texto_util(ln):
            t = total_por_pag.setdefault(pag_atual, [0, 0])
            t[0] += 1
            t[1] += 1 if ocultar[i] is not None else 0
    totais = sorted(p for p, (n, o) in total_por_pag.items() if n and o == n)
    parciais = sorted(p for p, (n, o) in total_por_pag.items() if 0 < o < n)
    # página conservadora = tocada por região em dúvida e NÃO coberta por inteiro por matriz confirmada
    cobertura = {}
    pag_c = None
    for i, ln in enumerate(linhas):
        m = RE_MARCADOR.match(ln.strip())
        if m and m.group(1).startswith("PÁGINA"):
            pag_c = int(m.group(1).split()[1])
            continue
        if pag_c is not None and texto_util(ln) and not estrutural(ln):
            c = cobertura.setdefault(pag_c, [0, 0])
            c[0] += 1
            c[1] += 1 if (ocultar[i] is not None and not ocultar[i]["duvida"]) else 0
    confirmadas = {p for p, (n0, o0) in cobertura.items() if n0 and o0 == n0}
    paginas_conservadoras = sorted(p for p, ids in paginas_tocadas.items()
                                   if any(r["duvida"] for r in regioes if r["id"] in ids) and p not in confirmadas)
    paginas_conservadoras = sorted((set(paginas_conservadoras) | {r["pagina_inteira"] for r in regioes
                                                                  if r.get("pagina_inteira")}) - confirmadas)
    linhas_uteis = sum(1 for ln in linhas if texto_util(ln) and not estrutural(ln))
    linhas_conservadoras = sum(1 for i, ln in enumerate(linhas) if ocultar[i] is not None and ocultar[i]["duvida"]
                               and not estrutural(ln))
    vazias = {r["id"] for r in regioes if contagem[r["id"]][0] == 0 and not r.get("pagina_inteira")}
    regioes[:] = [r for r in regioes if r["id"] not in vazias]  # v1.5.0: região sem linha ocultada não é registrada
    ambig[:] = [x for x in ambig if x.get("regiao") not in vazias]
    for r in regioes:
        r["numero_titulo"] = ".".join(map(str, r["numero_titulo"])) if r.get("numero_titulo") and not isinstance(r["numero_titulo"], str) else r.get("numero_titulo")
        r["linhas_ocultadas"], r["caracteres_ocultados"] = contagem[r["id"]]
        r["sha256_trecho"] = hashes[r["id"]].hexdigest()
    totais = sorted(set(totais) | {r["pagina_inteira"] for r in regioes if r.get("pagina_inteira")})
    parciais = [p for p in parciais if p not in totais]
    paginas = sorted({int(m.group(1).split()[1]) for ln in linhas for m in [RE_MARCADOR.match(ln.strip())]
                      if m and m.group(1).startswith("PÁGINA")})
    return {"regioes": regioes, "ambiguidades": ambig, "paginas_totalmente_ocultas": totais,
            "paginas_parcialmente_ocultas": parciais, "decisoes_aplicadas": aplicadas,
            "decisoes_ignoradas": ignoradas, "paginas_conservadoras": paginas_conservadoras,
            "paginas_confirmadas": sorted(confirmadas),
            "paginas_marcadas": paginas, "linhas_uteis": linhas_uteis, "linhas_conservadoras": linhas_conservadoras}


def intervalos(nums):
    out, ini, ant = [], None, None
    for n in sorted(nums):
        if ini is None:
            ini = ant = n
        elif n == ant + 1:
            ant = n
        else:
            out.append(f"{ini}" if ini == ant else f"{ini}-{ant}")
            ini = ant = n
    if ini is not None:
        out.append(f"{ini}" if ini == ant else f"{ini}-{ant}")
    return out


def _relatorio_doc(pasta: Path, prefixo: str) -> dict:
    """Triagem OCR e total de páginas do documento (do relatorio_extracao.json, inclusive dentro de ZIP)."""
    for base in (pasta, pasta.parent):
        rel = base / "relatorio_extracao.json"
        if not rel.exists():
            continue
        d = json.loads(rel.read_text(encoding="utf-8"))
        pilha = [d]
        while pilha:
            x = pilha.pop()
            nome = x.get("arquivo_texto") or ""
            img = x.get("imagem_avulsa") or ""
            if (Path(nome).name == f"{prefixo}__texto.txt" and Path(nome).parent.resolve() == pasta.resolve()) or \
                    (img == f"{prefixo}__img.png" and any(Path(q).parent.resolve() == pasta.resolve()
                                                          for q in x.get("imagens_renderizadas") or [])):
                return x
            pilha.extend(x.get("conteudo") or [])
    return {}


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--obra", default=None, help="padrão: nome da pasta acima de extraido/ (OBR-XXX)")
    ap.add_argument("--conjunto", default=None, help="padrão: nome da pasta acima da obra")
    ap.add_argument("--decisoes", default=None, help="padrão: decisoes_filtro.json na raiz da skill")
    a = ap.parse_args()
    raiz = Path(a.pasta).resolve()
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from comum import carregar_config
    limite = carregar_config()["rodadas_formais"]["triagem_ocr"]["limite_ocultacao_conservadora"]
    obra = a.obra or (raiz.parent.name if raiz.name == "extraido" else None)
    conjunto = a.conjunto or (raiz.parent.parent.name if raiz.name == "extraido" else None)
    arq_dec = Path(a.decisoes) if a.decisoes else Path(__file__).resolve().parent.parent / "decisoes_filtro.json"
    decisoes = [x for x in carregar_decisoes(arq_dec) if x.get("obra") == obra and x.get("conjunto") == conjunto]
    sha_dec = hashlib.sha256(arq_dec.read_bytes()).hexdigest() if arq_dec.exists() else None
    docs, interromper, usadas = [], [], set()
    # documentos = prefixos com texto, OCR ou imagem avulsa
    prefixos = {}
    for f in sorted(list(raiz.rglob("*__texto.txt")) + list(raiz.rglob("*__ocr.txt")) + list(raiz.rglob("*__img.png"))):
        pref = re.sub(r"__(texto\.txt|ocr\.txt|img\.png)$", "", f.name)
        prefixos.setdefault((f.parent, pref), []).append(f)
    for (pasta, prefixo), arqs in sorted(prefixos.items()):
        ctrl_doc = pasta / (f"controle_filtragem__{prefixo}.json")
        legado = pasta / "controle_filtragem.json"
        info = _relatorio_doc(pasta, prefixo)
        triagem = info.get("triagem_ocr") or {}
        nao_verif = sorted(int(p) for p, v in triagem.items() if v.get("situacao") == "nao_verificavel")
        falhas_tri = sorted(int(p) for p, v in triagem.items() if v.get("situacao") in ("falha_ocr", "nao_triada"))
        documento = str(pasta.relative_to(raiz))
        res_partes, ja = [], False
        for arq in sorted(arqs):
            if arq.name.endswith("__img.png"):
                continue
            contexto = {"obra": obra, "conjunto": conjunto, "documento": documento,
                        "fonte": "ocr" if arq.name.endswith("__ocr.txt") else "texto"}
            r = filtrar_texto(arq, decisoes, contexto,
                              paginas_nao_verificaveis=nao_verif if arq.name.endswith("__ocr.txt") else ())
            if r is None:
                ja = True
                continue
            r["fonte"] = contexto["fonte"]
            r["arquivo"] = str(arq.relative_to(raiz))
            res_partes.append(r)
        if ja and not res_partes:
            for c in (ctrl_doc, legado):
                if c.exists():
                    dd = json.loads(c.read_text(encoding="utf-8"))
                    docs.append(dd)
                    if dd.get("interromper"):
                        interromper.append({"documento": documento, "motivos": dd["interromper"]})
                    break
            continue
        if not res_partes and not falhas_tri and not nao_verif:
            continue
        totais = sorted(set().union(*[set(r["paginas_totalmente_ocultas"]) for r in res_partes]) | set(nao_verif)) if res_partes else nao_verif
        parciais = sorted(set().union(*[set(r["paginas_parcialmente_ocultas"]) for r in res_partes]) - set(totais)) if res_partes else []
        confirmadas_doc = set().union(*[set(r.get("paginas_confirmadas", [])) for r in res_partes]) if res_partes else set()
        conservadoras = sorted((set().union(*[set(r["paginas_conservadoras"]) for r in res_partes]) | set(nao_verif))
                               - confirmadas_doc) if res_partes else nao_verif
        n_pag = info.get("paginas") or max([max(r["paginas_marcadas"] or [0]) for r in res_partes] + [0])
        motivos = []
        if falhas_tri:
            motivos.append(f"triagem por OCR falhou ou não foi feita nas páginas {intervalos(falhas_tri)}: "
                           "não há garantia de exclusão de matrizes digitalizadas")
        if n_pag:
            frac = len(conservadoras) / n_pag
        else:  # documento sem paginação (DOCX, planilha): fração de linhas
            lu = sum(r["linhas_uteis"] for r in res_partes) or 1
            frac = sum(r["linhas_conservadoras"] for r in res_partes) / lu
        if frac > limite:
            motivos.append(f"ocultação conservadora de {frac:.0%} do documento, acima do limite de {limite:.0%}")
        # imagens: páginas ocultadas (total/parcial) em qualquer fonte, não verificáveis ou sem triagem
        apagadas = []
        bloquear = set(totais) | set(parciais) | set(falhas_tri)
        for p in sorted(bloquear):
            for png in pasta.glob(f"{prefixo}__p{p:03d}.png"):
                png.unlink()
                apagadas.append(png.name)
        img = pasta / f"{prefixo}__img.png"
        if img.exists() and (bloquear or any(r["regioes"] for r in res_partes)):
            img.unlink()
            apagadas.append(img.name)
        cons = set(conservadoras)
        sugestao = ([{"intervalo": iv, "motivo": "matriz de riscos ocultada (filtrar_matrizes.py)"}
                     for iv in intervalos([p for p in totais if p not in cons])] +
                    [{"intervalo": iv, "motivo": "ocultação conservadora: possível matriz ou análise de riscos preexistente, "
                                                 "ou página digitalizada não verificável (filtrar_matrizes.py)"}
                     for iv in intervalos([p for p in totais if p in cons])] +
                    [{"intervalo": str(p), "parcial": True,
                      "motivo": ("ocultação conservadora de trecho; " if p in cons else "trecho de matriz ocultado; ")
                                + "o restante da página foi preservado, sem imagem"}
                     for p in parciais])
        regioes = [dict(x, fonte=r["fonte"]) for r in res_partes for x in r["regioes"]]
        ambig = [dict(x, fonte=r["fonte"]) for r in res_partes for x in r["ambiguidades"]]
        aplic = [x for r in res_partes for x in r["decisoes_aplicadas"]]
        ign = [x for r in res_partes for x in r["decisoes_ignoradas"]]
        doc = {"versao_filtro": VERSAO_FILTRO, "documento": documento, "prefixo": prefixo,
               "arquivo_texto": next((r["arquivo"] for r in res_partes if r["fonte"] == "texto"), None),
               "arquivo_ocr": next((r["arquivo"] for r in res_partes if r["fonte"] == "ocr"), None),
               "paginas_documento": n_pag, "regioes_ocultadas": regioes, "ambiguidades": ambig,
               "ocultacoes_conservadoras": [x for x in regioes if x.get("duvida")],
               "paginas_totalmente_ocultas": totais, "paginas_parcialmente_ocultas": parciais,
               "paginas_conservadoras": conservadoras, "fracao_conservadora": round(frac, 3),
               "paginas_nao_verificaveis_ocr": nao_verif, "paginas_sem_triagem": falhas_tri,
               "imagens_apagadas": apagadas, "paginas_ignoradas_sugeridas": sugestao,
               "decisoes_manuais_aplicadas": aplic, "decisoes_manuais_ignoradas": ign, "interromper": motivos}
        usadas |= {x["decisao_id"] for x in aplic}
        ctrl_doc.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        # compatibilidade: controle_filtragem.json da pasta do documento (documento principal da pasta)
        if not legado.exists() or json.loads(legado.read_text(encoding="utf-8")).get("prefixo") == prefixo:
            legado.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        docs.append(doc)
        if motivos:
            interromper.append({"documento": documento, "prefixo": prefixo, "motivos": motivos})
    controle = {"versao_filtro": VERSAO_FILTRO,
                "arquivos_verificados": len(prefixos),
                "status": "interromper" if interromper else "ok",
                "interrupcoes": interromper, "limite_ocultacao_conservadora": limite,
                "obra": obra, "conjunto": conjunto,
                "arquivo_decisoes_sha256": sha_dec,
                "decisoes_da_obra": [x.get("id") for x in decisoes],
                "decisoes_aplicadas": sorted(usadas),
                "decisoes_nao_aplicadas": [x.get("id") for x in decisoes if x.get("id") not in usadas],
                "documentos": [d for d in docs if d.get("regioes_ocultadas") or d.get("ambiguidades")
                               or d.get("decisoes_manuais_aplicadas") or d.get("decisoes_manuais_ignoradas")
                               or d.get("paginas_nao_verificaveis_ocr") or d.get("paginas_sem_triagem")]}
    (raiz / "controle_filtragem.json").write_text(json.dumps(controle, ensure_ascii=False, indent=2), encoding="utf-8")
    resumo = {"status": controle["status"], "arquivos_verificados": controle["arquivos_verificados"],
              "interrupcoes": interromper,
              "decisoes_aplicadas": controle["decisoes_aplicadas"],
              "decisoes_nao_aplicadas": controle["decisoes_nao_aplicadas"],
              "com_ocultacao": [{"documento": d["documento"], "prefixo": d.get("prefixo"),
                                 "paginas_totais": d["paginas_totalmente_ocultas"],
                                 "paginas_parciais": d["paginas_parcialmente_ocultas"],
                                 "paginas_conservadoras": d.get("paginas_conservadoras", []),
                                 "fracao_conservadora": d.get("fracao_conservadora"),
                                 "nao_verificaveis_ocr": d.get("paginas_nao_verificaveis_ocr", []),
                                 "regioes": [(x["inicio"]["bloco"], x["fim"]["bloco"] if x.get("fim") else None, x["motivo"], x.get("fonte"))
                                             for x in d["regioes_ocultadas"]]} for d in controle["documentos"]]}
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    return 3 if interromper else 0


if __name__ == "__main__":
    sys.exit(main())
