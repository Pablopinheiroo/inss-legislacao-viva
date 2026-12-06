#!/usr/bin/env python3
"""Confere se os exercícios ativos correspondem aos artigos importados dos Word."""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
DIFFICULTIES = {"facil", "media", "dificil"}


def load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"Não foi possível ler {path.relative_to(ROOT)}: {exc}") from exc


def normalize(value: object) -> str:
    raw = unicodedata.normalize("NFD", str(value or ""))
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn").lower()
    return " ".join("".join(ch if ch.isalnum() or ch == "%" else " " for ch in raw).split())


def article_fingerprint(value: str) -> str:
    result = 2166136261
    for char in value:
        result = ((result ^ ord(char)) * 16777619) & 0xFFFFFFFF
    return f"{result:08x}"


def github_word_url(url: str) -> bool:
    try:
        parsed = urlparse(url)
        return parsed.scheme == "https" and parsed.hostname == "github.com" and "/blob/" in parsed.path
    except Exception:
        return False


def fail(errors: list[str], bank: str, item_id: str, message: str):
    errors.append(f"[{bank}] {item_id}: {message}")


def check_common(item: dict, bank: str, key: str, anchors: list[str], snapshots: dict, errors: list[str]):
    item_id = str(item.get("id") or "(sem id)")
    required = (
        "category", "topic", "law_id", "law_title", "article", "article_key",
        "difficulty", "legal_reference", "source_url", "source_snapshot_date",
        "source_snapshot_captured_at", "source_revision", "source_snapshot_hash",
        "source_article_hash", "explanation",
    )
    for field in required:
        if not item.get(field):
            fail(errors, bank, item_id, f"campo obrigatório ausente: {field}")
    if item.get("difficulty") not in DIFFICULTIES:
        fail(errors, bank, item_id, f"dificuldade inválida: {item.get('difficulty')!r}")
    reference = str(item.get("legal_reference") or "").strip()
    explanation = str(item.get("explanation") or "")
    if not reference or f"Fundamento legal: {reference}." not in explanation:
        fail(errors, bank, item_id, "comentário sem fundamento legal explícito")
    source = str(item.get("source_url") or "")
    if not github_word_url(source):
        fail(errors, bank, item_id, "fonte não aponta para uma versão de arquivo no GitHub")
    snapshot = snapshots.get(str(item.get("law_id") or ""))
    if snapshot is None:
        fail(errors, bank, item_id, "documento Word não foi encontrado na biblioteca")
        return None
    if snapshot.get("source_kind") != "arquivo_word_usuario":
        fail(errors, bank, item_id, "captura não foi originada de arquivo Word")
    if source != snapshot.get("source_url_used"):
        fail(errors, bank, item_id, "URL do exercício difere do Word usado na captura")
    if item.get("source_snapshot_hash") != snapshot.get("content_hash"):
        fail(errors, bank, item_id, "hash da captura não corresponde ao documento importado")
    if item.get("source_snapshot_captured_at") != snapshot.get("captured_at"):
        fail(errors, bank, item_id, "data da importação não corresponde à captura")
    article_text = (snapshot.get("articles") or {}).get(key)
    if not article_text:
        fail(errors, bank, item_id, f"dispositivo ausente no Word: {key!r}")
        return None
    if item.get("source_article_hash") != article_fingerprint(article_text):
        fail(errors, bank, item_id, "hash do dispositivo não corresponde ao Word")
    literal_text = str(item.get("literal_text") or "")
    if literal_text and normalize(literal_text) != normalize(article_text):
        fail(errors, bank, item_id, "texto integral exibido não corresponde ao artigo do Word")
    good_anchors = [str(anchor).strip() for anchor in anchors if str(anchor or "").strip()]
    if not good_anchors:
        fail(errors, bank, item_id, "questão sem trecho-âncora")
    else:
        current = normalize(article_text)
        for anchor in good_anchors:
            if normalize(anchor) not in current:
                fail(errors, bank, item_id, f"trecho-âncora não localizado: {anchor[:90]!r}")
    return article_text


