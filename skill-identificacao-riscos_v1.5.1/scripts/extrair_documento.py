#!/usr/bin/env python3
"""
Extrai o conteúdo de um documento de obra para leitura pela skill identificacao-riscos.

Uso:
    python extrair_documento.py <arquivo_local> <pasta_saida> [--dpi 110] [--dpi-grafico 200] [--max-imagens 40]

v1.5.0: resolução fixa por classe de página (textual: --dpi; prancha ou digitalizada: --dpi-grafico),
registrada página a página; triagem por OCR (triagem_ocr.py) de toda página da fila visual e de
imagens avulsas, gravada em <nome>__ocr.txt para o filtro (nunca entregue ao identificador);
SHA-256 de cada arquivo interno de ZIP.

O que faz:
  * PDF  -> texto por página (pdfplumber/pypdf) + diagnóstico de cada página
            (com texto, pouco texto, sem texto/digitalizada, prancha, com desenho/imagem relevante)
            + renderização em PNG das páginas que exigem inspeção visual (pdftoppm), em ordem de
            prioridade e ignorando logotipos e cabeçalhos repetidos (v1.2.1).
  * DOCX -> texto por parágrafo e tabelas (python-docx). DOCX não tem paginação fixa.
  * DOC/XLS/ODT/ODS/RTF -> conversão via LibreOffice (se disponível) e depois extração.
  * XLSX/XLSM/CSV -> conteúdo por aba e linha (openpyxl/pandas).
  * ZIP  -> extração segura em subpasta e processamento recursivo de cada arquivo.
  * PNG/JPG/TIF -> registrado para inspeção visual (cópia em PNG).

Saída (em <pasta_saida>):
  * relatorio_extracao.json  -> diagnóstico por arquivo, páginas e limitações.
  * <nome>__texto.txt        -> texto marcado com [PÁGINA n] / [ABA x] / [PARÁGRAFO n].
  * <nome>__pNNN.png         -> páginas renderizadas para leitura visual.

O script NÃO interpreta o conteúdo. Ele apenas prepara o material e informa o que
não pôde ser lido, para que a análise registre as limitações corretamente.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

TEXTO_MINIMO_PAGINA = 80          # abaixo disso a página é tratada como gráfica/digitalizada
LIMITE_ZIP_BYTES = 500 * 1024 * 1024
EXT_IMAGEM = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".gif"}
EXT_CONVERTER_PDF = {".doc", ".odt", ".rtf", ".wpd"}
EXT_CONVERTER_XLSX = {".xls", ".ods"}


def nome_seguro(p: Path) -> str:
    return re.sub(r"[^A-Za-z0-9._-]+", "_", p.stem)[:80]


def destinos_unicos(caminhos):
    """v1.5.1: pasta de extração de cada arquivo, relativa à pasta-mãe: <pasta>/<nome-base>. Se dois arquivos
    da mesma pasta têm o mesmo nome-base (ex.: PLANILHA.pdf e PLANILHA.xlsx), cada um usa
    <pasta>/<nome-base>__<extensão>. Nunca há dois arquivos com o mesmo destino (ValueError se houver)."""
    grupos = {}
    for c in caminhos:
        grupos.setdefault((c.parent.as_posix().lower(), c.stem.lower()), []).append(c)
    out = {}
    for (_, _), cs in grupos.items():
        for c in cs:
            ext = c.suffix.lower().lstrip(".") or "semext"
            out[c] = c.parent / (c.stem if len(cs) == 1 else f"{c.stem}__{ext}")
    vistos = {}
    for c, d in out.items():
        k = d.as_posix().lower()
        if k in vistos:
            raise ValueError(f"destino de extração repetido: {vistos[k]} e {c}")
        vistos[k] = c
    return out


def tem(cmd: str) -> bool:
    return shutil.which(cmd) is not None


def libreoffice_converter(arq: Path, destino: Path, formato: str):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    if not exe:
        return None, "LibreOffice indisponível no ambiente"
    destino.mkdir(parents=True, exist_ok=True)
    try:
        subprocess.run([exe, "--headless", "--convert-to", formato, "--outdir", str(destino), str(arq)],
                       check=True, capture_output=True, timeout=300)
    except Exception as e:  # noqa: BLE001
        return None, f"falha na conversão LibreOffice: {e}"
    ext = "." + formato.split(":")[0]
    out = destino / (arq.stem + ext)
    return (out, None) if out.exists() else (None, "conversão não gerou arquivo")


def sha256_arquivo(p: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def renderizar_paginas(pdf: Path, paginas, saida: Path, dpi_de: dict, orcamento: dict):
    """v1.5.0: a resolução de cada página vem de dpi_de[pagina] (fixada por classe) e fica registrada."""
    geradas, nao_geradas, registro = [], [], []
    if not tem("pdftoppm"):
        return [], list(paginas), []
    for n in paginas:
        if orcamento["restante"] <= 0:
            nao_geradas.append(n)
            continue
        prefixo = saida / f"{nome_seguro(pdf)}__p{n:03d}"
        try:
            subprocess.run(["pdftoppm", "-f", str(n), "-l", str(n), "-r", str(dpi_de[n]), "-png",
                            "-singlefile", str(pdf), str(prefixo)],
                           check=True, capture_output=True, timeout=180)
            geradas.append(str(prefixo) + ".png")
            registro.append({"pagina": n, "dpi": dpi_de[n], "png": prefixo.name + ".png",
                             "sha256": sha256_arquivo(Path(str(prefixo) + ".png")), "origem": "extracao"})
            orcamento["restante"] -= 1
        except Exception:  # noqa: BLE001
            nao_geradas.append(n)
    return geradas, nao_geradas, registro


def triar_paginas(pdf: Path, paginas, saida: Path, pranchas=(), com_texto=()) -> dict:
    """OCR de triagem (v1.5.0) das páginas indicadas, em paralelo. Grava <nome>__ocr.txt."""
    from concurrent.futures import ThreadPoolExecutor
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import triagem_ocr as tri
    res, partes = {}, []

    def um(n):
        try:
            r = tri.ocr_pagina_pdf(pdf, n)
            return n, r, None
        except Exception as e:  # noqa: BLE001
            return n, None, str(e)[:200]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for n, r, err in ex.map(um, sorted(paginas)):
            if err:
                res[n] = {"situacao": "falha_ocr", "erro": err}
                continue
            res[n] = {"situacao": tri.classificar(r, prancha=n in pranchas, texto_nativo=n in com_texto),
                      "confianca_media": r["confianca_media"],
                      "palavras": r["palavras"], "palavras_alta_confianca": r.get("palavras_alta_confianca"), "grade_tabela": r["grade"]["grade"], "tinta": r["grade"].get("tinta"),
                      "linhas_h": r["grade"]["linhas_horizontais"], "linhas_v": r["grade"]["linhas_verticais"]}
            partes.append(f"\n[PÁGINA {n}]\n{r['texto']}")
    if partes:
        (saida / f"{nome_seguro(pdf)}__ocr.txt").write_text("".join(partes), encoding="utf-8")
    return res


def _assinatura_imagem(img) -> tuple:
    """Assinatura aproximada (tamanho e posição) para reconhecer logotipos e cabeçalhos repetidos."""
    return (round(float(img.get("width", 0)) / 5), round(float(img.get("height", 0)) / 5),
            round(float(img.get("x0", 0)) / 10), round(float(img.get("top", 0)) / 10))


PRIORIDADE = {"sem_texto": 1, "prancha": 2, "grafica": 3, "pouco_texto": 4}


def extrair_pdf(arq: Path, saida: Path, dpi: int, orcamento: dict, dpi_grafico: int = 200, ocr: bool = True) -> dict:
    """v1.2.1: a fila de inspeção visual ignora logotipos/cabeçalhos repetidos e imagens pequenas e é
    priorizada (sem texto > prancha > desenho/imagem relevante > pouco texto) antes de aplicar o limite."""
    info = {"tipo": "pdf", "paginas": 0, "paginas_com_texto": [], "paginas_pouco_texto": [],
            "paginas_sem_texto": [], "paginas_com_imagem_ou_desenho": [], "paginas_prancha": [],
            "imagens_repetidas_ignoradas": 0, "fila_inspecao_visual": [], "imagens_renderizadas": [],
            "paginas_nao_renderizadas": [], "limitacoes": []}
    linhas, dados = [], []
    try:
        import pdfplumber
        with pdfplumber.open(str(arq)) as pdf:
            info["paginas"] = len(pdf.pages)
            for i, pg in enumerate(pdf.pages, start=1):
                try:
                    txt = pg.extract_text() or ""
                except Exception:  # noqa: BLE001
                    txt = ""
                    info["limitacoes"].append(f"página {i}: falha na extração de texto")
                largura, altura = float(pg.width), float(pg.height)
                try:
                    imgs = list(pg.images)
                    vetores = len(pg.lines) + len(pg.curves) + len(pg.rects)
                except Exception:  # noqa: BLE001
                    imgs, vetores = [], 0
                dados.append({"pag": i, "chars": len(txt.strip()), "area": max(largura * altura, 1.0),
                              "prancha": max(largura, altura) > 1300, "imgs": imgs, "vetores": vetores})
                linhas.append(f"\n[PÁGINA {i}]\n{txt}")
    except Exception as e:  # noqa: BLE001
        try:
            from pypdf import PdfReader
            r = PdfReader(str(arq))
            info["paginas"] = len(r.pages)
            info["limitacoes"].append(f"pdfplumber falhou ({e}); texto obtido com pypdf sem diagnóstico gráfico")
            for i, pg in enumerate(r.pages, start=1):
                txt = pg.extract_text() or ""
                (info["paginas_com_texto"] if len(txt.strip()) >= TEXTO_MINIMO_PAGINA else info["paginas_sem_texto"]).append(i)
                linhas.append(f"\n[PÁGINA {i}]\n{txt}")
        except Exception as e2:  # noqa: BLE001
            info["limitacoes"].append(f"PDF ilegível: {e2}")
            info["status_leitura"] = "falha"
            return info

    # Imagens que se repetem (mesmo tamanho e posição) em 3+ páginas ou em 30%+ delas = logotipo/cabeçalho.
    from collections import Counter
    cont = Counter(_assinatura_imagem(im) for d in dados for im in d["imgs"])
    limite_rep = max(3, int(0.3 * max(len(dados), 1)))
    repetidas = {k for k, n in cont.items() if n >= limite_rep}
    fila = []
    for d in dados:
        relevantes = [im for im in d["imgs"] if _assinatura_imagem(im) not in repetidas]
        info["imagens_repetidas_ignoradas"] += len(d["imgs"]) - len(relevantes)
        area_img = sum(float(im.get("width", 0)) * float(im.get("height", 0)) for im in relevantes
                       if float(im.get("width", 0)) * float(im.get("height", 0)) >= 0.05 * d["area"])
        grafica = area_img >= 0.20 * d["area"] or d["vetores"] > 300 or (d["vetores"] > 150 and d["chars"] < 1500)
        i = d["pag"]
        if d["chars"] == 0:
            info["paginas_sem_texto"].append(i)
        elif d["chars"] < TEXTO_MINIMO_PAGINA:
            info["paginas_pouco_texto"].append(i)
        else:
            info["paginas_com_texto"].append(i)
        if d["prancha"]:
            info["paginas_prancha"].append(i)
        if grafica or d["prancha"]:
            info["paginas_com_imagem_ou_desenho"].append(i)
        motivo = ("sem_texto" if d["chars"] == 0 else "prancha" if d["prancha"] else
                  "grafica" if grafica else "pouco_texto" if d["chars"] < TEXTO_MINIMO_PAGINA else None)
        # v1.5.0: classe de resolução. Prancha ou página digitalizada (sem texto, ou pouco texto com
        # imagem cobrindo a página) = "grafica" (dpi_grafico); demais = "textual" (dpi).
        digitalizada = d["chars"] == 0 or (d["chars"] < TEXTO_MINIMO_PAGINA and area_img >= 0.5 * d["area"])
        info.setdefault("classe_pagina", {})[str(i)] = "grafica" if (d["prancha"] or digitalizada) else "textual"
        if motivo:
            fila.append((PRIORIDADE[motivo], i, motivo))
    fila.sort()
    info["fila_inspecao_visual"] = [{"pagina": i, "motivo": m} for _, i, m in fila]

    (saida / f"{nome_seguro(arq)}__texto.txt").write_text("".join(linhas), encoding="utf-8")
    info["arquivo_texto"] = str(saida / f"{nome_seguro(arq)}__texto.txt")
    classe = info.get("classe_pagina", {})
    dpi_de = {i: (dpi_grafico if classe.get(str(i)) == "grafica" else dpi) for i in range(1, info["paginas"] + 1)}
    info["resolucao"] = {"dpi_textual": dpi, "dpi_grafico": dpi_grafico}
    # Triagem por OCR de TODAS as páginas da fila visual (independe do limite de imagens)
    if ocr and fila:
        info["triagem_ocr"] = {str(k): v for k, v in triar_paginas(arq, [i for _, i, _ in fila], saida,
                                                                    set(info["paginas_prancha"]),
                                                                    set(info["paginas_com_texto"])).items()}
    elif fila:
        info["triagem_ocr"] = {str(i): {"situacao": "nao_triada"} for _, i, _ in fila}
    geradas, nao, registro = renderizar_paginas(arq, [i for _, i, _ in fila], saida, dpi_de, orcamento)
    info["imagens_renderizadas"], info["paginas_nao_renderizadas"] = geradas, nao
    info["registro_renderizacao"] = registro
    if nao:
        motivo_de = {i: m for _, i, m in fila}
        criticas = [n for n in nao if motivo_de.get(n) in ("sem_texto", "prancha")]
        info["limitacoes"].append(
            f"{len(nao)} página(s) da fila visual não renderizadas (limite de imagens ou ferramenta ausente): {nao[:30]}"
            + (f"; entre elas, sem texto ou prancha: {criticas[:30]}" if criticas else "")
            + ". Use renderizar_paginas.py para renderizá-las depois da filtragem.")
    if info["paginas_sem_texto"]:
        info["limitacoes"].append(
            "páginas sem camada de texto exigem leitura visual da imagem (o OCR é usado só na triagem do filtro): "
            f"{info['paginas_sem_texto'][:30]}")
    info["status_leitura"] = "parcial" if info["limitacoes"] else "texto_completo"
    return info


def extrair_docx(arq: Path, saida: Path) -> dict:
    info = {"tipo": "docx", "paginas": None, "limitacoes": [],
            "nota_referencia": "DOCX não possui paginação fixa: referenciar seção/item ou número de parágrafo, não página"}
    try:
        import docx
        d = docx.Document(str(arq))
        partes = []
        for i, p in enumerate(d.paragraphs, start=1):
            if p.text.strip():
                estilo = p.style.name if p.style is not None else ""
                partes.append(f"[PARÁGRAFO {i}{' | ' + estilo if estilo.lower().startswith(('heading', 'título')) else ''}] {p.text}")
        for t_i, t in enumerate(d.tables, start=1):
            partes.append(f"\n[TABELA {t_i}]")
            for r in t.rows:
                partes.append(" | ".join(c.text.strip() for c in r.cells))
        n_img = len(d.inline_shapes)
        if n_img:
            info["limitacoes"].append(f"{n_img} imagem(ns) incorporada(s) não interpretada(s) pela extração textual")
        out = saida / f"{nome_seguro(arq)}__texto.txt"
        out.write_text("\n".join(partes), encoding="utf-8")
        info["arquivo_texto"] = str(out)
        info["status_leitura"] = "texto_completo" if not n_img else "parcial"
    except Exception as e:  # noqa: BLE001
        info["status_leitura"] = "falha"
        info["limitacoes"].append(f"DOCX ilegível: {e}")
    return info


def extrair_planilha(arq: Path, saida: Path) -> dict:
    info = {"tipo": "planilha", "paginas": None, "abas": [], "limitacoes": [],
            "nota_referencia": "planilha não possui páginas: referenciar aba e linha"}
    partes = []
    try:
        if arq.suffix.lower() == ".csv":
            import pandas as pd
            df = pd.read_csv(arq, sep=None, engine="python", dtype=str)
            partes.append("[ABA csv]")
            partes += [f"[LINHA {i + 2}] " + " | ".join(str(v) for v in r if str(v) != "nan") for i, r in enumerate(df.values)]
            info["abas"].append("csv")
        else:
            import openpyxl
            wb = openpyxl.load_workbook(str(arq), data_only=True, read_only=True)
            for ws in wb.worksheets:
                info["abas"].append(ws.title)
                partes.append(f"\n[ABA {ws.title}]")
                for r_i, row in enumerate(ws.iter_rows(values_only=True), start=1):
                    vals = [str(v) for v in row if v not in (None, "")]
                    if vals:
                        partes.append(f"[LINHA {r_i}] " + " | ".join(vals))
        out = saida / f"{nome_seguro(arq)}__texto.txt"
        out.write_text("\n".join(partes), encoding="utf-8")
        info["arquivo_texto"] = str(out)
        info["status_leitura"] = "texto_completo"
    except Exception as e:  # noqa: BLE001
        info["status_leitura"] = "falha"
        info["limitacoes"].append(f"planilha ilegível: {e}")
    return info


def extrair_zip(arq: Path, saida: Path, dpi: int, orcamento: dict, dpi_grafico: int = 200, ocr: bool = True) -> dict:
    info = {"tipo": "zip", "conteudo": [], "limitacoes": []}
    destino = saida / f"{nome_seguro(arq)}__zip"
    destino.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(str(arq)) as z:
            total = sum(m.file_size for m in z.infolist())
            if total > LIMITE_ZIP_BYTES:
                info["status_leitura"] = "falha"
                info["limitacoes"].append(f"ZIP descompactado excede {LIMITE_ZIP_BYTES // 2**20} MB")
                return info
            membros = [m for m in z.infolist() if not m.is_dir()]
            # v1.5.1: nomes internos repetidos no ZIP sobrescreveriam um ao outro: o ZIP inteiro é recusado
            nomes = [m.filename for m in membros]
            repetidos = sorted({n for n in nomes if nomes.count(n) > 1})
            if repetidos:
                info["status_leitura"] = "falha"
                info["colisao_nomes"] = repetidos
                info["limitacoes"].append(f"ZIP com nomes internos repetidos (nada foi extraído): {repetidos}")
                return info
            destinos = destinos_unicos([Path(m.filename) for m in membros])
            for m in membros:
                alvo = (destino / m.filename).resolve()
                if not str(alvo).startswith(str(destino.resolve())):
                    info["limitacoes"].append(f"entrada ignorada por caminho inseguro: {m.filename}")
                    continue
                alvo.parent.mkdir(parents=True, exist_ok=True)
                with z.open(m) as src, open(alvo, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                # v1.5.1: cada arquivo interno tem pasta de extração própria (caminho interno preservado;
                # nome-base repetido com extensões diferentes ganha o sufixo __<extensão>)
                sub_saida = saida / f"{nome_seguro(arq)}__conteudo" / destinos[Path(m.filename)]
                if (sub_saida / "relatorio_extracao.json").exists() or any(sub_saida.glob("*__texto.txt")):
                    info["status_leitura"] = "falha"
                    info["colisao_nomes"] = [m.filename]
                    info["limitacoes"].append(f"destino de extração já ocupado (colisão): {m.filename}")
                    return info
                sub_saida.mkdir(parents=True, exist_ok=True)
                r = processar(alvo, sub_saida, dpi, orcamento, dpi_grafico, ocr)
                r["destino_extracao"] = str(sub_saida)
                r["caminho_no_zip"] = m.filename
                r["sha256"] = sha256_arquivo(alvo)
                r["arquivo_canonico"] = f"{arq.name} > {m.filename}"
                info["conteudo"].append(r)
    except Exception as e:  # noqa: BLE001
        info["status_leitura"] = "falha"
        info["limitacoes"].append(f"ZIP ilegível: {e}")
        return info
    falhas = [c for c in info["conteudo"] if c.get("status_leitura") in ("falha", "nao_suportado")]
    info["status_leitura"] = "parcial" if falhas or any(c.get("limitacoes") for c in info["conteudo"]) else "texto_completo"
    return info


def processar(arq: Path, saida: Path, dpi: int, orcamento: dict, dpi_grafico: int = 200, ocr: bool = True) -> dict:
    ext = arq.suffix.lower()
    base = {"arquivo": arq.name, "tamanho_bytes": arq.stat().st_size, "sha256": sha256_arquivo(arq)}
    if ext == ".pdf":
        r = extrair_pdf(arq, saida, dpi, orcamento, dpi_grafico, ocr)
    elif ext == ".docx":
        r = extrair_docx(arq, saida)
    elif ext in (".xlsx", ".xlsm", ".csv"):
        r = extrair_planilha(arq, saida)
    elif ext in EXT_CONVERTER_PDF:
        conv, err = libreoffice_converter(arq, saida / "_convertidos", "pdf")
        r = extrair_pdf(conv, saida, dpi, orcamento, dpi_grafico, ocr) if conv else {"status_leitura": "falha", "limitacoes": [err]}
        r["observacao"] = "convertido para PDF pelo LibreOffice; páginas referem-se ao PDF convertido e podem diferir do original"
    elif ext in EXT_CONVERTER_XLSX:
        conv, err = libreoffice_converter(arq, saida / "_convertidos", "xlsx")
        r = extrair_planilha(conv, saida) if conv else {"status_leitura": "falha", "limitacoes": [err]}
    elif ext == ".zip":
        r = extrair_zip(arq, saida, dpi, orcamento, dpi_grafico, ocr)
    elif ext in EXT_IMAGEM:
        destino = saida / f"{nome_seguro(arq)}__img.png"
        try:
            from PIL import Image
            Image.open(arq).convert("RGB").save(destino)
            r = {"tipo": "imagem", "imagens_renderizadas": [str(destino)], "status_leitura": "somente_visual",
                 "limitacoes": ["imagem sem texto extraível: conteúdo depende de leitura visual"]}
            if ocr:  # v1.5.0: imagem avulsa também passa pela triagem
                sys.path.insert(0, str(Path(__file__).resolve().parent))
                import triagem_ocr as tri
                try:
                    o = tri.ocr_imagem(destino)
                    (saida / f"{nome_seguro(arq)}__ocr.txt").write_text(f"\n[PÁGINA 1]\n{o['texto']}", encoding="utf-8")
                    r["triagem_ocr"] = {"1": {"situacao": tri.classificar(o, prancha=max(Image.open(arq).size) > 5000), "confianca_media": o["confianca_media"],
                                              "palavras": o["palavras"], "grade_tabela": o["grade"]["grade"]}}
                except Exception as e2:  # noqa: BLE001
                    r["triagem_ocr"] = {"1": {"situacao": "falha_ocr", "erro": str(e2)[:200]}}
            else:
                r["triagem_ocr"] = {"1": {"situacao": "nao_triada"}}
            r["imagem_avulsa"] = destino.name
        except Exception as e:  # noqa: BLE001
            r = {"tipo": "imagem", "status_leitura": "falha", "limitacoes": [f"imagem ilegível: {e}"]}
    else:
        r = {"tipo": ext or "desconhecido", "status_leitura": "nao_suportado",
             "limitacoes": [f"formato {ext or '(sem extensão)'} não suportado pela extração"]}
    base.update(r)
    return base


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("arquivo")
    ap.add_argument("saida")
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--dpi-grafico", type=int, default=200)
    ap.add_argument("--max-imagens", type=int, default=40)
    ap.add_argument("--sem-ocr", action="store_true", help="só para testes: desliga a triagem (o filtro interrompe)")
    a = ap.parse_args()
    arq, saida = Path(a.arquivo), Path(a.saida)
    # v1.5.1: nunca grava sobre a extração de outro arquivo (sobrescrita silenciosa)
    if (saida / "relatorio_extracao.json").exists() or (saida.is_dir() and any(saida.glob("*__texto.txt"))):
        print(json.dumps({"arquivo": arq.name, "status_leitura": "falha", "colisao": True,
                          "limitacoes": [f"destino de extração já ocupado por outro arquivo: {saida}"]},
                         ensure_ascii=False))
        return 3
    saida.mkdir(parents=True, exist_ok=True)
    orcamento = {"restante": a.max_imagens}
    rel = processar(arq, saida, a.dpi, orcamento, a.dpi_grafico, not a.sem_ocr)
    (saida / "relatorio_extracao.json").write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    resumo = {k: rel.get(k) for k in ("arquivo", "tipo", "paginas", "status_leitura")}
    resumo["n_imagens_para_inspecao"] = len(rel.get("imagens_renderizadas", []))
    resumo["limitacoes"] = rel.get("limitacoes", [])
    resumo["nota_referencia"] = rel.get("nota_referencia")
    print(json.dumps(resumo, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
