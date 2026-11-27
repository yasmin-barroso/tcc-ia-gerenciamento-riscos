#!/usr/bin/env python3
"""
Gera as planilhas finais a partir do modelo Excel da pesquisadora (assets/modelo_identificacao.xlsx).
v1.4.1: uma planilha por conjunto e rodada (seis no total), cada uma só com os resultados da rodada:

    Treinamento_R1.xlsx, Treinamento_R2.xlsx, Treinamento_R3.xlsx   — 16 obras cada
    Avaliacao_R1.xlsx,   Avaliacao_R2.xlsx,   Avaliacao_R3.xlsx     — 4 obras cada

A geração é feita diretamente no pacote OpenXML do modelo (e não com openpyxl, que descarta
gráficos): estilos, tema, abas CATEGORIAS e METODOLOGIA_PMBOK são mantidos sem alteração; as abas
REGISTRO_RISCOS, TABELAS_DINAMICAS e RESUMO_E_GRAFICOS são reescritas com os mesmos estilos do
modelo; a tabela BaseRiscosClaude ganha as colunas "Rodada" e "Versão da skill"; o cache das
tabelas dinâmicas é preenchido e marcado para atualizar ao abrir; os gráficos seguem o formato
dos gráficos do modelo. Abas auxiliares: CONTROLE_EXECUCOES, RASTREABILIDADE, _DADOS (muito
oculta) e, só na avaliação, COMPARACAO_MANUAL (estrutura vazia para a comparação posterior).

Uso como módulo: gerar(dados, saida). `dados` é o JSON da aba _DADOS (ver rodada.py).
"""
import hashlib
import json
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

RAIZ = Path(__file__).resolve().parent.parent
MODELO = RAIZ / "assets" / "modelo_identificacao.xlsx"
FORMATO = "identificacao-planilha-rodada/1"
TAM_BLOCO = 30000
LIMITE = 5000  # última linha considerada pelas fórmulas do painel
RODADAS = ["R1", "R2", "R3"]
CATEGORIAS = ["Técnico", "Gerenciamento", "Comercial", "Externo"]
CAB = ["ID do risco", "Rodada", "ID da obra", "Documento(s) utilizado(s)", "Página(s)", "Evidência documental",
       "Evento de risco", "Causa ou condição", "Consequência potencial", "Categoria", "Observações / limitações",
       "Versão da skill"]
LARG = [18, 9, 11, 25, 18, 53, 48, 44, 43, 16, 36, 12]
F_ID, F_ROD, F_OBRA, F_CAT = 0, 1, 2, 9  # índices dos campos na tabela
# estilos do modelo (cellXfs)
S_TIT_REG, S_CAB_REG, S_COR_REG = 4, 2, 3
S_TIT_TD, S_SUB, S_SEC_TD, S_NOTA_TD = 18, 24, 36, 44
S_TIT_PAINEL, S_KPI_ROT, S_KPI_VAL, S_SECAO, S_CAB_TAB, S_ROT, S_NUM, S_TOT_ROT, S_TOT_NUM, S_NOTA = \
    50, 56, 66, 70, 36, 84, 86, 82, 88, 90
NS = 'xmlns:x="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
NS_R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
CT = "application/vnd.openxmlformats-officedocument"
ROTULO = {"treinamento": "TREINAMENTO", "avaliacao_final": "AVALIAÇÃO FINAL"}
ARQUIVO = {"treinamento": "Treinamento_{rodada}.xlsx", "avaliacao_final": "Avaliacao_{rodada}.xlsx"}
F_VER = 11


def nome_arquivo(conj, rodada):
    return ARQUIVO[conj].format(rodada=rodada)
_ILEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f￾￿]")


def num_obra(o):
    return int(str(o).split("-")[1])


def col(n):  # 1 -> A
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def ref(c, r, abs_=False):
    return f"${col(c)}${r}" if abs_ else f"{col(c)}{r}"


def txt(v):
    return escape(_ILEGAL.sub("", str(v)), {'"': "&quot;"})


# ------------------------------------------------------------------------------- folhas

class Folha:
    def __init__(self, nome):
        self.nome, self.linhas, self.alturas, self.larguras, self.mesclas = nome, {}, {}, {}, []
        self.congelar, self.extra, self.validacoes = None, "", []

    def c(self, cc, r, v=None, s=None, f=None):
        a = f' r="{ref(cc, r)}"' + (f' s="{s}"' if s is not None else "")
        if f is not None:
            x = f"<x:c{a}><x:f>{txt(f.lstrip('='))}</x:f></x:c>"
        elif v is None or v == "":
            x = f"<x:c{a} />"
        elif isinstance(v, (int, float)) and not isinstance(v, bool):
            x = f"<x:c{a}><x:v>{v}</x:v></x:c>"
        else:
            x = f'<x:c{a} t="inlineStr"><x:is><x:t xml:space="preserve">{txt(v)}</x:t></x:is></x:c>'
        self.linhas.setdefault(r, {})[cc] = x

    def faixa(self, c1, c2, r, s, v=None):
        for cc in range(c1, c2 + 1):
            self.c(cc, r, v if cc == c1 else None, s)

    def mesclar(self, c1, r1, c2, r2, v=None, s=None):
        for rr in range(r1, r2 + 1):
            for cc in range(c1, c2 + 1):
                if (cc, rr) != (c1, r1):
                    self.c(cc, rr, None, s)
        self.c(c1, r1, v, s)
        self.mesclas.append(f"{ref(c1, r1)}:{ref(c2, r2)}")

    def xml(self):
        partes = [f'<?xml version="1.0" encoding="utf-8"?><x:worksheet {NS} {NS_R}>']
        if self.congelar:
            partes.append(f'<x:sheetViews><x:sheetView workbookViewId="0"><x:pane ySplit="{self.congelar - 1}" '
                          f'topLeftCell="A{self.congelar}" activePane="bottomLeft" state="frozen" /></x:sheetView></x:sheetViews>')
        else:
            partes.append('<x:sheetViews><x:sheetView workbookViewId="0" /></x:sheetViews>')
        partes.append('<x:sheetFormatPr defaultRowHeight="15" />')
        if self.larguras:
            partes.append("<x:cols>" + "".join(f'<x:col min="{k}" max="{k}" width="{v}" customWidth="1" />'
                                               for k, v in sorted(self.larguras.items())) + "</x:cols>")
        partes.append("<x:sheetData>")
        for r in sorted(set(self.linhas) | set(self.alturas)):
            h = self.alturas.get(r)
            at = f' ht="{h}" customHeight="1"' if h else ""
            partes.append(f'<x:row r="{r}"{at}>' + "".join(v for _, v in sorted(self.linhas.get(r, {}).items())) + "</x:row>")
        partes.append("</x:sheetData>")
        if self.mesclas:
            partes.append(f'<x:mergeCells count="{len(self.mesclas)}">' +
                          "".join(f'<x:mergeCell ref="{m}" />' for m in self.mesclas) + "</x:mergeCells>")
        partes.append(self.extra)
        if self.validacoes:
            partes.append(f'<x:dataValidations count="{len(self.validacoes)}">' + "".join(self.validacoes) + "</x:dataValidations>")
        partes.append('<x:pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3" />')
        partes.append(getattr(self, "pos", ""))
        partes.append("</x:worksheet>")
        return "".join(partes)


# ------------------------------------------------------------------------------- dados

