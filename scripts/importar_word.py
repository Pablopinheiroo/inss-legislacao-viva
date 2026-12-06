#!/usr/bin/env python3
"""Importa exclusivamente arquivos Word enviados pelo usuário; não consulta a internet."""
from __future__ import annotations

import json
import os
import re
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import monitor  # noqa: E402

REPO = os.environ.get("GITHUB_REPOSITORY", "Pablopinheiroo/inss-legislacao-viva")
COMMIT = os.environ.get("GITHUB_SHA", "main")
FOLDERS = {
    "Administrativo": "Direito Administrativo",
    "Constitucional": "Direito Constitucional",
    "Previdenciario": "Direito Previdenciário",
}

EDITORIAL_NOTE_RE = re.compile(
    r"\s*\(\s*(?:"
    r"reda[cç][aã]o\s+dada\b|"
    r"inclu[ií]d[oa]s?\b|"
    r"vide\b|"
    r"regulamento\b|"
    r"vig[eê]ncia\b|"
    r"produ[cç][aã]o\s+de\s+efeitos\b|"
    r"efeitos?\s+financeiros\b|"
    r"acrescentad[oa]s?\b|"
    r"renumerad[oa]s?\b|"
    r"transformad[oa]s?\b|"
    r"retificad[oa]s?\b|"
    r"republicad[oa]s?\b|"
    r"promulgad[oa]s?\b|"
    r"regulamentad[oa]s?\b|"
    r"nr\b"
    r")[^)]*\)",
    re.IGNORECASE,
)
REVOKED_PROVENANCE_RE = re.compile(
    r"\(\s*(revogad[oa]s?)\s+(?:pela|pelo|por)\s+[^)]*\)",
    re.IGNORECASE,
)


def clean_editorial_notes(text: str) -> str:
    """Retira notas históricas/editoriais, sem apagar o texto normativo."""
    cleaned_lines = []
    for raw_line in str(text or "").splitlines():
        line = REVOKED_PROVENANCE_RE.sub(r"(\1)", raw_line)
        line = EDITORIAL_NOTE_RE.sub("", line)
        line = re.sub(r"[ \t]+", " ", line)
        line = re.sub(r"\s+([,.;:])", r"\1", line)
        line = re.sub(r"([,;])\s*[,;]+", r"\1", line)
        line = line.strip()
        if line:
            cleaned_lines.append(line)
    return "\n".join(cleaned_lines)

def now_utc() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")

def normalize(value: object) -> str:
    raw = unicodedata.normalize("NFD", str(value or ""))
    raw = "".join(ch for ch in raw if unicodedata.category(ch) != "Mn").lower()
    return " ".join("".join(ch if ch.isalnum() or ch == "%" else " " for ch in raw).split())

def fingerprint(value: str) -> str:
    result = 2166136261
    for char in value:
        result = ((result ^ ord(char)) * 16777619) & 0xFFFFFFFF
    return f"{result:08x}"

def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)

def read_json(path: Path, default: object) -> object:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))

def article_range(start: int, end: int) -> list[str]:
    return [f"Art. {number}" for number in range(start, end + 1)]

def discover_documents(root: Path) -> list[Path]:
    found: list[Path] = []
    for folder in FOLDERS:
        directory = root / folder
        if directory.exists():
            found.extend(
                path for path in directory.rglob("*.docx")
                if path.is_file() and not path.name.startswith("~$")
            )
    return sorted(found, key=lambda path: path.relative_to(root).as_posix().lower())

