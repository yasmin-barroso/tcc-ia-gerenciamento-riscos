#!/usr/bin/env python3
"""
Divide um arquivo grande (PDF, ZIP ou qualquer outro) em partes de até 9 MB, SEM PERDA, para que o
conector do Google Drive (limite de 10 MB por download) consiga baixá-lo. v1.5.0.

É executado pela PESQUISADORA, no próprio computador (Windows, macOS ou Linux), com Python 3.8+ e
SEM nenhuma biblioteca adicional. Não abre, não lê e não altera o conteúdo do arquivo: só copia os
bytes em partes e grava um manifesto de rastreabilidade. O original não é modificado.

Uso:
    python dividir_arquivo.py <arquivo_original> [--saida <pasta>] [--tamanho-parte 9437184]

Gera, numa pasta nova "<nome>__partes" (ou em --saida):
    <nome>.part001.bin, <nome>.part002.bin, ...      bytes consecutivos do original
    <nome>__manifesto.json                            nome, tamanho e SHA-256 do original e de cada parte

A skill (remontar_arquivo.py) junta as partes, confere cada SHA-256, o tamanho e o SHA-256 do
arquivo remontado, que fica byte a byte idêntico ao original (mesmas páginas, mesma resolução).
"""
import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

PARTE_PADRAO = 9 * 1024 * 1024


def main():
    ap = argparse.ArgumentParser(description="Divide um arquivo em partes sem perda, com manifesto SHA-256.")
    ap.add_argument("arquivo")
    ap.add_argument("--saida", default=None)
    ap.add_argument("--tamanho-parte", type=int, default=PARTE_PADRAO)
    a = ap.parse_args()
    orig = Path(a.arquivo)
    if not orig.is_file():
        print(f"arquivo não encontrado: {orig}")
        return 2
    if a.tamanho_parte > 9_900_000 or a.tamanho_parte < 1_000_000:
        print("tamanho de parte deve ficar entre 1 MB e 9,9 MB")
        return 2
    saida = Path(a.saida) if a.saida else orig.parent / f"{orig.name}__partes"
    saida.mkdir(parents=True, exist_ok=False)
    h_total = hashlib.sha256()
    partes = []
    with open(orig, "rb") as f:
        n = 0
        while True:
            bloco = f.read(a.tamanho_parte)
            if not bloco:
                break
            n += 1
            nome = f"{orig.name}.part{n:03d}.bin"
            (saida / nome).write_bytes(bloco)
            h_total.update(bloco)
            partes.append({"ordem": n, "arquivo": nome, "bytes": len(bloco),
                           "sha256": hashlib.sha256(bloco).hexdigest()})
    tamanho = orig.stat().st_size
    if sum(p["bytes"] for p in partes) != tamanho:
        print("erro: soma das partes difere do tamanho do original")
        return 1
    manifesto = {"formato": "identificacao-riscos/partes-v1", "versao_script": "1.5.0",
                 "original": {"arquivo": orig.name, "bytes": tamanho, "sha256": h_total.hexdigest()},
                 "tamanho_parte": a.tamanho_parte, "partes": partes,
                 "gerado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "observacao": "divisão binária sem perda; o arquivo remontado é idêntico ao original"}
    (saida / f"{orig.name}__manifesto.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2),
                                                        encoding="utf-8")
    print(f"{len(partes)} parte(s) gravadas em: {saida}")
    print(f"SHA-256 do original: {manifesto['original']['sha256']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
