from datetime import timedelta

import pytest
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.core.management import call_command
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APIClient

from personnel.models import Consultation, Profil

pytestmark = pytest.mark.django_db
DRH = "DRH-2018-044"
MOT_DE_PASSE = "Sigrh-Dev-2026"


@pytest.fixture
def api():
    call_command("seed_demo")
    return APIClient()


def connecter(api, matricule=DRH, mot_de_passe=MOT_DE_PASSE):
    return api.post("/api/v1/auth/login/", {"matricule": matricule, "password": mot_de_passe}, format="json")


def entete(reponse):
    return {"HTTP_AUTHORIZATION": f"Token {reponse.json()['token']}"}


def test_mot_de_passe_d_origine_a_changer_avant_tout(api):
    profil = Profil.objects.get(user__username="340188P")
    profil.user.set_password("340188P@2026")
    profil.user.save()
    connexion = connecter(api, "340188P", "340188P@2026")
    assert connexion.status_code == 200 and connexion.json()["user"]["mot_de_passe_a_changer"] is True
    auth = entete(connexion)
    refus = api.get("/api/v1/agents/340188P/", **auth)
    assert refus.status_code == 403 and refus.json()["code"] == "mot_de_passe_a_changer"
    assert api.get("/api/v1/me/", **auth).status_code == 200
    faible = {"actuel": "340188P@2026", "nouveau": "motdepasse12", "confirmation": "motdepasse12"}
    assert api.post("/api/v1/me/mot-de-passe/", faible, format="json", **auth).status_code == 400
    fort = {"actuel": "340188P@2026", "nouveau": "Lagune-Bleue-47", "confirmation": "Lagune-Bleue-47"}
    change = api.post("/api/v1/me/mot-de-passe/", fort, format="json", **auth)
    assert change.status_code == 200
    assert api.get("/api/v1/agents/340188P/", **entete(change)).status_code == 200


def test_essais_de_connexion_limites(api):
    for _essai in range(5):
        assert connecter(api, mot_de_passe="faux").status_code == 401
    # Même le bon mot de passe attend : sinon la limite ne protégerait de rien.
    assert connecter(api).status_code == 429
    assert connecter(api, "340188P").status_code == 200


def test_jeton_expire_apres_sa_duree(api, settings):
    auth = entete(connecter(api))
    Token.objects.filter(user__username=DRH).update(created=timezone.now() - timedelta(hours=settings.JETON_HEURES, minutes=1))
    assert api.get("/api/v1/me/", **auth).status_code == 401
    assert api.get("/api/v1/me/", **entete(connecter(api))).status_code == 200


def test_se_souvenir_de_moi_prolonge_la_session_a_trois_jours(api, settings):
    reponse = api.post("/api/v1/auth/login/", {"matricule": DRH, "password": "Sigrh-Dev-2026", "remember": True}, format="json")
    assert reponse.status_code == 200
    auth = entete(reponse)
    # Au-delà de la durée ordinaire, la session tient encore ; après 3 jours, elle expire.
    Token.objects.filter(user__username=DRH).update(created=timezone.now() - timedelta(hours=settings.JETON_HEURES + 1) + timedelta(days=3))
    assert api.get("/api/v1/me/", **auth).status_code == 200
    Token.objects.filter(user__username=DRH).update(created=timezone.now() - timedelta(days=3, minutes=1) + timedelta(hours=settings.JETON_HEURES))
    assert api.get("/api/v1/me/", **auth).status_code == 401


def test_fichier_depose_inaccessible_sans_autorisation(api, settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    nom = default_storage.save("identite/2026/12/piece.pdf", ContentFile(b"piece"))
    adresse = default_storage.url(nom)
    assert api.get(adresse).status_code == 200
    nu = adresse.split("?")[0]
    assert api.get(nu).status_code == 404
    assert api.get(f"{nu}?acces=9999999999.faux").status_code == 404
    # L'autorisation d'un fichier n'ouvre pas son voisin.
    voisin = default_storage.save("identite/2026/12/autre.pdf", ContentFile(b"autre"))
    assert api.get(default_storage.url(voisin).split("?")[0] + "?" + adresse.split("?")[1]).status_code == 404


def test_consultations_journalisees(api):
    auth = entete(connecter(api))
    assert api.get("/api/v1/agents/340188P/", **auth).status_code == 200
    api.get("/api/v1/agents/340188P/", **auth)
    api.get("/api/v1/agents/340188P/", HTTP_X_PRECHARGEMENT="1", **auth)
    assert sorted(Consultation.objects.values_list("matricule", "prechargement")) == [("340188P", False), ("340188P", True)]
    lignes = api.get("/api/v1/parametres/consultations/?matricule=340188P", **auth).json()["lignes"]
    assert len(lignes) == 2 and lignes[0]["lecteur"] == DRH
    agent = entete(connecter(api, "340188P"))
    api.get("/api/v1/agents/340188P/", **agent)
    assert Consultation.objects.count() == 2
    assert api.get("/api/v1/parametres/consultations/", **agent).status_code == 403
