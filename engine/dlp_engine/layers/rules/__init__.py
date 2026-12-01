# SPDX-License-Identifier: AGPL-3.0-or-later
from .detector import RulesDetector
from .packs import BUILTIN_DIR, Pack, PackError, load_pack, load_packs, recognizers_of
from .recognizers import Recognizer

# Reconnaisseurs des packs intégrés (sans les packs propres à une organisation).
BUILTIN_PACKS = load_packs()
RECOGNIZERS = recognizers_of(BUILTIN_PACKS)

__all__ = [
    "RulesDetector", "Recognizer", "RECOGNIZERS", "BUILTIN_PACKS", "BUILTIN_DIR",
    "Pack", "PackError", "load_pack", "load_packs", "recognizers_of",
]
