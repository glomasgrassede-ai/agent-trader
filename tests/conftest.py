import os
from pathlib import Path


def pytest_configure():
    """Fichiers temporaires en mémoire : SQLite force l'écriture disque à chaque transaction."""
    if Path("/dev/shm").is_dir():
        os.environ.setdefault("PYTEST_DEBUG_TEMPROOT", "/dev/shm")