def registros(d):
    """Linhas da base (ordem: rodada, obra, seq)."""
    out = []
    for chave in sorted(d["execucoes"], key=lambda k: (k.split("|")[1], num_obra(k.split("|")[0]))):
        e = d["execucoes"][chave]
        r = e["resultado"]
        if r["status"] == "falha":
            continue
        ob, rod = r["id_obra"], r["rodada"]
        for i, x in enumerate(sorted(r["riscos"], key=lambda z: z.get("seq", 0)), start=1):
            out.append([f"{rod}-{ob}-{i:02d}", rod, ob, x.get("documentos", ""), x.get("paginas", ""),
                        x.get("evidencia", ""), x.get("evento", ""), x.get("causa", ""), x.get("consequencia", ""),
                        x.get("categoria", ""), x.get("observacoes", "") or "", r.get("versao_skill", "")])
    return out


def rng(coluna):
    return f"REGISTRO_RISCOS!${coluna}$3:${coluna}${LIMITE}"


def conta(rodada=None, obra=None, cat=None):
    """Fórmula COUNTIFS sobre a base. Argumentos são referências de célula ou textos entre aspas."""
    partes = [rng("A"), '"<>"']
    for coluna, v in (("B", rodada), ("C", obra), ("J", cat)):
        if v is not None:
            partes += [rng(coluna), v]
    return "=COUNTIFS(" + ",".join(partes) + ")"


# ------------------------------------------------------------------------------- abas

def aba_registro(linhas, conj, rod):
    f = Folha("REGISTRO_RISCOS")
    f.congelar = 3
    for i, w in enumerate(LARG, start=1):
        f.larguras[i] = w
    f.alturas[1], f.alturas[2] = 34, 37
    f.mesclar(1, 1, len(CAB), 1, f"REGISTRO DE IDENTIFICAÇÃO DE RISCOS — CLAUDE | {ROTULO[conj]} — RODADA {rod}", S_TIT_REG)
    for j, t in enumerate(CAB, start=1):
        f.c(j, 2, t, S_CAB_REG)
    ult = max(3, 2 + len(linhas))
    for i in range(3, max(ult, 122) + 1):
        f.alturas[i] = 34
    for i, lin in enumerate(linhas or [[None] * len(CAB)], start=3):
        for j, v in enumerate(lin, start=1):
            f.c(j, i, v, S_COR_REG)
    f.extra = (f'<x:conditionalFormatting sqref="A3:{col(len(CAB))}{max(ult, 122)}"><x:cfRule type="expression" dxfId="1" priority="1">'
               '<x:formula>MOD(ROW(),2)=0</x:formula></x:cfRule><x:cfRule type="expression" dxfId="0" priority="2">'
               '<x:formula>MOD(ROW(),2)=1</x:formula></x:cfRule></x:conditionalFormatting>')
    f.pos = f'<x:tableParts count="1"><x:tablePart r:id="rIdTabela" /></x:tableParts>'
    tabela = (f'<?xml version="1.0" encoding="utf-8"?><x:table {NS} id="1" name="BaseRiscosClaude" displayName="BaseRiscosClaude" '
              f'ref="A2:{col(len(CAB))}{ult}" headerRowCount="1" totalsRowCount="0" totalsRowShown="0">'
              f'<x:autoFilter ref="A2:{col(len(CAB))}{ult}" /><x:tableColumns count="{len(CAB)}">' +
              "".join(f'<x:tableColumn id="{i}" name="{txt(t)}" />' for i, t in enumerate(CAB, start=1)) +
              '</x:tableColumns><x:tableStyleInfo name="TableStyleMedium2" showFirstColumn="0" showLastColumn="0" '
              'showRowStripes="1" showColumnStripes="0" /></x:table>')
    return f, tabela


def _cab_tabela(f, c0, r, titulos):
    for j, t in enumerate(titulos):
        f.c(c0 + j, r, t, S_CAB_TAB)


def _kpis(f, kpis, linha=4):
    for i, (rot, form) in enumerate(kpis):
        c1 = 1 + 3 * i
        f.mesclar(c1, linha, c1 + 2, linha, rot, S_KPI_ROT)
        for rr in (linha + 1, linha + 2):
            for cc in range(c1, c1 + 3):
                f.c(cc, rr, None, S_KPI_VAL)
        f.c(c1, linha + 1, None, S_KPI_VAL, f=form)
        f.mesclas.append(f"{ref(c1, linha + 1)}:{ref(c1 + 2, linha + 2)}")
    f.alturas.update({linha: 25, linha + 1: 27, linha + 2: 27})


def _titulo_painel(f, titulo, subtitulo, ultima_col=15):
    f.alturas.update({1: 26, 2: 26, 3: 25})
    f.mesclar(1, 1, ultima_col, 2, titulo, S_TIT_PAINEL)
    f.mesclar(1, 3, ultima_col, 3, subtitulo, S_SUB)


def _secao(f, c1, c2, r, t):
    f.alturas[r] = 26
    f.mesclar(c1, r, c2, r, t, S_SECAO)


def _nota(f, r, t, ultima_col=15, linhas=1):
    f.alturas[r] = 24
    f.mesclar(1, r, ultima_col, r + linhas - 1, t, S_NOTA)


def _tabela_contagem(f, c0, r0, rotulo, itens, cols, formula, total_linha=True, extras=()):
    """Tabela itens × cols com COUNTIFS; extras = [(titulo, fn(linha, c_ini, c_fim) -> fórmula)]."""
    _cab_tabela(f, c0, r0, [rotulo] + [c for c, _ in cols] + [t for t, _ in extras])
    for i, it in enumerate(itens, start=1):
        r = r0 + i
        f.alturas[r] = 21
        f.c(c0, r, it, S_ROT)
        for j, (_, crit) in enumerate(cols, start=1):
            f.c(c0 + j, r, None, S_NUM, f=formula(ref(c0, r, False).replace(col(c0), f"${col(c0)}"), crit))
        for k, (_, fn) in enumerate(extras, start=1):
            f.c(c0 + len(cols) + k, r, None, S_NUM, f=fn(r, c0 + 1, c0 + len(cols)))
    if total_linha:
        rt = r0 + len(itens) + 1
        f.c(c0, rt, "TOTAL", S_TOT_ROT)
        for j in range(1, len(cols) + 1 + len(extras)):
            cc = c0 + j
            titulo = ([c for c, _ in cols] + [t for t, _ in extras])[j - 1]
            if titulo.startswith(("Média", "Amplitude")):
                f.c(cc, rt, None, S_TOT_NUM, f=f"=IFERROR(ROUND(AVERAGE({ref(cc, r0 + 1)}:{ref(cc, rt - 1)}),1),0)")
            else:
                f.c(cc, rt, None, S_TOT_NUM, f=f"=SUM({ref(cc, r0 + 1)}:{ref(cc, rt - 1)})")
        return rt
    return r0 + len(itens)


def _ctl(c):
    return f"CONTROLE_EXECUCOES!${c}$12:${c}$500"


