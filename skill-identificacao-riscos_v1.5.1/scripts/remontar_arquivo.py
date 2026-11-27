#!/usr/bin/env python3
"""
Remonta, no ambiente da skill, um arquivo dividido por dividir_arquivo.py (v1.5.0). Executado pelo
agente principal (ou pelo subagente de preparação) ANTES de preparar_obra.py. Não lê conteúdo.

Uso:
    python remontar_arquivo.py <pasta_com_partes_e_manifesto> <pasta_originais> --tamanho-drive <bytes>
                               [--nome-drive "<título do original no Drive>"]

Verificações (qualquer falha = código 3 e nada é gravado em <pasta_originais>):
  * manifesto no formato esperado; partes completas, na ordem, sem sobras;
  * SHA-256 e tamanho de cada parte;
  * tamanho do original no manifesto igual ao tamanho do original informado pelo Drive
    (--tamanho-drive) e, se dado, nome igual ao título no Drive;
  * SHA-256 do arquivo remontado igual ao SHA-256 do original registrado no manifesto.
Grava <pasta_originais>/<nome original> (idêntico ao original) e imprime um registro de
rastreabilidade (manifesto, hashes, partes) para o preparacao/inventário.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta_partes")
    ap.add_argument("pasta_originais")
    ap.add_argument("--tamanho-drive", type=int, required=True)
    ap.add_argument("--nome-drive", default=None)
    a = ap.parse_args()
    pp, dest = Path(a.pasta_partes), Path(a.pasta_originais)
    mans = sorted(pp.glob("*__manifesto.json"))
    erro = None
    if len(mans) != 1:
        erro = f"esperado 1 manifesto em {pp}, encontrados {len(mans)}"
    else:
        man_bytes = mans[0].read_bytes()
        m = json.loads(man_bytes.decode("utf-8"))
        o = m.get("original") or {}
        partes = sorted(m.get("partes") or [], key=lambda x: x["ordem"])
        if m.get("formato") != "identificacao-riscos/partes-v1":
            erro = "formato de manifesto desconhecido"
        elif [p["ordem"] for p in partes] != list(range(1, len(partes) + 1)) or not partes:
            erro = "partes fora de ordem ou ausentes no manifesto"
        elif o.get("bytes") != a.tamanho_drive:
            erro = f"tamanho do original no manifesto ({o.get('bytes')}) difere do tamanho no Drive ({a.tamanho_drive})"
        elif a.nome_drive and o.get("arquivo") != a.nome_drive:
            erro = f"nome do original no manifesto ({o.get('arquivo')}) difere do título no Drive ({a.nome_drive})"
        else:
            sobras = {f.name for f in pp.glob("*.bin")} - {p["arquivo"] for p in partes}
            if sobras:
                erro = f"partes não previstas no manifesto: {sorted(sobras)}"
    if erro is None:
        h = hashlib.sha256()
        dados = bytearray()
        for p in partes:
            f = pp / p["arquivo"]
            if not f.is_file():
                erro = f"parte ausente: {p['arquivo']}"
                break
            b = f.read_bytes()
            if len(b) != p["bytes"] or sha(b) != p["sha256"]:
                erro = f"parte corrompida (tamanho ou SHA-256): {p['arquivo']}"
                break
            h.update(b)
            dados += b
        if erro is None and (len(dados) != o["bytes"] or h.hexdigest() != o["sha256"]):
            erro = "arquivo remontado difere do original (tamanho ou SHA-256)"
    if erro:
        print(json.dumps({"status": "falha", "erro": erro}, ensure_ascii=False))
        return 3
    dest.mkdir(parents=True, exist_ok=True)
    alvo = dest / o["arquivo"]
    if alvo.exists():
        print(json.dumps({"status": "falha", "erro": f"já existe em originais/: {alvo.name}"}, ensure_ascii=False))
        return 3
    alvo.write_bytes(bytes(dados))
    print(json.dumps({"status": "ok", "arquivo": o["arquivo"], "bytes": o["bytes"], "sha256": o["sha256"],
                      "partes": len(partes), "sha256_manifesto": sha(man_bytes),
                      "verificacao": "partes e arquivo remontado conferidos por SHA-256; tamanho igual ao do Drive"},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
