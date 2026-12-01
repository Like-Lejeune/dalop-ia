# SPDX-License-Identifier: AGPL-3.0-or-later
"""Moteur de détection de données sensibles — DaLoP IA, protection souveraine des données envoyées à l'IA (PsikaLab)."""

from .models import Finding, Severity
from .pipeline import Engine, ScanResult
from .redaction import RedactionSession, redact, restore

__version__ = "0.1.0"

__all__ = [
    "Engine", "ScanResult", "Finding", "Severity",
    "RedactionSession", "redact", "restore", "__version__",
]
