"""Execution scripts and output templates of the ontology rules.

Two layers, read in this order:

1. **Saved** – ``<data>/rule_engine/<ontology>.json``: what people saved in the
   rule engine page, imported from a workbook or applied from an Agent draft.
   Every save is also appended to ``<data>/rule_engine/history/<ontology>.jsonl``;
   nothing is deleted.
2. **Built-in** – ``assets/scripts/<ontology>/<rule>.py`` and ``<rule>.tpl``,
   shipped with the code.  These are the scripts migrated out of the cockpit
   cards' hard-coded rules.

The ontology attributes of a rule are never stored here: they stay read-only
in the catalog.
"""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import threading
from pathlib import Path

from . import catalog

BUILTIN = Path(__file__).resolve().parent / "assets" / "scripts"
ORIGINS = {"builtin": "内置（迁移自代码）", "manual": "人工编写", "agent": "Agent 生成", "import": "模版导入"}

_LOCK = threading.RLock()
_DATA_DIR: Path | None = None
_CACHE: dict[str, tuple[float, dict]] = {}


def configure(cwd: str | Path | None) -> Path:
    """Where saved scripts live: ``RULE_ENGINE_DIR`` or ``<cwd>/dataset/rule_engine``."""
    global _DATA_DIR
    override = os.environ.get("RULE_ENGINE_DIR", "").strip()
    _DATA_DIR = Path(override) if override else Path(cwd or os.getcwd()).resolve() / "dataset" / "rule_engine"
    _CACHE.clear()
    return _DATA_DIR


def data_dir() -> Path:
    """The saved layer's directory.  Until ``configure`` runs (the web app does
    it at start-up) only the built-in scripts are used, so library callers and
    tests never pick up a developer's saved edits."""
    if _DATA_DIR is None:
        raise RuntimeError("规则引擎存储目录未配置")
    return _DATA_DIR


def is_configured() -> bool:
    return _DATA_DIR is not None


def _saved_path(ontology_id: str) -> Path:
    return data_dir() / f"{ontology_id}.json"


def _history_path(ontology_id: str) -> Path:
    return data_dir() / "history" / f"{ontology_id}.jsonl"


def _safe_code(code: str) -> str:
    return "".join(char if char.isalnum() or char in "-_" else "_" for char in code)


def builtin(ontology_id: str, code: str) -> dict | None:
    folder = BUILTIN / ontology_id
    script, template = folder / f"{_safe_code(code)}.py", folder / f"{_safe_code(code)}.tpl"
    if not script.exists() and not template.exists():
        return None
    meta_path = folder / f"{_safe_code(code)}.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.exists() else {}
    return dict(script=script.read_text(encoding="utf-8") if script.exists() else "",
                template=template.read_text(encoding="utf-8") if template.exists() else "",
                origin="builtin", updatedAt="", updatedBy="", note=meta.get("note", ""),
                sample=meta.get("sample"), migratedFrom=meta.get("migratedFrom", ""))


def _saved(ontology_id: str) -> dict:
    if _DATA_DIR is None:
        return {}
    path = _saved_path(ontology_id)
    try:
        stamp = path.stat().st_mtime_ns
    except OSError:
        return {}
    cached = _CACHE.get(str(path))
    if cached and cached[0] == stamp:
        return cached[1]
    try:
        data = json.loads(path.read_text(encoding="utf-8")).get("rules") or {}
    except (OSError, json.JSONDecodeError):
        data = {}
    _CACHE[str(path)] = (stamp, data)
    return data


def get(ontology_id: str, code: str) -> dict:
    """The effective script and template of a rule (saved over built-in)."""
    saved = _saved(ontology_id).get(code)
    base = builtin(ontology_id, code)
    if saved:
        item = dict(saved)
        item.setdefault("sample", (base or {}).get("sample"))
        item["hasBuiltin"] = base is not None
        return item
    if base:
        return dict(base, hasBuiltin=True)
    return dict(script="", template="", origin="", updatedAt="", updatedBy="", note="", sample=None,
                hasBuiltin=False)


def configured(ontology_id: str) -> set[str]:
    codes = set(_saved(ontology_id))
    folder = BUILTIN / ontology_id
    if folder.exists():
        codes |= {path.stem for path in folder.glob("*.py")} | {path.stem for path in folder.glob("*.tpl")}
    by_safe = {_safe_code(code): code for code in catalog.load(ontology_id)["byCode"]}
    return {by_safe.get(code, code) for code in codes}


def save(ontology_id: str, code: str, *, script: str, template: str, origin: str, author: str = "",
         note: str = "", sample=None) -> dict:
    if catalog.rule(ontology_id, code) is None:
        raise KeyError(f"本体 {ontology_id} 中没有业务规则 {code}")
    if origin not in ORIGINS or origin == "builtin":
        raise ValueError(f"未知来源：{origin}")
    now = dt.datetime.now().isoformat(timespec="seconds")
    item = dict(script=script or "", template=template or "", origin=origin, updatedAt=now,
                updatedBy=author or "", note=note or "")
    if sample is not None:
        item["sample"] = sample
    with _LOCK:
        path = _saved_path(ontology_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            payload = dict(ontology=ontology_id, rules={})
        previous = (payload.get("rules") or {}).get(code)
        payload.setdefault("rules", {})[code] = item
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        os.replace(tmp, path)
        history = _history_path(ontology_id)
        history.parent.mkdir(parents=True, exist_ok=True)
        with history.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(dict(code=code, at=now, origin=origin, author=author or "", note=note or "",
                                         script=item["script"], template=item["template"],
                                         replaced=bool(previous) or builtin(ontology_id, code) is not None),
                                    ensure_ascii=False) + "\n")
        _CACHE.pop(str(path), None)
    return get(ontology_id, code)


def history(ontology_id: str, code: str, limit: int = 30) -> list[dict]:
    if _DATA_DIR is None:
        return []
    path = _history_path(ontology_id)
    if not path.exists():
        return []
    entries = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue
            if entry.get("code") == code:
                entries.append(entry)
    return list(reversed(entries))[:limit]


def any_sample(ontology_id: str):
    """A built-in sample of another rule of the same ontology (callers pass one ctx shape per card)."""
    folder = BUILTIN / ontology_id
    for path in sorted(folder.glob("*.json")) if folder.exists() else []:
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(meta.get("sample"), dict):
            return path.stem, meta["sample"]
    return "", None


def digest(ontology_id: str) -> str:
    """Hash of every effective script and template; changes when a rule is edited."""
    hasher = hashlib.sha256()
    for code in sorted(configured(ontology_id)):
        item = get(ontology_id, code)
        hasher.update(f"{code}\0{item['script']}\0{item['template']}\0".encode("utf-8"))
    return hasher.hexdigest()


# ---- last real input per rule (to test a script against production-shaped data)

def record_input(ontology_id: str, code: str, ctx: dict) -> None:
    if _DATA_DIR is None:
        return
    try:
        path = data_dir() / "inputs" / ontology_id / f"{_safe_code(code)}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(dict(at=dt.datetime.now().isoformat(timespec="seconds"), ctx=ctx),
                          ensure_ascii=False, default=str)
        if len(text) <= 2_000_000:
            tmp = path.with_suffix(".tmp")
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
    except OSError:
        pass


def last_input(ontology_id: str, code: str) -> dict | None:
    if _DATA_DIR is None:
        return None
    path = data_dir() / "inputs" / ontology_id / f"{_safe_code(code)}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