def document_config(path: Path, root: Path) -> dict:
    relative = path.relative_to(root).as_posix()
    folder = relative.split("/", 1)[0]
    matter = FOLDERS[folder]
    name = path.stem
    if relative.lower() == "constitucional/art_5ao17.docx".lower():
        return {
            "id": "constituicao-art-5-17",
            "title": "Constituição Federal — arts. 5º a 17",
            "short_title": "Constituição Federal — arts. 5º a 17",
            "category": "Constituição",
            "matter": matter,
            "subject": "Direitos e garantias fundamentais, direitos sociais, nacionalidade, direitos políticos e partidos políticos",
            "include_articles": article_range(5, 17),
            "word_require_all_articles": True,
            "study_priority": 1,
        }
    if relative.lower() == "constitucional/art_37ao41.docx".lower():
        return {
            "id": "constituicao-art-37-41",
            "title": "Constituição Federal — arts. 37 a 41",
            "short_title": "Constituição Federal — arts. 37 a 41",
            "category": "Constituição",
            "matter": matter,
            "subject": "Administração Pública e servidores públicos",
            "include_articles": article_range(37, 41),
            "word_require_all_articles": True,
            "study_priority": 1,
        }

    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if re.match(r"^(lei|decreto|lc|ec|in|portaria|decreto-lei)-[0-9]", slug):
        law_id = slug
    else:
        prefix = {"Administrativo": "administrativo", "Constitucional": "constitucional", "Previdenciario": "previdenciario"}[folder]
        law_id = prefix + "-" + (slug or "documento")
    category = "Lei" if slug.startswith("lei-") else "Decreto" if slug.startswith("decreto-") else "Lei Complementar" if slug.startswith("lc-") else "Emenda Constitucional" if slug.startswith("ec-") else "Instrução Normativa" if slug.startswith("in-") else "Documento Word"
    title = name.replace("_", " ").replace("-", " ").strip()
    return {
        "id": law_id,
        "title": title,
        "short_title": title,
        "category": category,
        "matter": matter,
        "subject": "Documento Word enviado para estudo",
        "include_articles": None,
        "word_require_all_articles": False,
        "study_priority": 2,
    }

def github_links(relative: str, repo: str, commit: str) -> tuple[str, str]:
    encoded = quote(relative, safe="/")
    stable = f"https://github.com/{repo}/blob/main/{encoded}"
    version = f"https://github.com/{repo}/blob/{quote(commit, safe='')}/{encoded}"
    return stable, version

def source_fields(law: dict, snapshot: dict) -> dict:
    return {
        "source_url": snapshot["source_url_used"],
        "source_name": "Arquivo Word enviado pelo usuário",
        "source_kind": "arquivo_word_usuario",
        "source_snapshot_date": snapshot["captured_at"][:10],
        "source_snapshot_captured_at": snapshot["captured_at"],
        "source_revision": snapshot["source_revision"],
        "source_snapshot_hash": snapshot["content_hash"],
        "source_article_hash": fingerprint(snapshot["articles"][law["_article_key"]]),
        "law_id": law["id"],
        "law_title": law["short_title"],
        "category": law["matter"],
        "article_key": law["_article_key"],
        "article": law["_article_key"] + "º",
        "validation_status": "validated",
        "validation_method": "word_import_article_and_anchor_check",
    }

def set_common_fields(item: dict, law: dict, snapshot: dict, article_key: str) -> dict:
    result = dict(item)
    result["law_id"] = law["id"]
    result["law_title"] = law["short_title"]
    result["category"] = law["matter"]
    result["article_key"] = article_key
    result["source_url"] = snapshot["source_url_used"]
    result["source_snapshot_date"] = snapshot["captured_at"][:10]
    result["source_snapshot_captured_at"] = snapshot["captured_at"]
    result["source_revision"] = snapshot["source_revision"]
    result["source_snapshot_hash"] = snapshot["content_hash"]
    result["source_article_hash"] = fingerprint(snapshot["articles"][article_key])
    result["literal_text"] = snapshot["articles"][article_key]
    result["preferred_source_url"] = None
    result["validation_status"] = "validated"
    result["validation_method"] = "word_import_article_and_anchor_check"
    return result

def candidate_documents(old_law_id: str, article_key: str, laws: list[dict], snapshots: dict) -> list[dict]:
    if old_law_id == "constituicao-1988":
        candidates = [law for law in laws if article_key in (snapshots.get(law["id"], {}).get("articles") or {})]
    else:
        candidates = [law for law in laws if law["id"] == old_law_id and article_key in (snapshots.get(law["id"], {}).get("articles") or {})]
    return candidates

