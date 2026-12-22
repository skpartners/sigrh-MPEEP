from django.apps import apps
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from personnel import normalisation as n
from personnel.models import Agent, Enfant, EmploiReferentiel
from personnel.normes import REGLES


class RèglesTests(SimpleTestCase):
    def test_phrase_remet_les_majuscules_en_forme(self):
        self.assertEqual(n.phrase("ADMINISTRATEUR DES SERVICES FINANCIERS"), "Administrateur des services financiers")
        self.assertEqual(n.phrase("CHARGE D'ETUDES RH"), "Chargé d'études RH")
        self.assertEqual(n.phrase("ingenieur  des systemes d'information"), "Ingénieur des systèmes d'information")
        self.assertEqual(n.phrase("Chef de service"), "Chef de service")
        self.assertEqual(n.phrase("  chef de   service "), "Chef de service")

    def test_phrase_respecte_la_casse_mixte_et_est_idempotente(self):
        for valeur in ("ADMINISTRATEUR CIVIL", "inspecteur du TRÉSOR", "Chargé d'études", "EN ACTIVITE", "DSI"):
            une = n.phrase(valeur)
            self.assertEqual(n.phrase(une), une, valeur)
        self.assertEqual(n.phrase("inspecteur du TRÉSOR"), "Inspecteur du TRÉSOR")
        self.assertEqual(n.phrase("EN ACTIVITE"), "En activité")

    def test_lieu(self):
        self.assertEqual(n.lieu("ABIDJAN"), "Abidjan")
        self.assertEqual(n.lieu("GRAND-BASSAM"), "Grand-Bassam")
        self.assertEqual(n.lieu("bouaké"), "Bouaké")
        self.assertEqual(n.lieu("Abidjan-Cocody"), "Abidjan-Cocody")
        self.assertEqual(n.lieu(n.lieu("SAINT-LOUIS-DU-SENEGAL")), n.lieu("SAINT-LOUIS-DU-SENEGAL"))

    def test_sexe(self):
        for brut, attendu in {"M": "H", "masculin": "H", "Homme": "H", "h": "H", "F": "F", "Féminin": "F", "femme": "F"}.items():
            self.assertEqual(n.sexe(brut), attendu)
        self.assertEqual(n.sexe("?"), "?")

    def test_contacts_et_codes(self):
        self.assertEqual(n.courriel(" Jean.Koffi@Mail.CI "), "jean.koffi@mail.ci")
        self.assertEqual(n.telephone("07.01.02.03.04"), "07 01 02 03 04")
        self.assertEqual(n.telephone("+225 0701020304"), "+225 07 01 02 03 04")
        self.assertEqual(n.telephone("00225 07 01 02 03 04"), "+225 07 01 02 03 04")
        self.assertEqual(n.telephone("12345"), "12345")
        self.assertEqual(n.code(" a 4 "), "A4")
        self.assertEqual(n.matricule(" 491160T "), "491160T")
        self.assertEqual(n.nom_personne("KOFFI yao"), "Koffi Yao")

    def test_declarations_valides(self):
        for etiquette, champs in REGLES.items():
            modele = apps.get_model(etiquette)
            for champ in champs:
                modele._meta.get_field(champ)


class EnregistrementTests(TestCase):
    def _agent(self, **valeurs):
        base = dict(
            matricule="T-001", nom="Koffi", prenoms="Yao", initiales="ky", corps="", grade="a4", echelon="3", structure="Direction",
        )
        base.update(valeurs)
        return Agent.objects.create(**base)

    def test_agent_enregistre_normalise(self):
        agent = self._agent(
            sexe="Masculin", emploi="ADMINISTRATEUR CIVIL", fonction="CHEF DE SERVICE", lieu_naissance="BOUAKÉ",
            telephone="0701020304", courriel="Y.Koffi@MAIL.ci", categorie="a", situation="EN ACTIVITE", type_agent="FONCTIONNAIRE",
        )
        agent.refresh_from_db()
        self.assertEqual(agent.sexe, "H")
        self.assertEqual(agent.emploi, "Administrateur civil")
        self.assertEqual(agent.fonction, "Chef de service")
        self.assertEqual(agent.lieu_naissance, "Bouaké")
        self.assertEqual(agent.telephone, "07 01 02 03 04")
        self.assertEqual(agent.courriel, "y.koffi@mail.ci")
        self.assertEqual((agent.grade, agent.categorie, agent.initiales), ("A4", "A", "KY"))
        self.assertEqual((agent.situation, agent.type_agent), ("En activité", "Fonctionnaire"))

    def test_enfant_et_referentiel(self):
        agent = self._agent()
        enfant = Enfant.objects.create(agent=agent, nom="koffi", prenoms="AMA MARIE", sexe="Fille", date_naissance="2015-01-01")
        self.assertEqual((enfant.nom, enfant.prenoms, enfant.sexe), ("KOFFI", "Ama Marie", "F"))
        emploi = EmploiReferentiel.objects.create(libelle="SECRETAIRE ADMINISTRATIF", famille="x", grade=self._grade())
        self.assertEqual(emploi.libelle, "Secrétaire administratif")

    def _grade(self):
        from personnel.models import GradeReferentiel

        return GradeReferentiel.objects.create(code="z9", categorie="z", libelle="GRADE Z9", ordre=99)

    def test_utilisateur(self):
        user = User.objects.create_user("N-001", first_name="JEAN MARC", last_name="koffi", email="J@X.CI")
        garde = User.objects.create_user("N-002", last_name="KOUASSI")
        self.assertEqual(garde.last_name, "KOUASSI")
        self.assertEqual((user.first_name, user.last_name, user.email), ("Jean Marc", "Koffi", "j@x.ci"))

    def test_commande_de_reprise(self):
        agent = self._agent()
        Agent.objects.filter(pk=agent.pk).update(emploi="CHEF DE BUREAU", sexe="F", lieu_naissance="ABIDJAN")
        call_command("normaliser_donnees")
        agent.refresh_from_db()
        self.assertEqual(agent.emploi, "CHEF DE BUREAU")
        call_command("normaliser_donnees", "--appliquer")
        agent.refresh_from_db()
        self.assertEqual((agent.emploi, agent.lieu_naissance), ("Chef de bureau", "Abidjan"))
