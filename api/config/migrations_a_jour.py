"""Refuse de servir l'API tant qu'une migration de base de données est en attente.

Un code déployé avant sa migration interroge des colonnes qui n'existent pas encore : chaque page échoue en erreur 500, sans
explication (la page Paramètres vide, par exemple). Ici l'API répond 503 avec la liste des migrations à appliquer, et reprend
d'elle-même (sans redémarrage) dès que `manage.py migrate` est passé. Le front et les fichiers restent servis.
"""

import logging
import time

from django.db import DatabaseError, connection
from django.db.migrations.executor import MigrationExecutor
from django.http import JsonResponse

journal = logging.getLogger("sigrh.migrations")
PREFIXE_API = "/sigrh/api/"
VALIDITE_S = 20
_etat = {"quand": 0.0, "noms": []}


def migrations_en_attente() -> list[str]:
    """Noms « application.migration » non appliqués ; le résultat est gardé quelques secondes."""
    maintenant = time.monotonic()
    if maintenant - _etat["quand"] < VALIDITE_S:
        return _etat["noms"]
    try:
        executeur = MigrationExecutor(connection)
        plan = executeur.migration_plan(executeur.loader.graph.leaf_nodes())
        noms = [f"{migration.app_label}.{migration.name}" for migration, _arriere in plan]
    except DatabaseError:
        # Base injoignable : ce n'est pas l'objet de cette garde, les vues répondront elles-mêmes.
        noms = []
    if noms and noms != _etat["noms"]:
        journal.critical("Migrations en attente : %s. L'API répond 503 jusqu'à « manage.py migrate ».", ", ".join(noms))
    _etat.update(quand=maintenant, noms=noms)
    return noms


class MigrationsAJour:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(PREFIXE_API):
            en_attente = migrations_en_attente()
            if en_attente:
                reponse = JsonResponse(
                    {
                        "detail": "Le serveur attend une mise à jour de sa base de données. Réessayez dans quelques minutes.",
                        "migrations": en_attente[:20],
                    },
                    status=503,
                )
                reponse["Retry-After"] = str(VALIDITE_S)
                return reponse
        return self.get_response(request)
