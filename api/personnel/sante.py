"""État de santé du service : base, cache, antivirus, worker Celery, espace disque, dernière sauvegarde.

`/api/v1/health/` reste un simple « le processus répond » (sonde de vie). `/api/v1/health/detail/` teste chaque dépendance et
répond 503 si une dépendance indispensable (base, cache) est en panne ; une dépendance secondaire en panne (antivirus, worker,
disque, sauvegarde) donne « degrade » avec un code 200, pour qu'une supervision puisse alerter sans couper le service.
Aucun détail technique n'est exposé : seulement « ok » ou « ko » par composant.
"""

from __future__ import annotations

import logging
import shutil
import socket
import time
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db import DatabaseError, connection

journal = logging.getLogger("sigrh.sante")

ESPACE_LIBRE_MIN_MO = 1024
SAUVEGARDE_AGE_MAX_H = 36
INDISPENSABLES = ("base", "cache")


def _base() -> bool:
    try:
        with connection.cursor() as curseur:
            curseur.execute("SELECT 1")
            return curseur.fetchone() == (1,)
    except DatabaseError:
        return False


def _cache() -> bool:
    try:
        cache.set("sigrh:sante", "ok", 10)
        return cache.get("sigrh:sante") == "ok"
    except Exception:  # noqa: BLE001 : Redis peut échouer de bien des façons ; seule l'issue compte ici
        return False


def _antivirus() -> bool | None:
    """None si l'analyse antivirus n'est pas activée (rien à contrôler)."""
    if not getattr(settings, "CLAMAV_ACTIF", False):
        return None
    try:
        with socket.create_connection((settings.CLAMAV_HOTE, settings.CLAMAV_PORT), timeout=2) as lien:
            lien.sendall(b"zPING\0")
            return lien.recv(16).strip(b"\0\n ") == b"PONG"
    except OSError:
        return False


def _worker() -> bool | None:
    """None sans broker (la boucle interne tient lieu de worker). Sinon : un worker répond-il au ping ?"""
    if not getattr(settings, "CELERY_BROKER_URL", None):
        return None
    try:
        from config.celery import app

        return bool(app.control.ping(timeout=1.5))
    except Exception:  # noqa: BLE001
        return False


def _disque() -> bool:
    try:
        racine = Path(settings.MEDIA_ROOT)
        racine = racine if racine.exists() else Path(settings.BASE_DIR)
        return shutil.disk_usage(racine).free >= ESPACE_LIBRE_MIN_MO * 1024 * 1024
    except OSError:
        return False


def _sauvegarde() -> bool | None:
    """None si aucune sauvegarde n'a jamais été faite (poste neuf, développement)."""
    try:
        from personnel import sauvegarde

        dossier = sauvegarde.dossier()
        archives = sorted(dossier.glob(f"sigrh-*{sauvegarde.SUFFIXE}"), key=lambda f: f.stat().st_mtime) if dossier.exists() else []
    except Exception:  # noqa: BLE001
        return False
    if not archives:
        return None
    return (time.time() - archives[-1].stat().st_mtime) / 3600 <= SAUVEGARDE_AGE_MAX_H


def etat() -> tuple[str, dict[str, str]]:
    """(« ok » | « degrade » | « ko », composant → « ok » | « ko »). Les composants sans objet sont omis."""
    mesures = {
        "base": _base(),
        "cache": _cache(),
        "antivirus": _antivirus(),
        "worker": _worker(),
        "disque": _disque(),
        "sauvegarde": _sauvegarde(),
    }
    composants = {nom: ("ok" if bon else "ko") for nom, bon in mesures.items() if bon is not None}
    if any(composants[nom] == "ko" for nom in INDISPENSABLES):
        global_ = "ko"
    elif "ko" in composants.values():
        global_ = "degrade"
    else:
        global_ = "ok"
    if global_ != "ok":
        journal.error("Santé %s : %s", global_, ", ".join(f"{n}={v}" for n, v in composants.items() if v == "ko"))
    return global_, composants
