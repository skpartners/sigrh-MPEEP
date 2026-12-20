"""Définitions : sources, champs, mesures et limites."""

from dataclasses import dataclass, field

from django.db import models

from ..models import (
    Absence,
    Acte,
    Agent,
    BesoinFormation,
    Demande,
    DemandeDotation,
    DossierRetraite,
    EnveloppeSociale,
    Evaluation,
    FicheBesoin,
    Formation,
    PrestationSociale,
    ProcedureDisciplinaire,
    SanctionDisciplinaire,
    SessionFormation,
)



VIDE = "Non renseigné"


MAX_CHAMPS = 8


MAX_VALEURS = 6


MAX_GROUPES = 20000


AGREGATS = ("nombre", "somme", "moyenne", "min", "max")


AFFICHAGES = ("valeur", "pct_total", "pct_ligne", "pct_colonne")


FORMES = (
    "barre", "horizontale", "empilee", "empilee-horizontale", "pourcentage",
    "ligne", "aire", "points", "entonnoir", "secteur", "anneau", "pyramide",
)


class CompositionInvalide(ValueError):
    pass


def _choix(enumeration) -> dict[str, str]:
    return {valeur: str(libelle) for valeur, libelle in enumeration}


@dataclass(frozen=True)
class Champ:
    code: str
    libelle: str
    chemin: str
    choix: dict[str, str] = field(default_factory=dict)
    # "" : valeur lue telle quelle ; "annee" : année du champ date ; "tranche_age" : tranche calculée.
    calcul: str = ""
    groupe: str = ""
    # Champ propre à une source croisée (la nature d'une absence) : le tableau passe au grain de cette source.
    detail: str = ""
    # Niveaux d'une même hiérarchie (les structures) : en lignes, l'en-tête du tableau ne les nomme qu'une fois, par ce nom.
    ensemble: str = ""
    # Champ qui s'ouvre en hiérarchie : le tableau place ces champs à sa place, dans cet ordre (« Structure » : direction
    # générale, puis direction, le Cabinet étant détaillé par ses directions).
    niveaux: tuple[str, ...] = ()


@dataclass(frozen=True)
class Mesure:
    code: str
    libelle: str
    chemin: str = ""
    # "" : champ numérique ; "duree" : années écoulées depuis la date du chemin ;
    # "compte", "somme", "moyenne" : total par agent d'une source croisée (chemin « source:champ »).
    calcul: str = ""
    groupe: str = ""

    @property
    def numerique(self) -> bool:
        return self.code != "nombre"


@dataclass(frozen=True)
class Source:
    code: str
    libelle: str
    modele: type[models.Model]
    champs: tuple[Champ, ...]
    mesures: tuple[Mesure, ...]
    # Les sources rattachées à un agent reçoivent aussi les champs du dossier agent.
    rattachee: bool = True
    # Mesures renommées : une composition enregistrée sous l'ancien code se lit sous le nouveau.
    anciennes: tuple[tuple[str, str], ...] = ()

    def champ(self, code: str) -> Champ:
        for item in self.champs:
            if item.code == code:
                return item
        raise CompositionInvalide(f"Le champ « {code} » n'existe pas dans {self.libelle.lower()}.")

    def mesure(self, code: str) -> Mesure:
        code = dict(self.anciennes).get(code, code)
        for item in self.mesures:
            if item.code == code:
                return item
        raise CompositionInvalide(f"La mesure « {code} » n'existe pas dans {self.libelle.lower()}.")


def _c(code: str, libelle: str, chemin: str, choix=None, calcul: str = "", ensemble: str = "", niveaux: tuple[str, ...] = ()) -> Champ:
    return Champ(code, libelle, chemin, choix or {}, calcul, ensemble=ensemble, niveaux=niveaux)


NOMBRE = Mesure("nombre", "Nombre")


SEXE = {"H": "Homme", "F": "Femme"}


