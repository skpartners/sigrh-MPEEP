import pytest

from personnel.models import Agent, EmploiReferentiel, PosteTravail

from .test_besoins import monde  # noqa: F401 - le même monde de structures et de comptes

pytestmark = pytest.mark.django_db


def test_un_deficit_se_voit_proposer_les_agents_en_surplus_ailleurs(monde):  # noqa: F811
    assert monde["simple"].get("/api/v1/gpeec/mobilite-interne/").status_code == 403
    service, sous = monde["structures"]["service"], monde["structures"]["sous"]
    emploi = EmploiReferentiel.objects.order_by("ordre", "id").first()
    un, deux, trois = list(Agent.objects.order_by("id")[:3])
    # Le service a deux postes pour l'emploi et aucun agent ; la sous-direction a un poste et deux agents (un en surplus).
    Agent.objects.filter(pk__in=[un.pk, deux.pk]).update(service="", sous_direction=sous.nom, direction="", structure=sous.nom, emploi=emploi.libelle, situation="En activité")
    PosteTravail.objects.create(structure=sous, intitule="Poste sous-direction", emploi=emploi, titulaire=un)
    PosteTravail.objects.create(structure=service, intitule="Poste A", emploi=emploi)
    PosteTravail.objects.create(structure=service, intitule="Poste B", emploi=emploi)

    corps = monde["drh"].get("/api/v1/gpeec/mobilite-interne/").json()
    proposition = next(item for item in corps["propositions"] if item["structure"]["id"] == service.id)
    assert proposition["emploi"] == emploi.libelle and proposition["manque"] == 2
    assert [agent["matricule"] for agent in proposition["candidats"]] == [deux.matricule]
    assert proposition["candidats"][0]["origine"] == sous.nom
    assert corps["mutations"] == [] and corps["positions"] == [] and corps["peut_demander"] is True
    # Le gestionnaire du service ne voit que les déficits de sa structure.
    seul = monde["service"].get("/api/v1/gpeec/mobilite-interne/").json()
    assert {item["structure"]["id"] for item in seul["propositions"]} == {service.id}
    assert seul["peut_demander"] is False and seul["agents"] == [] and seul["structures"] == []
    assert corps["agents"] and {item["id"] for item in corps["structures"]} >= {service.id, sous.id}
