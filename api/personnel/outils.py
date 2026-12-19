"""Outils communs aux modules de l'application.

`prochaine_reference` donne le numéro suivant d'une série (`TKT-2026-0012`, `DISC-2026-004`…). Elle remplace une quinzaine
de variantes écrites à la main qui comptaient les lignes puis ajoutaient 1 : un compte se trompe dès qu'une ligne est
supprimée, et deux requêtes simultanées obtenaient le même numéro (la contrainte d'unicité faisait alors échouer la seconde).

Ici le numéro est le plus grand déjà attribué plus 1, et, sur PostgreSQL, un verrou de conseil tenu jusqu'à la fin de la
transaction fait attendre la requête concurrente. **À appeler dans `transaction.atomic()`, juste avant la création** : hors
transaction le verrou est relâché aussitôt.
"""

import re
import zlib

from django.db import connection


def prochaine_reference(modele, champ: str, racine: str, largeur: int = 3) -> str:
    """Numéro suivant de la série `racine` (préfixe complet, tiret compris) dans `modele.champ`, complété à `largeur` chiffres."""
    if connection.vendor == "postgresql":
        with connection.cursor() as curseur:
            curseur.execute("SELECT pg_advisory_xact_lock(%s)", [zlib.crc32(f"{modele._meta.label}:{racine}".encode())])
    motif = re.compile(re.escape(racine) + r"(\d+)")
    dernier = 0
    for valeur in modele.objects.filter(**{f"{champ}__startswith": racine}).values_list(champ, flat=True):
        trouve = motif.fullmatch(valeur)
        if trouve:
            dernier = max(dernier, int(trouve.group(1)))
    return f"{racine}{dernier + 1:0{largeur}d}"
