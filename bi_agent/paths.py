"""Canonical project paths for datasets and generated runtime data."""

from __future__ import annotations

import os
from pathlib import Path


DATASET_DIR = Path("dataset")
HTML_DIR = Path("html")
DATABASES_DIR = DATASET_DIR / "databases"
SPREADSHEETS_DIR = DATASET_DIR / "spreadsheets"
WORKBENCH_LOCAL_DIR = Path("dataset-local")
GRAPHS_DIR = DATASET_DIR / "graphs"
CHARTS_DIR = DATASET_DIR / "charts"
CONVERSATIONS_DIR = DATASET_DIR / "conversations"
UPLOADED_REPORTS_DIR = DATASET_DIR / "uploaded_reports"


def project_path(cwd: str | Path, relative_path: Path) -> Path:
    """Return an absolute project path rooted at *cwd*."""
    return Path(cwd).resolve() / relative_path


def project_source_file(cwd: str | Path, name: str | Path, *, shared_directories: tuple[Path, ...] = ()) -> Path:
    """Resolve a source name while retaining its path relative to this release."""
    root = Path(cwd).resolve()
    candidate = Path(os.path.abspath(root / name))
    resolved = candidate.resolve()
    if resolved != root and resolved.is_relative_to(root):
        return candidate if candidate.is_relative_to(root) else resolved
    # Releases may share a whole dataset directory. Individual files cannot
    # use their own symlinks to escape the configured source directory.
    for directory in shared_directories:
        parent = root / directory
        if candidate.parent == parent and resolved.parent == parent.resolve():
            return candidate
    raise ValueError("source path leaves the project")