def check_unique_ids(rows: list[dict], bank: str, errors: list[str]):
    seen = set()
    for item in rows:
        item_id = str(item.get("id") or "")
        if not item_id:
            fail(errors, bank, "(sem id)", "identificador ausente")
        elif item_id in seen:
            fail(errors, bank, item_id, "identificador duplicado")
        seen.add(item_id)


def main() -> int:
    errors: list[str] = []
    laws = load_json(DATA / "laws.json")
    manifest = load_json(DATA / "legislacao.json")
    if not isinstance(laws, list):
        errors.append("data/laws.json precisa conter uma lista de documentos Word.")
        laws = []
    if manifest.get("mode") != "biblioteca_word":
        errors.append("data/legislacao.json não está no modo biblioteca_word.")
    if manifest.get("changes") != []:
        errors.append("O histórico de alterações legislativas deve permanecer desativado.")
    required_folders = ("Administrativo", "Constitucional", "Previdenciario")
    for folder in required_folders:
        if not (ROOT / folder).is_dir():
            errors.append(f"Pasta de documentos ausente: {folder}/")
    workflow_path = ROOT / ".github" / "workflows" / "importar-word.yml"
    if not workflow_path.is_file():
        errors.append("Workflow de importação Word ausente.")
    else:
        workflow = workflow_path.read_text(encoding="utf-8")
        if "schedule:" in workflow or "cron:" in workflow:
            errors.append("O workflow Word não pode ter execução agendada.")
        if "python scripts/importar_word.py" not in workflow:
            errors.append("O workflow não executa o importador Word.")
        if "python scripts/monitor.py" in workflow or "check_official_links.py" in workflow:
            errors.append("O workflow ainda chama ferramentas de consulta de fontes externas.")
    legacy_workflow = ROOT / ".github" / "workflows" / "monitorar-legislacao.yml"
    if legacy_workflow.exists():
        errors.append("O workflow antigo de consulta diária ainda está ativo no repositório.")

    laws_by_id = {str(law.get("id")): law for law in laws if law.get("id")}
    snapshots = {}
    for law_id, law in laws_by_id.items():
        path = DATA / "snapshots" / f"{law_id}.json"
        if not path.is_file():
            errors.append(f"{law_id}: captura local não encontrada.")
            continue
        try:
            snapshot = load_json(path)
        except ValueError as exc:
            errors.append(str(exc))
            continue
        snapshots[law_id] = snapshot
        if snapshot.get("source_kind") != "arquivo_word_usuario":
            errors.append(f"{law_id}: a captura não veio de um arquivo Word.")
        if snapshot.get("source_url_used") != law.get("url") or not github_word_url(snapshot.get("source_url_used", "")):
            errors.append(f"{law_id}: o endereço da captura não é o arquivo Word correspondente.")
        relative = str(law.get("source_file_path") or "")
        if not relative.endswith(".docx") or not (ROOT / relative).is_file():
            errors.append(f"{law_id}: o documento Word cadastrado não existe: {relative}")
        articles = snapshot.get("articles")
        if not isinstance(articles, dict) or not articles:
            errors.append(f"{law_id}: captura sem artigos identificáveis.")
        elif snapshot.get("article_count") != len(articles):
            errors.append(f"{law_id}: quantidade declarada de artigos não confere.")
        if law.get("study_blocked") is True:
            errors.append(f"{law_id}: documento disponível marcado como bloqueado.")
    if set(manifest.get("laws", []) and [x.get("id") for x in manifest["laws"]] or []) != set(laws_by_id):
        errors.append("O manifesto de importações não corresponde a data/laws.json.")
    if not laws and manifest.get("status") != "aguardando_word":
        errors.append("Sem documentos Word, o status deve ser aguardando_word.")

    ce = load_json(DATA / "questoes.json")
    find_error = load_json(DATA / "encontre-erro.json")
    discover = load_json(DATA / "descubra-artigo.json")
    multi = load_json(DATA / "afirmacoes-por-artigo.json")
    ce_rows = ce.get("questions") or []
    error_rows = find_error.get("items") or []
    discover_rows = discover.get("questions") or []
    multi_rows = multi.get("article_sets") or []
    check_unique_ids(ce_rows, "Certo ou Errado", errors)
    check_unique_ids(error_rows, "Encontre o erro", errors)
    check_unique_ids(discover_rows, "Descubra o artigo", errors)
    check_unique_ids(multi_rows, "Várias afirmações", errors)

    for item in ce_rows:
        if not isinstance(item.get("answer"), bool) or not str(item.get("statement") or "").strip():
            fail(errors, "Certo ou Errado", str(item.get("id")), "enunciado ou gabarito inválido")
        check_common(item, "Certo ou Errado", str(item.get("article_key") or ""),
                     item.get("supporting_excerpts") or [], snapshots, errors)
    for item in error_rows:
        segments = item.get("segments")
        index = item.get("wrong_segment_index")
        if not isinstance(segments, list) or len(segments) < 3 or not all(isinstance(x, str) for x in segments):
            fail(errors, "Encontre o erro", str(item.get("id")), "segmentos inválidos")
        elif not isinstance(index, int) or index < 0 or index >= len(segments) or not segments[index].strip():
            fail(errors, "Encontre o erro", str(item.get("id")), "posição do trecho incorreto inválida")
        check_common(item, "Encontre o erro", str(item.get("article_key") or ""),
                     [item.get("correct_phrase") or ""], snapshots, errors)
    for item in discover_rows:
        options = item.get("options") or []
        keys = [option.get("article_key") for option in options if isinstance(option, dict)]
        target = str(item.get("answer_article_key") or "")
        if len(options) != 4 or len(keys) != 4 or len(set(keys)) != 4 or target not in keys:
            fail(errors, "Descubra o artigo", str(item.get("id")), "alternativas inválidas")
        snapshot = snapshots.get(str(item.get("law_id") or ""))
        if snapshot:
            for key in keys:
                if key not in (snapshot.get("articles") or {}):
                    fail(errors, "Descubra o artigo", str(item.get("id")), f"alternativa ausente: {key}")
        check_common(item, "Descubra o artigo", target, [item.get("validation_phrase") or ""], snapshots, errors)
    statement_total = 0
    for group in multi_rows:
        statements = group.get("statements") or []
        statement_total += len(statements)
        article_key = str(group.get("article_key") or "")
        if len(statements) < 2:
            fail(errors, "Várias afirmações", str(group.get("id")), "grupo precisa de duas ou mais afirmações")
        for statement in statements:
            if not isinstance(statement.get("answer"), bool):
                fail(errors, "Várias afirmações", str(statement.get("id")), "gabarito deve ser booleano")
            check_common(statement, "Várias afirmações", article_key,
                         [statement.get("validation_phrase") or ""], snapshots, errors)
        snapshot = snapshots.get(str(group.get("law_id") or ""))
        if snapshot:
            article_text = (snapshot.get("articles") or {}).get(article_key, "")
            if group.get("source_url") != snapshot.get("source_url_used"):
                fail(errors, "Várias afirmações", str(group.get("id")), "fonte do grupo diverge da captura")
            if group.get("source_article_hash") != article_fingerprint(article_text):
                fail(errors, "Várias afirmações", str(group.get("id")), "hash do grupo diverge da captura")
            if normalize(group.get("literal_text")) != normalize(article_text):
                fail(errors, "Várias afirmações", str(group.get("id")), "texto integral do grupo não corresponde ao artigo Word")

    active_total = len(ce_rows) + len(error_rows) + len(discover_rows) + len(multi_rows)
    print("Validação da biblioteca Word e dos jogos")
    print(f"Documentos Word ativos: {len(laws_by_id)}")
    print(f"Artigos importados: {sum(x.get('article_count', 0) for x in manifest.get('laws', []))}")
    print(f"Questões C/E: {len(ce_rows)}; Encontre o erro: {len(error_rows)}; Descubra o artigo: {len(discover_rows)}")
    print(f"Conjuntos de afirmações: {len(multi_rows)}; afirmações: {statement_total}")
    print("Verificação de fontes externas: desativada.")
    if errors:
        print(f"FALHAS: {len(errors)}")
        for error in errors[:200]:
            print(" - " + error)
        return 1
    print(f"SUCESSO: {active_total} item(ns) ativo(s) conferem com os artigos Word.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
