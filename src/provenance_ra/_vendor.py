"""Helpers for loading vendored third-party packages."""

from __future__ import annotations

import sys
from pathlib import Path


def ensure_vendor_path() -> None:
    """Prepend the local `.vendor` directory to `sys.path` when it exists."""

    vendor_dir = Path(__file__).resolve().parents[2] / ".vendor"
    if vendor_dir.exists() and str(vendor_dir) not in sys.path:
        sys.path.insert(0, str(vendor_dir))
