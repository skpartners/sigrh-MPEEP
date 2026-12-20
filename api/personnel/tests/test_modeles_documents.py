"""Modèles de documents des actes : rédaction en texte riche, brouillon, publication."""

import pytest
from django.core.management import call_command
from django.utils import timezone
from rest_framework.test import APIClient

from personnel.modeles_documents import assainir_corps, normaliser


def test_le_corps_est_assaini():
    sale = '<p style="text-align:center;color:red" onclick="x()">Je <b>soussigné</b> <script>alert(1)</script>{{nom}}<img src=x></p><div>Suite</div>'
    propre = assainir_corps(sale)
    assert propre == '<p style="text-align:center">Je <strong>soussigné</strong> {{nom}}</p><p>Suite</p>'


def test_un_champ_inconnu_est_refuse():
    contenu, erreur = normaliser({"titre": "ATTESTATION", "corps": "<p>{{salaire}}</p>"})
    assert contenu is None and "salaire" in erreur
    contenu, erreur = normaliser({"titre": "ATTESTATION", "corps": "<p>Bonjour {{nom}}</p>", "ampliations": ["CHRONO", ""]})
    assert erreur is None and contenu["ampliations"] == ["CHRONO"]


@pytest.mark.django_db
def test_brouillon_puis_publication_puis_retour():
    call_command("seed_demo")
    api = APIClient()
    token = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    url = "/api/v1/circuits/modeles/attestation-travail/"
    assert api.get(url, **auth).json()["publie"] is None
    assert api.get("/api/v1/circuits/modeles/acte-qui-n-existe-pas/", **auth).status_code == 404

    corps = {"titre": "ATTESTATION DE TRAVAIL", "taille_titre": 1.667, "avec_numero": True, "corps": "<p>{{civilite}} {{nom}} est en service.</p>"}
    assert api.put(url, {**corps, "corps": "<p>{{inconnu}}</p>"}, format="json", **auth).status_code == 400
    enregistre = api.put(url, corps, format="json", **auth).json()
    assert enregistre["brouillon_non_publie"] is True and enregistre["publie"] is None
    # Tant que rien n'est publié, aucun modèle n'est servi aux demandes.
    assert api.get("/api/v1/modeles-documents/publies/", **auth).json() == {}

    publie = api.post(f"{url}publier/", {}, format="json", **auth).json()
    assert publie["version"] == 1 and publie["publie"]["titre"] == "ATTESTATION DE TRAVAIL" and publie["brouillon_non_publie"] is False
    assert api.get("/api/v1/modeles-documents/publies/", **auth).json()["attestation-travail"]["version"] == 1

    # Un nouveau brouillon ne change rien à ce qui est en vigueur, jusqu'à sa publication.
    api.put(url, {**corps, "titre": "ATTESTATION"}, format="json", **auth)
    assert api.get("/api/v1/modeles-documents/publies/", **auth).json()["attestation-travail"]["titre"] == "ATTESTATION DE TRAVAIL"
    retour = api.post(f"{url}revenir/", {}, format="json", **auth).json()
    assert retour["brouillon"]["titre"] == "ATTESTATION DE TRAVAIL" and retour["brouillon_non_publie"] is False


@pytest.mark.django_db
def test_chaque_variante_du_certificat_de_cessation_a_son_modele():
    call_command("seed_demo")
    api = APIClient()
    token = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    url = "/api/v1/circuits/modeles/certificat-cessation-maternite/"
    etat = api.get(url, **auth)
    assert etat.status_code == 200 and "reprise" in {champ["code"] for champ in etat.json()["champs"]}
    corps = {"titre": "CERTIFICAT DE CESSATION DE SERVICE", "taille_titre": 1.333, "avec_numero": True, "corps": "<p>{{civilite}} {{nom}} {{a_cesse}} le service le {{cessation}} ; reprise le {{reprise}}.</p>"}
    assert api.put(url, corps, format="json", **auth).status_code == 200
    assert api.post(f"{url}publier/", {}, format="json", **auth).json()["version"] == 1
    assert "certificat-cessation-maternite" in api.get("/api/v1/modeles-documents/publies/", **auth).json()
    assert api.get("/api/v1/circuits/modeles/certificat-cessation-inconnu/", **auth).status_code == 404


@pytest.mark.django_db
def test_un_acte_qui_a_un_modele_se_desactive_au_lieu_d_etre_retire():
    call_command("seed_demo")
    api = APIClient()
    token = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    actes = {acte["code"]: acte for acte in api.get("/api/v1/circuits/configuration/", **auth).json()["elements"]["actes"]}
    travail = actes["attestation-travail"]
    assert travail["a_modele"] is True and travail["actif"] is True
    assert api.delete(f"/api/v1/circuits/actes/{travail['id']}/", **auth).status_code == 409

    assert api.patch(f"/api/v1/circuits/actes/{travail['id']}/", {"actif": False}, format="json", **auth).status_code == 200
    proposes = {acte["code"] for acte in api.get("/api/v1/demandes-actes/", **auth).json().get("types", [])}
    assert "attestation-travail" not in proposes
    relu = {acte["code"]: acte for acte in api.get("/api/v1/circuits/configuration/", **auth).json()["elements"]["actes"]}
    assert relu["attestation-travail"]["actif"] is False

    assert api.patch(f"/api/v1/circuits/actes/{travail['id']}/", {"actif": True}, format="json", **auth).status_code == 200


