#!/usr/bin/env python3
"""Auditoria do site estático em modo biblioteca Word, sem dependência de fontes externas."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def normalize(value: object) -> str:
    raw = unicodedata.normalize("NFD", str(value or ""))
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn").lower()
    return " ".join("".join(ch if ch.isalnum() or ch == "%" else " " for ch in raw).split())


def fingerprint(value: str) -> str:
    result = 2166136261
    for char in value:
        result = ((result ^ ord(char)) * 16777619) & 0xFFFFFFFF
    return f"{result:08x}"


def main() -> int:
    errors: list[str] = []
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "app.js").read_text(encoding="utf-8")
    adapter = (ROOT / "data-storage.js").read_text(encoding="utf-8")
    styles = (ROOT / "styles.css").read_text(encoding="utf-8")

    ids = re.findall(r'\bid=["\']([^"\']+)["\']', html)
    duplicated = sorted({item for item in ids if ids.count(item) > 1})
    if duplicated:
        errors.append("IDs HTML duplicados: " + ", ".join(duplicated))
    id_set = set(ids)
    selector_ids = set(re.findall(r'\$\(["\']#([A-Za-z][A-Za-z0-9_-]*)["\']\)', app))
    missing = sorted(selector_ids - id_set)
    if missing:
        errors.append("Seletores JavaScript sem elemento HTML: " + ", ".join(missing))
    required_ids = {
        "area-estudar", "area-lei-seca", "area-jogos", "area-desempenho",
        "tab-radar", "notification-button", "notification-study-indicator",
        "tab-quiz", "tab-cloze", "tab-find-error", "tab-article", "tab-multi-ce",
        "tab-before-after", "tab-memory", "tab-simulado", "data-export-backup",
        "data-import-backup", "data-import-file",
    }
    if required_ids - id_set:
        errors.append("Elementos essenciais ausentes: " + ", ".join(sorted(required_ids - id_set)))
    if html.index("data-storage.js") > html.index("app.js"):
        errors.append("data-storage.js precisa carregar antes de app.js.")
    if re.search(r'localStorage\.(?:getItem|setItem|removeItem|clear)\s*\(', app):
        errors.append("app.js ainda acessa localStorage fora da camada central.")
    app_keys = set(re.findall(r'"(radarLegislativo\.[^"]+)"', app))
    adapter_keys = set(re.findall(r'"(radarLegislativo\.[^"]+)"', adapter))
    allowed_excluded = {"radarLegislativo.activityActiveSession.v1"}
    missing_backup_keys = sorted(app_keys - adapter_keys - allowed_excluded)
    if missing_backup_keys:
        errors.append("Chaves de progresso fora do backup: " + ", ".join(missing_backup_keys))
    views = {
        "study-view", "law-view", "quiz-view", "cloze-view", "find-error-view",
        "article-view", "multi-ce-view", "before-after-view", "memory-view",
        "simulado-view", "review-view", "history-view", "achievements-view",
        "performance-view", "radar-view",
    }
    if views - id_set:
        errors.append("Telas ausentes: " + ", ".join(sorted(views - id_set)))

    for folder in ("Administrativo", "Constitucional", "Previdenciario"):
        path = ROOT / folder
        if not path.is_dir() or not (path / "README.md").is_file():
            errors.append(f"Pasta de matéria ausente ou sem instruções: {folder}/")

    laws = read_json(DATA / "laws.json")
    manifest = read_json(DATA / "legislacao.json")
    if not isinstance(laws, list):
        errors.append("data/laws.json precisa ser uma lista.")
        laws = []
    if manifest.get("mode") != "biblioteca_word":
        errors.append("Manifesto não está no modo biblioteca_word.")
    if manifest.get("changes") != []:
        errors.append("Histórico de alterações externas deveria estar desativado.")
    law_ids = {str(law.get("id")) for law in laws if law.get("id")}
    manifest_ids = {str(law.get("id")) for law in manifest.get("laws", []) if law.get("id")}
    if law_ids != manifest_ids:
        errors.append("Catálogo e manifesto não contêm os mesmos documentos.")
    snapshots = {}
    for law in laws:
        law_id = str(law.get("id") or "")
        snapshot_path = DATA / "snapshots" / f"{law_id}.json"
        if not snapshot_path.is_file():
            errors.append(f"{law_id}: snapshot do Word não encontrado.")
            continue
        snapshot = read_json(snapshot_path)
        snapshots[law_id] = snapshot
        if snapshot.get("source_kind") != "arquivo_word_usuario":
            errors.append(f"{law_id}: origem da captura não é arquivo Word.")
        source = str(snapshot.get("source_url_used") or "")
        parsed = urlparse(source)
        if parsed.scheme != "https" or parsed.hostname != "github.com" or "/blob/" not in parsed.path:
            errors.append(f"{law_id}: URL deve apontar para arquivo Word no GitHub.")
        if source != law.get("url"):
            errors.append(f"{law_id}: URL do catálogo diverge do snapshot.")
        relative = str(law.get("source_file_path") or "")
        if not relative.endswith(".docx") or not (ROOT / relative).is_file():
            errors.append(f"{law_id}: arquivo Word original não foi encontrado ({relative}).")
        articles = snapshot.get("articles")
        if not isinstance(articles, dict) or not articles:
            errors.append(f"{law_id}: nenhum artigo foi importado.")
        elif snapshot.get("article_count") != len(articles):
            errors.append(f"{law_id}: quantidade de artigos não confere.")
        if law.get("study_blocked"):
            errors.append(f"{law_id}: documento ativo não pode estar bloqueado.")

    banks = [
        ("Certo ou Errado", read_json(DATA / "questoes.json").get("questions", []), "supporting_excerpts"),
        ("Encontre o erro", read_json(DATA / "encontre-erro.json").get("items", []), "correct_phrase"),
        ("Descubra o artigo", read_json(DATA / "descubra-artigo.json").get("questions", []), "validation_phrase"),
    ]
    for bank_name, rows, anchor_field in banks:
        for item in rows:
            snapshot = snapshots.get(str(item.get("law_id") or ""))
            if snapshot is None:
                errors.append(f"{bank_name}/{item.get('id')}: documento não está ativo.")
                continue
            key = str(item.get("article_key") or item.get("answer_article_key") or "")
            article = (snapshot.get("articles") or {}).get(key)
            if not article:
                errors.append(f"{bank_name}/{item.get('id')}: artigo não importado.")
                continue
            anchors = item.get(anchor_field) or []
            if isinstance(anchors, str):
                anchors = [anchors]
            if item.get("source_article_hash") != fingerprint(article):
                errors.append(f"{bank_name}/{item.get('id')}: hash do artigo diverge.")
            if item.get("source_snapshot_hash") != snapshot.get("content_hash"):
                errors.append(f"{bank_name}/{item.get('id')}: hash do documento diverge.")
            if item.get("source_url") != snapshot.get("source_url_used"):
                errors.append(f"{bank_name}/{item.get('id')}: URL do Word diverge.")
            for anchor in anchors:
                if normalize(anchor) not in normalize(article):
                    errors.append(f"{bank_name}/{item.get('id')}: âncora não encontrada.")
            if bank_name == "Descubra o artigo":
                for option in item.get("options", []):
                    if option.get("article_key") not in (snapshot.get("articles") or {}):
                        errors.append(f"{bank_name}/{item.get('id')}: alternativa fora do recorte.")

    multi = read_json(DATA / "afirmacoes-por-artigo.json").get("article_sets", [])
    for group in multi:
        snapshot = snapshots.get(str(group.get("law_id") or ""))
        if snapshot is None:
            errors.append(f"Várias afirmações/{group.get('id')}: documento não ativo.")
            continue
        article = (snapshot.get("articles") or {}).get(str(group.get("article_key") or ""))
        if not article or group.get("source_article_hash") != fingerprint(article):
            errors.append(f"Várias afirmações/{group.get('id')}: artigo/hash inválido.")
        if normalize(group.get("literal_text")) != normalize(article or ""):
            errors.append(f"Várias afirmações/{group.get('id')}: texto integral não corresponde ao Word.")
        for statement in group.get("statements", []):
            if normalize(statement.get("validation_phrase")) not in normalize(article or ""):
                errors.append(f"Várias afirmações/{statement.get('id')}: âncora não encontrada.")

    workflow = (ROOT / ".github" / "workflows" / "importar-word.yml")
    if not workflow.is_file():
        errors.append("Workflow importar-word.yml ausente.")
    else:
        workflow_text = workflow.read_text(encoding="utf-8")
        if "schedule:" in workflow_text or "cron:" in workflow_text:
            errors.append("Importação não deve ter agendamento.")
        if "python scripts/importar_word.py" not in workflow_text:
            errors.append("Workflow não executa scripts/importar_word.py.")
        if "python scripts/monitor.py" in workflow_text or "check_official_links.py" in workflow_text:
            errors.append("Workflow contém uma etapa de consulta externa.")
    if (ROOT / ".github" / "workflows" / "monitorar-legislacao.yml").exists():
        errors.append("Workflow antigo de monitoramento ainda existe.")

    forbidden = [
        path for path in ROOT.rglob("*")
        if path.is_file()
        and path.suffix.lower() in {".js", ".html", ".css", ".yml", ".yaml"}
        and ".git" not in path.parts and "node_modules" not in path.parts
    ]
    secret_patterns = {
        "token GitHub": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{25,}|github_pat_[A-Za-z0-9_]{20,})\b"),
        "chave privada": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
        "chave AWS": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    }
    for path in forbidden:
        content = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in secret_patterns.items():
            if pattern.search(content):
                errors.append(f"{path.relative_to(ROOT)}: possível {label} publicado.")

    print("Auditoria da biblioteca Lei Seca Word")
    print(f"Pastas de matérias: 3; documentos Word ativos: {len(law_ids)}")
    print(f"Capturas por artigo: {len(snapshots)}")
    print(f"Questões ativas: {sum(len(rows) for _, rows, _ in banks)} + {len(multi)} grupos")
    print("Consultas automáticas a fontes externas: desativadas.")
    if errors:
        print(f"FALHAS: {len(errors)}")
        for error in errors[:200]:
            print(" - " + error)
        return 1
    print("SUCESSO: biblioteca, vínculos e segurança passaram na auditoria.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
