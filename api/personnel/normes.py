"""Normalisation imposée à l'enregistrement : quelle que soit l'entrée (saisie, import Excel, script), la base reçoit une seule graphie.

Chaque champ à normaliser est déclaré ici, avec sa règle (fonctions de `normalisation.py`). Un signal `pre_save` les applique
à tout modèle déclaré. Les mises à jour en masse (`QuerySet.update`) n'appellent pas `save()` : la commande
`normaliser_donnees` reprend les valeurs déjà en base.
"""

from collections.abc import Callable

from django.apps import apps
from django.db.models.signals import pre_save

from . import normalisation as n

Regle = Callable[[str], str]

# « app.Modèle » → {champ: règle}. Le compte de connexion garde le nom en majuscules (import) ou en casse de titre (saisie) : les visas l écrivent tel quel. Les identités (nom, prénoms, nom de naissance) et les structures
# de l'agent passent par `Agent.save()` ; elles sont rappelées ici pour la commande de reprise.
REGLES: dict[str, dict[str, Regle]] = {
    "personnel.Agent": {
        "matricule": n.matricule,
        "initiales": n.code,
        "sexe": n.sexe,
        "corps": n.phrase,
        "grade": n.code,
        "echelon": n.espaces,
        "categorie": n.code,
        "emploi": n.phrase,
        "fonction": n.phrase,
        "type_agent": n.phrase,
        "mode_recrutement": n.phrase,
        "situation": n.phrase,
        "lieu_naissance": n.lieu,
        "ville": n.lieu,
        "localisation": n.lieu,
        "adresse_residence": n.phrase,
        "numero_piece_identite": n.code,
        "libelle_diplome": n.phrase,
        "domaine_formation": n.phrase,
        "conjoint_nom": n.nom_majuscules,
        "conjoint_prenoms": n.prenoms_titre,
        "conjoint_telephone": n.telephone,
        "conjoint_courriel": n.courriel,
        "contact_urgence_nom": n.nom_personne,
        "contact_urgence_telephone": n.telephone,
        "telephone": n.telephone,
        "telephone_secondaire": n.telephone,
        "courriel": n.courriel,
    },
    "personnel.Enfant": {
        "nom": n.nom_majuscules,
        "prenoms": n.prenoms_titre,
        "sexe": n.sexe,
        "lieu_naissance": n.lieu,
    },
    "personnel.AyantDroit": {"nom": n.nom_personne, "initiales": n.code},
    "personnel.Prestataire": {
        "ville": n.lieu,
        "contact_nom": n.nom_personne,
        "contact_email": n.courriel,
        "contact_telephone": n.telephone,
    },
    "personnel.EmploiReferentiel": {"libelle": n.phrase},
    "personnel.GradeReferentiel": {"code": n.code, "categorie": n.code, "libelle": n.phrase},
    "personnel.LigneAvancement": {"emploi": n.phrase},
    "personnel.PosteTravail": {"intitule": n.phrase},
    "personnel.Profil": {"fonction": n.phrase},
    "personnel.MembreProjet": {"fonction": n.phrase},
    "personnel.TicketDsi": {"courriel": n.courriel, "telephone": n.telephone},
    "auth.User": {"first_name": n.prenoms_titre, "last_name": n.nom_compte, "email": n.courriel},
}


def valeurs_normalisees(instance, champs: dict[str, Regle]) -> dict[str, str]:
    """Champs dont la valeur change une fois normalisée (nom du champ → nouvelle valeur)."""
    changes: dict[str, str] = {}
    for champ, regle in champs.items():
        actuelle = getattr(instance, champ, None)
        if isinstance(actuelle, str):
            nouvelle = regle(actuelle)
            if nouvelle != actuelle:
                changes[champ] = nouvelle
    return changes


def normaliser_instance(sender, instance, **kwargs) -> None:
    champs = REGLES.get(sender._meta.label)
    if champs is None:
        return
    for champ, valeur in valeurs_normalisees(instance, champs).items():
        setattr(instance, champ, valeur)


def brancher() -> None:
    """Relie le signal à chaque modèle déclaré. Une déclaration fausse (modèle ou champ inconnu) échoue au démarrage."""
    for etiquette, champs in REGLES.items():
        modele = apps.get_model(etiquette)
        for champ in champs:
            modele._meta.get_field(champ)
        pre_save.connect(normaliser_instance, sender=modele, dispatch_uid=f"normes-{etiquette}")
