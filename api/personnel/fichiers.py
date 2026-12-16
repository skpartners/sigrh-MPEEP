"""Fichiers déposés : leur adresse porte une autorisation signée, limitée dans le temps.

Un lien ou une image ne peut pas présenter le jeton de connexion. L'autorisation est donc dans l'adresse, que seul
l'API distribue, à un compte qui a le droit de lire la fiche. Sans elle, le serveur répond « introuvable ».
"""

import time

from django.core.files.storage import FileSystemStorage
from django.utils.crypto import constant_time_compare, salted_hmac

PARAMETRE = "acces"
# Habillage de l'application, visible avant la connexion.
PUBLICS = ("ministere/",)
HEURES = 12


def _signature(nom: str, fin: int) -> str:
    return salted_hmac("sigrh.fichiers", f"{fin}:{nom}", algorithm="sha256").hexdigest()[:40]


def autorisation(nom: str) -> str:
    # Arrondie à l'heure : l'adresse reste la même d'une page à l'autre, le navigateur ne retélécharge pas.
    fin = (int(time.time()) // 3600 + HEURES + 1) * 3600
    return f"{fin}.{_signature(nom, fin)}"


def autorise(nom: str, valeur: str) -> bool:
    if nom.startswith(PUBLICS):
        return True
    fin, _point, signature = (valeur or "").partition(".")
    if not fin.isdigit() or int(fin) < time.time():
        return False
    return constant_time_compare(signature, _signature(nom, int(fin)))


class StockageSigne(FileSystemStorage):
    def url(self, name):
        adresse = super().url(name)
        nom = str(name).replace("\\", "/").lstrip("/")
        return adresse if nom.startswith(PUBLICS) else f"{adresse}?{PARAMETRE}={autorisation(nom)}"
