#!/usr/bin/env python3
"""
Valida o arquivo de resultado intermediário de UMA obra antes de enviá-lo ao Drive.

Uso:
    python validar_obra.py <arquivo.json>

Sai com código 0 se o arquivo é válido (avisos podem existir) e 1 se há erros.
Ver o formato completo em references/esquema_dados.md.

v1.1.0: além das regras metodológicas (inalteradas), verifica conjunto, experimento,
pasta de origem, pertencimento da obra ao conjunto, coerência com o nome do arquivo e,
na avaliação final, a versão congelada. v1.3.0: resultados de rodada formal (campo 'rodada',
R1/R2/R3) exigem skill congelada, parâmetros fixos do config, hash do prompt e isolamento por
subagente. Resultados da v1.0.0 (sem 'conjunto') são
tratados como LEGADO: valem apenas como registro experimental de treinamento.
"""
import json
import os
import re
import sys

from comum import RE_EXPERIMENTO, carregar_config, conjunto_da_obra, interpretar_nome, ler_congelamento, normalizar_modelo

RE_SHA = re.compile(r"^[0-9a-f]{64}$")

CATEGORIAS = {"Técnico", "Gerenciamento", "Comercial", "Externo"}
STATUS = {"concluida", "concluida_com_limitacoes", "falha"}
CAMPOS_RISCO = ["documentos", "paginas", "evidencia", "evento", "causa", "consequencia", "categoria"]
PROIBIDOS = re.compile(r"probabilidade|impacto alto|impacto médio|impacto baixo|criticidade|severidade|resposta ao risco|mitiga",
                       re.IGNORECASE)
RE_OBRA = re.compile(r"^OBR-\d{3}$")
RE_DOC = re.compile(r"DOC-\d{5}")
# v1.2.0 — regras de fundamentação (aplicadas só a resultados com versao_skill >= 1.2.0)
RE_OMISSAO = re.compile(r"nao localizad|ausencia|ausente|inexist|nao consta|nao ha |omiss|omitid|"
                        r"sem (previsao|definicao|especificacao|detalhamento|projeto|indicacao)|"
                        r"incompativ|divergen|inconsisten|conflit|contradi")
RE_CONFERIDO = re.compile(r"conferid[oa]s? (em|nos|nas)", re.IGNORECASE)


