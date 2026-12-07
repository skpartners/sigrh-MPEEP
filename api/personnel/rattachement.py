"""Rattachement des agents aux structures des paramètres, et périmètre de supervision qui en découle.

Un agent n'est pas relié à une structure par une clé : son service, sa sous-direction ou sa direction
(le plus précis d'abord) est rapproché du nom d'une structure des paramètres. Le responsable d'une structure
supervise les agents de cette structure et de toutes celles qu'elle contient. Il ne voit ni ses pairs, ni
les agents rattachés directement à son propre supérieur.
"""

import re
import unicodedata

from django.apps import apps
from django.db import models

from .models import Agent, EntiteTutelle
from .roles import ROLES_SIMPLES

NIVEAUX_TEXTE = ("structure", "direction", "sous_direction", "service")


def normaliser(texte: str) -> str:
    """Comparable d'un nom de structure : sans accents, sans parenthèses, apostrophes et casse unifiées."""
    texte = re.sub(r"\([^)]*\)", " ", texte or "").replace("’", "'")
    texte = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", texte.lower()).strip()


def structures_par_nom() -> dict:
    """Les structures des paramètres (hors ministère), indexées par nom normalisé."""
    par_nom: dict = {}
    for entite in EntiteTutelle.objects.exclude(niveau="ministere").select_related("pole", "parent"):
        par_nom.setdefault(normaliser(entite.nom), entite)
    return par_nom


def structure_de(agent: Agent, par_nom: dict):
    """La structure des paramètres de l'agent, ou None si son rattachement n'y figure pas."""
    return next(
        (par_nom[cle] for cle in (normaliser(v) for v in (agent.service, agent.sous_direction, agent.direction, agent.structure)) if cle in par_nom),
        None,
    )


# Les trois directions de tutelle. DGEPN est le nom usuel de la structure enregistrée « DGPN ».
_DIRECTIONS_CENTRALES = {"cabinet": "Cabinet", "dgpe": "DGPE", "dgpn": "DGEPN"}


def index_directions_centrales():
    """Structures hors ministère, leur parent, et la direction de tutelle (Cabinet, DGPE ou DGEPN) de chacune."""
    entites = list(EntiteTutelle.objects.exclude(niveau="ministere").only("id", "code", "nom", "parent_id"))
    par_id = {entite.id: entite for entite in entites}
    libelle_de: dict[int, str] = {}
    for entite in entites:
        courant, vus, libelle = entite, set(), ""
        while courant is not None and courant.id not in vus:
            vus.add(courant.id)
            if courant.code in _DIRECTIONS_CENTRALES:
                libelle = _DIRECTIONS_CENTRALES[courant.code]
                break
            courant = par_id.get(courant.parent_id)
        if libelle:
            libelle_de[entite.id] = libelle
    return entites, par_id, libelle_de


def _chaine(entite, par_id) -> list:
    suite, vus, courant = [], set(), entite
    while courant is not None and courant.id not in vus:
        vus.add(courant.id)
        suite.append(courant)
        courant = par_id.get(courant.parent_id)
    return suite


def direction_centrale(agent: Agent, contexte) -> str:
    """Cabinet, DGPE ou DGEPN. Un même libellé peut exister sous plusieurs tutelles : on garde la branche cohérente avec les autres niveaux saisis."""
    entites, par_id, libelle_de = contexte
    noms = {normaliser(valeur) for valeur in (agent.direction, agent.sous_direction, agent.service, agent.structure) if normaliser(valeur)}
    for valeur in (agent.direction, agent.sous_direction, agent.service, agent.structure):
        cle = normaliser(valeur)
        if not cle:
            continue
        homonymes = [entite for entite in entites if normaliser(entite.nom) == cle and entite.id in libelle_de]
        coherents = [entite for entite in homonymes if noms <= {normaliser(item.nom) for item in _chaine(entite, par_id)}]
        if len(coherents) == 1:
            return libelle_de[coherents[0].id]
        if len(homonymes) == 1:
            return libelle_de[homonymes[0].id]
    return ""


# Niveaux qu'un état retient : au-dessous de la direction centrale (sous-directions, services…), on ne descend pas.
NIVEAUX_RETENUS = ("direction-generale", "direction-centrale")


def index_structures():
    """Structures hors ministère par nom normalisé (homonymes compris) et par identifiant, pour `structures_retenues`."""
    par_id = {entite.id: entite for entite in EntiteTutelle.objects.exclude(niveau="ministere").only("id", "code", "nom", "niveau", "parent_id")}
    par_nom: dict[str, list] = {}
    for entite in par_id.values():
        par_nom.setdefault(normaliser(entite.nom), []).append(entite)
    return par_nom, par_id