def aba_painel(d, conj, rod):
    """Painel da rodada, no layout do modelo: indicadores, categoria, obra, categoria × obra e gráficos.
    Só os resultados desta rodada (a planilha não contém outras)."""
    obras = sorted(d["obras"], key=num_obra)
    n = len(obras)
    f = Folha("RESUMO_E_GRAFICOS")
    f.congelar = 4
    graficos = []
    sufixo = f"{ROTULO[conj]} — RODADA {rod} ({n} OBRAS)"
    _titulo_painel(f, f"PAINEL DE RISCOS | IDENTIFICAÇÃO CLAUDE | {sufixo}",
                   "Gráficos atualizados por fórmulas conforme os registros são preenchidos. As tabelas dinâmicas nativas "
                   f"estão na aba TABELAS_DINAMICAS. Esta planilha contém somente a rodada {rod}.")
    fonte = (f'=COUNTIFS({rng("A")},"<>",{rng("D")},"<>",{rng("E")},"<>")')
    conferir = (f'=COUNTIF({rng("A")},"<>")-COUNTIFS({rng("A")},"<>",{rng("C")},"<>",{rng("D")},"<>",'
                f'{rng("E")},"<>",{rng("J")},"<>")')
    for k, w in {1: 19, 2: 12, 3: 3, 4: 20, 5: 12, 6: 3, 7: 22, 8: 12, 9: 12, 10: 12, 11: 12, 12: 12, 13: 12, 14: 12, 15: 10}.items():
        f.larguras[k] = w
    _secao(f, 1, 2, 9, "RISCOS POR CATEGORIA")
    _secao(f, 4, 5, 9, "RISCOS POR OBRA")
    # riscos por categoria (A/B) e por obra (D/E), como no modelo
    _cab_tabela(f, 1, 11, ["Categoria", "Riscos"])
    for i, cat in enumerate(CATEGORIAS, start=12):
        f.alturas[i] = 21
        f.c(1, i, cat, S_ROT)
        f.c(2, i, None, S_NUM, f=conta(cat=f"$A{i}"))
    _cab_tabela(f, 4, 11, ["Obra", "Riscos"])
    for i, ob in enumerate(obras, start=12):
        f.alturas[i] = 21
        f.c(4, i, ob, S_ROT)
        f.c(5, i, None, S_NUM, f=conta(obra=f"$D{i}"))
    ult_obra = 11 + n
    if conj == "avaliacao_final":
        # matriz categoria × obra com as obras em colunas (exatamente como no modelo)
        _secao(f, 7, 7 + n + 1, 9, "CATEGORIA × OBRA")
        _cab_tabela(f, 7, 11, ["Categoria / Obra"] + obras + ["Total"])
        for i, cat in enumerate(CATEGORIAS, start=12):
            f.c(7, i, cat, S_ROT)
            for j in range(n):
                cc = 8 + j
                f.c(cc, i, None, S_NUM, f=conta(obra=f"{col(cc)}$11", cat=f"$G{i}"))
            f.c(8 + n, i, None, S_NUM, f=f"=SUM(H{i}:{col(7 + n)}{i})")
        f.c(7, 16, "TOTAL", S_TOT_ROT)
        for cc in range(8, 9 + n):
            f.c(cc, 16, None, S_TOT_NUM, f=f"=SUM({ref(cc, 12)}:{ref(cc, 15)})")
        kpi_obras, kpi_cats = f'=COUNTIF($E$12:$E${ult_obra},">0")', '=COUNTIF($B$12:$B$15,">0")'
        nota_r, g_ini = 17, 18
        graficos.append(("col", "clustered", [("Riscos", f"$D$12:$D${ult_obra}", f"$E$12:$E${ult_obra}")], (0, g_ini, 8, g_ini + 16), False))
        graficos.append(("bar", "clustered", [("Riscos", "$A$12:$A$15", "$B$12:$B$15")], (8, g_ini, 15, g_ini + 16), False))
        graficos.append(("col", "stacked", [(ob, "$G$12:$G$15", f"${col(8 + j)}$12:${col(8 + j)}$15") for j, ob in enumerate(obras)],
                         (0, g_ini + 17, 15, g_ini + 35), True))
        fim = g_ini + 37
    else:
        # 16 obras: matriz com as obras em linhas, para caber na largura do painel
        _secao(f, 7, 12, 9, "CATEGORIA × OBRA")
        _cab_tabela(f, 7, 11, ["Obra / Categoria"] + CATEGORIAS + ["Total"])
        for i, ob in enumerate(obras, start=12):
            f.c(7, i, ob, S_ROT)
            for j, cat in enumerate(CATEGORIAS):
                f.c(8 + j, i, None, S_NUM, f=conta(obra=f"$G{i}", cat=f"{col(8 + j)}$11"))
            f.c(12, i, None, S_NUM, f=f"=SUM(H{i}:K{i})")
        rt = ult_obra + 1
        f.c(4, rt, "TOTAL", S_TOT_ROT)
        f.c(5, rt, None, S_TOT_NUM, f=f"=SUM(E12:E{ult_obra})")
        f.c(7, rt, "TOTAL", S_TOT_ROT)
        for cc in range(8, 13):
            f.c(cc, rt, None, S_TOT_NUM, f=f"=SUM({ref(cc, 12)}:{ref(cc, ult_obra)})")
        f.c(1, 16, "TOTAL", S_TOT_ROT)
        f.c(2, 16, None, S_TOT_NUM, f="=SUM(B12:B15)")
        kpi_obras, kpi_cats = f'=COUNTIF($E$12:$E${ult_obra},">0")', '=COUNTIF($B$12:$B$15,">0")'
        nota_r, g_ini = rt + 1, rt + 2
        graficos.append(("col", "clustered", [("Riscos", f"$D$12:$D${ult_obra}", f"$E$12:$E${ult_obra}")], (0, g_ini, 8, g_ini + 18), False))
        graficos.append(("bar", "clustered", [("Riscos", "$A$12:$A$15", "$B$12:$B$15")], (8, g_ini, 15, g_ini + 18), False))
        graficos.append(("col", "stacked", [(c, f"$G$12:$G${ult_obra}", f"${col(8 + j)}$12:${col(8 + j)}${ult_obra}")
                                            for j, c in enumerate(CATEGORIAS)], (0, g_ini + 19, 15, g_ini + 39), True))
        fim = g_ini + 41
    _kpis(f, [("RISCOS REGISTRADOS", f'=COUNTIF({rng("A")},"<>")'),
              (f"OBRAS COM RISCOS (DE {n})", kpi_obras),
              ("CATEGORIAS USADAS", kpi_cats),
              ("FONTE + PÁGINA", fonte),
              ("DADOS A CONFERIR", conferir)])
    _nota(f, nota_r, "A contagem considera apenas registros com ID preenchido. A matriz usa as obras do conjunto e as "
                     f"quatro categorias definidas na metodologia. Somente a rodada {rod}.")
    _nota(f, fim, "Os registros são gravados somente pela skill (rodada.py). O painel conta até a linha "
                  + f"{LIMITE:,}".replace(",", ".") + " da REGISTRO_RISCOS. Nas tabelas dinâmicas, o Excel atualiza os "
                  "totais ao abrir o arquivo ou ao usar Dados > Atualizar Tudo.", linhas=2)
    return f, graficos