def _norm(t: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", str(t).lower())
    return "".join(c for c in t if not unicodedata.combining(c))


def _versao(v: str):
    try:
        return tuple(int(x) for x in str(v).split(".")[:3])
    except ValueError:
        return (0, 0, 0)


def _paginas_por_doc(paginas: str) -> dict:
    """'DOC-00102 p. 35, 43 e 54-56; DOC-00103 p. 4' -> {'DOC-00102': {35,43,54,55,56}, ...}."""
    out = {}
    for seg in re.split(r";", str(paginas)):
        docs = RE_DOC.findall(seg)
        if not docs or "p." not in seg:
            continue
        nums = set()
        for trecho in re.findall(r"p\.\s*([\d,\se\-–]+)", seg):
            for a, b in re.findall(r"(\d+)\s*[-–]\s*(\d+)", trecho):
                nums.update(range(int(a), int(b) + 1))
            nums.update(int(n) for n in re.findall(r"\d+", re.sub(r"\d+\s*[-–]\s*\d+", "", trecho)))
        out.setdefault(docs[0], set()).update(nums)
    return out


def _intervalos(lista) -> set:
    nums = set()
    for item in lista or []:
        txt = str(item.get("intervalo", "") if isinstance(item, dict) else item)
        for a, b in re.findall(r"(\d+)\s*[-–]\s*(\d+)", txt):
            nums.update(range(int(a), int(b) + 1))
        nums.update(int(n) for n in re.findall(r"\d+", re.sub(r"\d+\s*[-–]\s*\d+", "", txt)))
    return nums


def validar_rodada(dados: dict, nome_arquivo: str | None, cfg: dict):
    """Regras (v1.4.0) para um resultado obra × rodada (R1-R3), de treinamento ou de avaliação.
    Não toca nos critérios metodológicos."""
    erros, avisos = [], []
    rf = cfg["rodadas_formais"]
    rod, obra, conj = dados.get("rodada"), dados.get("id_obra", ""), dados.get("conjunto")
    if rod not in rf["rodadas"]:
        erros.append(f"rodada inválida: {rod!r} (permitidas: {', '.join(rf['rodadas'])})")
    dono = conjunto_da_obra(obra, cfg)
    if dono is None:
        erros.append(f"{obra} está fora da amostra de 20 obras")
    elif conj != dono:
        erros.append(f"conjunto {conj!r} não corresponde ao conjunto da obra ({dono})")
    elif dados.get("pasta_conjunto_drive_id") != cfg["conjuntos"][dono]["pasta_entrada_id"]:
        erros.append("pasta_conjunto_drive_id não corresponde à pasta configurada para o conjunto")
    if dados.get("experimento"):
        erros.append("resultado de rodada não usa 'experimento' (TRE/AVF são histórico)")
    par = dados.get("parametros") or {}
    pv = rf.get("parametros_por_versao") or {}
    chaves = pv.get("ate_1.4.1") if _versao(dados.get("versao_skill")) < (1, 5, 0) and pv else list(rf["parametros"])
    for k, v in ((k, rf["parametros"][k]) for k in chaves):
        if par.get(k) != v:
            erros.append(f"parâmetro {k}={par.get(k)!r} difere do fixado para as rodadas ({v})")
    imp = dados.get("impressao_skill") or {}
    if not RE_SHA.match(str(imp.get("sha256_global", ""))) or imp.get("versao") != dados.get("versao_skill"):
        erros.append("impressao_skill ausente ou inconsistente (versao e sha256_global da skill que executou)")
    cg = dados.get("congelamento") or {}
    exige = rf["exige_congelamento"].get(dono or "", True)
    if exige and (not cg.get("sha256_global") or not cg.get("versao")):
        erros.append("a avaliação exige 'congelamento' com versao e sha256_global")
    if cg:
        if cg.get("versao") != dados.get("versao_skill"):
            erros.append("versao_skill difere da versão congelada")
        if imp.get("sha256_global") and cg.get("sha256_global") != imp.get("sha256_global"):
            erros.append("impressao_skill difere do sha256 do congelamento")
        local = ler_congelamento()
        if local is None:
            erros.append("o resultado indica skill congelada, mas a skill que valida não está congelada")
        elif local.get("sha256_global") != cg.get("sha256_global"):
            erros.append("sha256 do congelamento do resultado difere do CONGELAMENTO.json da skill")
        elif exige and normalizar_modelo(dados.get("modelo")) != local.get("modelo_rodadas"):
            erros.append(f"modelo {dados.get('modelo')!r} difere do fixado no congelamento ({local.get('modelo_rodadas')})")
    # Falha registrada pelo agente principal antes do subagente (por exemplo, dúvida de delimitação
    # no filtro) não tem prompt enviado: isolamento "nao_iniciada" e prompt vazio são aceitos.
    falha_antes = dados.get("status") == "falha" and dados.get("isolamento") == "nao_iniciada"
    ft = dados.get("falha_tecnica")
    if ft is not None:
        if dados.get("status") != "falha":
            erros.append("falha_tecnica só pode existir em resultado com status 'falha'")
        elif ft.get("tipo") not in rf["tipos_falha_tecnica"]:
            erros.append(f"falha_tecnica.tipo inválido: {ft.get('tipo')!r}")
    if falha_antes and not ft:
        erros.append("falha antes do subagente exige 'falha_tecnica' (gere com rodada.py falha)")
    pr = dados.get("prompt") or {}
    if not falha_antes:
        for k in ("sha256_modelo", "sha256_renderizado"):
            if not RE_SHA.match(str(pr.get(k, ""))):
                erros.append(f"prompt.{k} ausente ou inválido (gere o prompt com montar_prompt.py)")
        if dados.get("isolamento") != "subagente":
            erros.append("rodada formal exige isolamento 'subagente' (contexto novo por obra × rodada)")
    if nome_arquivo:
        info = interpretar_nome(nome_arquivo)
        if info is None or not info.get("rodada"):
            erros.append(f"nome de arquivo fora do padrão de rodada: {nome_arquivo}")
        else:
            for chave, campo in (("rodada", "rodada"), ("obra", "id_obra"), ("status", "status"), ("conjunto", "conjunto")):
                if info[chave] != dados.get(campo):
                    erros.append(f"nome do arquivo indica {chave}={info[chave]!r}, mas o conteúdo traz {dados.get(campo)!r}")
    return erros, avisos, conj


def validar_organizacao(dados: dict, nome_arquivo: str | None):
    """Regras da v1.1.0 sobre conjunto, experimento e versão. Não toca nos critérios metodológicos."""
    erros, avisos = [], []
    cfg = carregar_config()
    if "rodada" in dados:
        return validar_rodada(dados, nome_arquivo, cfg)
    if "conjunto" not in dados:
        avisos.append("LEGADO v1.0.0: resultado sem 'conjunto'/'experimento'. Só pode ser usado como registro "
                      "experimental de treinamento e nunca na avaliação final")
        return erros, avisos, "legado"
    conj = dados["conjunto"]
    if conj not in cfg["conjuntos"]:
        erros.append(f"conjunto inválido: {conj!r}")
        return erros, avisos, conj
    for c in ("experimento", "pasta_conjunto_drive_id", "parametros"):
        if c not in dados:
            erros.append(f"campo obrigatório ausente (v1.1.0): {c}")
    exp = dados.get("experimento", "")
    if exp and not RE_EXPERIMENTO[conj].match(exp):
        erros.append(f"experimento '{exp}' fora do padrão do conjunto {conj}")
    if dados.get("pasta_conjunto_drive_id") and dados["pasta_conjunto_drive_id"] != cfg["conjuntos"][conj]["pasta_entrada_id"]:
        erros.append("pasta_conjunto_drive_id não corresponde à pasta configurada para o conjunto")
    dono = conjunto_da_obra(dados.get("id_obra", ""), cfg)
    if dono != conj:
        erros.append(f"{dados.get('id_obra')} não pertence ao conjunto {conj} "
                     f"({'pertence a ' + dono if dono else 'fora da amostra'})")
    if conj == "avaliacao_final":
        cg = dados.get("congelamento") or {}
        if not cg.get("sha256_global") or not cg.get("versao"):
            erros.append("avaliação final exige 'congelamento' com versao e sha256_global da skill congelada")
        elif cg["versao"] != dados.get("versao_skill"):
            erros.append("versao_skill difere da versão congelada")
    if nome_arquivo:
        info = interpretar_nome(nome_arquivo)
        if info is None or info.get("rodada"):
            erros.append(f"nome de arquivo fora do padrão v1.1.0: {nome_arquivo}")
        else:
            for chave, campo in (("conjunto", "conjunto"), ("experimento", "experimento"), ("obra", "id_obra"), ("status", "status")):
                if info[chave] != dados.get(campo):
                    erros.append(f"nome do arquivo indica {chave}={info[chave]!r}, mas o conteúdo traz {dados.get(campo)!r}")
    return erros, avisos, conj


def validar(dados: dict):
    erros, avisos = [], []
    for c in ("versao_skill", "id_obra", "status", "data_execucao", "documentos_lidos", "documentos_com_falha", "riscos"):
        if c not in dados:
            erros.append(f"campo obrigatório ausente: {c}")
    if erros:
        return erros, avisos
    if not RE_OBRA.match(dados["id_obra"]):
        erros.append(f"id_obra fora do padrão OBR-XXX: {dados['id_obra']!r}")
    if dados["status"] not in STATUS:
        erros.append(f"status inválido: {dados['status']!r}")
    if dados["documentos_com_falha"] and dados["status"] == "concluida":
        erros.append("há documentos com falha de leitura: o status deve ser 'concluida_com_limitacoes'")
    if dados["status"] != "falha" and not dados["documentos_lidos"]:
        erros.append("nenhum documento lido registrado para uma obra marcada como concluída")

    ids_lidos = set()
    nomes_lidos = set()
    regras_v120 = _versao(dados.get("versao_skill")) >= (1, 2, 0)
    ignoradas = {d.get("id_doc"): _intervalos([x for x in (d.get("paginas_ignoradas") or [])
                                                if not (isinstance(x, dict) and x.get("parcial"))])
                 for d in dados["documentos_lidos"] if d.get("id_doc")}
    parciais = {d.get("id_doc"): _intervalos([x for x in (d.get("paginas_ignoradas") or [])
                                              if isinstance(x, dict) and x.get("parcial")])
                for d in dados["documentos_lidos"] if d.get("id_doc")}
    for d in dados["documentos_lidos"]:
        if d.get("id_doc"):
            ids_lidos.add(d["id_doc"])
        nomes_lidos.add(d.get("arquivo", ""))

    for i, r in enumerate(dados["riscos"], start=1):
        ref = f"risco #{i}"
        for c in CAMPOS_RISCO:
            if not str(r.get(c, "")).strip():
                erros.append(f"{ref}: campo '{c}' vazio")
        if r.get("categoria") not in CATEGORIAS:
            erros.append(f"{ref}: categoria '{r.get('categoria')}' fora das quatro categorias padronizadas")
        for doc in RE_DOC.findall(str(r.get("documentos", ""))):
            if doc not in ids_lidos:
                erros.append(f"{ref}: {doc} citado como fonte, mas não consta em documentos_lidos")
        if not RE_DOC.search(str(r.get("documentos", ""))) and not any(
                n and n in str(r.get("documentos", "")) for n in nomes_lidos):
            avisos.append(f"{ref}: documento de origem não corresponde a um DOC-XXXXX nem a um arquivo lido")
        if regras_v120:
            fontes = set(RE_DOC.findall(str(r.get("documentos", ""))))
            citadas = set(RE_DOC.findall(str(r.get("paginas", "")))) | set(RE_DOC.findall(str(r.get("evidencia", ""))))
            for doc in sorted(citadas - fontes):
                erros.append(f"{ref}: {doc} aparece em 'paginas' ou 'evidencia', mas não está em 'documentos'")
            if len(fontes) > 1:
                for doc in sorted(fontes - set(RE_DOC.findall(str(r.get("paginas", ""))))):
                    erros.append(f"{ref}: {doc} está em 'documentos', mas sem localização em 'paginas'")
            for doc, pags in _paginas_por_doc(r.get("paginas", "")).items():
                proibidas = pags & ignoradas.get(doc, set())
                if proibidas:
                    erros.append(f"{ref}: cita página(s) ocultada(s) de {doc} (possível matriz de riscos): {sorted(proibidas)}")
                if pags & parciais.get(doc, set()):
                    avisos.append(f"{ref}: cita página parcialmente ocultada de {doc} {sorted(pags & parciais[doc])}: "
                                  "confirme que a citação vem do trecho preservado")
            if RE_OMISSAO.search(_norm(str(r.get("causa", "")) + " " + str(r.get("evento", "")))) and not (
                    RE_CONFERIDO.search(str(r.get("observacoes", ""))) and RE_DOC.search(str(r.get("observacoes", "")))):
                erros.append(f"{ref}: risco baseado em ausência ou incompatibilidade sem registro da conferência cruzada "
                             "nas observações ('Conferido em DOC-..., DOC-...')")
        texto = " ".join(str(r.get(c, "")) for c in ("evento", "causa", "consequencia", "observacoes"))
        if PROIBIDOS.search(texto):
            avisos.append(f"{ref}: o texto parece conter avaliação de probabilidade/impacto ou resposta, fora do escopo")
        for c in ("evento", "causa", "consequencia", "evidencia"):
            if str(r.get(c, "")).count(";") > 2:
                avisos.append(f"{ref}: uso excessivo de ponto e vírgula em '{c}'")
    eventos = [str(r.get("evento", "")).strip().lower() for r in dados["riscos"]]
    dup = {e for e in eventos if e and eventos.count(e) > 1}
    if dup:
        avisos.append(f"eventos de risco repetidos: {sorted(dup)[:5]}")
    if dados["status"] == "falha" and dados["riscos"]:
        avisos.append("obra com status 'falha' contém riscos; confira o status")
    return erros, avisos


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    with open(sys.argv[1], encoding="utf-8") as f:
        dados = json.load(f)
    erros, avisos = validar(dados)
    e2, a2, conj = validar_organizacao(dados, os.path.basename(sys.argv[1]))
    erros, avisos = erros + e2, avisos + a2
    for a in avisos:
        print("AVISO:", a)
    for e in erros:
        print("ERRO:", e)
    print(f"Resultado: {'VÁLIDO' if not erros else 'INVÁLIDO'} | conjunto={conj} | "
          f"{'rodada=' + str(dados['rodada']) if 'rodada' in dados else 'experimento=' + str(dados.get('experimento', '-'))} | riscos={len(dados.get('riscos', []))} "
          f"| erros={len(erros)} | avisos={len(avisos)}")
    return 0 if not erros else 1


if __name__ == "__main__":
    sys.exit(main())
