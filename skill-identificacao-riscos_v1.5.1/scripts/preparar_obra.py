#!/usr/bin/env python3
"""
Prepara uma obra para o subagente identificador (v1.5.0; identificação e colisões na v1.5.1). Executado pelo AGENTE PRINCIPAL.

Uso:
    python preparar_obra.py <pasta_da_obra> --rodada R1|R2|R3 [--dpi 110] [--dpi-grafico 200] [--max-imagens 40]

<pasta_da_obra> = /tmp/identificacao_riscos/<conjunto>/OBR-XXX, contendo originais/ e inventario.json.
Arquivos acima do limite de download chegam em partes e são remontados ANTES, com
remontar_arquivo.py (ver references/arquivos_grandes.md); preparar_obra.py recusa originais/_partes.

Etapas (nenhum conteúdo é exibido):
  0. verifica o ambiente de OCR (triagem_ocr.py, com autoteste). Sem OCR confiável: código 4, nada é
     extraído;
  1. extrai cada arquivo de originais/ (inclusive subpastas) para extraido/<caminho>/<nome>/
     (extrair_documento.py): resolução fixa por classe de página, triagem por OCR, SHA-256 dos
     arquivos internos de ZIP;
  2. roda filtrar_matrizes.py sobre extraido/ (texto e OCR);
  3. move para o COFRE (/tmp/identificacao_riscos/<conjunto>/_cofre/OBR-XXX/) tudo o que não pode
     chegar ao identificador: os originais, PDF/XLSX convertidos, conteúdo bruto de ZIPs e os textos
     de OCR (*__ocr.txt, usados só pelo filtro);
  4. grava extraido/mapa_arquivos.json (nome canônico, id_doc e SHA-256 de cada arquivo, inclusive
     de ZIPs e subpastas), o registro de renderizações e o manifesto da pasta extraido/ no cofre;
  5. verificação de entrega: nenhuma imagem de página ocultada, não verificável ou sem triagem;
     nenhum texto de OCR em extraido/; parâmetros iguais aos fixados. Qualquer falha: código 3;
  6. grava preparacao.json (sem conteúdo).

Código de saída: 0 = pode entregar ao subagente; 3 = interromper (ocultação conservadora acima do
limite, triagem falhou ou verificação de entrega falhou) — registrar com rodada.py falha --tipo
filtro_duvida; 4 = ambiente sem OCR; outros = falha técnica.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

AQUI = Path(__file__).resolve().parent


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def id_doc(nome: str) -> str:
    m = re.search(r"DOC-\d{5}", nome)
    return m.group(0) if m else ""


def id_proprio(nome: str) -> str:
    """v1.5.1: ID DOC-XXXXX do próprio arquivo (o último que aparece no nome-base), ou ""."""
    ids = re.findall(r"DOC-\d{5}", Path(nome).name)
    return ids[-1] if ids else ""


def identificacao(caminho: str, interno: str | None = None) -> dict:
    """v1.5.1: identificação inequívoca de um arquivo da obra.
    caminho  = caminho relativo a originais/ (subpastas do Drive preservadas), em formato POSIX;
    interno  = caminho dentro do ZIP, quando o arquivo é interno de um ZIP.
    id_origem       = ID DOC do item de primeiro nível da obra no Drive (arquivo ou pasta) de onde veio;
    id_doc_proprio  = ID DOC do próprio arquivo, se o nome tiver um;
    id_doc          = id_doc_proprio, ou o ID do contêiner mais próximo (ZIP, subpasta, origem)."""
    partes = Path(caminho).parts
    id_origem = id_doc(partes[0]) if partes else ""
    proprio = id_proprio(interno if interno else caminho)
    conteineres = [id_doc(x) for x in partes[:-1]] + ([id_proprio(caminho)] if interno else [])
    conteineres = [x for x in conteineres if x]
    return {"id_origem": id_origem or (conteineres[0] if conteineres else ""), "id_doc_proprio": proprio,
            "id_doc": proprio or (conteineres[-1] if conteineres else id_origem)}


def relatorios(extraido: Path):
    for rel in sorted(extraido.rglob("relatorio_extracao.json")):
        yield rel, json.loads(rel.read_text(encoding="utf-8"))


def _percorrer(info: dict):
    pilha = [info]
    while pilha:
        x = pilha.pop()
        yield x
        pilha.extend(x.get("conteudo") or [])


def verificar_entrega(extraido: Path, par: dict) -> list:
    """Nenhuma imagem pode chegar ao identificador sem triagem, nem de página ocultada/não verificável."""
    prob = []
    for f in extraido.rglob("*__ocr.txt"):
        prob.append(f"texto de OCR presente em extraido/: {f.relative_to(extraido)}")
    bloqueadas = {}
    for ctrl in extraido.rglob("controle_filtragem__*.json"):
        c = json.loads(ctrl.read_text(encoding="utf-8"))
        chave = (ctrl.parent.resolve(), c.get("prefixo"))
        bloqueadas[chave] = set(c.get("paginas_totalmente_ocultas", [])) | set(c.get("paginas_parcialmente_ocultas", [])) \
            | set(c.get("paginas_nao_verificaveis_ocr", [])) | set(c.get("paginas_sem_triagem", []))
        if c.get("interromper"):
            prob.append(f"{c.get('documento')}: {'; '.join(c['interromper'])}")
    triadas = {}
    for rel, info in relatorios(extraido):
        for x in _percorrer(info):
            if x.get("arquivo_texto"):
                pasta_x, pref = Path(x["arquivo_texto"]).parent, Path(x["arquivo_texto"]).name.replace("__texto.txt", "")
            elif x.get("imagem_avulsa") and x.get("imagens_renderizadas"):
                pasta_x, pref = Path(x["imagens_renderizadas"][0]).parent, x["imagem_avulsa"].replace("__img.png", "")
            else:
                continue
            tri = x.get("triagem_ocr") or {}
            classe = x.get("classe_pagina") or {}
            fila = {str(y["pagina"]) for y in x.get("fila_inspecao_visual", [])}
            triadas[(pasta_x.resolve(), pref)] = (tri, classe, fila, x.get("resolucao") or {})
    for png in extraido.rglob("*.png"):
        m = re.match(r"^(.*)__p(\d{3,})\.png$", png.name)
        m_img = re.match(r"^(.*)__img\.png$", png.name)
        pref = (m or m_img).group(1) if (m or m_img) else None
        if pref is None:
            prob.append(f"imagem fora do padrão: {png.relative_to(extraido)}")
            continue
        pag = int(m.group(2)) if m else 1
        if pag in bloqueadas.get((png.parent.resolve(), pref), set()):
            prob.append(f"imagem de página ocultada/não verificável: {png.relative_to(extraido)}")
        tri, classe, fila, _ = triadas.get((png.parent.resolve(), pref), ({}, {}, set(), {}))
        sit = (tri.get(str(pag)) or {}).get("situacao")
        if sit in (None, "falha_ocr", "nao_triada") and (str(pag) in fila or m_img):
            prob.append(f"imagem sem triagem por OCR: {png.relative_to(extraido)}")
        if sit == "nao_verificavel":
            prob.append(f"imagem de página não verificável: {png.relative_to(extraido)}")
    return prob


def conferir_fixados(obra: str, originais: Path, cfg: dict) -> dict:
    """v1.5.1: arquivos fixados por metadados para a avaliação (ex.: versões comprimidas de PDFs acima do
    limite de download). Cada um precisa estar em originais/ no caminho fixado, com o tamanho e o SHA-256
    fixados. A conferência é feita logo após o download e antes de qualquer extração; divergência = código 3
    (o subagente não é lançado). Assim as três rodadas usam exatamente o mesmo arquivo."""
    probs, regs = [], []
    for f in (cfg["rodadas_formais"].get("arquivos_fixados") or {}).get("arquivos", []):
        if f.get("obra") != obra:
            continue
        alvo = originais / f["caminho"]
        reg = {"caminho": f["caminho"], "drive_id": f.get("drive_id"), "bytes_fixado": f.get("bytes"),
               "sha256_fixado": f.get("sha256")}
        if not alvo.is_file():
            probs.append(f"arquivo fixado ausente em originais/: {f['caminho']}")
            reg["situacao"] = "ausente"
        else:
            h, b = sha(alvo), alvo.stat().st_size
            reg.update({"bytes": b, "sha256": h})
            if b != f.get("bytes"):
                probs.append(f"arquivo fixado com tamanho diferente: {f['caminho']} ({b} != {f.get('bytes')})")
                reg["situacao"] = "divergente"
            elif f.get("sha256") and h.lower() != str(f["sha256"]).lower():
                probs.append(f"arquivo fixado com SHA-256 diferente do fixado: {f['caminho']}")
                reg["situacao"] = "divergente"
            elif not f.get("sha256") and f.get("conjunto", "avaliacao_final") == "avaliacao_final":
                probs.append(f"arquivo fixado sem SHA-256 registrado em config_amostra.json: {f['caminho']}")
                reg["situacao"] = "sem_sha256_fixado"
            else:
                reg["situacao"] = "conferido" if f.get("sha256") else "conferido_por_tamanho (SHA-256 ainda não fixado)"
        regs.append(reg)
    return {"problemas": probs, "registros": regs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta_obra")
    ap.add_argument("--dpi", type=int, default=110)
    ap.add_argument("--dpi-grafico", type=int, default=200)
    ap.add_argument("--max-imagens", type=int, default=40)
    ap.add_argument("--rodada", default=None)
    a = ap.parse_args()
    obra = Path(a.pasta_obra).resolve()
    sys.path.insert(0, str(AQUI))
    from comum import carregar_config, congelamento_integro, conjunto_da_obra
    cfg = carregar_config()
    conj = conjunto_da_obra(obra.name, cfg)
    par_fix = cfg["rodadas_formais"]["parametros"]
    par = {"extracao_dpi": a.dpi, "extracao_dpi_grafico": a.dpi_grafico, "extracao_max_imagens": a.max_imagens}
    if a.rodada is not None or conj is not None:
        rf = cfg["rodadas_formais"]
        motivo = None
        if conj is None or obra.parent.name != conj:
            motivo = f"{obra.name} fora da amostra ou fora da pasta do seu conjunto"
        elif a.rodada not in rf["rodadas"]:
            motivo = (f"{obra.name} é obra de avaliação: só pode ser preparada numa rodada (--rodada R1|R2|R3)"
                      if conj == "avaliacao_final" else
                      f"obras da amostra só são preparadas numa rodada (--rodada R1|R2|R3); recebido {a.rodada!r}")
        elif rf["exige_congelamento"][conj] and not congelamento_integro()[0]:
            motivo = "obra de avaliação: a rodada exige a skill congelada e íntegra"
        elif par != par_fix:
            motivo = f"parâmetros de extração {par} diferentes dos fixados para as rodadas {par_fix}"
        if motivo:
            print(json.dumps({"erro": motivo, "obra": obra.name}, ensure_ascii=False))
            return 2
    import triagem_ocr
    amb = triagem_ocr.verificar_ambiente(autoteste=True)
    if not amb["ok"]:
        print(json.dumps({"erro": "ambiente sem triagem por OCR confiável: preparação interrompida",
                          "problemas": amb["problemas"], "obra": obra.name}, ensure_ascii=False))
        return 4
    originais, extraido = obra / "originais", obra / "extraido"
    cofre = obra.parent / "_cofre" / obra.name
    if not originais.is_dir():
        print(json.dumps({"erro": f"pasta de originais não encontrada: {originais}"}, ensure_ascii=False))
        return 2
    if (originais / "_partes").exists():
        print(json.dumps({"erro": "originais/_partes presente: remonte os arquivos grandes com remontar_arquivo.py antes"},
                         ensure_ascii=False))
        return 2
    extraido.mkdir(exist_ok=True)
    resumo_ext = []
    arquivos = sorted(p for p in originais.rglob("*") if p.is_file())
    import extrair_documento
    problemas_id = []  # v1.5.1: colisões e identificação ambígua -> código 3 (nunca sobrescrita silenciosa)
    # v1.5.1: conferência dos arquivos fixados (versões comprimidas) antes de qualquer extração
    fixados = conferir_fixados(obra.name, originais, cfg)
    problemas_id += fixados["problemas"]
    try:
        rels = {arq: arq.relative_to(originais) for arq in arquivos}
        destinos = extrair_documento.destinos_unicos(list(rels.values()))
    except ValueError as e:
        print(json.dumps({"erro": f"colisão de destinos de extração: {e}", "obra": obra.name}, ensure_ascii=False))
        return 3
    destino_de = {}
    for arq in arquivos:
        rel = rels[arq]
        destino = extraido / destinos[rel]
        destino_de[arq] = destino
        r = subprocess.run([sys.executable, "-I", str(AQUI / "extrair_documento.py"), str(arq), str(destino),
                            "--dpi", str(a.dpi), "--dpi-grafico", str(a.dpi_grafico), "--max-imagens", str(a.max_imagens)],
                           capture_output=True, text=True, timeout=5400)
        try:
            info = json.loads(r.stdout)
        except Exception:  # noqa: BLE001
            info = {"arquivo": arq.name, "status_leitura": "falha", "limitacoes": [f"extração falhou: {r.stderr[-300:]}"]}
        if r.returncode == 3 or info.get("colisao"):
            problemas_id.append(f"colisão na extração de {rel.as_posix()}: destino já ocupado")
        resumo_ext.append({"caminho": rel.as_posix(), "destino": destinos[rel].as_posix()} |
                          {k: info.get(k) for k in ("arquivo", "tipo", "paginas", "status_leitura", "n_imagens_para_inspecao")})
    # v1.5.1: cada destino descreve exatamente o seu arquivo (prova de que nada foi sobrescrito)
    for arq, destino in destino_de.items():
        rel_j = destino / "relatorio_extracao.json"
        dono = json.loads(rel_j.read_text(encoding="utf-8")).get("arquivo") if rel_j.exists() else None
        if dono != arq.name:
            problemas_id.append(f"relatório de extração de {rels[arq].as_posix()} ausente ou de outro arquivo ({dono})")
        elif rel_j.exists():
            for x in _percorrer(json.loads(rel_j.read_text(encoding="utf-8"))):
                if x.get("colisao_nomes"):
                    problemas_id.append(f"colisão de nomes dentro de {rels[arq].as_posix()}: {x['colisao_nomes']}")
    f = subprocess.run([sys.executable, "-I", str(AQUI / "filtrar_matrizes.py"), str(extraido)],
                       capture_output=True, text=True, timeout=5400)
    try:
        filtro = json.loads(f.stdout)
    except Exception:  # noqa: BLE001
        filtro = {"status": "falha", "erro": f.stderr[-300:]}

    # Mapa canônico de arquivos (v1.5.1): nome canônico = caminho completo (subpastas do Drive preservadas;
    # arquivo interno de ZIP = "<caminho do ZIP> > <caminho interno>"), ID de origem, ID próprio e SHA-256
    # individual. Nome canônico repetido é erro (código 3).
    mapa = []
    for arq in arquivos:
        rel = rels[arq]
        sub = rel.parent.as_posix() if rel.parent.as_posix() != "." else ""
        mapa.append({"arquivo": rel.as_posix(), "caminho": rel.as_posix(), "titulo": arq.name, "subpasta_local": sub,
                     **identificacao(rel.as_posix()), "sha256": sha(arq), "bytes": arq.stat().st_size,
                     "origem": "subpasta" if sub else "raiz", "destino_extracao": destinos[rel].as_posix()})
        rel_j = destino_de[arq] / "relatorio_extracao.json"
        info = json.loads(rel_j.read_text(encoding="utf-8")) if rel_j.exists() else {}
        if info.get("tipo") == "zip":
            for x in _percorrer(info):
                if x is info or not x.get("caminho_no_zip"):
                    continue
                canon = f"{rel.as_posix()} > {x['caminho_no_zip']}"
                x["arquivo_canonico"] = canon
                dest_x = Path(x.get("destino_extracao") or "")
                mapa.append({"arquivo": canon, "caminho": canon, "titulo": Path(x["caminho_no_zip"]).name,
                             "zip": rel.as_posix(), "caminho_no_zip": x["caminho_no_zip"],
                             **identificacao(rel.as_posix(), x["caminho_no_zip"]), "sha256": x.get("sha256"),
                             "bytes": x.get("tamanho_bytes"), "origem": "zip",
                             "destino_extracao": dest_x.relative_to(extraido).as_posix() if dest_x.is_absolute() else ""})
            rel_j.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    nomes_mapa = [m["arquivo"].lower() for m in mapa]
    for n in sorted({n for n in nomes_mapa if nomes_mapa.count(n) > 1}):
        problemas_id.append(f"nome canônico repetido no mapa de arquivos: {n}")
    for m in mapa:
        if not m.get("sha256"):
            problemas_id.append(f"arquivo sem SHA-256 individual: {m['arquivo']}")
    (extraido / "mapa_arquivos.json").write_text(json.dumps({"versao_mapa": "1.5.1", "arquivos": mapa}, ensure_ascii=False,
                                                            indent=2), encoding="utf-8")

    # Registro de renderizações (extração) no cofre
    cofre.mkdir(parents=True, exist_ok=True)
    registro = []
    for rel_j, info in relatorios(extraido):
        for x in _percorrer(info):
            pref = Path(x.get("arquivo_texto") or "").name.replace("__texto.txt", "")
            # v1.5.1: documento = pasta onde as imagens deste arquivo estão (arquivo interno de ZIP tem pasta própria)
            pasta_x = Path(x["arquivo_texto"]).parent if x.get("arquivo_texto") else rel_j.parent
            doc_x = str(pasta_x.relative_to(extraido)) if pasta_x.is_absolute() else str(rel_j.parent.relative_to(extraido))
            for e in x.get("registro_renderizacao") or []:
                registro.append(dict(e, documento=doc_x, prefixo=pref,
                                     classe=(x.get("classe_pagina") or {}).get(str(e["pagina"]))))
    # Material bruto (não filtrado) e textos de OCR vão para o cofre
    movidos = []
    for bruto in list(extraido.rglob("_convertidos")) + list(extraido.rglob("*__zip")):
        if bruto.is_dir():
            alvo = cofre / "extraido_bruto" / bruto.relative_to(extraido)
            alvo.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(bruto), str(alvo))
            movidos.append(str(bruto.relative_to(extraido)))
    for o in list(extraido.rglob("*__ocr.txt")):
        alvo = cofre / "ocr" / o.relative_to(extraido)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(o), str(alvo))
    if (cofre / "originais").exists():
        shutil.rmtree(cofre / "originais")
    shutil.move(str(originais), str(cofre / "originais"))
    # v1.5.1: documento (pasta em extraido/, relativa) -> PDF de origem no cofre. Chave inequívoca: a pasta de
    # extração de cada arquivo (antes era o nome-base, ambíguo entre subpastas).
    mapa_orig = {}
    for m in mapa:
        if not m.get("destino_extracao"):
            continue
        if m["origem"] == "zip":
            zdest = Path(next(x["destino_extracao"] for x in mapa if x["arquivo"] == m["zip"]))
            src = cofre / "extraido_bruto" / zdest / f"{extrair_documento.nome_seguro(Path(m['zip']))}__zip" / m["caminho_no_zip"]
        else:
            src = cofre / "originais" / m["caminho"]
        dest = m["destino_extracao"]
        conv = cofre / "extraido_bruto" / dest / "_convertidos" / (Path(m["titulo"]).stem + ".pdf")
        if src.suffix.lower() == ".pdf":
            mapa_orig[dest] = str(src)
        elif conv.exists():
            mapa_orig[dest] = str(conv)
    # PNGs gerados na extração: confere com o registro (hash) e retira as entradas de imagens apagadas
    existentes = {(str(p.parent.relative_to(extraido)), p.name): sha(p) for p in extraido.rglob("*.png")}
    registro = [e for e in registro if (e["documento"], e["png"]) in existentes]
    (cofre / "registro_renderizacoes.json").write_text(json.dumps({"renderizacoes": registro}, ensure_ascii=False, indent=2),
                                                       encoding="utf-8")
    problemas = verificar_entrega(extraido, par)
    manifesto = {str(p.relative_to(extraido)): sha(p) for p in sorted(extraido.rglob("*")) if p.is_file()}
    (cofre / "manifesto_extraido.json").write_text(json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8")
    problemas = problemas_id + problemas
    codigo = 3 if (f.returncode == 3 or problemas) else (0 if f.returncode == 0 else 1)
    prep = {"obra": obra.name, "rodada": a.rodada, "versao_preparacao": "1.5.1", "parametros": par,
            "arquivos_fixados": fixados["registros"],
            "preparado_em": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ambiente_ocr": amb["info"], "status_filtro": filtro.get("status"), "codigo_filtro": codigo,
            "verificacao_entrega": problemas, "extracao": resumo_ext, "filtro": filtro, "cofre": str(cofre),
            "movidos_para_cofre": movidos, "mapa_documento_original": mapa_orig,
            "sha256_manifesto_extraido": hashlib.sha256(json.dumps(manifesto, sort_keys=True).encode()).hexdigest()}
    (obra / "preparacao.json").write_text(json.dumps(prep, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: prep[k] for k in ("obra", "status_filtro", "codigo_filtro", "movidos_para_cofre")} |
                     {"documentos": len(resumo_ext), "verificacao_entrega": problemas[:10],
                      "interrupcoes": filtro.get("interrupcoes", []),
                      "com_ocultacao": filtro.get("com_ocultacao", [])}, ensure_ascii=False, indent=2))
    return codigo


if __name__ == "__main__":
    sys.exit(main())
