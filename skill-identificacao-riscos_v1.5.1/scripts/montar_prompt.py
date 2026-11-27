#!/usr/bin/env python3
"""
Renderiza o prompt canônico do subagente para UMA execução obra × rodada (v1.4.0).

Uso:
    python montar_prompt.py --rodada R1 --obra OBR-004 --pasta-obra-id <ID do Drive> \
        --modelo <identificador do modelo> [--caminho-skill <raiz da skill>] [--base /tmp/identificacao_riscos] \
        [--texto]

Sem --texto, imprime só um JSON de controle (hashes e campos), sem o texto. Com --texto, imprime o
texto a enviar ao subagente: o modelo renderizado e, na última linha, `sha256_renderizado: <hex>`.

O modelo é o trecho de references/prompt_subagente.md entre <!-- INICIO_MODELO_RODADA --> e
<!-- FIM_MODELO_RODADA -->. Os parâmetros (dpi, máximo de imagens) vêm de config_amostra.json e a
versão e o hash, da skill instalada. Avaliação: exige a skill congelada e íntegra e o modelo fixado no
congelamento. Treinamento: aceita a skill em calibração e registra versão e SHA-256 (v1.4.0).
"""
import argparse
import hashlib
import json
import re
import sys

from comum import RAIZ_SKILL, carregar_config, congelamento_integro, conjunto_da_obra, normalizar_modelo

INICIO, FIM = "<!-- INICIO_MODELO_RODADA -->", "<!-- FIM_MODELO_RODADA -->"
BASE_PADRAO = "/tmp/identificacao_riscos"


def sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def modelo() -> str:
    txt = (RAIZ_SKILL / "references" / "prompt_subagente.md").read_text(encoding="utf-8")
    i, f = txt.index(INICIO) + len(INICIO), txt.index(FIM)
    return txt[i:f].strip("\n") + "\n"


def estado_skill(conj: str, cfg=None):
    """(versao, sha_skill, congelamento|None, estado) da skill que vai executar a obra.

    Avaliação: exige congelamento íntegro (Recusa via ValueError). Treinamento: aceita a skill em
    calibração; se ela estiver congelada e íntegra, registra também o congelamento."""
    cfg = cfg or carregar_config()
    ok, cong, atual = congelamento_integro()
    if cfg["rodadas_formais"]["exige_congelamento"][conj] and not ok:
        raise ValueError("a avaliação exige a skill congelada e íntegra: rodadas recusadas")
    if ok:
        c = {"versao": cong["versao"], "sha256_global": cong["sha256_global"]}
        return cong["versao"], atual, c, "congelada"
    return cfg["versao_skill"], atual, None, "em calibração, não congelada"


def campos_execucao(rodada: str, obra: str, pasta_obra_id: str, modelo_ia: str, caminho_skill: str | None = None,
                    base: str = BASE_PADRAO, cfg=None, estado=None) -> dict:
    cfg = cfg or carregar_config()
    conj = conjunto_da_obra(obra, cfg)
    versao, sha_skill, cong, rotulo = estado or estado_skill(conj, cfg)
    par = cfg["rodadas_formais"]["parametros"]
    return {"OBRA": obra, "RODADA": rodada, "CONJUNTO": conj, "VERSAO": versao, "ESTADO_VERSAO": rotulo,
            "SHA_SKILL": sha_skill, "CONGELAMENTO_JSON": json.dumps(cong, ensure_ascii=False) if cong else "null",
            "CAMINHO_SKILL": caminho_skill or str(RAIZ_SKILL),
            "PASTA_OBRA": f"{base.rstrip('/')}/{conj}/{obra}", "PREFIXO_RESULTADO": f"RODADA__{rodada}__{obra}__resultado__",
            "PASTA_CONJUNTO_ID": cfg["conjuntos"][conj]["pasta_entrada_id"], "PASTA_OBRA_ID": pasta_obra_id,
            "MODELO": normalizar_modelo(modelo_ia), "DPI": str(par["extracao_dpi"]), "DPI_GRAFICO": str(par["extracao_dpi_grafico"]), "MAX_IMAGENS": str(par["extracao_max_imagens"]),
            "SHA_MODELO": sha(modelo())}


def renderizar(campos: dict) -> str:
    txt = modelo()
    for k, v in campos.items():
        txt = txt.replace("{{" + k + "}}", str(v))
    restantes = re.findall(r"\{\{[A-Z_]+\}\}", txt)
    if restantes:
        raise ValueError(f"campos não preenchidos no modelo: {sorted(set(restantes))}")
    return txt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rodada", required=True)
    ap.add_argument("--obra", required=True)
    ap.add_argument("--pasta-obra-id", required=True)
    ap.add_argument("--modelo", required=True)
    ap.add_argument("--caminho-skill", default=None)
    ap.add_argument("--base", default=BASE_PADRAO)
    ap.add_argument("--texto", action="store_true")
    a = ap.parse_args()
    cfg = carregar_config()
    if a.rodada not in cfg["rodadas_formais"]["rodadas"]:
        print(json.dumps({"erro": f"rodada inválida: {a.rodada}"}, ensure_ascii=False))
        return 1
    if conjunto_da_obra(a.obra, cfg) is None:
        print(json.dumps({"erro": f"{a.obra} fora da amostra de 20 obras"}, ensure_ascii=False))
        return 1
    conj = conjunto_da_obra(a.obra, cfg)
    try:
        estado = estado_skill(conj, cfg)
    except ValueError as e:
        print(json.dumps({"erro": str(e)}, ensure_ascii=False))
        return 1
    if conj == "avaliacao_final":
        cong = congelamento_integro()[1]
        if not cong.get("modelo_rodadas") or normalizar_modelo(a.modelo) != cong["modelo_rodadas"]:
            print(json.dumps({"erro": f"modelo '{a.modelo}' diferente do fixado no congelamento "
                                      f"({cong.get('modelo_rodadas')}): execução bloqueada"}, ensure_ascii=False))
            return 1
    campos = campos_execucao(a.rodada, a.obra, a.pasta_obra_id, a.modelo, a.caminho_skill, a.base, cfg, estado)
    texto = renderizar(campos)
    h = sha(texto)
    if a.texto:
        sys.stdout.write(texto + f"\nsha256_renderizado: {h}\n")
    else:
        print(json.dumps({"sha256_modelo": campos["SHA_MODELO"], "sha256_renderizado": h, "campos": campos},
                         ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