def aba_comparacao(d, rod):
    """Estrutura vazia para a comparação posterior com a identificação manual (só avaliação, uma rodada)."""
    obras = sorted(d["obras"], key=num_obra)
    f = Folha("COMPARACAO_MANUAL")
    f.congelar = 4
    for k, w in {1: 20, 2: 16, 3: 12, 4: 12, 5: 16, 6: 12, 7: 12, 8: 30, 9: 3}.items():
        f.larguras[k] = w
    _titulo_painel(f, f"COMPARAÇÃO IA × IDENTIFICAÇÃO MANUAL | RODADA {rod} | ESTRUTURA",
                   "Preencha somente depois de encerrada esta rodada (CONTROLE_EXECUCOES indica \"Arquivo encerrado\"). "
                   "Células amarelas são de preenchimento da pesquisadora. A skill nunca lê esta aba e recusa processar o "
                   "arquivo se ela tiver qualquer valor.", ultima_col=16)
    _secao(f, 1, 4, 5, f"QUANTIDADE DE RISCOS POR OBRA — IA ({rod}) × MANUAL")
    _cab_tabela(f, 1, 7, ["Obra", f"IA {rod}", "Manual", "Diferença (IA − manual)"])
    for i, ob in enumerate(obras, start=8):
        f.alturas[i] = 21
        f.c(1, i, ob, S_ROT)
        f.c(2, i, None, S_NUM, f=conta(obra=f"$A{i}"))
        f.c(3, i, None, ESTILO_ENTRADA)
        f.c(4, i, None, S_NUM, f=f'=IF(C{i}="","",B{i}-C{i})')
    rt = 8 + len(obras)
    f.c(1, rt, "TOTAL", S_TOT_ROT)
    f.c(2, rt, None, S_TOT_NUM, f=f"=SUM(B8:B{rt - 1})")
    f.c(3, rt, None, S_TOT_NUM, f=f'=IF(COUNT(C8:C{rt - 1})=0,"",SUM(C8:C{rt - 1}))')
    f.c(4, rt, None, S_TOT_NUM, f=f'=IF(C{rt}="","",B{rt}-C{rt})')
    manual = [f"C8:C{rt - 1}"]
    r0 = rt + 2
    _secao(f, 1, 5, r0, "QUANTIDADE POR OBRA E CATEGORIA")
    _cab_tabela(f, 1, r0 + 2, ["Obra", "Categoria", f"IA {rod}", "Manual", "Diferença"])
    r = r0 + 2
    for ob in obras:
        for cat in CATEGORIAS:
            r += 1
            f.alturas[r] = 21
            f.c(1, r, ob, S_ROT)
            f.c(2, r, cat, S_ROT)
            f.c(3, r, None, S_NUM, f=conta(obra=f"$A{r}", cat=f"$B{r}"))
            f.c(4, r, None, ESTILO_ENTRADA)
            f.c(5, r, None, S_NUM, f=f'=IF(D{r}="","",C{r}-D{r})')
    manual.append(f"D{r0 + 3}:D{r}")
    r1 = r + 2
    _secao(f, 1, 8, r1, "CORRESPONDÊNCIA ENTRE RISCOS (IA × MANUAL)")
    _cab_tabela(f, 1, r1 + 2, ["ID do risco IA", "ID da obra", "ID do risco manual", "", "Correspondência", "", "", "Observação"])
    for rr in range(r1 + 3, r1 + 3 + 60):
        for cc in range(1, 9):
            f.c(cc, rr, None, ESTILO_ENTRADA)
    manual.append(f"A{r1 + 3}:H{r1 + 62}")
    f.validacoes.append(f'<x:dataValidation type="list" allowBlank="1" showErrorMessage="1" sqref="E{r1 + 3}:E{r1 + 62}">'
                        '<x:formula1>"total,parcial,sem correspondência"</x:formula1></x:dataValidation>')
    graf = [("col", "clustered", [(f"IA {rod}", f"$A$8:$A${rt - 1}", f"$B$8:$B${rt - 1}"),
                                  ("Manual", f"$A$8:$A${rt - 1}", f"$C$8:$C${rt - 1}")], (9, 4, 16, 22), True)]
    return f, graf, manual


def aba_controle(d, conj, rod):
    obras = sorted(d["obras"], key=num_obra)
    f = Folha("CONTROLE_EXECUCOES")
    f.congelar = 12
    cg = d.get("congelamento") or {}
    concl = sum(1 for e in d["execucoes"].values() if e["resultado"]["status"] != "falha")
    bloco = [
        ("Arquivo", nome_arquivo(conj, rod)),
        ("Conjunto e rodada", f"{ROTULO[conj]} — rodada {rod} — {len(obras)} obras (uma execução independente por obra)"),
        ("Situação", ("Arquivo encerrado: execuções completas" if d.get("encerrada") else "Em execução")
         + f" ({concl} de {len(obras)} concluídas)"),
        ("Versão da skill", (f"{cg.get('versao')} congelada · sha256 {cg.get('sha256_global')} · {cg.get('congelada_em')} · {cg.get('aprovacao')}"
                             if conj == "avaliacao_final" else "registrada por execução (calibração permitida no treinamento)")),
        ("Modelo fixado", d.get("modelo_fixado") or "definido na primeira execução"),
        ("Prompt (modelo canônico)", d.get("prompt_sha256_modelo") or "registrado por execução"),
        ("Parâmetros de extração", ", ".join(f"{k}={v}" for k, v in sorted(d["parametros"].items()))),
        ("Isolamento", "um subagente novo por obra × rodada, sem acesso às planilhas, a outras rodadas, a outras execuções ou ao Drive"),
        ("Verificação de modelo", "configuração e último modelo servido da sessão, lidos antes e depois de cada execução; "
                                  "o modelo que atendeu o subagente não é informado diretamente pelo ambiente"),
    ]
    f.alturas[1] = 34
    f.mesclar(1, 1, 19, 1, f"CONTROLE DAS EXECUÇÕES | {ROTULO[conj]} — RODADA {rod}", S_TIT_REG)
    for i, (k, v) in enumerate(bloco, start=2):
        f.c(1, i, k, S_CAB_REG)
        f.mesclar(2, i, 19, i, v, S_COR_REG)
    cab = ["Conjunto", "ID da obra", "Rodada", "Status", "Data de execução", "Versão da skill", "SHA-256 da skill",
           "Skill congelada", "Modelo (resultado)", "Modelo sessão / servido antes / depois", "Qtd. riscos",
           "Qtd. documentos lidos", "Arquivos com falha de leitura", "Documentos excluídos", "Limitações",
           "Falha técnica (tipo · etapa)", "Tentativa", "SHA-256 do prompt renderizado", "Observações de controle"]
    for j, (t, w) in enumerate(zip(cab, [14, 11, 8, 22, 20, 10, 20, 10, 20, 30, 9, 11, 34, 30, 50, 24, 9, 20, 34]), start=1):
        f.c(j, 11, t, S_CAB_REG)
        f.larguras[j] = w
    f.alturas[11] = 37
    falhas = {}
    for t in d.get("tentativas_com_falha", []):
        falhas[(t["obra"], t["rodada"])] = falhas.get((t["obra"], t["rodada"]), 0) + 1
    r = 11
    for rod in [rod]:
        for ob in obras:
            r += 1
            e = d["execucoes"].get(f"{ob}|{rod}")
            if not e:
                vals = [conj, ob, rod, "pendente"] + [""] * 15
                vals[16] = falhas.get((ob, rod), 0) or ""
            else:
                x = e["resultado"]
                cm = e.get("controle_modelo") or {}
                ft = x.get("falha_tecnica") or {}
                st = x["status"] + (" (definitiva)" if e.get("falha_definitiva") else "")
                vals = [conj, ob, rod, st, x.get("data_execucao"), x.get("versao_skill"),
                        (x.get("impressao_skill") or {}).get("sha256_global", ""),
                        "sim" if x.get("congelamento") else "não", x.get("modelo"),
                        " / ".join(str(cm.get(k, "")) for k in ("sessao", "servido_antes", "servido_depois")),
                        0 if x["status"] == "falha" else len(x["riscos"]), len(x.get("documentos_lidos", [])),
                        "; ".join(f"{y.get('id_doc') or y.get('arquivo', '')} ({y.get('motivo', '')})" for y in x.get("documentos_com_falha", [])),
                        "; ".join(f"{y.get('arquivo', '')} ({y.get('motivo', '')})" for y in x.get("documentos_excluidos", [])),
                        " | ".join(x.get("limitacoes", [])), f"{ft.get('tipo')} · {ft.get('etapa')}" if ft else "",
                        e.get("tentativa", 1), (x.get("prompt") or {}).get("sha256_renderizado", ""),
                        " | ".join(e.get("avisos_controle", []) + [f"substitui execução da versão {s}" for s in e.get("substituiu", [])])]
            for j, v in enumerate(vals, start=1):
                f.c(j, r, v, S_COR_REG)
    return f


