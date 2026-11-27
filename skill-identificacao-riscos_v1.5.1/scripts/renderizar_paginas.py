#!/usr/bin/env python3
"""
Renderiza páginas adicionais de um PDF depois da filtragem, sem desfazê-la (v1.5.0).

Uso (pelo subagente, quando o limite de imagens deixou páginas da fila visual sem PNG):
    python renderizar_paginas.py <pasta_da_obra> <DOC-XXXXX ou nome do documento> <páginas>
    ex.: python renderizar_paginas.py /tmp/identificacao_riscos/treinamento/OBR-007 DOC-00109 41,42,50-52

v1.5.0: NÃO aceita resolução livre. A resolução vem da classe de cada página registrada na extração
(textual = extracao_dpi; prancha ou digitalizada = extracao_dpi_grafico, do config). Recusa páginas
total ou parcialmente ocultadas, não verificáveis pelo OCR ou sem triagem por OCR quando a triagem
era exigida (páginas não textuais). Cada imagem gerada é registrada (documento, página, dpi, SHA-256)
no registro de renderizações do cofre, usado na consolidação para detectar desvios.
"""
import argparse
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def paginas(txt: str):
    out = set()
    for parte in txt.split(","):
        m = re.match(r"^\s*(\d+)\s*(?:-\s*(\d+))?\s*$", parte)
        if m:
            a, b = int(m.group(1)), int(m.group(2) or m.group(1))
            out.update(range(a, b + 1))
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta_obra")
    ap.add_argument("documento")
    ap.add_argument("paginas")
    a = ap.parse_args()
    sys.path.insert(0, str(AQUI))
    from comum import carregar_config
    par = carregar_config()["rodadas_formais"]["parametros"]
    obra = Path(a.pasta_obra)
    prep = json.loads((obra / "preparacao.json").read_text(encoding="utf-8"))
    # v1.5.1: <documento> = pasta do documento em extraido/ (ex.: "DOC-00009/EDITAL"); chave inequívoca
    mdo = prep["mapa_documento_original"]
    chave = Path(a.documento).as_posix()
    if chave not in mdo:  # nome curto (ex.: "DOC-00009"): aceito só se identificar uma única pasta
        cand = [k for k in mdo if Path(k).name == chave]
        if len(cand) > 1:
            print(json.dumps({"erro": f"documento ambíguo: {a.documento}; use a pasta em extraido/", "opcoes": cand},
                             ensure_ascii=False))
            return 2
        chave = cand[0] if cand else chave
    a.documento = chave
    original = mdo.get(chave)
    if not original or not original.lower().endswith(".pdf"):
        print(json.dumps({"erro": f"documento sem PDF disponível para renderização: {a.documento}"}, ensure_ascii=False))
        return 2
    pasta_doc = obra / "extraido" / a.documento
    rel_p = pasta_doc / "relatorio_extracao.json"
    rel = json.loads(rel_p.read_text(encoding="utf-8")) if rel_p.exists() else {}
    classe = rel.get("classe_pagina") or {}
    triagem = rel.get("triagem_ocr") or {}
    fila = {str(x["pagina"]) for x in rel.get("fila_inspecao_visual", [])}
    bloqueadas = set()
    prefixo = Path(rel.get("arquivo_texto") or "").name.replace("__texto.txt", "") or Path(a.documento).name
    for ctrl in [pasta_doc / f"controle_filtragem__{prefixo}.json", pasta_doc / "controle_filtragem.json"]:
        if ctrl.exists():
            c = json.loads(ctrl.read_text(encoding="utf-8"))
            bloqueadas |= set(c.get("paginas_totalmente_ocultas", [])) | set(c.get("paginas_parcialmente_ocultas", [])) \
                | set(c.get("paginas_nao_verificaveis_ocr", [])) | set(c.get("paginas_sem_triagem", []))
            if c.get("interromper"):
                print(json.dumps({"erro": "documento com interrupção do filtro: renderização bloqueada"}, ensure_ascii=False))
                return 3
    pedidas = paginas(a.paginas)
    recusadas, geradas, novos = [], [], []
    cofre = Path(prep["cofre"])
    reg_p = cofre / "registro_renderizacoes.json"
    for p in pedidas:
        sit = (triagem.get(str(p)) or {}).get("situacao")
        if p in bloqueadas:
            recusadas.append({"pagina": p, "motivo": "ocultada pelo filtro ou não verificável"})
            continue
        if str(p) in fila and sit not in ("legivel", "pouco_texto", "em_branco", "desenho_ilegivel", "imagem_complementar", "ilegivel_sem_indicio"):
            recusadas.append({"pagina": p, "motivo": "página não textual sem triagem por OCR válida"})
            continue
        if not classe and rel.get("tipo") == "pdf":
            recusadas.append({"pagina": p, "motivo": "classe de resolução não registrada na extração"})
            continue
        dpi = par["extracao_dpi_grafico"] if classe.get(str(p)) == "grafica" else par["extracao_dpi"]
        prefixo = pasta_doc / f"{a.documento}__p{p:03d}"
        r = subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", str(dpi), "-png", "-singlefile",
                            original, str(prefixo)], capture_output=True, timeout=180)
        if r.returncode == 0:
            png = Path(str(prefixo) + ".png")
            h = hashlib.sha256(png.read_bytes()).hexdigest()
            geradas.append({"png": png.name, "dpi": dpi})
            novos.append({"documento": a.documento, "prefixo": a.documento, "pagina": p, "dpi": dpi, "png": png.name,
                          "sha256": h, "classe": classe.get(str(p), "textual"), "origem": "renderizar_paginas",
                          "data": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
    if novos:
        reg = json.loads(reg_p.read_text(encoding="utf-8")) if reg_p.exists() else {"renderizacoes": []}
        reg["renderizacoes"].extend(novos)
        reg_p.write_text(json.dumps(reg, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"documento": a.documento, "geradas": geradas, "recusadas": recusadas}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