def rebase_banks(root: Path, laws: list[dict], snapshots: dict) -> dict:
    base = root / "data" / "bancos-base"
    output_dir = root / "data"
    results = {}
    specs = [
        ("questoes.json", "questions", "supporting_excerpts"),
        ("encontre-erro.json", "items", "correct_phrase"),
        ("descubra-artigo.json", "questions", "validation_phrase"),
        ("afirmacoes-por-artigo.json", "article_sets", None),
    ]
    for filename, collection, anchors_field in specs:
        source_path = base / filename
        if not source_path.exists():
            source_path = output_dir / filename
        original = read_json(source_path, {collection: []})
        current = read_json(output_dir / filename, {collection: []})
        base_rows = original.get(collection, []) if isinstance(original, dict) else []
        current_rows = current.get(collection, []) if isinstance(current, dict) else []
        # Mantém questões novas/editadas no banco ativo e também preserva o banco-base original.
        merged = {str(row.get("id") or f"base-{index}"): row for index, row in enumerate(base_rows)}
        for index, row in enumerate(current_rows):
            merged[str(row.get("id") or f"active-{index}")] = row
        rows = list(merged.values())
        accepted = []
        for row in rows:
            article_key = row.get("article_key") or row.get("answer_article_key")
            if not article_key:
                continue
            old_id = str(row.get("law_id") or "")
            candidates = candidate_documents(old_id, article_key, laws, snapshots)
            for law in candidates:
                snapshot = snapshots[law["id"]]
                article_text = snapshot["articles"].get(article_key, "")
                if collection == "article_sets":
                    statements = row.get("statements") or []
                    if len(statements) < 2:
                        continue
                    valid = all(
                        normalize(statement.get("validation_phrase")) and
                        normalize(statement.get("validation_phrase")) in normalize(article_text)
                        for statement in statements
                    )
                    if not valid:
                        continue
                    updated = dict(row)
                    updated.update({
                        "law_id": law["id"],
                        "law_title": law["short_title"],
                        "category": law["matter"],
                        "article_key": article_key,
                        "article": article_key + "º",
                        "source_url": snapshot["source_url_used"],
                        "source_snapshot_date": snapshot["captured_at"][:10],
                        "source_snapshot_captured_at": snapshot["captured_at"],
                        "source_revision": snapshot["source_revision"],
                        "source_snapshot_hash": snapshot["content_hash"],
                        "source_article_hash": fingerprint(article_text),
                        "literal_text": article_text,
                        "validation_status": "validated",
                        "validation_method": "word_import_all_statement_anchors",
                    })
                    updated.pop("preferred_source_url", None)
                    nested = []
                    for statement in statements:
                        nested_item = set_common_fields(statement, law, snapshot, article_key)
                        nested_item["article"] = article_key + "º"
                        nested_item.pop("preferred_source_url", None)
                        nested.append(nested_item)
                    updated["statements"] = nested
                    accepted.append(updated)
                    break
                if collection == "descubra-artigo.json":
                    options = row.get("options") or []
                    if len(options) != 4 or any(option.get("article_key") not in snapshot["articles"] for option in options):
                        continue
                if isinstance(anchors_field, str):
                    raw = row.get(anchors_field, "")
                    anchors = raw if isinstance(raw, list) else [raw]
                else:
                    anchors = []
                anchors = [anchor for anchor in anchors if normalize(anchor)]
                if not anchors or any(normalize(anchor) not in normalize(article_text) for anchor in anchors):
                    continue
                updated = set_common_fields(row, law, snapshot, article_key)
                if collection == "descubra-artigo.json":
                    updated["answer_article_key"] = article_key
                    updated["article"] = article_key + "º"
                    updated.pop("preferred_source_url", None)
                accepted.append(updated)
                break
        output = dict(original) if isinstance(original, dict) else {}
        output[collection] = accepted
        output["source_mode"] = "manual_word_import"
        output["source_note"] = "Somente documentos Word enviados ao repositório; sem consulta ou verificação externa."
        results[filename] = output
        write_json(output_dir / filename, output)
    return results