def structures_retenues(valeurs, contexte) -> list:
    """La direction générale puis la direction centrale de l'agent, d'après la hiérarchie des paramètres (vide : hors organigramme).

    `valeurs` : son service, sa sous-direction, sa direction et sa structure. Le plus précis qui figure aux paramètres fixe la branche ;
    entre homonymes, on garde celle qui contient aussi les autres niveaux saisis. Une direction centrale sans direction générale
    se retrouve seule, et rien au-dessous de la direction centrale n'est retenu.
    """
    par_nom, par_id = contexte
    cles = [normaliser(valeur) for valeur in valeurs]
    noms = {cle for cle in cles if cle}
    for cle in cles:
        homonymes = par_nom.get(cle) if cle else None
        if not homonymes:
            continue
        coherents = [entite for entite in homonymes if noms <= {normaliser(item.nom) for item in _chaine(entite, par_id)}]
        chaine = chaine_retenue((coherents or homonymes)[0], contexte)
        if chaine:
            return chaine
    return []


def chaine_retenue(entite, contexte) -> list:
    """Comme `structures_retenues`, pour une structure que l'on tient déjà (un responsable, par exemple) : sa direction générale puis sa
    direction centrale, vide si elle n'en a aucune."""
    _par_nom, par_id = contexte
    return [item for item in reversed(_chaine(entite, par_id)) if item.niveau in NIVEAUX_RETENUS]


HORS_ORGANIGRAMME = "Hors organigramme"
# La direction générale que les états détaillent par ses directions : le Cabinet. Les autres tiennent une ligne.
DIRECTION_DETAILLEE = "cabinet"


def entite_presentee(chaine: list, detaillee: str | None = DIRECTION_DETAILLEE):
    """La structure sous laquelle un état présente celle de `chaine` (non vide) : sa direction générale sur une ligne, le Cabinet
    détaillé par ses directions. Au-dessous de la direction centrale on ne descend jamais."""
    tete = chaine[0]
    return chaine[1] if tete.code == detaillee and len(chaine) > 1 else tete


def libelle_presente(chaine: list, detaillee: str | None = DIRECTION_DETAILLEE) -> str:
    """Le nom que porte cette structure dans un état (voir `entite_presentee`). Ceux du Cabinet qu'aucune de ses directions
    n'accueille tiennent une ligne à part, qui ne se confond pas avec le total du Cabinet."""
    tete = chaine[0]
    if tete.code == detaillee and len(chaine) == 1:
        return f"{tete.nom} (hors directions)"
    return entite_presentee(chaine, detaillee).nom


def structure_presentee(valeurs, contexte, detaillee: str | None = DIRECTION_DETAILLEE) -> str:
    """La structure sous laquelle un état compte l'agent (voir `libelle_presente`) ; « Hors organigramme » si elle n'est pas aux paramètres."""
    chaine = structures_retenues(valeurs, contexte)
    return libelle_presente(chaine, detaillee) if chaine else HORS_ORGANIGRAMME


def champs_texte() -> list[tuple[type[models.Model], str]]:
    """Les champs texte qui nomment une structure (rattachement d'un agent, d'un avancement, d'une demande de dotation)."""
    return [
        (modele, champ.name)
        for modele in apps.get_models()
        for champ in modele._meta.get_fields()
        if isinstance(champ, models.CharField) and not champ.is_relation and champ.name in NIVEAUX_TEXTE
    ]


