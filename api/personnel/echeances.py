"""Surveillance périodique : retours de congé du lendemain et dossiers à relancer."""

import logging
import os
import sys
import threading
import time

from django.core.cache import cache
from django.db import close_old_connections

logger = logging.getLogger(__name__)
_fil = None


def surveiller() -> int:
    """Prévient les retours du lendemain et relance les dossiers. Retourne le nombre de rappels créés."""
    from .dossiers_en_cours import rappeler
    from .retours import surveiller_retours

    return surveiller_retours() + rappeler()


def surveiller_si_besoin() -> int:
    """Au plus un passage par heure, lorsque l'application est consultée."""
    if not cache.add("sigrh-echeances-conges", "1", timeout=3600):
        return 0
    try:
        return surveiller()
    except Exception:
        logger.exception("Surveillance des retours et des relances")
        cache.delete("sigrh-echeances-conges")
        return 0


def demarrer_si_serveur() -> None:
    """Lance la tâche avec le serveur de développement. Les tests ne la démarrent pas."""
    global _fil
    if _fil is not None or "pytest" in sys.modules:
        return
    # Celery beat planifie la surveillance quand un broker est configuré : la boucle interne ferait doublon.
    if os.environ.get("CELERY_BROKER_URL", "").strip():
        return
    if os.environ.get("RUN_MAIN") != "true" and "--noreload" not in sys.argv:
        return
    _fil = threading.Thread(target=_boucle, name="echeances-conges", daemon=True)
    _fil.start()


def _boucle() -> None:
    """Sans Celery : les positions sont relevées toutes les 30 minutes, les retours et relances toutes les six heures."""
    from .discipline import surveiller_reintegrations
    from .positions import synchroniser_tous

    time.sleep(5)
    tour = 0
    while True:
        try:
            close_old_connections()
            synchroniser_tous()
            surveiller_reintegrations()
        except Exception:
            logger.exception("Relevé des positions des agents")
        if tour % 12 == 0:
            try:
                surveiller()
            except Exception:
                logger.exception("Surveillance des retours et des relances")
        tour += 1
        time.sleep(30 * 60)
