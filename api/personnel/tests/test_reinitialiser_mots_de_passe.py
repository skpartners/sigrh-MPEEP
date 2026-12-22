from django.contrib.auth.models import User
from django.core.management import CommandError, call_command
from django.test import TestCase
from rest_framework.authtoken.models import Token

from personnel.models import Profil


class ReinitialiserMotsDePasseTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("ADMIN-TEST", password="Secret-Admin-9!")
        Profil.objects.create(user=self.admin, fonction="Administrateur", role="Administrateur", administrateur=True)
        self.agent = User.objects.create_user("AGT-001", password="Choisi-par-agent-7!")
        Profil.objects.create(user=self.agent, fonction="Agent", role="Agent")
        Token.objects.create(user=self.agent)

    def test_apercu_ne_change_rien(self):
        call_command("reinitialiser_mots_de_passe")
        self.agent.refresh_from_db()
        self.assertTrue(self.agent.check_password("Choisi-par-agent-7!"))
        self.assertFalse(self.agent.profil.mot_de_passe_a_changer)

    def test_applique_remet_le_mot_de_passe_sauf_admin(self):
        call_command("reinitialiser_mots_de_passe", "--appliquer")
        self.agent.refresh_from_db()
        self.admin.refresh_from_db()
        self.assertTrue(self.agent.check_password("AGT-001@2026"))
        self.assertTrue(self.agent.profil.mot_de_passe_a_changer)
        self.assertFalse(Token.objects.filter(user=self.agent).exists())
        self.assertTrue(self.admin.check_password("Secret-Admin-9!"))
        self.assertFalse(self.admin.profil.mot_de_passe_a_changer)

    def test_un_seul_agent_par_matricule(self):
        autre = User.objects.create_user("AGT-002", password="Autre-choix-5!")
        Profil.objects.create(user=autre, fonction="Agent", role="Agent")
        call_command("reinitialiser_mots_de_passe", "--appliquer", "--matricule", "AGT-001")
        self.agent.refresh_from_db()
        autre.refresh_from_db()
        self.assertTrue(self.agent.check_password("AGT-001@2026"))
        self.assertTrue(autre.check_password("Autre-choix-5!"))

    def test_matricule_inconnu_ou_administrateur_refuse(self):
        with self.assertRaises(CommandError):
            call_command("reinitialiser_mots_de_passe", "--appliquer", "--matricule", "INCONNU")
        with self.assertRaises(CommandError):
            call_command("reinitialiser_mots_de_passe", "--appliquer", "--matricule", "ADMIN-TEST")
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.check_password("Secret-Admin-9!"))