def import_documents(root: Path = ROOT, repo: str = REPO, commit: str = COMMIT) -> dict:
    root = Path(root)
    detected = now_utc()
    paths = discover_documents(root)
    laws: list[dict] = []
    snapshots: dict[str, dict] = {}
    results: list[dict] = []

    for path in paths:
        relative = path.relative_to(root).as_posix()
        config = document_config(path, root)
        if any(existing["id"] == config["id"] for existing in laws):
            raise ValueError(f"Identificador duplicado para documentos Word: {config['id']}")
        text = clean_editorial_notes(monitor.extract_docx_text(path))
        stable_url, version_url = github_links(relative, repo, commit)
        law = {
            **config,
            "enabled": True,
            "study_blocked": False,
            "source_kind": "arquivo_word_usuario",
            "source_file_path": relative,
            "url": stable_url,
            "word_require_all_articles": config.get("word_require_all_articles", False),
            "snapshot_scope": "selected_articles" if config.get("include_articles") else "all_detected_articles",
        }
        snapshot = monitor.make_snapshot(
            text, law, stable_url, detected,
            monitor.WORD_SOURCE_KIND,
            "Arquivo Word enviado pelo usuário",
            f"Arquivo Word enviado em {detected}; sem validação externa de vigência.",
            version_url,
        )
        snapshot["source_revision"] = f"Arquivo Word enviado em {detected}; sem validação externa de vigência."
        snapshot["source_version_url"] = version_url
        if snapshot["article_count"] == 0:
            raise ValueError(f"Nenhum artigo foi identificado em {relative}.")
        laws.append(law)
        snapshots[law["id"]] = snapshot
        write_json(root / "data" / "snapshots" / (law["id"] + ".json"), snapshot)
        results.append({
            "id": law["id"],
            "title": law["title"],
            "short_title": law["short_title"],
            "category": law["category"],
            "matter": law["matter"],
            "subject": law["subject"],
            "url": stable_url,
            "source_name": "Arquivo Word enviado pelo usuário",
            "source_kind": "arquivo_word_usuario",
            "source_file_path": relative,
            "last_checked": detected,
            "article_count": snapshot["article_count"],
            "parser_mode": snapshot["parser_mode"],
            "snapshot_scope": snapshot["snapshot_scope"],
            "source_url_used": stable_url,
            "source_version_url": version_url,
            "source_status": "arquivo_word",
            "source_attempts": [],
            "source_failure_count": 0,
            "source_failure_type": None,
            "new_changes_detected": 0,
            "error": None,
        })

    laws.sort(key=lambda law: (law["matter"], law["title"]))
    # Só publica a nova base depois que todos os DOCX foram lidos e validados.
    write_json(root / "data" / "laws.json", laws)
    rebase_banks(root, laws, snapshots)
    manifest = {
        "schema_version": 1,
        "monitor_version": 0,
        "mode": "biblioteca_word",
        "generated_at": detected,
        "last_word_import": detected if laws else None,
        "status": "biblioteca_word" if laws else "aguardando_word",
        "summary": (
            f"{len(laws)} documento(s) Word importado(s). O conteúdo só muda quando uma nova versão do Word é enviada. "
            "Não há consulta automática a fontes externas nem verificação de atualizações ou vigência."
            if laws else
            "Nenhum documento Word foi enviado. Adicione os arquivos às pastas Administrativo, Constitucional ou Previdenciario."
        ),
        "baseline_updated_count": 0,
        "laws": results,
        "changes": [],
        "errors": [],
    }
    write_json(root / "data" / "legislacao.json", manifest)
    print(f"Documentos Word importados: {len(laws)}")
    for law in laws:
        print(f"OK: {law['source_file_path']} — {snapshots[law['id']]['article_count']} artigos")
    print("Fontes externas consultadas: 0")
    return {"laws": laws, "snapshots": snapshots, "manifest": manifest}

def main() -> int:
    try:
        import_documents()
    except Exception as exc:
        print(f"Falha na importação Word: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