def aba_rastreabilidade(d, conj, rod):
    f = Folha("RASTREABILIDADE")
    f.congelar = 3
    cab = ["Conjunto", "ID da obra", "Rodada", "Registro", "ID do documento", "Arquivo", "Tipo documental",
           "SHA-256 do original", "Situação de leitura", "Páginas não lidas / local", "Motivo / observação",
           "SHA-256 do trecho ocultado", "Decisão manual"]
    f.alturas[1], f.alturas[2] = 34, 37
    f.mesclar(1, 1, len(cab), 1, f"RASTREABILIDADE DOS DOCUMENTOS E DA FILTRAGEM | {ROTULO[conj]} — RODADA {rod} (sem texto dos documentos)", S_TIT_REG)
    for j, (t, w) in enumerate(zip(cab, [14, 11, 8, 16, 14, 32, 24, 24, 16, 26, 50, 24, 14]), start=1):
        f.c(j, 2, t, S_CAB_REG)
        f.larguras[j] = w
    r = 2

    def lin(vals):
        nonlocal r
        r += 1
        for j, v in enumerate(vals, start=1):
            f.c(j, r, v, S_COR_REG)
    for chave in sorted(d["execucoes"], key=lambda k: (k.split("|")[1], num_obra(k.split("|")[0]))):
        e = d["execucoes"][chave]
        x = e["resultado"]
        ob, rod = x["id_obra"], x["rodada"]
        hashes = {y["arquivo"]: y["sha256"] for y in e.get("originais") or []}

        def sha(y):
            a = str(y.get("arquivo", "")).split(" > ")[0]
            return hashes.get(a) or hashes.get(f"{y.get('id_doc')}{Path(a).suffix}") or ""
        for y in x.get("documentos_lidos", []):
            lin([conj, ob, rod, "documento lido", y.get("id_doc", ""), y.get("arquivo", ""), y.get("tipo_documental", ""),
                 sha(y), y.get("status_leitura", ""),
                 "; ".join((f"{p.get('intervalo')}{' (parcial)' if p.get('parcial') else ''}" if isinstance(p, dict) else str(p))
                           for p in y.get("paginas_ignoradas") or []), y.get("observacao", ""), "", ""])
        for y in x.get("documentos_com_falha", []):
            lin([conj, ob, rod, "falha de leitura", y.get("id_doc", ""), y.get("arquivo", ""), y.get("tipo_documental", ""),
                 sha(y), "falha", "", y.get("motivo", ""), "", ""])
        for y in x.get("documentos_excluidos", []):
            lin([conj, ob, rod, "excluído", y.get("id_doc", ""), y.get("arquivo", ""), "", sha(y), "excluído", "",
                 y.get("motivo", ""), "", ""])
        for doc in (e.get("filtragem") or {}).get("documentos", []):
            id_doc = str(doc.get("arquivo_texto", "")).split("/")[0]
            aplic = {a.get("regiao"): a.get("decisao_id") for a in doc.get("decisoes_manuais_aplicadas", [])}
            for g in doc.get("regioes_ocultadas", []):
                ini, fim = g.get("inicio", {}), g.get("fim", {})
                lin([conj, ob, rod, "região ocultada", id_doc, doc.get("arquivo_texto", ""), "", "", "",
                     f"{ini.get('bloco')} l.{ini.get('linha')} → {fim.get('bloco')} l.{fim.get('linha')}",
                     f"{g.get('motivo', '')} ({g.get('linhas_ocultadas', '?')} linhas)", g.get("sha256_trecho", ""),
                     aplic.get(g.get("id"), "")])
    if r == 2:
        lin([""] * len(cab))
    return f


