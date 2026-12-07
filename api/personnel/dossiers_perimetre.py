"""Périmètre d'imputation : à qui un compte peut imputer un dossier, et au nom de qui il peut le faire.

Imputer, c'est confier un dossier à ses collaborateurs ou à un service. Le choix se limite donc à ce que le compte encadre :
les personnes qui relèvent de lui (et celles qui relèvent d'elles), les agents des structures qu'il dirige, et les services de
ces structures — un service reçoit le dossier par l'intermédiaire de son responsable. Jamais sa hiérarchie, ni ses pairs, ni
le ministère entier : l'administrateur lui-même n'impute qu'au nom de celui dont il agit, avec son périmètre.

Une secrétaire impute pour le compte de celui qui a décidé : le périmètre est alors celui du décideur, pas le sien.
"""

from django.contrib.auth.models import User

from .models import EntiteTutelle
from .rattachement import structures_sous
from .rattachements import _superieurs
from .relais import responsables_dans
from .utilisateurs import _descendants, _matricules_supervises, _structures_dirigees

# Les cases « Instructions » du bordereau, rangées en colonnes comme sur le papier.
INSTRUCTIONS_COLONNES = (
    (("urgence", "Urgence signalée"), ("attribution", "Attribution"), ("classement", "Classement")),
    (("information", "Information"), ("etude", "Étude"), ("examen_reponse", "Examen et projet de réponse")),
    (("verification", "Vérification"), ("necessaire", "Nécessaire à faire"), ("reponse", "Réponse")),
    (("parler", "M'en parler / Me voir"), ("affichage", "Affichage"), ("suivi", "Suivi")),
)
INSTRUCTIONS = {cle: libelle for colonne in INSTRUCTIONS_COLONNES for cle, libelle in colonne}


def cases_valides(valeurs) -> list[str]:
    """Les clés de cases reconnues, sans doublon, dans l'ordre du bordereau."""
    if isinstance(valeurs, str):
        valeurs = [valeurs]
    voulues = {str(valeur).strip() for valeur in (valeurs or [])}
    return [cle for cle in INSTRUCTIONS if cle in voulues]


def _administrateur(user: User) -> bool:
    profil = getattr(user, "profil", None)
    return bool(profil is not None and profil.administrateur)


def collaborateurs(de: User):
    """Comptes actifs à qui `de` peut imputer : ses collaborateurs et les agents des structures qu'il dirige, jamais lui-même."""
    # Toujours borné à la supervision de `de` (ses subordonnés et les agents de ses structures), même pour l'administrateur.
    matricules = _matricules_supervises(de, _descendants(de.pk) | {de.pk})
    comptes = User.objects.filter(is_active=True, profil__isnull=False, username__in=matricules).exclude(pk=de.pk)
    return comptes.select_related("profil__structure").order_by("last_name", "first_name", "username")


def services(de: User) -> list[tuple[EntiteTutelle, list[User]]]:
    """Services (structures contenues dans celles que `de` dirige) qui ont un responsable, avec leurs responsables."""
    racines = _structures_dirigees(de)
    if not racines:
        return []
    ids = structures_sous(racines) - {racine.id for racine in racines}
    if not ids:
        return []
    par_structure: dict[int, list[User]] = {}
    for compte in responsables_dans(ids, [de]):
        for identifiant in {compte.profil.structure_id, compte.profil.interim_id}:
            if identifiant is not None and identifiant in ids:
                par_structure.setdefault(identifiant, []).append(compte)
    structures = EntiteTutelle.objects.filter(id__in=par_structure).order_by("ordre", "nom")
    return [(structure, par_structure[structure.id]) for structure in structures]


def peut_agir_pour(user: User, de: User) -> bool:
    """Imputer au nom de `de` : soi-même, un supérieur, ou un responsable de sa propre structure (la secrétaire du directeur)."""
    if de.pk == user.pk or _administrateur(user):
        return True
    if any(superieur.pk == de.pk for superieur in _superieurs(user)):
        return True
    profil = getattr(user, "profil", None)
    structures = {identifiant for identifiant in (getattr(profil, "structure_id", None), getattr(profil, "interim_id", None)) if identifiant is not None}
    return bool(structures) and any(compte.pk == de.pk for compte in responsables_dans(structures))


def au_nom_de(user: User) -> list[User]:
    """Les comptes au nom de qui `user` peut imputer, lui compris : ses supérieurs et les responsables de sa structure."""
    comptes = {user.pk: user}
    for superieur in _superieurs(user):
        comptes[superieur.pk] = superieur
    profil = getattr(user, "profil", None)
    structures = {identifiant for identifiant in (getattr(profil, "structure_id", None), getattr(profil, "interim_id", None)) if identifiant is not None}
    if structures:
        for compte in responsables_dans(structures):
            comptes[compte.pk] = compte
    return list(comptes.values())


def cadre_des_responsables(user: User, de: User) -> set[int]:
    """Qui peut être désigné responsable du suivi ou de l'exécution : le décideur, celui qui enregistre et leurs collaborateurs."""
    cadre = {user.pk, de.pk} | set(collaborateurs(de).values_list("pk", flat=True))
    return cadre if de.pk == user.pk else cadre | set(collaborateurs(user).values_list("pk", flat=True))


def resoudre(de: User, comptes: list[User], identifiants_services) -> tuple[list[tuple[User, EntiteTutelle | None]], str | None]:
    """Vérifie le choix d'imputation et résout les services en leurs responsables.

    Renvoie `(cibles, erreur)` : chaque cible est un compte, avec le service visé quand il est reçu par son responsable.
    Un compte ou un service hors du périmètre de `de` fait refuser tout le choix.
    """
    autorises = set(collaborateurs(de).values_list("pk", flat=True))
    hors = [compte for compte in comptes if compte.pk not in autorises]
    if hors:
        noms = ", ".join(compte.get_full_name() or compte.username for compte in hors)
        return [], f"{noms} : ne fait pas partie de vos collaborateurs ni de vos services."
    cibles: dict[int, tuple[User, EntiteTutelle | None]] = {compte.pk: (compte, None) for compte in comptes}
    voulus = set()
    for brut in identifiants_services or []:
        try:
            voulus.add(int(brut))
        except (TypeError, ValueError):
            return [], "Un service indiqué n'est pas valide."
    if voulus:
        permis = {structure.id: (structure, responsables) for structure, responsables in services(de)}
        inconnus = voulus - permis.keys()
        if inconnus:
            return [], "Un service choisi ne fait pas partie de vos services, ou n'a pas de responsable."
        for identifiant in voulus:
            structure, responsables = permis[identifiant]
            for responsable in responsables:
                cibles.setdefault(responsable.pk, (responsable, structure))
    return list(cibles.values()), None
