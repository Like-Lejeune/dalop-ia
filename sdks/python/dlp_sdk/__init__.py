# SPDX-License-Identifier: AGPL-3.0-or-later
"""SDK Python de DaLoP IA (PsikaLab)."""

from .client import (
    DLPClient,
    DLPError,
    DLPUnavailable,
    Finding,
    ProtectSession,
    Redacted,
    ScanResult,
    restore,
)

__version__ = "0.1.0"

__all__ = [
    "DLPClient", "DLPError", "DLPUnavailable", "Finding", "ProtectSession",
    "Redacted", "ScanResult", "restore", "__version__",
]
