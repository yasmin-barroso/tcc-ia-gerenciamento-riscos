"""Funções compartilhadas pelos scripts da skill identificacao-riscos (v1.1.0; rodadas formais na v1.3.0).

Centraliza a definição dos dois conjuntos da pesquisa (treinamento e avaliação final),
os padrões de nome de arquivo e o cálculo da impressão digital da versão da skill.
"""
import hashlib
import json
import re
from pathlib import Path

RAIZ_SKILL = Path(__file__).resolve().parent.parent
CONJUNTOS = ("treinamento", "avaliacao_final")
ARQ_CONGELAMENTO = "CONGELAMENTO.json"

# Nome dos resultados intermediários (v1.1.0):
#   TREINO__TRE-01__OBR-007__resultado__20261118T101500Z__concluida.json
#   AVALIACAO__AVF-01__OBR-004__resultado__20261120T090000Z__concluida_com_limitacoes.json
RE_RESULTADO = re.compile(
    r"^(TREINO|AVALIACAO)__((?:TRE|AVF)-\d{2,3})__(OBR-\d{3})__resultado__(\d{8}T\d{6}Z)__"
    r"(concluida|concluida_com_limitacoes|falha)\.json$")
# v1.3.0 — resultado temporário de uma execução obra × rodada formal (R1, R2, R3). O conjunto não
# está no nome: é derivado da obra pelo config_amostra.json.
#   RODADA__R1__OBR-004__resultado__20261201T090000Z__concluida.json
RE_RESULTADO_RODADA = re.compile(
    r"^RODADA__(R\d)__(OBR-\d{3})__resultado__(\d{8}T\d{6}Z)__(concluida|concluida_com_limitacoes|falha)\.json$")
RE_EXPERIMENTO = {"treinamento": re.compile(r"^TRE-\d{2,3}$"), "avaliacao_final": re.compile(r"^AVF-\d{2,3}$")}


def carregar_config() -> dict:
    return json.loads((RAIZ_SKILL / "config_amostra.json").read_text(encoding="utf-8"))


def conjunto_da_obra(id_obra: str, cfg: dict | None = None):
    cfg = cfg or carregar_config()
    for nome, c in cfg["conjuntos"].items():
        if id_obra in c["obras"]:
            return nome
    return None


def nome_resultado(conjunto: str, experimento: str, id_obra: str, ts: str, status: str, cfg=None) -> str:
    cfg = cfg or carregar_config()
    pref = cfg["conjuntos"][conjunto]["prefixo_arquivo"]
    return f"{pref}__{experimento}__{id_obra}__resultado__{ts}__{status}.json"


def interpretar_nome(nome: str):
    """Devolve dict com conjunto, experimento, obra, ts, status — ou None se não for resultado v1.1.0."""
    m = RE_RESULTADO.match(nome)
    if not m:
        r = RE_RESULTADO_RODADA.match(nome)
        if not r:
            return None
        rod, obra, ts, st = r.groups()
        return {"conjunto": conjunto_da_obra(obra), "experimento": None, "rodada": rod,
                "obra": obra, "ts": ts, "status": st}
    pref, exp, obra, ts, st = m.groups()
    return {"conjunto": "treinamento" if pref == "TREINO" else "avaliacao_final",
            "experimento": exp, "rodada": None, "obra": obra, "ts": ts, "status": st}


def nome_resultado_rodada(rodada: str, id_obra: str, ts: str, status: str) -> str:
    return f"RODADA__{rodada}__{id_obra}__resultado__{ts}__{status}.json"


def ler_congelamento():
    """Conteúdo do CONGELAMENTO.json da skill, ou None se a skill não estiver congelada."""
    arq = RAIZ_SKILL / ARQ_CONGELAMENTO
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else None


def congelamento_integro():
    """(ok, congelamento, sha_atual). ok = congelada e arquivos idênticos aos congelados."""
    cong = ler_congelamento()
    atual = impressao_digital()["sha256_global"]
    return (bool(cong) and cong.get("sha256_global") == atual), cong, atual


def arquivos_da_skill():
    """Arquivos que definem o comportamento da skill (entram na impressão digital)."""
    ignorar = {ARQ_CONGELAMENTO}
    for p in sorted(RAIZ_SKILL.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc" and p.name not in ignorar:
            yield p


def impressao_digital() -> dict:
    """SHA-256 de cada arquivo da skill e um SHA-256 global (ordem estável)."""
    por_arquivo = {}
    for p in arquivos_da_skill():
        por_arquivo[str(p.relative_to(RAIZ_SKILL))] = hashlib.sha256(p.read_bytes()).hexdigest()
    glob = hashlib.sha256(json.dumps(por_arquivo, sort_keys=True).encode()).hexdigest()
    return {"sha256_global": glob, "arquivos": por_arquivo}


def normalizar_modelo(m) -> str:
    """Identificador de modelo comparável: minúsculas, sem espaços e sem sufixo de janela ('[1m]')."""
    return re.sub(r"\[[^\]]*\]$", "", str(m or "").strip().lower()).strip()
