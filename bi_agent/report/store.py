"""
Report storage with a legacy on-disk reader and optional durable backend.

Layout under <cwd>/dataset/uploaded_reports/:
    <id>.pdf | <id>.docx        original uploaded file
    <id>.json                   metadata + parsed text

Each <id>.json:
    {
        "id":           "ab12cd34",
        "filename":     "2024-Q3-financials.pdf",
        "ext":          ".pdf",
        "size_bytes":   182431,
        "uploaded_at":  "2026-04-22T14:12:03+08:00",
        "page_count":   24,
        "text_length":  48210,
        "tables_count": 6,
        "preview":      "first ~180 chars of text, for the history list",
        "text":         "<full parsed text, possibly long>",
        "tables_markdown": ["### Page 1 · Table 1 ...", ...],
        "warnings":     ["..."]
    }
"""

from __future__ import annotations

import json
import os
import re
import secrets
import tempfile
from dataclasses import dataclass, asdict
from datetime import datetime
from pathlib import Path
from typing import Any, Optional, Protocol
from zoneinfo import ZoneInfo

from ..paths import UPLOADED_REPORTS_DIR, project_path
from .parser import ParseResult, parse_report


ALLOWED_EXT = {".pdf", ".docx", ".md", ".markdown"}
# Hard cap to keep accidental 500MB uploads from taking the server down.
MAX_UPLOAD_BYTES = 50 * 1024 * 1024   # 50 MB
REPORT_ID_RE = re.compile(r"^[0-9a-f]{8,64}$", re.IGNORECASE)


@dataclass
class ReportRecord:
    """Public shape of a stored report."""
    id: str
    filename: str
    ext: str
    size_bytes: int
    uploaded_at: str
    page_count: int
    text_length: int
    tables_count: int
    preview: str
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class ReportStorageUnavailable(RuntimeError):
    """The configured durable attachment store could not be reached."""


class DurableReports(Protocol):
    def save(self, summary: dict, parsed: dict, data: bytes) -> bool: ...
    def get(self, rid: str) -> tuple[dict, bool] | None: ...
    def list(self) -> list[tuple[dict, bool]]: ...
    def archive(self, rid: str) -> bool: ...


