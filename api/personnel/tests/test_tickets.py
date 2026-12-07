"""Tickets DSI : dépôt public borné, file réservée à l'administrateur, prise en charge et résolution."""

import pytest
from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from personnel.models import Notification, TicketDsi
from personnel.tests.test_dossiers_en_cours import _client, _compte, _rattacher

pytestmark = pytest.mark.django_db

DEMANDE = {
    "nom": "Koné Awa",
    "matricule": "123456A",
    "courriel": "awa@example.ci",
    "categorie": "enrolement",
    "objet": "Mon matricule ne se synchronise pas",
    "description": "Après mon enrôlement, mon matricule reste introuvable.",
}


@pytest.fixture(autouse=True)
def plafond_remis_a_zero():
    """Le plafond par adresse vit dans le cache : chaque test repart de zéro."""
    cache.clear()


@pytest.fixture
def admin():
    compte = _compte("ADM-T", "Administrateur")
    _rattacher(compte, administrateur=True)
    return compte


def _deposer(client: APIClient, **plus):
    return client.post(reverse("tickets-deposer"), {**DEMANDE, **plus}, format="json")


def test_un_visiteur_non_connecte_depose_un_ticket_et_l_administrateur_est_prevenu(admin):
    reponse = _deposer(APIClient())
    assert reponse.status_code == 201
    assert reponse.json()["reference"] == f"TKT-{timezone.localdate().year}-0001"
    ticket = TicketDsi.objects.get()
    assert (ticket.nom, ticket.statut, ticket.auteur) == ("Koné Awa", "ouvert", None)
    notification = Notification.objects.get(destinataire=admin)
    assert ticket.reference in notification.message and notification.lien == "/app/tickets-dsi"
    # Le suivant reçoit le numéro suivant.
    assert _deposer(APIClient(), objet="Autre").json()["reference"].endswith("-0002")


def test_les_champs_obligatoires_et_le_contact(admin):
    anonyme = APIClient()
    for champ in ("nom", "objet", "description"):
        assert _deposer(anonyme, **{champ: "  "}).status_code == 400
    assert _deposer(anonyme, categorie="inconnue").status_code == 400
    assert _deposer(anonyme, courriel="pas-un-courriel").status_code == 400
    # Sans connexion, il faut de quoi rappeler ; un téléphone suffit.
    sans_contact = _deposer(anonyme, courriel="", telephone="")
    assert sans_contact.status_code == 400 and "courriel ou un téléphone" in sans_contact.json()["detail"]
    assert _deposer(anonyme, courriel="", telephone="07 00 00 00 00").status_code == 201
    # Connecté, le compte suffit.
    agent = _compte("AGT-T", "Agent")
    connecte = _deposer(_client(agent), courriel="", telephone="")
    assert connecte.status_code == 201 and TicketDsi.objects.get(reference=connecte.json()["reference"]).auteur == agent
    assert TicketDsi.objects.count() == 2


def test_le_champ_piege_ecarte_les_robots_sans_rien_enregistrer(admin):
    reponse = _deposer(APIClient(), site_web="http://spam.example")
    assert reponse.status_code == 201 and reponse.json()["reference"] == ""
    assert TicketDsi.objects.count() == 0 and Notification.objects.count() == 0


def test_le_depot_est_plafonne_par_adresse(admin):
    anonyme = APIClient()
    assert [_deposer(anonyme).status_code for _ in range(20)] == [201] * 20
    assert _deposer(anonyme).status_code == 429
    assert TicketDsi.objects.count() == 20


def test_la_file_est_reservee_a_l_administrateur(admin):
    _deposer(APIClient())
    agent = _compte("AGT-T", "Agent")
    assert _client(agent).get(reverse("tickets-file")).status_code == 403
    assert APIClient().get(reverse("tickets-file")).status_code in (401, 403)
    file = _client(admin).get(reverse("tickets-file")).json()
    assert file["ouverts"] == 1 and len(file["tickets"]) == 1
    assert file["tickets"][0]["courriel"] == "awa@example.ci" and file["tickets"][0]["connecte"] is False


def test_la_file_met_les_tickets_a_traiter_avant_les_resolus(admin):
    for objet in ("A", "B", "C"):
        _deposer(APIClient(), objet=objet)
    a, b, c = TicketDsi.objects.order_by("id")
    TicketDsi.objects.filter(pk=a.pk).update(statut="resolu")
    TicketDsi.objects.filter(pk=b.pk).update(statut="en_cours")
    file = _client(admin).get(reverse("tickets-file")).json()
    assert [t["objet"] for t in file["tickets"]] == ["C", "B", "A"]
    assert (file["ouverts"], file["en_cours"], file["resolus"]) == (1, 1, 1)


def test_prise_en_charge_puis_resolution_avec_reponse_et_notification_de_l_auteur(admin):
    agent = _compte("AGT-T", "Agent")
    _deposer(_client(agent), courriel="", telephone="")
    ticket = TicketDsi.objects.get()
    adresse = reverse("tickets-traiter", args=[ticket.pk])
    client = _client(admin)

    pris = client.patch(adresse, {"statut": "en_cours"}, format="json")
    assert pris.status_code == 200 and pris.json()["statut"] == "en_cours" and pris.json()["traite_par"]
    assert not Notification.objects.filter(destinataire=agent).exists()

    resolu = client.patch(adresse, {"statut": "resolu", "reponse": "Matricule synchronisé, reconnectez-vous."}, format="json")
    assert resolu.status_code == 200 and resolu.json()["resolu_le"] and resolu.json()["reponse"].startswith("Matricule")
    prevenu = Notification.objects.get(destinataire=agent)
    assert ticket.reference in prevenu.message and "reconnectez-vous" in prevenu.message

    # Une note de plus sur un ticket déjà résolu ne prévient pas deux fois ; rouvert, il perd sa date de résolution.
    client.patch(adresse, {"reponse": "Précision."}, format="json")
    assert Notification.objects.filter(destinataire=agent).count() == 1
    rouvert = client.patch(adresse, {"statut": "ouvert"}, format="json")
    assert rouvert.json()["resolu_le"] is None


def test_le_traitement_refuse_ce_qui_n_est_pas_valable(admin):
    _deposer(APIClient())
    ticket = TicketDsi.objects.get()
    adresse = reverse("tickets-traiter", args=[ticket.pk])
    assert _client(_compte("AGT-T", "Agent")).patch(adresse, {"statut": "resolu"}, format="json").status_code == 403
    client = _client(admin)
    assert client.patch(adresse, {"statut": "perdu"}, format="json").status_code == 400
    assert client.patch(adresse, {}, format="json").status_code == 400
    assert client.patch(reverse("tickets-traiter", args=[9999]), {"statut": "resolu"}, format="json").status_code == 404
    ticket.refresh_from_db()
    assert ticket.statut == "ouvert"
