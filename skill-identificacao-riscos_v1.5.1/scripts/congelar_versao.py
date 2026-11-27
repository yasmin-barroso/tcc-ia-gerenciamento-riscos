#!/usr/bin/env python3
"""
Congela e verifica a versão da skill usada nas rodadas formais (R1, R2, R3).

Uso:
    python congelar_versao.py verificar
        Mostra se a skill está congelada e se os arquivos atuais são idênticos aos congelados.
        Código de saída 0 = congelada e íntegra (avaliação final permitida); 1 = caso contrário.

    python congelar_versao.py impressao
        Mostra a impressão digital (SHA-256) dos arquivos atuais, sem gravar nada.

    python congelar_versao.py congelar --versao X.Y.Z --modelo <identificador> --aprovacao "texto da aprovação"
        Grava CONGELAMENTO.json na raiz da skill. Use SOMENTE quando a pesquisadora pedir
        explicitamente o congelamento, depois de encerrado o treinamento. A versão informada
        precisa coincidir com config_amostra.json e com o SKILL.md. --modelo fixa o modelo das
        rodadas formais (v1.3.0): R1, R2 e R3 recusam execuções com outro modelo.

O congelamento não impede edições no arquivo, mas qualquer alteração posterior muda a
impressão digital, e o modo Avaliação Final passa a recusar a execução.
"""
import argparse
import json
import re
import sys
from datetime import datetime, timezone

from comum import ARQ_CONGELAMENTO, RAIZ_SKILL, carregar_config, impressao_digital, normalizar_modelo


def versao_skill_md() -> str | None:
    m = re.search(r"Versão da skill:\s*\*\*(\d+\.\d+\.\d+)\*\*", (RAIZ_SKILL / "SKILL.md").read_text(encoding="utf-8"))
    return m.group(1) if m else None


def verificar() -> int:
    arq = RAIZ_SKILL / ARQ_CONGELAMENTO
    atual = impressao_digital()
    if not arq.exists():
        print(json.dumps({"congelada": False, "avaliacao_final_permitida": False,
                          "motivo": "skill não congelada (CONGELAMENTO.json ausente)",
                          "versao_atual": carregar_config()["versao_skill"],
                          "sha256_atual": atual["sha256_global"]}, ensure_ascii=False, indent=2))
        return 1
    cong = json.loads(arq.read_text(encoding="utf-8"))
    divergentes = sorted(
        set(k for k in cong["arquivos"] if cong["arquivos"][k] != atual["arquivos"].get(k))
        | set(k for k in atual["arquivos"] if k not in cong["arquivos"]))
    ok = not divergentes and cong["sha256_global"] == atual["sha256_global"]
    print(json.dumps({"congelada": True, "avaliacao_final_permitida": ok,
                      "versao_congelada": cong["versao"], "congelada_em": cong["congelada_em"],
                      "aprovacao": cong.get("aprovacao"), "sha256_congelado": cong["sha256_global"],
                      "sha256_atual": atual["sha256_global"], "modelo_rodadas": cong.get("modelo_rodadas"),
                      "arquivos_divergentes": divergentes},
                     ensure_ascii=False, indent=2))
    return 0 if ok else 1


def congelar(versao: str, aprovacao: str, modelo: str) -> int:
    cfg_v, md_v = carregar_config()["versao_skill"], versao_skill_md()
    if not (versao == cfg_v == md_v):
        print(f"ERRO: versão informada ({versao}), config_amostra.json ({cfg_v}) e SKILL.md ({md_v}) divergem.")
        return 1
    if not aprovacao.strip():
        print("ERRO: informe o registro da aprovação (por exemplo, data e quem aprovou).")
        return 1
    if not normalizar_modelo(modelo):
        print("ERRO: informe o identificador do modelo das rodadas formais (--modelo).")
        return 1
    # v1.5.1: os arquivos fixados da avaliação precisam ter SHA-256 registrado antes do congelamento
    sem_sha = [f"{f.get('obra')}: {f.get('caminho')}" for f in
               (carregar_config()["rodadas_formais"].get("arquivos_fixados") or {}).get("arquivos", []) if not f.get("sha256")]
    if sem_sha:
        print("ERRO: arquivos fixados sem SHA-256 em config_amostra.json (rodadas_formais.arquivos_fixados): "
              + "; ".join(sem_sha))
        return 1
    imp = impressao_digital()
    dados = {"versao": versao, "modelo_rodadas": normalizar_modelo(modelo), "congelada_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
             "aprovacao": aprovacao, "sha256_global": imp["sha256_global"], "arquivos": imp["arquivos"]}
    (RAIZ_SKILL / ARQ_CONGELAMENTO).write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"congelada": True, "versao": versao, "modelo_rodadas": dados["modelo_rodadas"],
                      "sha256_global": imp["sha256_global"]}, ensure_ascii=False))
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("verificar")
    sub.add_parser("impressao")
    c = sub.add_parser("congelar")
    c.add_argument("--versao", required=True)
    c.add_argument("--aprovacao", required=True)
    c.add_argument("--modelo", required=True)
    a = ap.parse_args()
    if a.cmd == "verificar":
        return verificar()
    if a.cmd == "impressao":
        print(json.dumps(impressao_digital(), ensure_ascii=False, indent=2))
        return 0
    return congelar(a.versao, a.aprovacao, a.modelo)


if __name__ == "__main__":
    sys.exit(main())
