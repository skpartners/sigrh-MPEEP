"""Commande demo_dossiers : des courriers et des tâches entre un responsable et ses collaborateurs, sans rien écrire en aperçu."""

from io import StringIO

import pytest
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError

from personnel.models import DossierEnCours, Notification
from personnel.tests.test_dossiers_en_cours import _compte, _rattacher

pytestmark = pytest.mark.django_db


@pytest.fixture
def equipe():
    """Un chef de service et trois collaborateurs qui relèvent de lui ; un étranger qui ne relève de personne."""
    chef = _compte("CHEF-T", "Chef de service")
    comptes = [_compte(matricule, "Agent") for matricule in ("COL-1", "COL-2", "COL-3")]
    for compte in comptes:
        _rattacher(compte, superieur=chef)
    return chef, comptes, _compte("ETR-T", "Agent")


def _lancer(*options) -> str:
    sortie = StringIO()
    call_command("demo_dossiers", *options, stdout=sortie)
    return sortie.getvalue()


def test_l_apercu_n_ecrit_rien_et_annonce_la_base(equipe):
    texte = _lancer("--chef", "CHEF-T")
    assert "Base visée : " in texte and "APERÇU" in texte and "COL-1" in texte
    assert DossierEnCours.objects.count() == 0 and Notification.objects.count() == 0


def test_cinq_courriers_et_cinq_taches_entre_le_chef_et_ses_collaborateurs(equipe):
    chef, collaborateurs, etranger = equipe
    _lancer("--chef", "CHEF-T", "--appliquer")
    dossiers = DossierEnCours.objects.all()
    assert dossiers.count() == 10
    assert dossiers.filter(nature="courrier").count() == 5 and dossiers.filter(nature="tache").count() == 5
    assert set(dossiers.values_list("enregistre_par__username", flat=True)) == {"CHEF-T"}
    # Chacun des collaborateurs a du travail ; l'étranger ne voit rien ; le décompte a du sens (traités, en retard, à relancer).
    from personnel.dossiers_en_cours import compter

    assert all(compter(compte)["a_traiter"] + dossiers.filter(imputations__a_user=compte, statut="traite").distinct().count() > 0 for compte in collaborateurs)
    assert compter(etranger)["ouverts"] == 0
    bilan = compter(chef)
    assert bilan["ouverts"] == 7 and bilan["en_retard"] == 2 and bilan["a_relancer"] == 1
    assert dossiers.filter(statut="traite").count() == 3 and dossiers.filter(statut="traite_provisoire").count() == 1
    # Rejouée, la commande refuse : les dossiers sont déjà là.
    with pytest.raises(CommandError, match="déjà"):
        _lancer("--chef", "CHEF-T", "--appliquer")
    assert DossierEnCours.objects.count() == 10


def test_sans_notification_les_collaborateurs_ne_sont_pas_sollicites(equipe):
    _lancer("--chef", "CHEF-T", "--appliquer", "--sans-notification")
    assert Notification.objects.filter(lue=False).count() == 0 and Notification.objects.count() > 0


def test_un_compte_sans_equipe_ou_inconnu_est_refuse(equipe):
    with pytest.raises(CommandError, match="aucun collaborateur"):
        _lancer("--chef", "ETR-T", "--appliquer")
    with pytest.raises(CommandError, match="Aucun compte"):
        _lancer("--chef", "INCONNU", "--appliquer")
    assert DossierEnCours.objects.count() == 0


def test_un_agent_qui_encadre_sans_role_de_responsable_est_refuse(equipe):
    chef, collaborateurs, _ = equipe
    sous_chef = collaborateurs[0]
    _rattacher(collaborateurs[1], superieur=sous_chef)
    with pytest.raises(CommandError, match="rôle de responsable"):
        _lancer("--chef", sous_chef.username, "--appliquer")


def test_une_equipe_d_une_seule_personne_suffit(equipe):
    chef, collaborateurs, _ = equipe
    seul = _compte("SEUL-C", "Chef de service")
    _rattacher(_compte("SEUL-A", "Agent"), superieur=seul)
    _lancer("--chef", "SEUL-C", "--appliquer")
    assert DossierEnCours.objects.filter(enregistre_par=seul).count() == 10
    assert User.objects.get(username="SEUL-A")


def test_le_jeu_personnel_et_les_collaborateurs_directs_d_abord(equipe):
    chef, collaborateurs, _ = equipe
    # Trois agents relèvent du premier collaborateur : ils sont dans le périmètre du chef, mais ses collaborateurs directs passent avant.
    for matricule in ("SOUS-1", "SOUS-2", "SOUS-3"):
        _rattacher(_compte(matricule, "Agent"), superieur=collaborateurs[0])
    retenus = next(ligne for ligne in _lancer("--chef", "CHEF-T", "--jeu", "personnel").splitlines() if ligne.startswith("Collaborateurs retenus"))
    assert all(matricule in retenus for matricule in ("COL-1", "COL-2", "COL-3")) and retenus.count("(SOUS-") == 1

    _lancer("--chef", "CHEF-T", "--jeu", "personnel", "--appliquer")
    dossiers = DossierEnCours.objects.filter(enregistre_par=chef)
    assert dossiers.count() == 10 and dossiers.filter(nature="courrier").count() == 5 and dossiers.filter(nature="tache").count() == 5
    assert dossiers.filter(objet__icontains="effectifs").exists() and not dossiers.filter(objet__icontains="budget").exists()
    from personnel.dossiers_en_cours import compter

    bilan = compter(chef)
    assert bilan["ouverts"] == 7 and bilan["en_retard"] == 2 and bilan["a_relancer"] == 1
    # Le jeu budget reste possible pour le même responsable : ce sont d'autres dossiers.
    _lancer("--chef", "CHEF-T", "--appliquer")
    assert DossierEnCours.objects.filter(enregistre_par=chef).count() == 20
    with pytest.raises(CommandError, match="déjà"):
        _lancer("--chef", "CHEF-T", "--jeu", "personnel", "--appliquer")