class ReportStore:
    """Store new reports durably when configured and retain old file IDs."""

    def __init__(self, cwd: str, *, durable: DurableReports | None = None) -> None:
        self.root = project_path(cwd, UPLOADED_REPORTS_DIR)
        self.root.mkdir(parents=True, exist_ok=True)
        self.durable = durable

    # ------------------------------------------------------------------
    # Write path
    # ------------------------------------------------------------------

    def save(self, *, filename: str, data: bytes) -> ReportRecord:
        """Persist an uploaded file, parse it, return the public record."""
        if len(data) > MAX_UPLOAD_BYTES:
            raise ValueError(
                f"文件过大 ({len(data) / 1024 / 1024:.1f} MB),"
                f"上限 {MAX_UPLOAD_BYTES // 1024 // 1024} MB"
            )
        ext = os.path.splitext(filename)[1].lower()
        if ext not in ALLOWED_EXT:
            raise ValueError(f"不支持的文件类型: {ext}  (仅支持 .pdf / .docx / .md / .markdown)")

        rid = self._new_id()
        with tempfile.TemporaryDirectory(dir=self.root, prefix=".parse-") as directory:
            upload = Path(directory) / f"{rid}{ext}"
            upload.write_bytes(data)
            parsed = parse_report(str(upload))
            report_text = parsed.text.replace("\x00", "")
            meta = {
                "id": rid,
                "filename": filename,
                "ext": ext,
                "size_bytes": len(data),
                "uploaded_at": datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds"),
                "page_count": parsed.page_count,
                "text_length": len(report_text),
                "tables_count": parsed.tables_count,
                "preview": _preview(report_text),
                "text": report_text,
                "tables_markdown": [table.replace("\x00", "") for table in parsed.tables_markdown],
                "warnings": parsed.warnings,
            }
            record = self._public_record(meta)
            if self.durable is not None:
                if not self.durable.save(record.to_dict(), meta, data):
                    raise ReportStorageUnavailable("附件标识冲突，请重新上传")
                return record

            # Publish the metadata last so list/get never see a half-written upload.
            staged_meta = Path(directory) / f"{rid}.json"
            with staged_meta.open("w", encoding="utf-8") as stream:
                json.dump(meta, stream, ensure_ascii=False, indent=2)
                stream.flush()
                os.fsync(stream.fileno())
            file_path = self.root / upload.name
            os.link(upload, file_path)
            try:
                os.replace(staged_meta, self.root / staged_meta.name)
            except OSError:
                file_path.unlink(missing_ok=True)
                raise
            return record

    # ------------------------------------------------------------------
    # Read path
    # ------------------------------------------------------------------

    def list(self) -> list[ReportRecord]:
        """Return all stored reports, newest first."""
        records: dict[str, ReportRecord] = {}
        for p in self.root.glob("*.json"):
            meta = self._load_meta(p)
            if meta is None:
                continue
            try:
                record = self._public_record(meta)
                records[record.id] = record
            except (KeyError, TypeError, ValueError):
                continue
        if self.durable is not None:
            for summary, archived in self.durable.list():
                record = self._public_record(summary)
                if archived:
                    records.pop(record.id, None)
                else:
                    records[record.id] = record
        return sorted(records.values(), key=lambda record: record.uploaded_at, reverse=True)

    def get(self, rid: str) -> Optional[dict[str, Any]]:
        """Return the full meta dict (including text + tables) or None."""
        return self._get(rid, copy_legacy=False)

    def get_for_activation(self, rid: str) -> Optional[dict[str, Any]]:
        """Copy an accessible legacy upload under its original ID when used."""
        return self._get(rid, copy_legacy=True)

    def _get(self, rid: str, *, copy_legacy: bool) -> Optional[dict[str, Any]]:
        path = self._meta_path(rid)
        if path is None:
            return None
        try:
            stored = self.durable.get(rid) if self.durable is not None else None
        except ReportStorageUnavailable:
            local = self._load_meta(path)
            if local is None:
                raise
            stored = (local, False)
        if stored is not None:
            meta, archived = stored
            if archived:
                return None
        else:
            meta = self._load_meta(path)
        if meta is None:
            return None
        try:
            record = self._public_record(meta)
            if record.id != rid:
                return None
        except (KeyError, TypeError, ValueError):
            return None
        if copy_legacy and self.durable is not None and stored is None:
            try:
                with (self.root / f"{rid}{record.ext}").open("rb") as file:
                    data = file.read(MAX_UPLOAD_BYTES + 1)
            except OSError:
                return meta  # Parsed-only legacy backups still support analysis.
            if len(data) == record.size_bytes and len(data) <= MAX_UPLOAD_BYTES:
                try:
                    if not self.durable.save(record.to_dict(), meta, data):
                        return self.get(rid)
                except ReportStorageUnavailable:
                    return meta  # The local pair is still usable during a PG outage.
        return meta

    def get_prompt_block(self, rid: str, max_chars: int = 60_000) -> Optional[str]:
        """Convenience: assembled content ready to inject into a system prompt."""
        meta = self.get(rid)
        if not meta:
            return None
        return report_prompt_block(meta, max_chars)

    def delete(self, rid: str) -> bool:
        """Remove both the original file and the metadata. Idempotent."""
        meta_path = self._meta_path(rid)
        if meta_path is None:
            return False
        archived = self.durable.archive(rid) if self.durable is not None else False
        meta = self._load_meta(meta_path)
        if meta is None:
            return archived
        ext = meta.get("ext", "")
        file_path = self.root / f"{rid}{ext}" if ext in ALLOWED_EXT else None
        try:
            if file_path is not None:
                file_path.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            meta_path.unlink(missing_ok=True)
        except Exception:
            pass
        return True

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    def _meta_path(self, rid: str) -> Optional[Path]:
        safe = str(rid or "").strip()
        if not REPORT_ID_RE.fullmatch(safe):
            return None
        return self.root / f"{safe}.json"

    def _new_id(self) -> str:
        """Return an id with no existing metadata or source file."""
        for _ in range(16):
            rid = secrets.token_hex(16 if self.durable is not None else 4)
            if (
                self._meta_path(rid) is not None
                and not (self.root / f"{rid}.json").exists()
                and not any(
                    (self.root / f"{rid}{candidate_ext}").exists()
                    for candidate_ext in ALLOWED_EXT
                )
            ):
                return rid
        raise RuntimeError("无法生成唯一报表 ID")

    def _load_meta(self, path: Path) -> Optional[dict[str, Any]]:
        if not path.is_file():
            return None
        try:
            meta = json.loads(path.read_text(encoding="utf-8"))
            return meta if isinstance(meta, dict) else None
        except Exception:
            return None

    @staticmethod
    def _public_record(meta: dict[str, Any]) -> ReportRecord:
        rid = str(meta.get("id") or "")
        if not REPORT_ID_RE.fullmatch(rid):
            raise ValueError("invalid report metadata id")
        ext = str(meta.get("ext") or "").lower()
        if ext not in ALLOWED_EXT:
            raise ValueError("invalid report metadata extension")
        return ReportRecord(
            id=rid,
            filename=meta.get("filename", ""),
            ext=ext,
            size_bytes=int(meta.get("size_bytes", 0)),
            uploaded_at=meta.get("uploaded_at", ""),
            page_count=int(meta.get("page_count", 0)),
            text_length=int(meta.get("text_length", 0)),
            tables_count=int(meta.get("tables_count", 0)),
            preview=meta.get("preview", "") or "",
            warnings=list(meta.get("warnings", []) or []),
        )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def report_prompt_block(meta: dict[str, Any], max_chars: int) -> str:
    return ParseResult(
        ext=meta.get("ext", ""),
        page_count=int(meta.get("page_count", 0)),
        text=meta.get("text", "") or "",
        tables_markdown=list(meta.get("tables_markdown", []) or []),
        warnings=list(meta.get("warnings", []) or []),
    ).to_prompt_block(max_chars=max_chars)


def _preview(text: str, limit: int = 180) -> str:
    flat = " ".join((text or "").split())
    if len(flat) <= limit:
        return flat
    return flat[:limit].rstrip() + "…"