@pytest.mark.django_db
def test_modifier_les_circuits_exige_le_niveau_validation(monkeypatch):
    from personnel import garde_habilitations as garde

    class Compte:
        profil = object()

    def acces(niveau):
        return lambda _profil: {"modules": {"Statistiques & RBAC": niveau}, "fonctions": {"Statistiques & RBAC|Circuits et habilitations": niveau}}

    monkeypatch.setattr(garde, "acces_menu", acces("lecture"))
    assert garde.autorise(Compte(), "Statistiques & RBAC", "Circuits et habilitations") is True
    assert garde.autorise(Compte(), "Statistiques & RBAC", "Circuits et habilitations", "validation") is False
    monkeypatch.setattr(garde, "acces_menu", acces("saisie"))
    assert garde.autorise(Compte(), "Statistiques & RBAC", "Circuits et habilitations", "validation") is False
    monkeypatch.setattr(garde, "acces_menu", acces("validation"))
    assert garde.autorise(Compte(), "Statistiques & RBAC", "Circuits et habilitations", "validation") is True
    monkeypatch.setattr(garde, "acces_menu", acces("refus"))
    assert garde.autorise(Compte(), "Statistiques & RBAC", "Circuits et habilitations") is False
    # Les routes des circuits, des actes et des modèles de documents sont bien dans la rubrique qui exige la validation pour écrire.
    for route in ("circuits/configuration/", "circuits/elements/", "circuits/actes/", "circuits/modeles/"):
        assert garde._regle(route + "x/") == ("Statistiques & RBAC", "Circuits et habilitations")


@pytest.mark.django_db
def test_un_circuit_ne_se_supprime_qu_une_fois_desactive():
    from personnel.models import CircuitValidation

    call_command("seed_demo")
    api = APIClient()
    token = api.post("/api/v1/auth/login/", {"matricule": "DRH-2018-044", "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
    auth = {"HTTP_AUTHORIZATION": f"Token {token}"}
    circuit = CircuitValidation.objects.create(nom="À retirer")
    url = f"/api/v1/circuits/configuration/{circuit.pk}/"
    assert api.delete(url, **auth).status_code == 409
    assert api.patch(url, {"actif": False}, format="json", **auth).status_code == 200
    assert api.delete(url, **auth).status_code == 204
    assert not CircuitValidation.objects.filter(pk=circuit.pk).exists()


@pytest.mark.django_db
def test_le_circuit_par_defaut_se_choisit_par_element():
    from datetime import timedelta

    from personnel.models import Demande, Profil, TypeAbsence

    call_command("seed_demo")
    api = APIClient()

    def jeton(matricule):
        token = api.post("/api/v1/auth/login/", {"matricule": matricule, "password": "Sigrh-Dev-2026"}, format="json").json()["token"]
        return {"HTTP_AUTHORIZATION": f"Token {token}"}

    drh, agent = jeton("DRH-2018-044"), jeton("394812H")
    config = api.get("/api/v1/circuits/configuration/", **drh).json()
    permission = next(item for item in config["elements"]["actes"] if item["code"] == "permission")
    attestation = next(item for item in config["elements"]["actes"] if item["code"] == "attestation-travail")
    assert permission["sans_n1"] is False and attestation["sans_n1"] is True

    # Choix explicite : une permission sans N+1, une attestation avec N+1.
    assert api.patch(f"/api/v1/circuits/actes/{permission['id']}/", {"defaut": "sans"}, format="json", **drh).status_code == 200
    assert api.patch(f"/api/v1/circuits/actes/{attestation['id']}/", {"defaut": "avec"}, format="json", **drh).status_code == 200
    assert api.patch(f"/api/v1/circuits/actes/{attestation['id']}/", {"defaut": "autre"}, format="json", **drh).status_code == 400
    Profil.objects.filter(user__username="394812H").update(superieur=None)
    demain = (timezone.localdate() + timedelta(days=1)).isoformat()
    depot = "/api/v1/agents/394812H/actes-demandes/"
    assert api.post(depot, {"type": "attestation-travail", "motif": "x"}, format="json", **agent).status_code == 400  # avec N+1 : un supérieur est requis
    assert api.post(depot, {"type": "permission", "motif": "x", "debut": demain, "fin": demain}, format="json", **agent).status_code == 201
    visas = list(Demande.objects.get(type_acte="permission").visas.order_by("ordre").values_list("instance", flat=True))
    assert visas[:2] == ["Requête déposée", "Visa RH ou sous-direction du personnel"]

    # Une absence peut elle aussi se passer du N+1.
    absence = TypeAbsence.objects.first()
    elements = api.get("/api/v1/circuits/configuration/", **drh).json()["elements"]["absences"]
    cible = next(item for item in elements if item["code"] == absence.code)
    assert api.patch(f"/api/v1/circuits/elements/absence/{cible['id']}/", {"defaut": "sans"}, format="json", **drh).status_code == 200
    # La reprise (`fin`) n'est pas comptée : on part d'un lundi pour que la période compte des jours ouvrables quel que soit le jour du test.
    lundi = timezone.localdate() + timedelta(days=20)
    lundi += timedelta(days=(7 - lundi.weekday()) % 7)
    reponse = api.post(
        "/api/v1/agents/394812H/conges/demande/", {"type": absence.code, "debut": lundi.isoformat(), "fin": (lundi + timedelta(days=2)).isoformat()},
        format="json", **agent,
    )
    assert reponse.status_code == 201
    demande = next(item for item in reponse.json()["demandes"] if item["categorie"] == "conge")
    assert [visa["instance"] for visa in demande["visas"]][:2] == ["Requête déposée", "Visa RH ou sous-direction du personnel"]
