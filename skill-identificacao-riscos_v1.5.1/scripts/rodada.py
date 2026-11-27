#!/usr/bin/env python3
"""
Rodadas R1, R2 e R3 (v1.4.1). Executado SOMENTE pelo AGENTE PRINCIPAL.

Seis planilhas finais, uma por conjunto e rodada, geradas a partir do modelo Excel da
pesquisadora (planilha_modelo.py). Cada uma contém só os resultados da sua rodada:
  Treinamento_R1/R2/R3.xlsx  16 obras cada (48 identificações); skill em calibração permitida
                             (versão e SHA-256 registrados por execução)
  Avaliacao_R1/R2/R3.xlsx    4 obras cada (12 identificações); skill congelada, mesmo prompt,
                             mesmos parâmetros e mesmo modelo em todas as execuções

Subcomandos:
  planejar --conjunto treinamento|avaliacao_final --rodada R [--planilha <arquivo da rodada>]
      Situação das obras na rodada e a próxima execução.

  verificar-isolamento --rodada R --obra OBR-XXX --modelo-esperado <m> --modelo-sessao <m>
                       --modelo-servido <m> [--base /tmp/identificacao_riscos]
      Antes de lançar o subagente: área local só com a obra atual preparada para esta rodada, sem
      planilhas (de nenhuma rodada), resultados ou outras obras; modelo da sessão igual ao fixado.

  falha --rodada R --obra OBR-XXX --pasta-obra-id <ID> --modelo <m> --tipo <tipo>
        --etapa antes|depois --motivo "..." [--base ...]
      Grava o resultado 'falha' de uma falha técnica (tipos em config_amostra.json).

  consolidar --resultado <json> --saida <novo.xlsx> [--planilha <arquivo da mesma rodada>]
             [--outras-planilhas <arquivos das outras rodadas do conjunto>] --modelo-sessao <m>
             --modelo-servido-antes <m> --modelo-servido-depois <m> [--substituir] [--base ...]
      Valida o resultado e o grava SOMENTE na planilha da sua rodada. As planilhas das outras
      rodadas são lidas só depois do subagente, e só para conferir códigos de verificação: mesmo
      modelo fixado, mesma skill congelada (avaliação) e mesmos documentos originais da obra. Nenhum
      risco de outra rodada é lido, aproveitado ou copiado. Avaliação: sem repetição; arquivo da
      rodada encerrado depois das 4 obras. Treinamento: --substituir troca uma execução concluída
      por outra feita com uma versão diferente da skill (calibração); a anterior fica no histórico.

  reconstruir --planilha <arquivo> --saida <novo.xlsx>
  consistencia --planilhas <Treinamento_R1.xlsx> [<..._R2.xlsx> <..._R3.xlsx>]
      Mesmo conjunto, rodadas diferentes: documentos iguais por obra, versões, modelos e contagens.

Nenhum subcomando imprime o texto dos riscos.
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

import montar_prompt
import planilha_modelo as pm
from comum import carregar_config, congelamento_integro, conjunto_da_obra, interpretar_nome, nome_resultado_rodada, \
    normalizar_modelo
from validar_obra import validar, validar_organizacao

BASE_PADRAO = "/tmp/identificacao_riscos"
RODADAS = ["R1", "R2", "R3"]


class Recusa(Exception):
    pass


def agora() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def num_obra(o: str) -> int:
    return int(o.split("-")[1])


def sha_arquivo(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def estado(conj: str, cfg: dict):
    try:
        return montar_prompt.estado_skill(conj, cfg)
    except ValueError as e:
        raise Recusa(str(e)) from None


def congelamento_avaliacao():
    ok, cong, atual = congelamento_integro()
    if not ok:
        raise Recusa(f"avaliação exige a skill congelada e íntegra (sha256 atual {atual[:12]}…)")
    if not cong.get("modelo_rodadas"):
        raise Recusa("CONGELAMENTO.json sem modelo_rodadas: congele de novo informando --modelo")
    return cong


def conferir_modelos(fixo: str, **observados):
    dif = {k: v for k, v in observados.items() if normalizar_modelo(v) != fixo}
    if dif:
        raise Recusa(f"modelo diferente do fixado ({fixo}): " + ", ".join(f"{k}={v!r}" for k, v in dif.items())
                     + ". Execução bloqueada; registre falha técnica do tipo 'modelo' se ela já tiver começado")


# ---------------------------------------------------------------------------------- dados

def ler(planilha) -> dict:
    try:
        return pm.ler_dados(Path(planilha))
    except Exception as e:  # noqa: BLE001
        raise Recusa(f"{Path(planilha).name}: {e}") from None


def dados_novos(conj: str, rod: str, cfg: dict, modelo: str) -> dict:
    d = {"formato": pm.FORMATO, "conjunto": conj, "rodada": rod, "arquivo": pm.nome_arquivo(conj, rod),
         "obras": list(cfg["conjuntos"][conj]["obras"]), "criada_em": agora(), "atualizada_em": None,
         "parametros": dict(cfg["rodadas_formais"]["parametros"]), "modelo_fixado": normalizar_modelo(modelo),
         "execucoes": {}, "tentativas_com_falha": [], "substituidas": [], "encerrada": False}
    if conj == "avaliacao_final":
        cong = congelamento_avaliacao()
        d["congelamento"] = {k: cong.get(k) for k in ("versao", "sha256_global", "congelada_em", "aprovacao", "modelo_rodadas")}
        d["modelo_fixado"] = cong["modelo_rodadas"]
        d["prompt_sha256_modelo"] = montar_prompt.sha(montar_prompt.modelo())
    return d


def conferir_arquivo(d: dict, conj: str, cfg: dict, origem: str, rod: str | None = None):
    if d.get("conjunto") != conj:
        raise Recusa(f"{origem} é do conjunto {d.get('conjunto')}, não {conj}")
    if rod is not None and d.get("rodada") != rod:
        raise Recusa(f"{origem} é da rodada {d.get('rodada')}, não {rod}: cada rodada tem a sua planilha")
    par_cfg = cfg["rodadas_formais"]["parametros"]
    par_arq = d.get("parametros") or {}
    # v1.5.0: arquivos de treinamento anteriores (sem extracao_dpi_grafico) continuam válidos;
    # os parâmetros que eles registram precisam coincidir com os fixados. Avaliação: igualdade exata.
    if (conj == "avaliacao_final" and par_arq != par_cfg) or any(par_cfg.get(k) != v for k, v in par_arq.items()) \
            or not par_arq:
        raise Recusa(f"{origem}: parâmetros diferentes dos fixados no config")
    if sorted(d.get("obras", [])) != sorted(cfg["conjuntos"][conj]["obras"]):
        raise Recusa(f"{origem}: lista de obras diferente da do config")
    if conj == "avaliacao_final":
        cong = congelamento_avaliacao()
        esperado = {"versão": cong["versao"], "sha256 do congelamento": cong["sha256_global"],
                    "modelo": cong["modelo_rodadas"], "modelo de prompt": montar_prompt.sha(montar_prompt.modelo())}
        atual = {"versão": d["congelamento"]["versao"], "sha256 do congelamento": d["congelamento"]["sha256_global"],
                 "modelo": d["modelo_fixado"], "modelo de prompt": d.get("prompt_sha256_modelo")}
        dif = [k for k in esperado if esperado[k] != atual[k]]
        if dif:
            raise Recusa(f"{origem}: {', '.join(dif)} diferente(s) da skill congelada atual. Todas as execuções da "
                         "avaliação precisam da mesma skill, prompt, parâmetros e modelo")


def manual_preenchida(planilha) -> int:
    try:
        return pm.faixas_manuais(Path(planilha))
    except Exception:  # noqa: BLE001
        return 0


def situacao(d: dict | None, conj: str, rod: str, cfg: dict) -> dict:
    out = {"concluidas": [], "falha_a_refazer": [], "falha_definitiva": [], "pendentes": []}
    for ob in sorted(cfg["conjuntos"][conj]["obras"], key=num_obra):
        e = ((d or {}).get("execucoes") or {}).get(f"{ob}|{rod}") or {}
        st = (e.get("resultado") or {}).get("status")
        item = f"{ob}/{rod}"
        if st in ("concluida", "concluida_com_limitacoes"):
            out["concluidas"].append(item)
        elif st == "falha" and e.get("falha_definitiva"):
            out["falha_definitiva"].append(item)
        elif st == "falha":
            out["falha_a_refazer"].append(item)
        else:
            out["pendentes"].append(item)
    out["fila"] = sorted(out["falha_a_refazer"] + out["pendentes"], key=lambda x: num_obra(x.split("/")[0]))
    return out


# ---------------------------------------------------------------------------------- comandos

def cmd_planejar(a):
    cfg = carregar_config()
    conj, rod = a.conjunto, a.rodada
    if rod not in RODADAS:
        raise Recusa(f"rodada inválida: {rod}")
    versao, sha_skill, cong, rotulo = estado(conj, cfg)
    d = None
    if a.planilha:
        d = ler(a.planilha)
        conferir_arquivo(d, conj, cfg, Path(a.planilha).name, rod)
        if conj == "avaliacao_final" and manual_preenchida(a.planilha):
            raise Recusa("a aba COMPARACAO_MANUAL tem valores: a skill não processa mais este arquivo")
    s = situacao(d, conj, rod, cfg)
    return {"conjunto": conj, "rodada": rod, "arquivo": pm.nome_arquivo(conj, rod), "arquivo_existe": d is not None,
            "encerrado": bool(d and d.get("encerrada")), "skill": {"versao": versao, "sha256": sha_skill, "estado": rotulo},
            "modelo_fixado": (d or {}).get("modelo_fixado") or (congelamento_avaliacao()["modelo_rodadas"]
                                                                if conj == "avaliacao_final" else None),
            **{k: v for k, v in s.items() if k != "fila"}, "fila": s["fila"],
            "proxima": s["fila"][0] if s["fila"] and not (d or {}).get("encerrada") else None,
            "lembrete": "apague a cópia local da planilha antes de preparar a obra e lançar o subagente"}


def cmd_verificar_isolamento(a):
    base = Path(a.base)
    cfg = carregar_config()
    conj = conjunto_da_obra(a.obra, cfg)
    if conj is None:
        raise Recusa(f"{a.obra} fora da amostra")
    if a.rodada not in RODADAS:
        raise Recusa(f"rodada inválida: {a.rodada}")
    estado(conj, cfg)
    fixo = normalizar_modelo(a.modelo_esperado)
    if conj == "avaliacao_final" and fixo != congelamento_avaliacao()["modelo_rodadas"]:
        raise Recusa("modelo esperado diferente do fixado no congelamento")
    conferir_modelos(fixo, modelo_sessao=a.modelo_sessao, modelo_servido=a.modelo_servido)
    problemas = []
    if base.exists():
        for p in sorted(base.rglob("*")):
            rel = p.relative_to(base)
            partes = rel.parts
            if p.is_file() and p.suffix.lower() in (".xlsx", ".xlsm", ".xls") and partes[0] in ("_planilhas", "_rodadas"):
                problemas.append(f"planilha presente: {rel}")
            elif p.is_file() and re.match(r"(?i)^identificacao_", p.name) and p.suffix.lower() in (".xlsx", ".xlsm"):
                problemas.append(f"planilha de resultados presente: {rel}")
            elif p.is_file() and partes[0] in ("_planilhas", "_rodadas"):
                problemas.append(f"arquivo na área de planilhas: {rel}")
            if p.is_file() and "__resultado__" in p.name:
                problemas.append(f"resultado de execução presente: {rel}")
            if len(partes) == 2 and p.is_dir() and partes[0] in cfg["conjuntos"] and partes[1] != "_cofre" \
                    and partes != (conj, a.obra):
                problemas.append(f"pasta de outra obra/execução: {rel}")
            if len(partes) == 3 and p.is_dir() and partes[1] == "_cofre" and partes != (conj, "_cofre", a.obra):
                problemas.append(f"cofre de outra obra: {rel}")
            if len(partes) == 1 and p.is_dir() and partes[0] not in cfg["conjuntos"] and partes[0] not in ("_planilhas", "_rodadas"):
                problemas.append(f"pasta inesperada na área local: {rel}")
    pasta = base / conj / a.obra
    prep = pasta / "preparacao.json"
    if not (pasta / "extraido").is_dir() or not prep.exists():
        problemas.append("a obra ainda não foi preparada (extraido/ e preparacao.json)")
    else:
        p = json.loads(prep.read_text(encoding="utf-8"))
        if p.get("codigo_filtro") != 0:
            problemas.append(f"filtro terminou com código {p.get('codigo_filtro')}: não lance o subagente")
        if p.get("rodada") != a.rodada:
            problemas.append(f"obra preparada para a rodada {p.get('rodada')!r}, não {a.rodada}")
        if p.get("parametros") and p["parametros"] != cfg["rodadas_formais"]["parametros"]:
            problemas.append("obra preparada com parâmetros diferentes dos fixados")
    if (pasta / "originais").exists():
        problemas.append("originais/ ainda está na pasta da obra (deveria estar no cofre)")
    if problemas:
        raise Recusa("isolamento não garantido: " + " | ".join(problemas))
    return {"rodada": a.rodada, "obra": a.obra, "conjunto": conj, "isolamento": "ok", "modelo": fixo, "pasta_obra": str(pasta)}


def cmd_falha(a):
    cfg = carregar_config()
    conj = conjunto_da_obra(a.obra, cfg)
    if conj is None or a.rodada not in RODADAS:
        raise Recusa("obra ou rodada inválida")
    tipos = cfg["rodadas_formais"]["tipos_falha_tecnica"]
    if a.tipo not in tipos:
        raise Recusa(f"tipo de falha inválido: {a.tipo} (use: {', '.join(tipos)})")
    if a.tipo == "filtro_duvida" and a.etapa != "antes":
        raise Recusa("dúvida de filtro só ocorre antes do subagente")
    est = estado(conj, cfg)
    versao, sha_skill, cong, _ = est
    pasta = Path(a.base) / conj / a.obra
    pasta.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc)
    prompt = {}
    if a.etapa == "depois":
        campos = montar_prompt.campos_execucao(a.rodada, a.obra, a.pasta_obra_id, a.modelo, None, a.base, cfg, est)
        prompt = {"sha256_modelo": campos["SHA_MODELO"], "sha256_renderizado": montar_prompt.sha(montar_prompt.renderizar(campos))}
    dados = {"versao_skill": versao, "rodada": a.rodada, "conjunto": conj, "id_obra": a.obra,
             "status": "falha", "data_execucao": ts.strftime("%Y-%m-%dT%H:%M:%SZ"), "modelo": normalizar_modelo(a.modelo),
             "isolamento": "nao_iniciada" if a.etapa == "antes" else "subagente",
             "falha_tecnica": {"tipo": a.tipo, "etapa": f"{a.etapa}_do_subagente", "motivo": a.motivo},
             "pasta_conjunto_drive_id": cfg["conjuntos"][conj]["pasta_entrada_id"],
             "pasta_obra_drive_id": a.pasta_obra_id, "parametros": dict(cfg["rodadas_formais"]["parametros"]),
             "impressao_skill": {"versao": versao, "sha256_global": sha_skill}, "congelamento": cong,
             "prompt": prompt, "documentos_lidos": [], "documentos_com_falha": [], "documentos_excluidos": [],
             "limitacoes": [f"falha técnica ({tipos[a.tipo]}), {a.etapa} do subagente: {a.motivo}"], "riscos": []}
    arq = pasta / nome_resultado_rodada(a.rodada, a.obra, ts.strftime("%Y%m%dT%H%M%SZ"), "falha")
    arq.write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"arquivo": str(arq), "status": "falha", "tipo": a.tipo}


def _originais(base: Path, conj: str, obra: str):
    """v1.5.0: todos os arquivos (inclusive de subpastas) e os arquivos internos de ZIP, cada um com
    SHA-256 próprio. Nome canônico: título do arquivo; arquivo de ZIP = "<zip> > <caminho interno>"."""
    cofre = base / conj / "_cofre" / obra / "originais"
    if not cofre.is_dir():
        return None
    mapa_p = base / conj / obra / "extraido" / "mapa_arquivos.json"
    mapa = json.loads(mapa_p.read_text(encoding="utf-8")).get("arquivos", []) if mapa_p.exists() else []
    ids = {x.get("caminho"): x for x in mapa}
    out = []
    for p in sorted(cofre.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(cofre).as_posix()
        # v1.5.1: nome canônico = caminho completo (o de arquivo de subpasta deixa de ser só o título)
        e = {"arquivo": rel, "sha256": sha_arquivo(p), "bytes": p.stat().st_size,
             **({"caminho": rel} if p.parent != cofre else {})}
        m = ids.get(rel) or {}
        for k in ("id_origem", "id_doc", "id_doc_proprio"):
            if k in m:
                e[k] = m[k]
        out.append(e)
    for x in mapa:
        if x.get("origem") == "zip" and x.get("sha256"):
            out.append({"arquivo": x["arquivo"], "sha256": x["sha256"], "bytes": x.get("bytes"), "interno_de_zip": True,
                        **{k: x[k] for k in ("id_origem", "id_doc", "id_doc_proprio", "zip", "caminho_no_zip") if k in x}})
    return out


def _chave_original(x):
    """Chave de comparação entre rodadas: caminho completo (arquivo de subpasta), senão o nome canônico."""
    return x.get("caminho") or x["arquivo"]


def _dif_originais(a_lst, b_lst):
    a_map = {_chave_original(x): x["sha256"] for x in a_lst or []}
    b_map = {_chave_original(x): x["sha256"] for x in b_lst or []}
    return sorted(k for k in set(a_map) | set(b_map) if a_map.get(k) != b_map.get(k))


def _conferir_fixados(obra, originais, cfg):
    """v1.5.1: na avaliação, cada arquivo fixado da obra precisa estar entre os originais, com o tamanho e o
    SHA-256 fixados em config_amostra.json (mesmo arquivo nas três rodadas)."""
    probs = []
    por_caminho = {_chave_original(x): x for x in originais or []}
    for f in (cfg["rodadas_formais"].get("arquivos_fixados") or {}).get("arquivos", []):
        if f.get("obra") != obra:
            continue
        x = por_caminho.get(f["caminho"])
        if x is None:
            probs.append(f"arquivo fixado ausente: {f['caminho']}")
        elif x.get("bytes") != f.get("bytes"):
            probs.append(f"arquivo fixado com tamanho diferente: {f['caminho']}")
        elif not f.get("sha256"):
            probs.append(f"SHA-256 do arquivo fixado não registrado em config_amostra.json: {f['caminho']}")
        elif str(x.get("sha256", "")).lower() != str(f["sha256"]).lower():
            probs.append(f"arquivo fixado com SHA-256 diferente do fixado: {f['caminho']}")
    return probs


def cmd_consolidar(a):
    cfg = carregar_config()
    arq = Path(a.resultado)
    res = json.loads(arq.read_text(encoding="utf-8"))
    info = interpretar_nome(arq.name)
    if not info or not info.get("rodada"):
        raise Recusa(f"{arq.name}: não é um resultado de rodada")
    e1, _ = validar(res)
    e2, _, _ = validar_organizacao(res, arq.name)
    if e1 + e2:
        raise Recusa(f"resultado inválido ({len(e1 + e2)} erro(s)); rode validar_obra.py: " + " | ".join((e1 + e2)[:5]))
    obra, conj, rod = res["id_obra"], res["conjunto"], res["rodada"]
    est = estado(conj, cfg)
    versao, sha_skill, _, _ = est
    if res["impressao_skill"]["sha256_global"] != sha_skill:
        raise Recusa("o resultado foi produzido por outra versão da skill (SHA-256 diferente da skill instalada)")
    base = Path(a.base)

    outras = []
    for o in a.outras_planilhas or []:
        od = ler(o)
        conferir_arquivo(od, conj, cfg, Path(o).name)
        if od.get("rodada") == rod:
            raise Recusa(f"{Path(o).name} é da mesma rodada {rod}; informe-a em --planilha")
        outras.append(od)
    if len({od["rodada"] for od in outras}) != len(outras):
        raise Recusa("--outras-planilhas com rodadas repetidas")
    modelos_outros = {od["modelo_fixado"] for od in outras}
    if len(modelos_outros) > 1:
        raise Recusa(f"as outras rodadas têm modelos fixados diferentes: {sorted(modelos_outros)}")
    if a.planilha:
        d = ler(a.planilha)
    else:
        d = dados_novos(conj, rod, cfg, next(iter(modelos_outros)) if modelos_outros else res.get("modelo", ""))
    conferir_arquivo(d, conj, cfg, Path(a.planilha).name if a.planilha else "arquivo novo", rod)
    if modelos_outros and d["modelo_fixado"] not in modelos_outros:
        raise Recusa(f"modelo fixado desta rodada ({d['modelo_fixado']}) difere do das outras rodadas ({next(iter(modelos_outros))})")
    if a.planilha and conj == "avaliacao_final" and manual_preenchida(a.planilha):
        raise Recusa("a aba COMPARACAO_MANUAL tem valores: a skill não processa mais este arquivo")
    if d.get("encerrada") and conj == "avaliacao_final":
        raise Recusa(f"planilha da avaliação {rod} encerrada: as 4 execuções já estão registradas")

    # Modelo: fixado no arquivo (avaliação: no congelamento); qualquer mudança identificável bloqueia
    fixo = d["modelo_fixado"]
    controle_modelo = {"fixado": fixo, "resultado": res.get("modelo"), "sessao": a.modelo_sessao,
                       "servido_antes": a.modelo_servido_antes, "servido_depois": a.modelo_servido_depois,
                       "data_execucao": res.get("data_execucao"), "verificado_em": agora()}
    tipo_falha = (res.get("falha_tecnica") or {}).get("tipo")
    if res["status"] != "falha":
        conferir_modelos(fixo, modelo_resultado=res.get("modelo"), modelo_sessao=a.modelo_sessao,
                         modelo_servido_antes=a.modelo_servido_antes, modelo_servido_depois=a.modelo_servido_depois)
    elif tipo_falha != "modelo":
        try:
            conferir_modelos(fixo, modelo_sessao=a.modelo_sessao, modelo_servido_antes=a.modelo_servido_antes,
                             modelo_servido_depois=a.modelo_servido_depois)
        except Recusa as e:
            raise Recusa(f"{e}. Para registrar esta tentativa, gere a falha com --tipo modelo") from None

    # Prompt canônico reproduzível
    campos = None
    if res["isolamento"] == "subagente":
        campos = montar_prompt.campos_execucao(rod, obra, res.get("pasta_obra_drive_id", ""), res.get("modelo", ""),
                                               None, a.base, cfg, est)
        if res["prompt"]["sha256_modelo"] != campos["SHA_MODELO"]:
            raise Recusa("o resultado foi produzido com outro modelo de prompt")
        if res["prompt"]["sha256_renderizado"] != montar_prompt.sha(montar_prompt.renderizar(campos)):
            raise Recusa("sha256_renderizado não confere com o prompt canônico desta obra × rodada")

    chave = f"{obra}|{rod}"
    anterior = d["execucoes"].get(chave)
    sha_res = sha_arquivo(arq)
    vistos = {e.get("sha256_resultado") for e in d["execucoes"].values()} | \
             {t.get("sha256_resultado") for t in d["tentativas_com_falha"] + d["substituidas"]}
    if sha_res in vistos:
        raise Recusa(f"{arq.name} já foi incorporado")
    substituiu = []
    if anterior and anterior["resultado"]["status"] != "falha":
        if conj != "treinamento" or not a.substituir:
            raise Recusa(f"{obra}/{rod} já foi concluída" + ("" if conj == "treinamento" else " (avaliação não admite repetição)")
                         + ("; use --substituir com uma nova versão da skill" if conj == "treinamento" else ""))
        sha_ant = anterior["resultado"]["impressao_skill"]["sha256_global"]
        if sha_ant == sha_skill:
            raise Recusa("substituição no treinamento só é permitida com outra versão da skill (calibração)")
        d["substituidas"].append({"obra": obra, "rodada": rod, "versao_skill": anterior["resultado"].get("versao_skill"),
                                  "sha256_skill": sha_ant, "sha256_resultado": anterior.get("sha256_resultado"),
                                  "execucao": anterior, "substituida_em": agora()})
        substituiu = [anterior["resultado"].get("versao_skill")]
        anterior = None
    if anterior and anterior.get("falha_definitiva"):
        raise Recusa(f"{obra}/{rod} tem falha definitiva; não há nova tentativa")
    max_t = cfg["rodadas_formais"]["max_tentativas_por_obra"]
    feitas = sum(1 for t in d["tentativas_com_falha"] if t["obra"] == obra and t["rodada"] == rod
                 and t.get("sha256_skill") == sha_skill) + (1 if anterior else 0)
    if feitas >= max_t:
        raise Recusa(f"{obra}/{rod} já usou as {max_t} tentativas permitidas")
    tentativa = feitas + 1
    definitiva = res["status"] == "falha" and (tipo_falha == "filtro_duvida" or tentativa >= max_t)

    originais = _originais(base, conj, obra)
    if originais is None and res["status"] != "falha":
        raise Recusa("cofre da obra não encontrado: não há como registrar o SHA-256 dos documentos originais")
    filtragem = None
    ctrl = arq.parent / "extraido" / "controle_filtragem.json"
    if ctrl.exists():
        filtragem = json.loads(ctrl.read_text(encoding="utf-8"))
    elif res["status"] != "falha":
        raise Recusa("controle_filtragem.json da obra não encontrado")
    # v1.5.1: arquivos fixados (versões comprimidas) — avaliação: tamanho e SHA-256 fixados obrigatórios
    if originais is not None and conj == "avaliacao_final" and res["status"] != "falha":
        pf = _conferir_fixados(obra, originais, cfg)
        if pf:
            raise Recusa("arquivos fixados divergentes: " + " | ".join(pf))
    # mesmos documentos de entrada em todas as rodadas da obra (só SHA-256; nenhum risco é lido)
    if originais is not None:
        for od in outras:
            e = od["execucoes"].get(f"{obra}|{od['rodada']}")
            if e and e.get("originais") is not None:
                dif = _dif_originais(originais, e["originais"])
                if dif:
                    raise Recusa(f"documentos de {obra} diferentes dos usados em {od['rodada']}: {', '.join(dif)}")

    # v1.5.0: parâmetros efetivos (resolução de cada imagem, registro e hash). Treinamento: desvio vira
    # aviso de controle; avaliação: desvio bloqueia a consolidação.
    verif = None
    avisos = []
    if res["status"] != "falha" or (arq.parent / "preparacao.json").exists():
        import verificar_parametros
        verif = verificar_parametros.verificar(arq.parent, cfg)
        if verif["desvios"]:
            if conj == "avaliacao_final" and res["status"] != "falha":
                raise Recusa("desvio de parâmetros na execução (avaliação bloqueada): " + " | ".join(verif["desvios"][:10]))
            avisos = [f"desvio de parâmetros: {x}" for x in verif["desvios"]]
    # v1.5.0: cada documento lido precisa ter SHA-256 próprio (nome canônico do mapa_arquivos.json)
    if originais is not None and res["status"] != "falha":
        nomes = {x["arquivo"] for x in originais} | {x["caminho"] for x in originais if x.get("caminho")}
        sem_hash = [d0.get("arquivo") for d0 in res.get("documentos_lidos", [])
                    if d0.get("arquivo") not in nomes]
        if sem_hash:
            avisos.append("documento(s) lido(s) sem SHA-256 próprio (nome fora do mapa_arquivos.json): "
                          + "; ".join(str(x) for x in sem_hash[:10]))
    if anterior:
        d["tentativas_com_falha"].append({"obra": obra, "rodada": rod, "sha256_skill": anterior["resultado"]["impressao_skill"]["sha256_global"],
                                          "arquivo_resultado": anterior["arquivo_resultado"],
                                          "sha256_resultado": anterior.get("sha256_resultado"),
                                          "data_execucao": anterior["resultado"].get("data_execucao"),
                                          "falha_tecnica": anterior["resultado"].get("falha_tecnica"),
                                          "limitacoes": anterior["resultado"].get("limitacoes", []), "substituida_em": agora()})
    d["execucoes"][chave] = {"arquivo_resultado": arq.name, "sha256_resultado": sha_res, "resultado": res,
                             "filtragem": filtragem, "originais": originais, "prompt_campos": campos,
                             "avisos_controle": avisos, "verificacao_parametros": verif,
                             "controle_modelo": controle_modelo, "tentativa": tentativa,
                             "falha_definitiva": definitiva, "substituiu": substituiu, "consolidado_em": agora()}
    d["atualizada_em"] = agora()
    s = situacao(d, conj, rod, cfg)
    d["encerrada"] = not s["fila"]
    tot = pm.gerar(d, Path(a.saida))
    return {"conjunto": conj, "obra": obra, "rodada": rod, "planilha": pm.nome_arquivo(conj, rod),
            "status": res["status"], "versao_skill": versao,
            "tentativa": tentativa, "falha_definitiva": definitiva, "substituiu": substituiu,
            "riscos_da_execucao": len(res["riscos"]), "riscos_no_arquivo": tot["riscos"], "saida": a.saida,
            "concluidas": len(s["concluidas"]), "na_fila": len(s["fila"]), "falhas_definitivas": s["falha_definitiva"],
            "arquivo_encerrado": d["encerrada"]}


def cmd_reconstruir(a):
    d = ler(a.planilha)
    tot = pm.gerar(d, Path(a.saida))
    return {"conjunto": d["conjunto"], "saida": a.saida, **tot}


def cmd_consistencia(a):
    ds = [ler(p) for p in a.planilhas]
    conj = {d["conjunto"] for d in ds}
    if len(conj) != 1:
        raise Recusa("as planilhas precisam ser do mesmo conjunto")
    conj = conj.pop()
    rods = [d["rodada"] for d in ds]
    if len(set(rods)) != len(rods):
        raise Recusa("rodadas repetidas na comparação")
    cfg = carregar_config()
    docs_div, por_obra, versoes, modelos, shas = {}, {}, {}, set(), {}
    for d in ds:
        for k, e in sorted(d["execucoes"].items()):
            ob, rod = k.split("|")
            r = e["resultado"]
            por_obra.setdefault(ob, {})[rod] = {"status": r["status"], "riscos": len(r["riscos"]),
                                                "versao_skill": r.get("versao_skill")}
            versoes.setdefault(r.get("versao_skill"), []).append(f"{ob}/{rod}")
            shas.setdefault((r.get("impressao_skill") or {}).get("sha256_global", "")[:12], []).append(f"{ob}/{rod}")
            modelos.add(r.get("modelo"))
    for ob in por_obra:
        exs = [(d["rodada"], d["execucoes"][f"{ob}|{d['rodada']}"].get("originais")) for d in ds
               if f"{ob}|{d['rodada']}" in d["execucoes"]]
        exs = [x for x in exs if x[1] is not None]
        for i in range(1, len(exs)):
            dif = _dif_originais(exs[0][1], exs[i][1])
            if dif:
                docs_div.setdefault(ob, []).append({"entre": [exs[0][0], exs[i][0]], "arquivos": dif})
    fixados = {d["rodada"]: d.get("modelo_fixado") for d in ds}
    return {"conjunto": conj, "rodadas": sorted(rods), "modelo_fixado_por_rodada": fixados,
            "modelos_registrados": sorted(map(str, modelos - {None})),
            "versoes_por_execucao": {k: len(v) for k, v in versoes.items()},
            "skills_por_execucao": {k: len(v) for k, v in shas.items()},
            "documentos_divergentes_entre_rodadas": docs_div,
            "execucoes": {o: por_obra[o] for o in sorted(por_obra, key=num_obra)},
            "pendentes": {d["rodada"]: situacao(d, conj, d["rodada"], cfg)["fila"] for d in ds},
            "substituicoes": sum(len(d.get("substituidas", [])) for d in ds),
            "consistente": not docs_div and len(modelos - {None}) <= 1 and len(set(fixados.values())) <= 1
            and (conj == "treinamento" or len(shas) <= 1)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("planejar")
    p.add_argument("--conjunto", required=True, choices=["treinamento", "avaliacao_final"])
    p.add_argument("--rodada", required=True)
    p.add_argument("--planilha")
    p = sub.add_parser("verificar-isolamento")
    for k in ("--rodada", "--obra", "--modelo-esperado", "--modelo-sessao", "--modelo-servido"):
        p.add_argument(k, required=True)
    p.add_argument("--base", default=BASE_PADRAO)
    p = sub.add_parser("falha")
    for k in ("--rodada", "--obra", "--pasta-obra-id", "--modelo", "--tipo", "--motivo"):
        p.add_argument(k, required=True)
    p.add_argument("--etapa", required=True, choices=["antes", "depois"])
    p.add_argument("--base", default=BASE_PADRAO)
    p = sub.add_parser("consolidar")
    p.add_argument("--resultado", required=True)
    p.add_argument("--saida", required=True)
    p.add_argument("--planilha")
    p.add_argument("--substituir", action="store_true")
    p.add_argument("--outras-planilhas", nargs="*")
    for k in ("--modelo-sessao", "--modelo-servido-antes", "--modelo-servido-depois"):
        p.add_argument(k, required=True)
    p.add_argument("--base", default=BASE_PADRAO)
    p = sub.add_parser("reconstruir")
    p.add_argument("--planilha", required=True)
    p.add_argument("--saida", required=True)
    p = sub.add_parser("consistencia")
    p.add_argument("--planilhas", nargs="+", required=True)
    a = ap.parse_args()
    fn = {"planejar": cmd_planejar, "verificar-isolamento": cmd_verificar_isolamento, "falha": cmd_falha,
          "consolidar": cmd_consolidar, "reconstruir": cmd_reconstruir, "consistencia": cmd_consistencia}[a.cmd]
    try:
        out = fn(a)
    except Recusa as e:
        print(json.dumps({"erro": str(e)}, ensure_ascii=False, indent=2))
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