def reporter_le_renommage(structure, ancien_nom: str) -> dict[str, int]:
    """Réécrit au nouveau nom de `structure` les libellés de rattachement qui portaient son ancien nom.

    Un agent tient à sa structure par le nom (voir plus haut) : sans cela, renommer une structure l'en détache. Appelée une fois la
    structure enregistrée sous son nouveau nom. Quand une autre structure porte (ou portait) le même nom, seuls les agents dont les
    autres libellés désignent cette structure-ci sont réécrits, pour ne pas prendre ceux d'une homonyme.

    Retourne `agents` (réécrits), `agents_laisses` (libellé conservé : l'ancien nom est aussi celui d'une autre structure et rien ne
    tranche) et `agents_a_verifier` (réécrits, mais le nouveau nom est celui d'une autre structure et rien ne tranche entre elles).
    Les autres libellés (avancements, demandes de dotation) ne portent qu'un nom : ils ne sont réécrits que si le nom était unique.
    """
    bilan = {"agents": 0, "agents_laisses": 0, "agents_a_verifier": 0}
    cle = normaliser(ancien_nom)
    nouveau = structure.nom
    cle_nouveau = normaliser(nouveau)
    if not cle or nouveau == ancien_nom or cle_nouveau == cle:
        return bilan  # rien ne change, ou seulement la casse et les accents : le rapprochement les ignore déjà

    entites = list(EntiteTutelle.objects.exclude(niveau="ministere").only("id", "nom", "niveau", "parent_id"))
    par_id = {entite.id: entite for entite in entites}
    par_id[structure.id] = structure
    autres = [entite for entite in entites if entite.id != structure.id]
    anciens = [entite for entite in autres if normaliser(entite.nom) == cle]
    nouveaux = [entite for entite in autres if normaliser(entite.nom) == cle_nouveau]

    def noms_de_la_chaine(entite, nom_de_structure: str) -> set[str]:
        """Noms de l'entité et de ses supérieures, `structure` comptée sous le nom donné (l'ancien, ou le nouveau)."""
        return {nom_de_structure if item.id == structure.id else normaliser(item.nom) for item in _chaine(entite, par_id)}

    a_ecrire = []
    for agent in Agent.objects.only(*NIVEAUX_TEXTE):
        libelles = [normaliser(getattr(agent, champ)) for champ in NIVEAUX_TEXTE]
        if cle not in libelles:
            continue
        if anciens:
            lus = {libelle for libelle in libelles if libelle}
            coherentes = [entite for entite in (structure, *anciens) if lus <= noms_de_la_chaine(entite, cle)]
            if coherentes and structure.id not in {entite.id for entite in coherentes}:
                continue  # cet agent est celui d'une homonyme : on n'y touche pas
            if len(coherentes) != 1:
                bilan["agents_laisses"] += 1  # ses libellés conviennent à plusieurs structures, ou à aucune : rien ne tranche
                continue
        for champ, libelle in zip(NIVEAUX_TEXTE, libelles):
            if libelle == cle:
                setattr(agent, champ, nouveau)
        if nouveaux:
            lus = {normaliser(getattr(agent, champ)) for champ in NIVEAUX_TEXTE} - {""}
            if len([entite for entite in (structure, *nouveaux) if lus <= noms_de_la_chaine(entite, cle_nouveau)]) > 1:
                bilan["agents_a_verifier"] += 1
        a_ecrire.append(agent)
    if a_ecrire:
        Agent.objects.bulk_update(a_ecrire, list(NIVEAUX_TEXTE), batch_size=500)
    bilan["agents"] = len(a_ecrire)

    if not anciens:
        for modele, champ in champs_texte():
            if modele is Agent:
                continue
            for valeur in set(modele.objects.exclude(**{champ: ""}).values_list(champ, flat=True)):
                if normaliser(valeur) == cle:
                    modele.objects.filter(**{champ: valeur}).update(**{champ: nouveau})
    return bilan


def structures_sous(racines) -> set[int]:
    """Identifiants des structures données et de toutes celles qu'elles contiennent."""
    ids = {structure.id for structure in racines}
    front = list(ids)
    while front:
        enfants = [pk for pk in EntiteTutelle.objects.filter(parent_id__in=front).values_list("id", flat=True) if pk not in ids]
        ids.update(enfants)
        front = enfants
    return ids


def matricules_des_structures(ids: set[int]) -> set[str]:
    """Matricules des agents rattachés à l'une de ces structures, comptes ou non."""
    par_nom = structures_par_nom()
    return {agent.matricule for agent in Agent.objects.all() if (entite := structure_de(agent, par_nom)) is not None and entite.id in ids}


def seuils_effectifs(defaut: int) -> dict[int, tuple[int, bool]]:
    """Seuil de quorum de chaque structure : le sien, sinon celui de la structure qui la contient, sinon le défaut.

    Retourne `{id: (seuil, hérité)}`.
    """
    lignes = {e.id: (e.parent_id, e.quorum_presence_pourcent) for e in EntiteTutelle.objects.only("id", "parent_id", "quorum_presence_pourcent")}
    resultat: dict[int, tuple[int, bool]] = {}
    for identifiant, (_parent, propre) in lignes.items():
        if propre:
            resultat[identifiant] = (propre, False)
            continue
        courant, vus = lignes[identifiant][0], {identifiant}
        valeur = defaut
        while courant is not None and courant in lignes and courant not in vus:
            vus.add(courant)
            parent, propre_parent = lignes[courant]
            if propre_parent:
                valeur = propre_parent
                break
            courant = parent
        resultat[identifiant] = (valeur, True)
    return resultat


def structures_reglables(user) -> set[int] | None:
    """Structures dont l'utilisateur peut régler le quorum : None pour tout le ministère, sinon la sienne et celles qu'elle contient."""
    from .utilisateurs import perimetre_ids

    if perimetre_ids(user) is None:
        return None
    profil = getattr(user, "profil", None)
    racines = []
    if profil is not None:
        if profil.structure_id and profil.role not in ROLES_SIMPLES:
            racines.append(profil.structure)
        if profil.interim_id:
            racines.append(profil.interim)
    return structures_sous(racines) if racines else set()
