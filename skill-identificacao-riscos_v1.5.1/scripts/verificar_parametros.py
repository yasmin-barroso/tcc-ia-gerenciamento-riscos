#!/usr/bin/env python3
"""
Verificação dos parâmetros EFETIVAMENTE usados numa execução (v1.5.0). Executado pelo agente
principal (rodada.py consolidar chama esta verificação; também pode ser rodado à parte).

Uso:
    python verificar_parametros.py <pasta_da_obra>

Confere, sem ler conteúdo:
  * preparacao.json: parâmetros iguais aos fixados no config;
  * cada imagem em extraido/: registrada no registro de renderizações do cofre (documento, página,
    dpi, SHA-256) e com o mesmo SHA-256 (imagem nova, alterada ou gerada por outro meio = desvio);
  * resolução efetiva de cada imagem de página, calculada pelo tamanho em pixels e pelo tamanho da
    página no PDF original (cofre), igual à fixada para a classe da página (textual ou gráfica),
    com tolerância de 2%;
  * nenhum texto de OCR em extraido/.
Imprime {"parametros_efetivos": ..., "imagens_verificadas": n, "desvios": [...]}. Código 0 sem
desvios, 5 com desvios.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
TOLERANCIA = 0.02


def _tamanho_pagina(pdf: str, pagina: int):
    try:
        from pypdf import PdfReader
        pg = PdfReader(pdf).pages[pagina - 1]
        w, h = float(pg.mediabox.width), float(pg.mediabox.height)
        if (pg.get("/Rotate") or 0) % 180:
            w, h = h, w
        return w, h
    except Exception:  # noqa: BLE001
        return None


def verificar(pasta_obra: Path, cfg: dict | None = None) -> dict:
    sys.path.insert(0, str(AQUI))
    from comum import carregar_config
    cfg = cfg or carregar_config()
    par = cfg["rodadas_formais"]["parametros"]
    desvios = []
    prep_p = pasta_obra / "preparacao.json"
    if not prep_p.exists():
        return {"parametros_efetivos": None, "imagens_verificadas": 0, "desvios": ["preparacao.json ausente"]}
    prep = json.loads(prep_p.read_text(encoding="utf-8"))
    if prep.get("parametros") != par:
        desvios.append(f"preparação com parâmetros {prep.get('parametros')} diferentes dos fixados {par}")
    cofre = Path(prep.get("cofre", ""))
    reg_p = cofre / "registro_renderizacoes.json"
    reg = json.loads(reg_p.read_text(encoding="utf-8"))["renderizacoes"] if reg_p.exists() else None
    if reg is None:
        desvios.append("registro de renderizações ausente no cofre (preparação anterior à v1.5.0?)")
        reg = []
    por_png = {}
    for e in reg:
        por_png[(e["documento"], e["png"])] = e  # o último registro de cada imagem prevalece
    extraido = pasta_obra / "extraido"
    seguro = lambda s: re.sub(r"[^A-Za-z0-9._-]+", "_", s)[:80]  # noqa: E731 (igual a extrair_documento.nome_seguro)
    # v1.5.1: PDF de origem por pasta do documento em extraido/ (chave inequívoca); preparações anteriores
    # (chave = nome-base) usam a busca por nome-base, só quando ela não é ambígua.
    por_pasta = {Path(k).as_posix(): v for k, v in (prep.get("mapa_documento_original") or {}).items()
                 if str(v).lower().endswith(".pdf")}
    candidatos = {}
    for v in list(cofre.glob("originais/**/*.pdf")) + list(cofre.glob("extraido_bruto/**/*.pdf")):
        candidatos.setdefault(seguro(v.stem), set()).add(str(v))
    for k, v in por_pasta.items():
        candidatos.setdefault(seguro(Path(k).name), set()).add(v)
    pdfs = {k: next(iter(v)) for k, v in candidatos.items() if len(v) == 1}
    usados = {"textual": set(), "grafica": set()}
    n = 0
    for f in extraido.rglob("*__ocr.txt"):
        desvios.append(f"texto de OCR em extraido/: {f.relative_to(extraido)}")
    for png in sorted(extraido.rglob("*.png")):
        doc = str(png.parent.relative_to(extraido))
        if png.name.endswith("__img.png"):
            continue  # imagem avulsa convertida na extração: sem resolução de página
        n += 1
        e = por_png.get((doc, png.name))
        h = hashlib.sha256(png.read_bytes()).hexdigest()
        if e is None:
            desvios.append(f"imagem sem registro de renderização: {doc}/{png.name}")
            continue
        if e.get("sha256") != h:
            desvios.append(f"imagem diferente da registrada (SHA-256): {doc}/{png.name}")
        classe = e.get("classe") or "textual"
        esperado = par["extracao_dpi_grafico"] if classe == "grafica" else par["extracao_dpi"]
        if e.get("dpi") != esperado:
            desvios.append(f"{doc}/{png.name}: registrada com {e.get('dpi')} dpi, fixado {esperado} dpi ({classe})")
        m = re.match(r"^(.*)__p(\d{3,})\.png$", png.name)
        original = (por_pasta.get(doc) or pdfs.get(m.group(1))) if m else None
        if original and original.lower().endswith(".pdf"):
            tam = _tamanho_pagina(original, int(m.group(2)))
            if tam:
                from PIL import Image
                with Image.open(png) as im:
                    wpx, hpx = im.size
                efetivo = round(wpx * 72 / tam[0]) if tam[0] else None
                if efetivo is not None:
                    usados[classe].add(efetivo)
                    if abs(efetivo - esperado) > TOLERANCIA * esperado:
                        desvios.append(f"{doc}/{png.name}: resolução efetiva {efetivo} dpi, fixada {esperado} dpi ({classe})")
    return {"parametros_efetivos": {"extracao_dpi_textual_observado": sorted(usados["textual"]),
                                    "extracao_dpi_grafico_observado": sorted(usados["grafica"]),
                                    "extracao_max_imagens": (prep.get("parametros") or {}).get("extracao_max_imagens"),
                                    "fixados": par},
            "imagens_verificadas": n, "desvios": desvios}


def main():
    r = verificar(Path(sys.argv[1]).resolve())
    print(json.dumps(r, ensure_ascii=False, indent=2))
    return 5 if r["desvios"] else 0


if __name__ == "__main__":
    sys.exit(main())