CHAMPS_AGENT: tuple[Champ, ...] = (
    _c("sexe", "Sexe", "sexe", SEXE),
    _c("corps", "Type d'agent", "corps"),
    _c("grade", "Grade", "grade"),
    _c("categorie", "Catégorie", "categorie"),
    _c("situation", "Situation", "situation"),
    _c("type_agent", "Type d'agent", "type_agent"),
    _c("mode_recrutement", "Mode de recrutement", "mode_recrutement"),
    _c("programme", "Programme", "direction", calcul="programme"),
    _c("direction_generale", "Direction générale", "direction", calcul="direction_generale", ensemble="Structure"),
    _c("direction_centrale", "Direction centrale", "direction", calcul="direction_centrale", ensemble="Structure"),
    _c("direction_cabinet", "Direction (Cabinet détaillé)", "direction", calcul="direction_cabinet", ensemble="Structure"),
    # « Structure » se présente comme dans l'état du personnel : une hiérarchie à deux niveaux, la direction générale puis, dans
    # le Cabinet, ses directions ; rien au-dessous. Le détail (direction, sous-direction, service) reste disponible dans les
    # champs qui suivent. Calculé seul (sans ouvrir la hiérarchie), il donne une ligne par direction générale ou direction du Cabinet.
    _c("structure", "Structure", "direction", calcul="structure_presentee", ensemble="Structure", niveaux=("direction_generale", "direction_cabinet")),
    _c("direction", "Direction", "direction"),
    _c("sous_direction", "Sous-direction", "sous_direction"),
    _c("service", "Service", "service"),
    _c("categorie_statutaire", "Catégorie (d'après le grade)", "grade", calcul="categorie_statutaire"),
    _c("categorie_fonction", "Type d'agent (conception, application, exécution)", "grade", calcul="categorie_fonction"),
    _c("famille_emploi", "Famille d'emploi", "emploi", calcul="famille_emploi"),
    _c("tranche_age_detail", "Tranche d'âge (détaillée)", "date_naissance", calcul="tranche_detail"),
    _c("emploi", "Emploi", "emploi"),
    _c("fonction", "Fonction", "fonction"),
    _c("localisation", "Localisation", "localisation"),
    _c("tranche_age", "Tranche d'âge", "date_naissance", calcul="tranche_age"),
    _c("annee_naissance", "Année de naissance", "date_naissance", calcul="annee"),
    _c("annee_prise_service", "Année de prise de service", "prise_service_ministere", calcul="annee"),
    _c("annee_depart_retraite", "Année de départ à la retraite", "date_naissance", calcul="annee_depart_retraite"),
)


def _source(code, libelle, modele, champs, mesures=(), rattachee=True, anciennes=()) -> Source:
    propres = tuple(champs)
    if rattachee:
        propres += tuple(
            Champ(
                f"agent.{item.code}",
                item.libelle,
                f"agent__{item.chemin}",
                item.choix,
                item.calcul,
                "Agent",
                ensemble=item.ensemble,
                niveaux=tuple(f"agent.{niveau}" for niveau in item.niveaux),
            )
            for item in CHAMPS_AGENT
        )
    return Source(code, libelle, modele, propres, (NOMBRE, *mesures), rattachee, tuple(anciennes))


