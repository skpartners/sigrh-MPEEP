import pytest
from rest_framework.test import APIClient

# Les routes publiques sont sous /sigrh ; les tests continuent d'écrire /api/v1/…
_generique = APIClient.generic


def _avec_racine(self, method, path, *args, **kwargs):
    if isinstance(path, str) and path.startswith("/") and not path.startswith("/sigrh/") and path != "/sigrh":
        path = "/sigrh" + path
    return _generique(self, method, path, *args, **kwargs)


APIClient.generic = _avec_racine


@pytest.fixture(autouse=True)
def hachage_rapide(settings):
    """seed_demo crée neuf comptes à chaque test : un hachage rapide, réservé aux tests, évite une minute d'attente."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    settings.CONNEXION_OUVERTE = True


@pytest.fixture(autouse=True)
def fichiers_jetables(settings, tmp_path_factory):
    """Aucun test n'écrit dans api/media, qui contient les vrais fichiers déposés (dont, sinon, le virus d'essai EICAR)."""
    settings.MEDIA_ROOT = tmp_path_factory.mktemp("media")


@pytest.fixture(autouse=True)
def cache_vide():
    """Les compteurs de limitation de débit (cache partagé) ne passent pas d'un test à l'autre."""
    from django.core.cache import cache

    cache.clear()
    yield
    cache.clear()
