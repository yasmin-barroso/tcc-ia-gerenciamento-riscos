#!/usr/bin/env python3
"""
Triagem por OCR (v1.5.0; regra de página em branco corrigida na v1.5.1). Usada SOMENTE na preparação, pelo agente principal, antes de qualquer
imagem ser disponibilizada ao identificador.

Objetivo: páginas sem camada de texto (digitalizadas), pranchas, páginas com imagem relevante e
imagens avulsas não podem chegar ao identificador sem que o filtro de matrizes tenha "lido" o seu
conteúdo. O OCR produz um texto auxiliar (`<nome>__ocr.txt`) que passa pelo mesmo filtro; esse
texto NUNCA é entregue ao identificador (preparar_obra.py o move para o cofre).

Para cada página triada registra (sem conteúdo): confiança média do OCR, número de palavras,
dimensões usadas no OCR e um indicador de grade de tabela (linhas horizontais e verticais longas),
usado para tratar como "não verificável" uma página tabular cujo OCR não é confiável.

Uso como módulo:
    from triagem_ocr import verificar_ambiente, ocr_pagina_pdf, ocr_imagem
Uso como script (verificação do ambiente, com autoteste):
    python triagem_ocr.py --verificar
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

AQUI = Path(__file__).resolve().parent
MAX_LADO_PX = 5200            # limita o tamanho da imagem enviada ao OCR (pranchas grandes)


def _cfg() -> dict:
    sys.path.insert(0, str(AQUI))
    from comum import carregar_config
    return carregar_config()["rodadas_formais"]["triagem_ocr"]


def verificar_ambiente(autoteste: bool = True) -> dict:
    """Confere tesseract + idioma, pdftoppm, pypdf, Pillow e numpy; com autoteste, faz OCR de uma
    imagem sintética e exige que o texto seja reconhecido. Retorna {"ok": bool, "problemas": [...]}."""
    cfg = _cfg()
    prob, info = [], {}
    if not shutil.which("tesseract"):
        prob.append("tesseract ausente (instale: apt-get install -y tesseract-ocr tesseract-ocr-por)")
    else:
        v = subprocess.run(["tesseract", "--version"], capture_output=True, text=True)
        info["tesseract"] = (v.stdout or v.stderr).splitlines()[0] if (v.stdout or v.stderr) else "?"
        langs = subprocess.run(["tesseract", "--list-langs"], capture_output=True, text=True).stdout.split()
        if cfg["idioma"] not in langs:
            prob.append(f"idioma '{cfg['idioma']}' do tesseract ausente (apt-get install -y tesseract-ocr-por)")
    if not shutil.which("pdftoppm"):
        prob.append("pdftoppm ausente (poppler-utils)")
    for mod in ("pypdf", "PIL", "numpy", "pdfplumber"):
        try:
            __import__(mod)
        except Exception:  # noqa: BLE001
            prob.append(f"módulo Python ausente: {mod}")
    if autoteste and not prob:
        try:
            from PIL import Image, ImageDraw, ImageFont
            img = Image.new("L", (1600, 400), 255)
            dr = ImageDraw.Draw(img)
            try:
                fonte = ImageFont.truetype("DejaVuSans.ttf", 64)
            except Exception:  # noqa: BLE001
                fonte = ImageFont.load_default()
            dr.text((40, 150), "MATRIZ DE ALOCACAO DE RISCOS", fill=0, font=fonte)
            with tempfile.TemporaryDirectory() as td:
                p = Path(td) / "teste.png"
                img.save(p)
                r = ocr_imagem(p)
            ok_txt = "riscos" in r["texto"].lower() and r["confianca_media"] >= cfg["confianca_minima"]
            info["autoteste"] = {"reconhecido": ok_txt, "confianca": r["confianca_media"]}
            if not ok_txt:
                prob.append("autoteste de OCR falhou: texto sintético não reconhecido com confiança suficiente")
        except Exception as e:  # noqa: BLE001
            prob.append(f"autoteste de OCR falhou: {e}")
    return {"ok": not prob, "problemas": prob, "info": info}


def _grade_tabela(img) -> dict:
    """Estrutura de tabela: linhas horizontais longas (>= 40% da largura) e, na faixa entre a primeira e
    a última delas, linhas verticais que cruzam >= 80% dessa faixa. Remove ruído (mediana) antes.
    Também mede a fração de tinta (página em branco ~ 0)."""
    import numpy as np
    from PIL import ImageFilter
    g = img.convert("L")
    if max(g.size) > 2600:  # reduz para acelerar; linhas continuam detectáveis
        f = 2600 / max(g.size)
        g = g.resize((int(g.size[0] * f), int(g.size[1] * f)))
    g = g.filter(ImageFilter.MedianFilter(3))
    a = np.asarray(g)
    escuro = a < 200
    tinta = float((a < 128).mean())
    tinta_clara = float(escuro.mean())  # v1.5.1: traço claro (< 200), mesmo limiar da detecção de grade

    def grupos(mask):
        idx = np.where(mask)[0]
        if not idx.size:
            return []
        quebras = np.where(np.diff(idx) > 3)[0]
        ini = np.concatenate(([idx[0]], idx[quebras + 1]))
        fim = np.concatenate((idx[quebras], [idx[-1]]))
        return list(zip(ini.tolist(), fim.tolist()))
    hs = grupos(escuro.mean(axis=1) >= 0.40)
    vs = []
    if len(hs) >= 2:
        faixa = escuro[hs[0][0]:hs[-1][1] + 1, :]
        vs = grupos(faixa.mean(axis=0) >= 0.80)
    return {"linhas_horizontais": len(hs), "linhas_verticais": len(vs),
            "grade": len(hs) >= 3 and len(vs) >= 2, "tinta": round(tinta, 4), "tinta_clara": round(tinta_clara, 4)}


def ocr_imagem(caminho: Path) -> dict:
    """OCR (tesseract, TSV) de uma imagem. Retorna texto por linha, confiança média e nº de palavras."""
    cfg = _cfg()
    from PIL import Image
    img = Image.open(caminho)
    img.load()
    escala = 1.0
    if max(img.size) > MAX_LADO_PX:
        escala = MAX_LADO_PX / max(img.size)
        img = img.resize((int(img.size[0] * escala), int(img.size[1] * escala)))
    grade = _grade_tabela(img)
    import os
    env = dict(os.environ, OMP_THREAD_LIMIT="1")  # paralelismo é feito por página, não dentro do tesseract

    def rodar(psm):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "pagina.png"
            img.convert("L").save(p)
            try:
                r = subprocess.run(["tesseract", str(p), "stdout", "-l", cfg["idioma"], "--psm", psm, "tsv"],
                                   capture_output=True, text=True, timeout=cfg.get("tempo_maximo_pagina_s", 180), env=env)
            except subprocess.TimeoutExpired:
                raise RuntimeError("OCR excedeu o tempo máximo por página") from None
        if r.returncode != 0:
            raise RuntimeError(f"tesseract falhou: {r.stderr[-200:]}")
        linhas, confs = {}, []
        for ln in r.stdout.splitlines()[1:]:
            c = ln.split("\t")
            if len(c) < 12 or not c[11].strip():
                continue
            try:
                conf = float(c[10])
            except ValueError:
                continue
            if conf < 0:
                continue
            chave = (int(c[2]), int(c[3]), int(c[4]))  # bloco, parágrafo, linha
            linhas.setdefault(chave, []).append(c[11])
            confs.append(conf)
        return linhas, confs
    linhas, confs = rodar("3")
    # Tabelas e páginas com pouco texto: segunda passagem em modo de texto esparso (células)
    if grade["grade"] or len(confs) < cfg["palavras_minimas"]:
        l2, c2 = rodar("11")
        if len(c2) > len(confs):
            extra = [" ".join(v) for _, v in sorted(l2.items())]
            base_txt = [" ".join(v) for _, v in sorted(linhas.items())]
            linhas = {(i,): [x] for i, x in enumerate(base_txt + ["[CÉLULAS]"] + extra)}
            confs = c2
    texto = "\n".join(" ".join(v) for _, v in sorted(linhas.items()))
    return {"texto": texto, "confianca_media": round(sum(confs) / len(confs), 1) if confs else 0.0,
            "palavras": len(confs), "palavras_alta_confianca": sum(1 for c in confs if c >= 80),
            "escala": round(escala, 3), "grade": grade}


def ocr_pagina_pdf(pdf: Path, pagina: int) -> dict:
    cfg = _cfg()
    with tempfile.TemporaryDirectory() as td:
        pref = Path(td) / "p"
        subprocess.run(["pdftoppm", "-f", str(pagina), "-l", str(pagina), "-r", str(cfg["dpi_ocr"]), "-gray",
                        "-png", "-singlefile", str(pdf), str(pref)], check=True, capture_output=True, timeout=600)
        return ocr_imagem(Path(str(pref) + ".png"))


def classificar(r: dict, prancha: bool = False, texto_nativo: bool = False) -> str:
    """Situação de triagem de uma página não textual (v1.5.0):
    'legivel'               OCR confiável: média >= confianca_minima com >= palavras_minimas palavras, ou
                            >= palavras_alta_confianca_minimas palavras lidas com confiança >= 80 (pranchas e
                            desenhos têm média baixa por causa dos traços, mas os rótulos são lidos);
                            o filtro decide sobre o texto do OCR;
    'em_branco'             página sem grade de tabela, sem palavra lida e praticamente sem traço (escuro ou claro);
    'nao_verificavel'       grade de tabela sem leitura confiável (possível matriz digitalizada): ocultada;
    'pouco_texto'           pouco texto, lido com confiança, sem grade: entregue (o filtro avalia o que foi lido);
    'imagem_complementar'   página com camada de texto nativa (o texto passa pelo filtro), sem grade, cuja
                            imagem não é legível pelo OCR (fotos, logotipos): entregue;
    'desenho_ilegivel'      prancha de grande formato sem grade, ilegível ao OCR: entregue, limitação registrada;
    'ilegivel_sem_indicio'  digitalizada com OCR de baixa confiança, mas com texto suficiente lido, sem grade e sem
                            vocabulário de matriz: entregue, limitação registrada;
    'nao_verificavel'       grade de tabela ou indício de matriz sem leitura confiável, ou página digitalizada
                            quase sem texto lido: ocultada por precaução."""
    cfg = _cfg()
    conf_ok = r["confianca_media"] >= cfg["confianca_minima"]
    muitas = r["palavras"] >= cfg["palavras_minimas"]
    alta = r.get("palavras_alta_confianca", 0) >= cfg.get("palavras_alta_confianca_minimas", 20)
    if (conf_ok and muitas) or alta:
        return "legivel"
    # v1.5.1: só é "em branco" a página sem grade de tabela, sem palavra lida e sem traço, nem escuro
    # (< 128) nem claro (< 200). Grade detectada nunca é página em branco: segue para a regra da grade.
    g = r["grade"]
    if (not g.get("grade") and r["palavras"] == 0 and g.get("tinta", 1) < 0.002
            and g.get("tinta_clara", 1) < 0.002):
        return "em_branco"
    if r["grade"]["grade"] or indicio_matriz(r.get("texto", "")):
        return "nao_verificavel"
    if conf_ok:
        return "pouco_texto"
    if texto_nativo:
        return "imagem_complementar"
    if prancha:
        return "desenho_ilegivel"
    # digitalizada ilegível: só é entregue se o OCR leu texto suficiente para afastar indícios de matriz
    return "ilegivel_sem_indicio" if muitas else "nao_verificavel"


def indicio_matriz(texto: str) -> bool:
    """Vocabulário típico de matriz/análise de riscos no texto lido pelo OCR (mesmo com baixa confiança)."""
    import re
    import unicodedata
    n = unicodedata.normalize("NFKD", texto.lower())
    n = "".join(c for c in n if not unicodedata.combining(c))
    if re.search(r"probabilidad|mitigac|alocacao|severidad|matriz\s+de", n):
        return True
    niveis = {w for w in ("rara", "improvavel", "possivel", "provavel", "alta", "media", "baixa", "alto", "medio", "baixo")
              if re.search(r"\b" + w + r"\b", n)}
    return bool(re.search(r"\briscos?\b", n)) and (len(niveis) >= 2 or "impacto" in n)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificar", action="store_true")
    a = ap.parse_args()
    v = verificar_ambiente(autoteste=True)
    print(json.dumps(v, ensure_ascii=False, indent=2))
    return 0 if v["ok"] else 4


if __name__ == "__main__":
    sys.exit(main())