SOURCES: tuple[Source, ...] = (
    _source(
        "agents",
        "Dossiers agents",
        Agent,
        CHAMPS_AGENT,
        (
            Mesure("age", "Âge atteint dans l'année", "date_naissance", "duree"),
            Mesure("anciennete", "Ancienneté au ministère (années)", "prise_service_ministere", "duree"),
            Mesure("indice", "Indice", "indice"),
            Mesure("conges_acquis", "Congés acquis (jours)", "conges_acquis"),
            Mesure("conges_consommes", "Congés consommés (jours)", "conges_consommes"),
        ),
        rattachee=False,
    ),
    _source(
        "actes",
        "Actes",
        Acte,
        (
            _c("domaine", "Domaine", "domaine", _choix(Acte.Domaine.choices)),
            _c("statut", "Statut", "statut", _choix(Acte.Statut.choices)),
            _c("nature", "Nature", "nature"),
            _c("annee", "Année d'enregistrement", "date_enregistrement", calcul="annee"),
            _c("annee_effet", "Année d'effet", "date_effet", calcul="annee"),
        ),
    ),
    _source(
        "absences",
        "Absences",
        Absence,
        (
            _c("nature", "Nature", "nature"),
            _c("statut", "Statut", "statut"),
            _c("type_autorisation", "Type d'autorisation", "type_autorisation", _choix(Absence.TypeAutorisation.choices)),
            _c("decision", "Décision", "decision", _choix(Absence.Decision.choices)),
            _c("instruction", "Instruction", "instruction", _choix(Absence.Instruction.choices)),
            _c("annee", "Année de début", "debut", calcul="annee"),
        ),
        (Mesure("jours", "Jours d'absence", "jours"),),
    ),
    _source(
        "demandes",
        "Demandes",
        Demande,
        (
            _c("categorie", "Catégorie", "categorie"),
            _c("nature", "Nature", "nature"),
            _c("etape", "Étape", "etape"),
            _c("annee", "Année de dépôt", "depose_le", calcul="annee"),
        ),
    ),
    _source(
        "notations",
        "Notations",
        Evaluation,
        (
            _c("mention", "Mention", "mention"),
            _c("statut", "Statut", "statut"),
            _c("annee", "Année", "annee"),
        ),
        (Mesure("note", "Note", "note"),),
    ),
    _source(
        "formations",
        "Formations suivies",
        Formation,
        (
            _c("statut", "Statut", "statut"),
            _c("organisme", "Organisme de formation", "organisme"),
            _c("annee", "Année de début", "debut", calcul="annee"),
        ),
        (Mesure("heures", "Heures", "heures"),),
    ),
    _source(
        "sessions",
        "Sessions de formation",
        SessionFormation,
        (
            _c("type", "Type", "type_formation__libelle"),
            _c("prestataire", "Prestataire", "prestataire__nom"),
            _c("lieu", "Lieu", "lieu"),
            _c("annee", "Année de début", "date_debut", calcul="annee"),
        ),
        (
            Mesure("heures", "Heures", "heures"),
            Mesure("places", "Places", "places"),
            Mesure("cout_participant", "Coût par participant (FCFA)", "cout_participant"),
        ),
        rattachee=False,
    ),
    _source(
        "besoins_formation",
        "Besoins de formation",
        BesoinFormation,
        (
            _c("priorite", "Priorité", "priorite", _choix(BesoinFormation.Priorite.choices)),
            _c("statut", "Statut", "statut", _choix(BesoinFormation.Statut.choices)),
            _c("structure", "Structure", "structure__nom"),
            _c("type", "Type", "type_formation__libelle"),
            _c("annee", "Année", "annee"),
        ),
        (Mesure("effectif", "Effectif concerné", "effectif"),),
        rattachee=False,
    ),
    _source(
        "prestations",
        "Prestations sociales",
        PrestationSociale,
        (
            _c("nature", "Nature", "nature"),
            _c("statut", "Statut", "statut"),
            _c("etat", "État", "etat", _choix(PrestationSociale.Etat.choices)),
            _c("annee", "Année de demande", "date_demande", calcul="annee"),
        ),
        (Mesure("montant", "Montant (FCFA)", "montant"),),
    ),
    _source(
        "enveloppes",
        "Enveloppes sociales",
        EnveloppeSociale,
        (
            _c("ligne", "Ligne", "ligne"),
        ),
        (
            Mesure("allouee", "Montant alloué (FCFA)", "allouee"),
            Mesure("engagee", "Montant engagé (FCFA)", "engagee"),
        ),
        rattachee=False,
    ),
    _source(
        "dotations",
        "Demandes de dotation",
        DemandeDotation,
        (
            _c("nature", "Nature", "nature", _choix(DemandeDotation.Nature.choices)),
            _c("statut", "Statut", "statut", _choix(DemandeDotation.Statut.choices)),
            _c("entite", "Entité", "entite__nom"),
        ),
        (Mesure("impact", "Impact sur l'effectif", "impact"),),
        rattachee=False,
    ),
    _source(
        "besoins",
        "Fiches de besoin",
        FicheBesoin,
        (
            _c("entite", "Structure", "entite__nom"),
            _c("exercice", "Exercice", "campagne__exercice"),
        ),
        (
            Mesure("fonctionnaires", "Fonctionnaires demandés", "fonctionnaires"),
        ),
        rattachee=False,
        # Le volume ne compte plus que les fonctionnaires : les contractuels ne sont plus programmés.
        anciennes=(("volume", "fonctionnaires"),),
    ),
    _source(
        "procedures",
        "Procédures disciplinaires",
        ProcedureDisciplinaire,
        (
            _c("avis", "Avis", "avis", _choix(ProcedureDisciplinaire.Avis.choices)),
            _c("degre", "Degré", "degre"),
            _c("grief", "Faute", "grief"),
            _c("annee", "Année de saisine", "saisine", calcul="annee"),
        ),
    ),
    _source(
        "sanctions",
        "Sanctions disciplinaires",
        SanctionDisciplinaire,
        (
            _c("nature", "Nature", "nature", _choix(SanctionDisciplinaire.Nature.choices)),
            _c("degre", "Degré", "degre"),
            _c("annee", "Année de prononcé", "prononcee_le", calcul="annee"),
        ),
    ),
    _source(
        "retraites",
        "Dossiers de retraite",
        DossierRetraite,
        (
            _c("statut", "Statut", "statut", _choix(DossierRetraite.Statut.choices)),
            _c("annee_cessation", "Année de cessation", "date_cessation", calcul="annee"),
        ),
    ),
)


PAR_CODE = {item.code: item for item in SOURCES}


PIVOT = "agents"


LIENS = {
    "actes": "actes",
    "absences": "absences",
    "demandes": "demandes",
    "notations": "evaluations",
    "formations": "formations",
    "prestations": "prestations",
    "procedures": "procedures",
    "sanctions": "sanctions",
    "retraites": "dossier_retraite",
}


# Un seul enregistrement par agent : ses champs se lisent directement depuis l'agent.
UNIQUES = {"retraites"}


SINGULIERS = {
    "actes": "Acte",
    "absences": "Absence",
    "demandes": "Demande",
    "notations": "Notation",
    "formations": "Formation suivie",
    "prestations": "Prestation sociale",
    "procedures": "Procédure disciplinaire",
    "sanctions": "Sanction",
    "retraites": "Dossier de retraite",
}


MOYENNES = {"note"}


# Année de rattachement de chaque source croisée, pour la période choisie : (champ, déjà une année).
DATES = {
    "actes": ("date_enregistrement", False),
    "absences": ("debut", False),
    "demandes": ("depose_le", False),
    "notations": ("annee", True),
    "formations": ("debut", False),
    "prestations": ("date_demande", False),
    "procedures": ("saisine", False),
    "sanctions": ("prononcee_le", False),
    "retraites": ("date_cessation", False),
}


def _liste(valeur, zone: str) -> list:
    if valeur is None:
        return []
    if not isinstance(valeur, list):
        raise CompositionInvalide(f"La zone « {zone} » doit être une liste.")
    return valeur


def _texte(valeur) -> str:
    if valeur is None:
        return ""
    return str(valeur).strip()
