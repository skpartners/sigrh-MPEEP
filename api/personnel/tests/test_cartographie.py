import pytest

from personnel.models import Agent, EmploiReferentiel, PosteTravail

from .test_besoins import _fichier, monde  # noqa: F401 - le même monde de structures et de comptes

pytestmark = pytest.mark.django_db


def _classeur(*lignes):
    from personnel.cartographie import COLONNES
    from personnel.classeur import habiller

    return habiller([{"nom": "Postes", "titre": "Postes", "sous_titre": "Test", "notice": "Test", "lignes": [list(COLONNES), *lignes]}])


def test_seuls_la_drh_et_les_gestionnaires_tiennent_la_cartographie(monde):  # noqa: F811
    assert monde["simple"].get("/api/v1/cartographie/").status_code == 403
    assert monde["chef_service"].get("/api/v1/cartographie/").status_code == 403
    assert monde["service"].get("/api/v1/cartographie/").status_code == 200
    assert monde["drh"].get("/api/v1/cartographie/").status_code == 200
    assert monde["simple"].get("/api/v1/cartographie/modele/").status_code == 403
    assert monde["service"].get("/api/v1/cartographie/modele/").content.startswith(b"PK")


def test_saisie_a_l_ecran_limitee_a_sa_structure(monde):  # noqa: F811
    service = monde["structures"]["service"]
    emploi = EmploiReferentiel.objects.order_by("ordre", "id").first()
    agent = Agent.objects.first()
    cree = monde["service"].post("/api/v1/cartographie/postes/", {"intitule": "  Chargé   d'études ", "emploi": emploi.id, "matricule": agent.matricule}, format="json")
    assert cree.status_code == 201
    corps = cree.json()
    assert corps["intitule"] == "Chargé d'études" and corps["titulaire"]["matricule"] == agent.matricule
    # Une autre structure est refusée.
    autre = monde["service"].post("/api/v1/cartographie/postes/", {"structure": monde["structures"]["sous"].id, "intitule": "Poste"}, format="json")
    assert autre.status_code == 400
    # Matricule inconnu.
    assert monde["service"].patch(f"/api/v1/cartographie/postes/{corps['id']}/", {"matricule": "INCONNU-1"}, format="json").status_code == 400
    # Poste vacant, puis suppression.
    vacant = monde["service"].patch(f"/api/v1/cartographie/postes/{corps['id']}/", {"matricule": ""}, format="json")
    assert vacant.json()["titulaire"] is None
    # Un gestionnaire d'une autre structure ne voit pas ce poste.
    assert monde["sous"].delete(f"/api/v1/cartographie/postes/{corps['id']}/").status_code == 404
    assert monde["service"].delete(f"/api/v1/cartographie/postes/{corps['id']}/").status_code == 204
    assert not PosteTravail.objects.filter(structure=service).exists()


def test_versement_excel_tout_ou_rien_sans_doublon(monde):  # noqa: F811
    emploi = EmploiReferentiel.objects.order_by("ordre", "id").first()
    agent = Agent.objects.first()
    url = "/api/v1/cartographie/fichier/"
    faux = monde["service"].post(url, {"fichier": _fichier(_classeur(["", "Poste A", emploi.libelle, ""], ["", "Poste B", "Emploi inconnu", ""]))}, format="multipart")
    assert faux.status_code == 400 and PosteTravail.objects.count() == 0
    autre = monde["service"].post(url, {"fichier": _fichier(_classeur(["Sous-direction Test", "Poste A", "", ""]))}, format="multipart")
    assert autre.status_code == 400
    lignes = (["", "Poste A", emploi.libelle, agent.matricule], ["", "Poste B", "", ""], ["", "Poste B", "", ""])
    premier = monde["service"].post(url, {"fichier": _fichier(_classeur(*lignes))}, format="multipart")
    assert premier.status_code == 201 and premier.json() == {"creees": 3, "corrigees": 0}
    # Versé de nouveau, le même fichier met à jour sans dupliquer.
    second = monde["service"].post(url, {"fichier": _fichier(_classeur(*lignes))}, format="multipart")
    assert second.json() == {"creees": 0, "corrigees": 3} and PosteTravail.objects.count() == 3
    vue = monde["drh"].get("/api/v1/cartographie/").json()
    service = next(s for s in vue["structures"] if s["nom"] == "Service Test")
    assert len(service["postes"]) == 3 and sum(1 for p in service["postes"] if p["titulaire"]) == 1