def aba_dados(d):
    f = Folha("_DADOS")
    t = json.dumps(d, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    f.c(1, 1, FORMATO)
    f.c(2, 1, hashlib.sha256(t.encode("utf-8")).hexdigest())
    for i in range(0, len(t), TAM_BLOCO):
        f.c(1, 2 + i // TAM_BLOCO, t[i:i + TAM_BLOCO])
    return f


# ------------------------------------------------------------------------------- tabelas dinâmicas

def cache_pivo(linhas):
    """Itens compartilhados (na ordem de exibição) e registros indexados."""
    ordem = {F_ROD: lambda v: RODADAS.index(v) if v in RODADAS else 99, F_OBRA: lambda v: num_obra(v) if re.match(r"OBR-\d+", v) else 10 ** 6,
             F_CAT: lambda v: CATEGORIAS.index(v) if v in CATEGORIAS else 99}
    itens = []
    for j in range(len(CAB)):
        vals = []
        for lin in linhas:
            v = lin[j]
            if v not in (None, "") and v not in vals:
                vals.append(str(v))
        if j in ordem:
            vals.sort(key=ordem[j])
        itens.append(vals)
    campos = []
    for j, nome in enumerate(CAB):
        vazio = any(lin[j] in (None, "") for lin in linhas)
        longo = any(len(str(v)) > 255 for v in itens[j])
        at = f' count="{len(itens[j])}"' + (' containsBlank="1"' if vazio else "") + (' longText="1"' if longo else "")
        si = "".join(f'<x:s v="{txt(v)}" />' for v in itens[j])
        campos.append(f'<x:cacheField name="{txt(nome)}" numFmtId="0"><x:sharedItems{at}>{si}</x:sharedItems></x:cacheField>')
    idx = [{v: i for i, v in enumerate(itens[j])} for j in range(len(CAB))]
    recs = "".join("<x:r>" + "".join("<x:m />" if lin[j] in (None, "") else f'<x:x v="{idx[j][str(lin[j])]}" />'
                                     for j in range(len(CAB))) + "</x:r>" for lin in linhas)
    definicao = (f'<?xml version="1.0" encoding="utf-8"?><x:pivotCacheDefinition {NS} {NS_R} r:id="rIdRegistros" '
                 f'refreshOnLoad="1" createdVersion="5" refreshedVersion="8" minRefreshableVersion="3" recordCount="{len(linhas)}">'
                 '<x:cacheSource type="worksheet"><x:worksheetSource name="BaseRiscosClaude" /></x:cacheSource>'
                 f'<x:cacheFields count="{len(CAB)}">' + "".join(campos) + "</x:cacheFields></x:pivotCacheDefinition>")
    registros_xml = f'<?xml version="1.0" encoding="utf-8"?><x:pivotCacheRecords {NS} count="{len(linhas)}">{recs}</x:pivotCacheRecords>'
    return itens, definicao, registros_xml


def tabela_pivo(nome, itens, linhas, f_lin, f_col, f_pag, c0, r0, folha, nomes_campo):
    """Tabela dinâmica de contagem de IDs: linhas (e colunas, se f_col) com um campo de filtro (f_pag).
    Também grava a saída estática; o Excel e o LibreOffice recalculam a partir da base ao abrir."""
    lin_its = list(itens[f_lin])
    col_its = list(itens[f_col]) if f_col is not None else []
    nl, nc = len(lin_its), len(col_its)
    if f_col is not None:
        fim_c, fim_r = (c0 + nc + 1, r0 + 2 + nl) if nl and nc else (c0, r0 + 1)
        loc = (f'<x:location ref="{ref(c0, r0)}:{ref(fim_c, fim_r)}" firstHeaderRow="1" firstDataRow="2" firstDataCol="1" '
               'rowPageCount="1" colPageCount="1" />')
    else:
        fim_c, fim_r = (c0 + 1, r0 + 1 + nl) if nl else (c0, r0)
        loc = (f'<x:location ref="{ref(c0, r0)}:{ref(fim_c, fim_r)}" firstHeaderRow="1" firstDataRow="1" firstDataCol="1" '
               'rowPageCount="1" colPageCount="1" />')
    campos = []
    for j in range(len(CAB)):
        eixo = {f_lin: "axisRow", f_pag: "axisPage"}.get(j) or ("axisCol" if f_col is not None and j == f_col else None)
        df = ' dataField="1"' if j == F_ID else ""
        if eixo:
            its = "".join(f'<x:item x="{i}" />' for i in range(len(itens[j]))) + '<x:item t="default" />'
            campos.append(f'<x:pivotField axis="{eixo}"{df} showAll="0"><x:items count="{len(itens[j]) + 1}">{its}</x:items></x:pivotField>')
        else:
            campos.append(f'<x:pivotField{df} showAll="0" />')
    cab_col = f' colHeaderCaption="{txt(nomes_campo[f_col])}"' if f_col is not None else ""
    xml = (f'<?xml version="1.0" encoding="utf-8"?><x:pivotTableDefinition {NS} name="{nome}" cacheId="1" dataOnRows="0" '
           'dataCaption="Valores" updatedVersion="8" minRefreshableVersion="3" showDrill="1" rowGrandTotals="1" '
           'colGrandTotals="1" createdVersion="5" compact="1" outline="0" outlineData="0" compactData="1" '
           f'grandTotalCaption="Total" rowHeaderCaption="{txt(nomes_campo[f_lin])}"{cab_col}>'
           + loc + f'<x:pivotFields count="{len(CAB)}">' + "".join(campos) + "</x:pivotFields>"
           f'<x:rowFields count="1"><x:field x="{f_lin}" /></x:rowFields>'
           + (f'<x:colFields count="1"><x:field x="{f_col}" /></x:colFields>' if f_col is not None else "")
           + f'<x:pageFields count="1"><x:pageField fld="{f_pag}" hier="-1" /></x:pageFields>'
           '<x:dataFields count="1"><x:dataField name="Riscos" fld="0" subtotal="count" baseField="0" baseItem="0" /></x:dataFields>'
           '<x:pivotTableStyleInfo name="PivotStyleMedium9" showRowHeaders="1" showColHeaders="1" showRowStripes="0" '
           'showColStripes="0" showLastColumn="1" /></x:pivotTableDefinition>')
    folha.c(c0, r0 - 2, nomes_campo[f_pag])
    folha.c(c0 + 1, r0 - 2, "(Tudo)")
    if f_col is None:
        folha.c(c0, r0, nomes_campo[f_lin])
        folha.c(c0 + 1, r0, "Riscos")
        for i, lv in enumerate(lin_its, start=1):
            folha.c(c0, r0 + i, lv)
            folha.c(c0 + 1, r0 + i, sum(1 for lin in linhas if str(lin[f_lin]) == lv))
        if nl:
            folha.c(c0, fim_r, "Total")
            folha.c(c0 + 1, fim_r, len(linhas))
        return xml, fim_r
    folha.c(c0, r0, "Riscos")
    if nl and nc:
        folha.c(c0 + 1, r0, nomes_campo[f_col])
        folha.c(c0, r0 + 1, nomes_campo[f_lin])
        for k, v in enumerate(col_its, start=1):
            folha.c(c0 + k, r0 + 1, v)
        folha.c(c0 + nc + 1, r0 + 1, "Total")
        tot_col = [0] * nc
        for i, lv in enumerate(lin_its, start=1):
            folha.c(c0, r0 + 1 + i, lv)
            soma = 0
            for k, cv in enumerate(col_its):
                n = sum(1 for lin in linhas if str(lin[f_lin]) == lv and str(lin[f_col]) == cv)
                if n:
                    folha.c(c0 + 1 + k, r0 + 1 + i, n)
                soma += n
                tot_col[k] += n
            folha.c(c0 + nc + 1, r0 + 1 + i, soma)
        folha.c(c0, fim_r, "Total")
        for k, n in enumerate(tot_col):
            folha.c(c0 + 1 + k, fim_r, n)
        folha.c(c0 + nc + 1, fim_r, sum(tot_col))
    return xml, fim_r


def aba_pivos(linhas, conj, rod):
    f = Folha("TABELAS_DINAMICAS")
    f.congelar = 4
    itens, definicao, recs = cache_pivo(linhas)
    nomes = {F_ROD: "Rodada", F_OBRA: "Obra", F_CAT: "Categoria", F_VER: "Versão da skill"}
    f.larguras.update({1: 22, 2: 12, 3: 3, 4: 23, 5: 12, 6: 3, 7: 23})
    for k in range(8, 27):
        f.larguras[k] = 12
    f.alturas.update({1: 26, 2: 26, 3: 33})
    f.mesclar(1, 1, 24, 2, f"TABELAS DINÂMICAS | IDENTIFICAÇÃO CLAUDE | {ROTULO[conj]} — RODADA {rod}", S_TIT_TD)
    f.mesclar(1, 3, 24, 3, "Filtros interativos por categoria e obra (campo de filtro acima de cada tabela). As tabelas "
                           "atualizam ao abrir o arquivo; após mudanças, use Dados > Atualizar Tudo.", S_SUB)
    defs = [("TD_Obra", F_OBRA, None, F_CAT, 1, "RISCO POR OBRA (FILTRO: CATEGORIA)"),
            ("TD_Categoria", F_CAT, None, F_OBRA, 4, "RISCO POR CATEGORIA (FILTRO: OBRA)"),
            ("TD_Categoria_Obra", F_CAT, F_OBRA, F_VER, 7, "CATEGORIA × OBRA (FILTRO: VERSÃO DA SKILL)")]
    pivos, fim = [], 9
    for nome, fl, fc, fp, c0, titulo in defs:
        f.c(c0, 5, titulo, S_SEC_TD)
        xml, ult = tabela_pivo(nome, itens, linhas, fl, fc, fp, c0, 9, f, nomes)
        pivos.append(xml)
        fim = max(fim, ult)
    f.alturas[fim + 2] = 26
    f.mesclar(1, fim + 2, 24, fim + 3, "As tabelas dinâmicas usam os registros da tabela BaseRiscosClaude da aba "
                                        f"REGISTRO_RISCOS (somente a rodada {rod}).", S_NOTA_TD)
    return f, pivos, definicao, recs


# ------------------------------------------------------------------------------- gráficos

def grafico(folha, tipo, agrup, series, legenda):
    eixo = '<c:axId val="48650112" /><c:axId val="48672768" />'
    ln = ('<c:majorGridlines><c:spPr><a:ln w="9525" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
          '<a:solidFill><a:srgbClr val="CCCCCC" /></a:solidFill><a:prstDash val="dash" /></a:ln></c:spPr></c:majorGridlines>')
    ser = ""
    for i, (nome, cat, val) in enumerate(series):
        ser += (f'<c:ser><c:idx val="{i}" /><c:order val="{i}" /><c:tx><c:v>{txt(nome)}</c:v></c:tx>'
                f"<c:cat><c:strRef><c:f>'{folha}'!{cat}</c:f><c:strCache><c:ptCount val=\"0\" /></c:strCache></c:strRef></c:cat>"
                f"<c:val><c:numRef><c:f>'{folha}'!{val}</c:f><c:numCache><c:formatCode>0</c:formatCode><c:ptCount val=\"0\" />"
                "</c:numCache></c:numRef></c:val></c:ser>")
    pos_cat, pos_val = ("b", "l") if tipo == "col" else ("l", "b")
    over = '<c:overlap val="100" />' if agrup == "stacked" else '<c:gapWidth val="80" />'
    leg = '<c:legend><c:legendPos val="b" /><c:overlay val="0" /></c:legend>' if legenda else ""
    return ('<?xml version="1.0" encoding="utf-8"?><c:chartSpace xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart">'
            '<c:lang val="pt-BR" /><c:roundedCorners val="0" /><c:chart><c:autoTitleDeleted val="1" /><c:plotArea><c:barChart>'
            f'<c:barDir val="{tipo}" /><c:grouping val="{agrup}" /><c:varyColors val="0" />{ser}{over}{eixo}</c:barChart>'
            f'<c:catAx><c:axId val="48650112" /><c:scaling><c:orientation val="minMax" /></c:scaling><c:delete val="0" />'
            f'<c:axPos val="{pos_cat}" />{ln}<c:numFmt formatCode="General" /><c:majorTickMark val="none" />'
            '<c:minorTickMark val="none" /><c:tickLblPos val="nextTo" /><c:crossAx val="48672768" /></c:catAx>'
            f'<c:valAx><c:axId val="48672768" /><c:scaling><c:orientation val="minMax" /></c:scaling><c:delete val="0" />'
            f'<c:axPos val="{pos_val}" />{ln}<c:numFmt formatCode="General" /><c:majorTickMark val="none" />'
            '<c:minorTickMark val="none" /><c:crossAx val="48650112" /><c:crossBetween val="between" /></c:valAx></c:plotArea>'
            f'{leg}<c:plotVisOnly val="1" /></c:chart><c:spPr><a:ln w="9525" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
            '<a:solidFill><a:srgbClr val="D9D9D9" /></a:solidFill><a:prstDash val="solid" /></a:ln></c:spPr></c:chartSpace>')


def desenho(ancoras):
    corpo = ""
    for i, (c1, r1, c2, r2) in enumerate(ancoras, start=1):
        corpo += (f'<xdr:twoCellAnchor><xdr:from><xdr:col>{c1}</xdr:col><xdr:colOff>0</xdr:colOff><xdr:row>{r1}</xdr:row>'
                  f'<xdr:rowOff>0</xdr:rowOff></xdr:from><xdr:to><xdr:col>{c2}</xdr:col><xdr:colOff>0</xdr:colOff>'
                  f'<xdr:row>{r2}</xdr:row><xdr:rowOff>0</xdr:rowOff></xdr:to><xdr:graphicFrame macro="">'
                  f'<xdr:nvGraphicFramePr><xdr:cNvPr id="{i + 1}" name="Gráfico {i}" /><xdr:cNvGraphicFramePr /></xdr:nvGraphicFramePr>'
                  '<xdr:xfrm><a:off x="0" y="0" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" />'
                  '<a:ext cx="0" cy="0" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" /></xdr:xfrm>'
                  '<a:graphic xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                  '<a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/chart">'
                  f'<c:chart r:id="rIdG{i}" xmlns:r="{REL}" xmlns:c="http://schemas.openxmlformats.org/drawingml/2006/chart" />'
                  '</a:graphicData></a:graphic></xdr:graphicFrame><xdr:clientData /></xdr:twoCellAnchor>')
    return ('<?xml version="1.0" encoding="utf-8"?><xdr:wsDr xmlns:xdr="http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing">'
            + corpo + "</xdr:wsDr>")


def rels(itens):
    return ('<?xml version="1.0" encoding="utf-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            + "".join(f'<Relationship Id="{i}" Type="{REL}/{t}" Target="{alvo}" />' for i, t, alvo in itens) + "</Relationships>")


# ------------------------------------------------------------------------------- montagem

ESTILO_ENTRADA = None  # definido em _estilos()


def _estilos(xml):
    """Acrescenta ao styles.xml do modelo um estilo de célula de preenchimento manual (fundo amarelo-claro)."""
    global ESTILO_ENTRADA
    m = re.search(r'<x:fills count="(\d+)">(.*?)</x:fills>', xml, re.S)
    n_fill = int(m.group(1))
    novo_fill = '<x:fill><x:patternFill patternType="solid"><x:fgColor rgb="FFFFF2CC" /><x:bgColor indexed="64" /></x:patternFill></x:fill>'
    xml = xml.replace(m.group(0), f'<x:fills count="{n_fill + 1}">{m.group(2)}{novo_fill}</x:fills>')
    m = re.search(r'<x:cellXfs count="(\d+)">(.*?)</x:cellXfs>', xml, re.S)
    n_xf = int(m.group(1))
    xfs = re.findall(r"<x:xf [^>]*?(?:/>|>.*?</x:xf>)", m.group(2), re.S)
    base = re.sub(r'fillId="\d+"', f'fillId="{n_fill}"', xfs[S_NUM])
    base = base.replace("<x:xf ", '<x:xf applyProtection="1" ', 1) if "applyProtection" not in base else base
    xml = xml.replace(m.group(0), f'<x:cellXfs count="{n_xf + 1}">{m.group(2)}{base}</x:cellXfs>')
    ESTILO_ENTRADA = n_xf
    return xml


def gerar(d: dict, saida: Path):
    conj, rod = d["conjunto"], d["rodada"]
    with zipfile.ZipFile(MODELO) as z:
        modelo = {n: z.read(n) for n in z.namelist()}
    estilos = _estilos(modelo["xl/styles.xml"].decode("utf-8-sig"))
    linhas = registros(d)

    reg, tabela = aba_registro(linhas, conj, rod)
    piv, pivos, cache_def, cache_rec = aba_pivos(linhas, conj, rod)
    painel, graf_painel = aba_painel(d, conj, rod)
    ctl = aba_controle(d, conj, rod)
    ras = aba_rastreabilidade(d, conj, rod)
    dados = aba_dados(d)
    comp, graf_comp = (None, [])
    if conj == "avaliacao_final":
        comp, graf_comp, _ = aba_comparacao(d, rod)

    arquivos = {"xl/styles.xml": estilos, "xl/theme/theme1.xml": modelo["xl/theme/theme1.xml"],
                "xl/sharedStrings.xml": modelo["xl/sharedStrings.xml"],
                "xl/worksheets/sheet2.xml": modelo["xl/worksheets/sheet2.xml"],
                "xl/worksheets/sheet3.xml": modelo["xl/worksheets/sheet3.xml"],
                "_rels/.rels": modelo["_rels/.rels"]}
    # (nome, parte, estado, rels)
    folhas = [("REGISTRO_RISCOS", "sheet1.xml", reg), ("CATEGORIAS", "sheet2.xml", None),
              ("METODOLOGIA_PMBOK", "sheet3.xml", None), ("TABELAS_DINAMICAS", "sheet4.xml", piv),
              ("RESUMO_E_GRAFICOS", "sheet5.xml", painel)]
    if comp:
        folhas.append(("COMPARACAO_MANUAL", "sheet8.xml", comp))
    folhas += [("CONTROLE_EXECUCOES", "sheet6.xml", ctl), ("RASTREABILIDADE", "sheet7.xml", ras), ("_DADOS", "sheet9.xml", dados)]
    tipos = [("/xl/styles.xml", f"{CT}.spreadsheetml.styles+xml"), ("/xl/theme/theme1.xml", f"{CT}.theme+xml"),
             ("/xl/sharedStrings.xml", f"{CT}.spreadsheetml.sharedStrings+xml"),
             ("/xl/workbook.xml", f"{CT}.spreadsheetml.sheet.main+xml"),
             ("/xl/tables/table1.xml", f"{CT}.spreadsheetml.table+xml"),
             ("/xl/pivotCache/pivotCacheDefinition1.xml", f"{CT}.spreadsheetml.pivotCacheDefinition+xml"),
             ("/xl/pivotCache/pivotCacheRecords1.xml", f"{CT}.spreadsheetml.pivotCacheRecords+xml")]
    for _, parte, folha in folhas:
        tipos.append((f"/xl/worksheets/{parte}", f"{CT}.spreadsheetml.worksheet+xml"))
        if folha is not None:
            arquivos[f"xl/worksheets/{parte}"] = folha.xml()
    # tabela
    arquivos["xl/tables/table1.xml"] = tabela
    arquivos["xl/worksheets/_rels/sheet1.xml.rels"] = rels([("rIdTabela", "table", "/xl/tables/table1.xml")])
    # tabelas dinâmicas
    arquivos["xl/pivotCache/pivotCacheDefinition1.xml"] = cache_def
    arquivos["xl/pivotCache/pivotCacheRecords1.xml"] = cache_rec
    arquivos["xl/pivotCache/_rels/pivotCacheDefinition1.xml.rels"] = rels(
        [("rIdRegistros", "pivotCacheRecords", "/xl/pivotCache/pivotCacheRecords1.xml")])
    rel_piv = []
    for i, xml in enumerate(pivos, start=1):
        arquivos[f"xl/pivotTables/pivotTable{i}.xml"] = xml
        arquivos[f"xl/pivotTables/_rels/pivotTable{i}.xml.rels"] = rels(
            [("rIdCache", "pivotCacheDefinition", "/xl/pivotCache/pivotCacheDefinition1.xml")])
        tipos.append((f"/xl/pivotTables/pivotTable{i}.xml", f"{CT}.spreadsheetml.pivotTable+xml"))
        rel_piv.append((f"rIdP{i}", "pivotTable", f"/xl/pivotTables/pivotTable{i}.xml"))
    arquivos["xl/worksheets/_rels/sheet4.xml.rels"] = rels(rel_piv)
    # gráficos (um desenho por folha com gráficos)
    n_graf = 0
    for parte, folha, grafs, nome in (("sheet5.xml", painel, graf_painel, "RESUMO_E_GRAFICOS"),
                                      ("sheet8.xml", comp, graf_comp, "COMPARACAO_MANUAL")):
        if folha is None or not grafs:
            continue
        k = 1 if parte == "sheet5.xml" else 2
        folha.pos = '<x:drawing r:id="rIdDesenho" />'
        arquivos[f"xl/worksheets/{parte}"] = folha.xml()
        arquivos[f"xl/worksheets/_rels/{parte}.rels"] = rels([("rIdDesenho", "drawing", f"/xl/drawings/drawing{k}.xml")])
        arquivos[f"xl/drawings/drawing{k}.xml"] = desenho([g[3] for g in grafs])
        tipos.append((f"/xl/drawings/drawing{k}.xml", f"{CT}.drawing+xml"))
        rel_g = []
        for i, (tp, ag, series, _, leg) in enumerate(grafs, start=1):
            n_graf += 1
            arquivos[f"xl/charts/chart{n_graf}.xml"] = grafico(nome, tp, ag, series, leg)
            tipos.append((f"/xl/charts/chart{n_graf}.xml", f"{CT}.drawingml.chart+xml"))
            rel_g.append((f"rIdG{i}", "chart", f"/xl/charts/chart{n_graf}.xml"))
        arquivos[f"xl/drawings/_rels/drawing{k}.xml.rels"] = rels(rel_g)
    # pasta de trabalho
    abas = "".join(f'<x:sheet name="{n}" sheetId="{i}" r:id="rIdS{i}"' + (' state="veryHidden"' if n == "_DADOS" else "") + " />"
                   for i, (n, _, _) in enumerate(folhas, start=1))
    arquivos["xl/workbook.xml"] = (f'<?xml version="1.0" encoding="utf-8"?><x:workbook {NS} {NS_R}>'
                                   '<x:bookViews><x:workbookView activeTab="0" /></x:bookViews>'
                                   f'<x:sheets>{abas}</x:sheets><x:calcPr calcId="191029" fullCalcOnLoad="1" />'
                                   '<x:pivotCaches><x:pivotCache cacheId="1" r:id="rIdCache" /></x:pivotCaches></x:workbook>')
    arquivos["xl/_rels/workbook.xml.rels"] = rels(
        [("rIdEstilos", "styles", "/xl/styles.xml"), ("rIdTema", "theme", "/xl/theme/theme1.xml"),
         ("rIdTextos", "sharedStrings", "/xl/sharedStrings.xml"),
         ("rIdCache", "pivotCacheDefinition", "/xl/pivotCache/pivotCacheDefinition1.xml")] +
        [(f"rIdS{i}", "worksheet", f"/xl/worksheets/{p}") for i, (_, p, _) in enumerate(folhas, start=1)])
    arquivos["[Content_Types].xml"] = (
        '<?xml version="1.0" encoding="utf-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="xml" ContentType="application/xml" />'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />'
        + "".join(f'<Override PartName="{p}" ContentType="{t}" />' for p, t in tipos) + "</Types>")
    ordem = ["[Content_Types].xml", "_rels/.rels", "xl/workbook.xml", "xl/_rels/workbook.xml.rels"]
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as z:
        for nome in ordem + sorted(k for k in arquivos if k not in ordem):
            dado = arquivos[nome]
            info = zipfile.ZipInfo(nome, date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, dado if isinstance(dado, bytes) else dado.encode("utf-8"))
    return {"riscos": len(linhas), "abas": [n for n, _, _ in folhas]}


def ler_dados(planilha: Path) -> dict:
    """Lê e confere a aba _DADOS (sem openpyxl, para não depender da renderização)."""
    from openpyxl import load_workbook
    wb = load_workbook(planilha, read_only=True)
    if "_DADOS" not in wb.sheetnames:
        raise ValueError("aba _DADOS ausente")
    ws = wb["_DADOS"]
    vals = [r[0] for r in ws.iter_rows(min_col=1, max_col=2, values_only=True)]
    cab = next(ws.iter_rows(min_row=1, max_row=1, max_col=2, values_only=True))
    if cab[0] != FORMATO:
        raise ValueError(f"formato desconhecido: {cab[0]!r}")
    t = "".join(v for v in vals[1:] if v)
    if hashlib.sha256(t.encode("utf-8")).hexdigest() != cab[1]:
        raise ValueError("dados ocultos corrompidos (hash não confere)")
    return json.loads(t)


def faixas_manuais(planilha: Path) -> int:
    """Quantidade de células preenchidas na área de comparação manual (só avaliação). Nunca devolve os valores."""
    from openpyxl import load_workbook
    wb = load_workbook(planilha, read_only=True)
    if "COMPARACAO_MANUAL" not in wb.sheetnames:
        return 0
    if ESTILO_ENTRADA is None:
        with zipfile.ZipFile(MODELO) as z:
            _estilos(z.read("xl/styles.xml").decode("utf-8-sig"))
    dd = ler_dados(planilha)
    _, _, faixas = aba_comparacao(dd, dd["rodada"])
    ws = wb["COMPARACAO_MANUAL"]
    n = 0
    for fx in faixas:
        for row in ws[fx]:
            n += sum(1 for c in row if c.value not in (None, ""))
    return n
