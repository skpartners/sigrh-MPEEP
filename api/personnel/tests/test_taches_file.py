from datetime import timedelta

import pytest
from django.contrib.auth.models import User
from django.utils import timezone

from personnel import taches
from personnel.models import TacheFond

pytestmark = pytest.mark.django_db


def _tache(user, statut=TacheFond.Statut.ATTENTE):
    return TacheFond.objects.create(utilisateur=user, libelle="Export", vue="x", statut=statut, requete={})


def test_un_utilisateur_ne_peut_pas_empiler_les_traitements():
    user = User.objects.create(username="a")
    assert taches._file_saturee(user) == ""
    for _ in range(taches.TACHES_PAR_UTILISATEUR):
        _tache(user)
    assert "déjà" in taches._file_saturee(user)
    # Un autre compte n'est pas pénalisé.
    assert taches._file_saturee(User.objects.create(username="b")) == ""


def test_les_traitements_termines_ne_comptent_pas():
    user = User.objects.create(username="a")
    for _ in range(taches.TACHES_PAR_UTILISATEUR + 2):
        _tache(user, TacheFond.Statut.TERMINEE)
    assert taches._file_saturee(user) == ""


def test_la_file_globale_est_bornee(monkeypatch):
    monkeypatch.setattr(taches, "TACHES_EN_FILE_MAX", 4)
    for i in range(4):
        _tache(User.objects.create(username=f"u{i}"))
    assert "beaucoup de demandes" in taches._file_saturee(User.objects.create(username="neuf"))


def test_une_demande_restee_trop_longtemps_en_file_est_abandonnee():
    user = User.objects.create(username="a")
    tache = _tache(user)
    TacheFond.objects.filter(pk=tache.pk).update(cree_le=timezone.now() - taches.ATTENTE_MAX - timedelta(minutes=1))
    taches.executer_vue(str(tache.pk))
    tache.refresh_from_db()
    assert tache.statut == TacheFond.Statut.ECHEC and tache.code_http == 408


def test_la_surveillance_de_sante_alerte_une_fois_par_panne(monkeypatch):
    from django.core.management import call_command

    from personnel import sante, taches
    from personnel.models import Notification

    call_command("seed_demo")
    monkeypatch.setattr(sante, "_disque", lambda: False)
    assert taches.surveiller_sante() == "degrade"
    envoyees = Notification.objects.filter(titre="Service dégradé").count()
    assert envoyees >= 1
    taches.surveiller_sante()  # même panne : pas de nouvelle alerte
    assert Notification.objects.filter(titre="Service dégradé").count() == envoyees
    monkeypatch.setattr(sante, "_disque", lambda: True)
    assert taches.surveiller_sante() == "ok"
    assert Notification.objects.filter(titre="Service rétabli").count() >= 1
