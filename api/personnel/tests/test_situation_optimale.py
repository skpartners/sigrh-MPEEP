import pytest

from personnel.models import Agent, EmploiReferentiel, PosteTravail

from .test_besoins import monde  # noqa: F401 - le même monde de structures et de comptes

pytestmark = pytest.mark.django_db


def test_la_situation_optimale_rapproche_postes_et_agents_en_place(monde):  # noqa: F811
    assert monde["simple"].get("/api/v1/gpeec/situation-optimale/").status_code == 403
    service = monde["structures"]["service"]
    emploi = EmploiReferentiel.objects.order_by("ordre", "id").first()
    un, deux = list(Agent.objects.order_by("id")[:2])
    for agent in (un, deux):
        Agent.objects.filter(pk=agent.pk).update(service=service.nom, sous_direction="", direction="", structure=service.nom, emploi=emploi.libelle, situation="En activité")
    # Trois postes prévus pour l'emploi, deux agents en place, dont un seul titulaire.
    PosteTravail.objects.create(structure=service, intitule="Poste 1", emploi=emploi, titulaire=un)
    PosteTravail.objects.create(structure=service, intitule="Poste 2", emploi=emploi)
    PosteTravail.objects.create(structure=service, intitule="Poste 3", emploi=emploi)

    corps = monde["service"].get("/api/v1/gpeec/situation-optimale/").json()
    assert len(corps["structures"]) == 1
    cible = corps["structures"][0]
    assert (cible["postes"], cible["occupes"], cible["en_place"], cible["ecart"], cible["statut"]) == (3, 1, 2, -1, "deficit")
    ligne = next(item for item in cible["lignes"] if item["emploi"] == emploi.libelle)
    assert (ligne["prevus"], ligne["en_place"], ligne["ecart"], ligne["statut"]) == (3, 2, -1, "deficit")
    assert len(cible["postes_vacants"]) == 2
    assert [item["matricule"] for item in cible["agents_sans_poste"]] == [deux.matricule]
    assert corps["totaux"]["deficit"] == 1 and corps["totaux"]["cartographiees"] == 1

    # Un poste de plus pourvu par le second agent : plus d'agent sans poste, l'écart reste celui du nombre de postes.
    PosteTravail.objects.filter(intitule="Poste 2").update(titulaire=deux)
    apres = monde["service"].get("/api/v1/gpeec/situation-optimale/").json()["structures"][0]
    assert apres["agents_sans_poste"] == [] and apres["occupes"] == 2
    # Structure sans cartographie : signalée comme telle, pas comme un écart.
    ensemble = monde["drh"].get("/api/v1/gpeec/situation-optimale/").json()["structures"]
    sans = next(item for item in ensemble if item["id"] == monde["structures"]["sous"].id)
    assert sans["statut"] == "non_cartographiee"
