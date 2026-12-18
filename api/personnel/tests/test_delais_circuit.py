"""Délai de chaque étape d'un circuit de congé : le goulot est l'étape où les demandes restent le plus longtemps."""

from datetime import timedelta

import pytest
from django.core.management import call_command
from django.utils import timezone

from personnel.models import Agent, Demande, VisaDemande
from personnel.suivi_conges import delais


@pytest.mark.django_db
def test_goulot_du_circuit_des_conges():
    call_command("seed_demo")
    Demande.objects.filter(categorie="conge").delete()
    jour = timezone.localdate()
    agent = Agent.objects.first()
    demande = Demande.objects.create(
        reference="DM-TEST-1", agent=agent, nature="Congé annuel (10 j)", icone="calendar_month", etape="Étape 3 : RH",
        responsable="RH", echeance="", depose_le=jour - timedelta(days=9), categorie="conge",
    )
    etapes = [
        ("Requête déposée", "Déposée", jour - timedelta(days=9)),
        ("Supérieur hiérarchique", "Favorable", jour - timedelta(days=8)),  # 1 jour
        ("Visa RH ou sous-direction du personnel", "En attente", None),  # attend depuis 8 jours
    ]
    for ordre, (instance, avis, date) in enumerate(etapes, start=1):
        VisaDemande.objects.create(demande=demande, ordre=ordre, instance=instance, fonction="Acteur", avis=avis, date=date)

    resultat = delais(None)
    par_etape = {ligne["etape"]: ligne for ligne in resultat["etapes"]}
    assert par_etape["Supérieur hiérarchique"]["moyen"] == 1.0
    assert par_etape["Visa RH ou sous-direction du personnel"]["en_attente"] == 1
    assert par_etape["Visa RH ou sous-direction du personnel"]["attente_max"] == 8
    assert resultat["goulot"] == "Visa RH ou sous-direction du personnel"
